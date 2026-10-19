"""Detector puro: um 404 armazenado nao equivale a indisponibilidade atual."""

import hashlib
import json

from mapscout.classification.presence import classificar_por_url
from mapscout.db.models import Place
from mapscout.opportunities.destinations import (
    HOST_RULES_HASH,
    LIMITES_DESTINO,
    detectar_destino,
)
from mapscout.opportunities.mobile import (
    LIMITES_MOBILE,
    TIPO_MOBILE,
    elegivel_mobile,
    estado_mobile,
)
from mapscout.opportunities.schemas import RULES_VERSION, AssessmentSnapshot, Evidence
from mapscout.web.security import url_externa_segura

CAMPOS_V2 = ("website_uri", "website_status_code", "presence_level", "enriquecido_em")
CAMPOS = (*CAMPOS_V2, "has_mobile_viewport")


def fingerprint(place: Place) -> str:
    """Preserva valores e datas dos sinais realmente usados pelo detector."""
    entrada = place.model_dump(mode="json", include=set(CAMPOS))
    return fingerprint_dos_campos(entrada)


def fingerprint_dos_campos(entrada: dict[str, object]) -> str:
    """Compartilha serializacao canonica sem construir uma entidade de banco."""
    serializado = json.dumps([RULES_VERSION, HOST_RULES_HASH, entrada], sort_keys=True)
    return hashlib.sha256(serializado.encode()).hexdigest()


def fingerprint_v2(place: Place) -> str:
    """Conserva serializacao da versao historica, sem reinterpretar snapshots."""
    entrada = place.model_dump(mode="json", include=set(CAMPOS_V2))
    serializado = json.dumps(
        ["opportunities-v2", HOST_RULES_HASH, entrada], sort_keys=True
    )
    return hashlib.sha256(serializado.encode()).hexdigest()


def contexto_hash(id: int, versao: str, entrada: str, ultimo: int) -> str:
    """Compartilha o token de contexto entre SQL e acompanhamento individual."""
    return hashlib.sha256(f"{id}:{versao}:{entrada}:{ultimo}".encode()).hexdigest()


def avaliar_conjunto(place: Place) -> AssessmentSnapshot:
    """Avalia as tres familias autorizadas sem rede ou alteracao de presenca."""
    antigo = avaliar(place)
    destino = detectar_destino(place.website_uri)
    tipos = (
        (["revisao_link_http404"] if elegivel(place) else [])
        + ([destino] if destino else [])
        + ([TIPO_MOBILE] if elegivel_mobile(place) else [])
    )
    return AssessmentSnapshot(
        schema_version=3,
        resultado="avaliado" if tipos else antigo.resultado,
        motivo="Hipoteses sobre sinais locais; verificacao humana necessaria."
        if tipos
        else antigo.motivo,
        evidencias=[
            *antigo.evidencias,
            Evidence(
                campo="has_mobile_viewport",
                valor=place.has_mobile_viewport,
                estado="desconhecido"
                if place.has_mobile_viewport is None
                else "registrado",
            ),
        ],
        tipos=tipos,
        familias={
            "revisao_tecnica": antigo.resultado,
            "destino_digital": "avaliado" if destino else "inconclusivo",
            "manutencao_tecnica_web": estado_mobile(place),
        },
        limitacoes=(
            antigo.limitacoes
            if "revisao_link_http404" in tipos
            else ["Sinais locais nao comprovam o funcionamento atual do destino."]
        )
        + LIMITES_DESTINO
        + LIMITES_MOBILE,
    )


def avaliar(place: Place) -> AssessmentSnapshot:
    """Classifica exclusivamente a coerencia do HTTP 404 registrado, sem rede."""
    valores = place.model_dump(mode="json", include=set(CAMPOS_V2))
    evidencias = [
        Evidence(
            campo=campo,
            valor=valores[campo],
            estado="desconhecido" if valores[campo] is None else "registrado",
        )
        for campo in CAMPOS_V2
    ]
    if not url_externa_segura(place.website_uri) or place.enriquecido_em is None:
        return AssessmentSnapshot(
            resultado="insuficiente",
            motivo="URL valida e enriquecimento registrado sao necessarios.",
            evidencias=evidencias,
        )
    if place.website_status_code is None:
        return AssessmentSnapshot(
            resultado="insuficiente",
            motivo="Nao ha resposta HTTP registrada; nivel ou timeout nao bastam.",
            evidencias=evidencias,
        )
    if place.website_status_code != 404:
        return AssessmentSnapshot(
            resultado="avaliado",
            motivo="O HTTP registrado nao e 404; nenhuma oportunidade deste tipo.",
            evidencias=evidencias,
        )
    if place.presence_level != 2 or classificar_por_url(place.website_uri) is not None:
        return AssessmentSnapshot(
            resultado="inconclusivo",
            motivo="HTTP 404 sem classificacao coerente de presenca.",
            evidencias=evidencias,
        )
    return AssessmentSnapshot(
        resultado="avaliado",
        motivo=(
            "HTTP 404 e nivel 2 coerentes no registro; oportunidade potencial, "
            "nao necessidade comprovada."
        ),
        evidencias=evidencias,
    )


def elegivel(place: Place) -> bool:
    """Indica o unico caso sustentado, sem inferir diagnosticos adicionais."""
    return avaliar(place).resultado == "avaliado" and place.website_status_code == 404
