"""Selecao de exportacao pela consulta existente da lista e blocklist atual."""

from sqlmodel import Session

from mapscout.ai.cache import consultar_abordagem_cache
from mapscout.db.models import Place
from mapscout.db.repo import esta_bloqueado
from mapscout.web.queries import filtrar_leads
from mapscout.web.schemas import ExportacaoFiltros, ExportacaoPreviaResponse


def preparar_exportacao(
    sessao: Session,
    filtros: ExportacaoFiltros,
) -> tuple[list[Place], ExportacaoPreviaResponse]:
    """Consulta todos os filtrados, excluindo bloqueios antes de ler cache."""
    itens, _ = filtrar_leads(
        sessao,
        busca=filtros.busca,
        cidade=filtros.cidade,
        nivel=filtros.nivel,
        status_lead=filtros.status_lead,
        min_score=filtros.min_score,
        limite=None,
        ordenacao="score_desc",
    )
    elegiveis = [
        item["place"] for item in itens if esta_bloqueado(sessao, item["place"]) is None
    ]
    com_abordagem = sum(
        consultar_abordagem_cache(sessao, place).abordagem is not None
        for place in elegiveis
    )
    return elegiveis, ExportacaoPreviaResponse(
        filtros=filtros,
        elegiveis=len(elegiveis),
        bloqueados=len(itens) - len(elegiveis),
        com_abordagem=com_abordagem,
        sem_abordagem=len(elegiveis) - com_abordagem,
    )
