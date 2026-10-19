"""Hipotese local de revisao do sinal mobile, nunca diagnostico de responsividade."""

from typing import Literal

from mapscout.classification.presence import classificar_por_url
from mapscout.db.models import Place
from mapscout.opportunities.destinations import detectar_destino, host_destino_seguro
from mapscout.opportunities.schemas import OpportunityResponse

TIPO_MOBILE: Literal["revisao_viewport_mobile"] = "revisao_viewport_mobile"
FATO_MOBILE = (
    "O cadastro local registra que o parser nao identificou o sinal de viewport mobile."
)
LIMITES_MOBILE = [
    "A flag local nao comprova falta de responsividade ou necessidade comercial.",
    "URL final, HTML analisado e experiencia atual em celulares nao estao comprovados.",
    "HTTP 200 pode corresponder a challenge/WAF; "
    "o parser pode produzir falso positivo.",
    "O enriquecimento registrado nao comprova o momento da requisicao HTTP.",
    "Verificacao humana do endereco, configuracao e navegacao mobile e necessaria.",
]


def estado_mobile(place: Place) -> Literal["avaliado", "insuficiente", "inconclusivo"]:
    """Classifica apenas suficiência/coerencia dos campos locais, sem rede."""
    if host_destino_seguro(place.website_uri) is None or place.enriquecido_em is None:
        return "insuficiente"
    if (
        detectar_destino(place.website_uri) is not None
        or classificar_por_url(place.website_uri) is not None
    ):
        return "inconclusivo"
    if place.website_status_code is None or place.has_mobile_viewport is None:
        return "insuficiente"
    if place.website_status_code != 200:
        return "inconclusivo"
    if place.has_mobile_viewport is True:
        return "avaliado"
    return "avaliado" if place.presence_level == 8 else "inconclusivo"


def elegivel_mobile(place: Place) -> bool:
    """Exige flag false e todos os gates aprovados sem reclassificar o lead."""
    return (
        estado_mobile(place) == "avaliado"
        and place.presence_level == 8
        and place.has_mobile_viewport is False
    )


def descrever_mobile(id: int) -> OpportunityResponse:
    """Descreve somente uma verificacao tecnica potencial, com confianca limitada."""
    return OpportunityResponse(
        id=id,
        tipo=TIPO_MOBILE,
        familia="manutencao_tecnica_web",
        servico_id="revisao_mobile",
        servico="Revisao do sinal de viewport mobile",
        fato=FATO_MOBILE,
        inferencia="Pode valer verificar a configuracao e a experiencia em celulares.",
        motivo_confianca=" ".join(LIMITES_MOBILE),
    )
