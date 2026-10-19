"""Cache persistente de chamadas de IA por place_id e hash de entrada."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError
from sqlmodel import Session, col, select

from mapscout.ai.schemas import AbordagemLead, validar_ancoragem
from mapscout.db.models import AiCache, Place


def calcular_hash_place(place: Place) -> str:
    """Calcula o hash SHA-256 dos campos de entrada do lead."""
    dados = {
        "versao": 2,
        "entrada": {
            campo: getattr(place, campo)
            for campo in (
                "place_id",
                "display_name",
                "website_uri",
                "presence_level",
                "presence_evidence",
                "rating",
                "user_rating_count",
                "cidade",
                "emails",
                "instagram_url",
                "facebook_url",
            )
        },
    }
    entrada = json.dumps(dados, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(entrada.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ConsultaCache:
    """Consulta sem escrita, distinguindo ausencia de cache incompativel."""

    estado: Literal["cache_valido", "ausente", "cache_invalido"]
    abordagem: AbordagemLead | None = None


def consultar_abordagem_cache(sessao: Session, place: Place) -> ConsultaCache:
    """Le somente cache atual e revalida schema e ancoragem contra o Place."""
    consulta = (
        select(AiCache)
        .where(
            col(AiCache.place_id) == place.place_id,
            col(AiCache.hash_entrada) == calcular_hash_place(place),
        )
        .order_by(col(AiCache.id).desc())
    )
    registro = sessao.exec(consulta).first()
    if registro is None:
        antigo = sessao.exec(
            select(AiCache).where(
                col(AiCache.place_id) == place.place_id,
            )
        ).first()
        return ConsultaCache("cache_invalido" if antigo else "ausente")
    try:
        abordagem = AbordagemLead.model_validate_json(registro.resposta_json)
    except ValidationError:
        return ConsultaCache("cache_invalido")
    if not validar_ancoragem(abordagem, place):
        return ConsultaCache("cache_invalido")
    return ConsultaCache("cache_valido", abordagem)


def obter_abordagem_cache(sessao: Session, place: Place) -> AbordagemLead | None:
    """Recupera somente uma abordagem compativel e ancorada no registro atual."""
    return consultar_abordagem_cache(sessao, place).abordagem


def salvar_abordagem_cache(
    sessao: Session,
    place_id: str,
    hash_entrada: str,
    abordagem: AbordagemLead,
) -> None:
    """Salva a abordagem no banco de dados para evitar recomputação."""
    linha = AiCache(
        place_id=place_id,
        hash_entrada=hash_entrada,
        resposta_json=abordagem.model_dump_json(),
    )
    sessao.add(linha)
    sessao.commit()
