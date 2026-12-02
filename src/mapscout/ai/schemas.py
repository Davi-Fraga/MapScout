"""Schemas Pydantic da camada de IA e validação de ancoragem estrita."""

from __future__ import annotations

from pydantic import BaseModel, Field

from mapscout.ai.lead_copy import texto_ancorado
from mapscout.db.models import Place


class AbordagemLead(BaseModel):
    """Rascunho de abordagem comercial personalizada ancorada em dados reais."""

    gancho_comercial: str = Field(
        description="A dor central identificada na presença digital da empresa."
    )
    justificativa: str = Field(
        description="Por que abordar esta empresa, citando campo real."
    )
    mensagem_whatsapp: str = Field(
        description="Mensagem direta e consultiva para contato no WhatsApp."
    )
    mensagem_email: str | None = Field(
        default=None,
        description="E-mail consultivo de diagnóstico rápido (se houver e-mail).",
    )


def validar_ancoragem(abordagem: AbordagemLead, place: Place) -> bool:
    """Valida todos os campos contra o texto conservador permitido ao cadastro."""
    return (
        abordagem.gancho_comercial,
        abordagem.justificativa,
        abordagem.mensagem_whatsapp,
        abordagem.mensagem_email,
    ) == texto_ancorado(place)
