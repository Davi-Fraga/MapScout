"""Cliente da camada de IA com ancoragem estrita e gerador consultivo de copy."""

from __future__ import annotations

from typing import Literal

from sqlmodel import Session

from mapscout.ai.cache import (
    calcular_hash_place,
    obter_abordagem_cache,
    salvar_abordagem_cache,
)
from mapscout.ai.lead_copy import texto_ancorado
from mapscout.ai.schemas import AbordagemLead, validar_ancoragem
from mapscout.db.models import Place


class AncoragemError(ValueError):
    """Geracao rejeitada pela validacao de ancoragem existente."""


def _gerar_copy_deterministica(place: Place) -> AbordagemLead:
    """Gera pergunta conservadora baseada somente no cadastro local."""
    gancho, justificativa, whatsapp, email = texto_ancorado(place)
    return AbordagemLead(
        gancho_comercial=gancho,
        justificativa=justificativa,
        mensagem_whatsapp=whatsapp,
        mensagem_email=email,
    )


def gerar_rascunho_abordagem(
    place: Place, *, sessao: Session | None = None
) -> AbordagemLead:
    """Gera abordagem comercial personalizada com cache e validação estrita."""
    abordagem, _ = obter_ou_gerar_abordagem(place, sessao=sessao)
    return abordagem


def obter_ou_gerar_abordagem(
    place: Place,
    *,
    sessao: Session | None = None,
) -> tuple[AbordagemLead, Literal["cache_valido", "gerada"]]:
    """Reutiliza cache validado ou gera o mesmo texto, informando sua origem."""
    hash_entrada = calcular_hash_place(place)

    if sessao is not None:
        em_cache = obter_abordagem_cache(sessao, place)
        if em_cache is not None:
            return em_cache, "cache_valido"

    abordagem = _gerar_copy_deterministica(place)

    if not validar_ancoragem(abordagem, place):
        msg_erro = f"Abordagem violou ancoragem para o place {place.place_id}"
        raise AncoragemError(msg_erro)

    if sessao is not None:
        salvar_abordagem_cache(sessao, place.place_id, hash_entrada, abordagem)

    return abordagem, "gerada"
