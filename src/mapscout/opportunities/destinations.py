"""Reconhecimento conservador do destino local, sem inferir ausencia de site."""

import hashlib
import json
import re
from urllib.parse import urlsplit

from mapscout.dominios import CONSTRUTOR_GRATIS, MARKETPLACE, SOCIAL
from mapscout.opportunities.schemas import OpportunityResponse
from mapscout.web.security import url_externa_segura

AGREGADORES = frozenset({"linktr.ee", "beacons.ai", "bio.link", "campsite.bio"})
HOST_RULES_HASH = hashlib.sha256(
    json.dumps(
        [
            "host-exato-tenant-v1",
            sorted(SOCIAL),
            sorted(MARKETPLACE),
            sorted(CONSTRUTOR_GRATIS),
            sorted(AGREGADORES),
        ]
    ).encode()
).hexdigest()
TIPOS = {
    "revisao_destino_sem_url": "Nao ha URL preenchida no campo de site local.",
    "revisao_destino_whatsapp": "A URL cadastrada aponta para endereco WhatsApp.",
    "revisao_destino_social": "A URL cadastrada aponta para plataforma social.",
    "revisao_destino_agregador": "A URL cadastrada aponta para agregador de links.",
    "revisao_destino_marketplace": "A URL cadastrada aponta para marketplace.",
    "revisao_destino_subdominio": "A URL usa subdominio de plataforma compartilhada.",
}
LIMITES_DESTINO = [
    "O endereco registrado nao comprova ausencia de site proprio em outro endereco.",
    "Titularidade, destino final e funcionamento atual nao foram verificados.",
    "Subdominio nao comprova gratuidade, qualidade ou plano contratado.",
    "Necessidade, interesse e impacto comercial permanecem desconhecidos.",
]


def host_destino_seguro(valor: str | None) -> str | None:
    """Valida o hostname real e porta pela politica conservadora do Engine."""
    if valor is None or not url_externa_segura(valor):
        return None
    url = urlsplit(valor)
    host = (url.hostname or "").lower()
    try:
        host = host.encode("idna").decode("ascii")
        host.encode("ascii").decode("idna")
    except UnicodeError:
        return None
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host):
        return None
    if (
        any(
            not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
            for label in host.split(".")
        )
        or len(host) > 253
    ):
        return None
    if url.port not in {None, 443 if url.scheme.lower() == "https" else 80}:
        return None
    return host


def detectar_destino(valor: str | None) -> str | None:
    """Reconhece somente URL segura e hosts explicitamente conhecidos."""
    if valor is None or not valor.strip():
        return "revisao_destino_sem_url"
    host = host_destino_seguro(valor)
    if host is None:
        return None
    url = urlsplit(valor)
    if host in {"wa.me", "api.whatsapp.com", "chat.whatsapp.com"} or (
        host in {"whatsapp.com", "www.whatsapp.com"} and url.path.rstrip("/") == "/send"
    ):
        return "revisao_destino_whatsapp"
    # Only exact platform roots and conventional www are recognized here.
    canonical = host.removeprefix("www.")
    for domains, tipo in (
        (AGREGADORES, "revisao_destino_agregador"),
        (SOCIAL - AGREGADORES, "revisao_destino_social"),
        (MARKETPLACE, "revisao_destino_marketplace"),
    ):
        if canonical in domains:
            return tipo
    for domain in CONSTRUTOR_GRATIS:
        if host.endswith("." + domain):
            tenant = host[: -(len(domain) + 1)]
            if "." not in tenant and tenant not in {
                "www",
                "api",
                "admin",
                "app",
                "docs",
                "support",
                "status",
            }:
                return "revisao_destino_subdominio"
    return None


def descrever_oportunidade(id: int, tipo: str) -> OpportunityResponse:
    """Descreve hipotese permitida por tipo, sem reinterpretar dados atuais."""
    from mapscout.opportunities.process_evidence import SERVICES

    for service, (family, human_type, label) in SERVICES.items():
        if tipo == human_type:
            return OpportunityResponse(
                id=id,
                tipo=tipo,
                familia=family,
                servico_id=service,
                servico=label,
                fato=(
                    "Existe um relato de processo registrado pelo operador "
                    "como declaracao da empresa."
                ),
                inferencia="Pode ser util verificar a necessidade especifica relatada.",
                motivo_confianca=(
                    "Relato manual, sem comprovacao de viabilidade ou interesse."
                ),
            )
    if tipo == "revisao_link_http404":
        return OpportunityResponse(id=id)
    if tipo == "revisao_viewport_mobile":
        from mapscout.opportunities.mobile import descrever_mobile

        return descrever_mobile(id)
    if tipo not in TIPOS:
        raise ValueError("Tipo de oportunidade incompatível.")
    return OpportunityResponse(
        id=id,
        tipo=tipo,
        familia="destino_digital",
        servico_id="revisao_destino",
        servico="Revisao do destino digital cadastrado",
        fato=TIPOS[tipo],
        inferencia="Pode ser util confirmar qual endereco a empresa prefere divulgar.",
        motivo_confianca=(
            "Campo local observado; site proprio e necessidade desconhecidos."
        ),
    )
