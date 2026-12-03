"""Configuração lida de variáveis de ambiente, com padrões conservadores."""

from __future__ import annotations

import os
from typing import Literal

RATE_LIMIT_RPS_PADRAO = 2.0
TETO_CHAMADAS_DIA_PADRAO = 500
PASSO_PADRAO_M = 1200.0
RAIO_MINIMO_M = 300.0
LIMIAR_SATURACAO = 55

ModoRevisao = Literal["desativado", "consulta", "qualificacao"]
RENDER_PUBLIC_ORIGIN = "https://mapscout.onrender.com"
RENDER_INGRESS_POLICY = "fixed-origin-no-forwarded-v1"


def origem_publica_fixa() -> str | None:
    """Exige o perfil publico aprovado completo; outros ambientes ficam inalterados."""
    policy = os.environ.get("MAPSCOUT_RENDER_PROXY_POLICY")
    origin = os.environ.get("MAPSCOUT_PUBLIC_ORIGIN")
    if policy is None and origin is None:
        return None
    if (
        policy != RENDER_INGRESS_POLICY
        or origin != RENDER_PUBLIC_ORIGIN
        or os.environ.get("MAPSCOUT_MODO_REVISAO") != "consulta"
        or "FORWARDED_ALLOW_IPS" in os.environ
    ):
        raise ValueError("Perfil de ingresso publico incompleto ou incompativel.")
    return RENDER_PUBLIC_ORIGIN


def modo_revisao() -> ModoRevisao:
    """Le o modo tecnico de instancia sem aceitar valores desconhecidos."""
    valor = os.environ.get("MAPSCOUT_MODO_REVISAO", "desativado")
    if valor == "desativado":
        return "desativado"
    if valor == "consulta":
        return "consulta"
    if valor == "qualificacao":
        return "qualificacao"
    raise ValueError("MAPSCOUT_MODO_REVISAO invalido; inicializacao recusada.")


def interface_principal() -> Literal["legado", "react"]:
    """Le a selecao de entrada e recusa valores invalidos antes do startup."""
    valor = os.environ.get("MAPSCOUT_INTERFACE_PRINCIPAL", "legado")
    if valor not in {"legado", "react"}:
        raise ValueError("MAPSCOUT_INTERFACE_PRINCIPAL deve ser legado ou react.")
    return "react" if valor == "react" else "legado"


def scheduler_ativado() -> bool:
    """Resolve opt-in estrito e alias legado, recusando qualquer divergencia."""
    valor = os.environ.get("MAPSCOUT_SCHEDULER")
    legado = os.environ.get("MAPSCOUT_AUTOMACOES_AUTOMATICAS")
    if valor is not None and valor not in {"ativado", "desativado"}:
        raise ValueError("MAPSCOUT_SCHEDULER deve ser ativado ou desativado.")
    if legado is not None and legado not in {"habilitadas", "desabilitadas"}:
        raise ValueError(
            "MAPSCOUT_AUTOMACOES_AUTOMATICAS deve ser habilitadas ou desabilitadas."
        )
    if (
        valor is not None
        and legado is not None
        and (valor == "ativado") != (legado == "habilitadas")
    ):
        raise ValueError(
            "MAPSCOUT_SCHEDULER e MAPSCOUT_AUTOMACOES_AUTOMATICAS conflitantes."
        )
    return valor == "ativado" if valor is not None else legado == "habilitadas"


def automacoes_automaticas() -> Literal["habilitadas", "desabilitadas"]:
    """Alias de compatibilidade da autoridade canonica do scheduler."""
    return "habilitadas" if scheduler_ativado() else "desabilitadas"


def _float_do_ambiente(nome: str, padrao: float) -> float:
    """Lê um float de variável de ambiente, caindo no padrão se ausente ou inválido."""
    bruto = os.environ.get(nome)
    if not bruto:
        return padrao
    try:
        return float(bruto)
    except ValueError:
        return padrao


def _int_do_ambiente(nome: str, padrao: int) -> int:
    """Lê um int de variável de ambiente, caindo no padrão se ausente ou inválido."""
    bruto = os.environ.get(nome)
    if not bruto:
        return padrao
    try:
        return int(bruto)
    except ValueError:
        return padrao


def rate_limit_rps() -> float:
    """Requisições por segundo permitidas ao varrer o grid."""
    return _float_do_ambiente("MAPSCOUT_RATE_LIMIT_RPS", RATE_LIMIT_RPS_PADRAO)


def teto_chamadas_dia() -> int:
    """Teto diário de chamadas à Places API — o freio de custo exigido pela regra 6."""
    return _int_do_ambiente("MAPSCOUT_TETO_CHAMADAS_DIA", TETO_CHAMADAS_DIA_PADRAO)


TICKETS_CATEGORIA: dict[str, float] = {
    "dentista": 1.25,
    "odonto": 1.25,
    "medico": 1.30,
    "clinica": 1.30,
    "advogado": 1.30,
    "advocacia": 1.30,
    "engenharia": 1.25,
    "arquiteto": 1.25,
    "arquitetura": 1.25,
    "contabilidade": 1.20,
    "imobiliaria": 1.20,
    "estetica": 1.15,
    "salao": 1.05,
    "restaurante": 1.00,
    "pizzaria": 1.00,
    "oficina": 1.05,
}


def multiplicador_ticket(categoria: str | None) -> float:
    """Devolve o peso estimado de ticket médio para a categoria da empresa."""
    if not categoria:
        return 1.0
    cat_lower = categoria.lower().strip()
    for chave, valor in TICKETS_CATEGORIA.items():
        if chave in cat_lower:
            return valor
    return 1.0
