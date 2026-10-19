"""Runner sequencial local hospedado no TaskManager existente."""

import asyncio
import logging

from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityEvaluationBatch,
    OpportunityEvaluationBatchItem,
    agora_utc,
)
from mapscout.db.opportunity_batches import falhar_item, finalizar, processar_item
from mapscout.tasks.manager import TaskManager

logger = logging.getLogger(__name__)


def _processar(engine: Engine, id: int, autor: str) -> str | None:
    try:
        with Session(engine) as sessao:
            return processar_item(sessao, id, autor)
    except Exception:
        logger.exception("Falha individual na avaliacao local")
        with Session(engine) as sessao:
            falhar_item(sessao, id)
        return None


async def executar_lote(
    manager: TaskManager, engine: Engine, batch_id: int, autor: str
) -> None:
    """Processa um item por thread/sessao, sem rede ou repeticao automatica."""
    try:
        with Session(engine) as sessao:
            ids = [
                i.id
                for i in sessao.exec(
                    select(OpportunityEvaluationBatchItem)
                    .where(OpportunityEvaluationBatchItem.batch_id == batch_id)
                    .order_by(col(OpportunityEvaluationBatchItem.ordem))
                )
            ]
        manager.total = len(ids)
        for id in ids:
            assert id is not None
            thread = asyncio.create_task(
                asyncio.to_thread(_processar, engine, id, autor)
            )
            try:
                afetado = await asyncio.shield(thread)
            except asyncio.CancelledError:
                # A thread pode commitar: aguardar antes de marcar remanescentes.
                await thread
                raise
            if afetado:
                with Session(engine) as sessao:
                    ids_oportunidades = sessao.exec(
                        select(LeadOpportunity.id)
                        .join(
                            OpportunityAssessment,
                            col(OpportunityAssessment.id)
                            == col(LeadOpportunity.assessment_id),
                        )
                        .where(OpportunityAssessment.place_id == afetado)
                    )
                    manager.registrar_assessments(
                        afetado, {id for id in ids_oportunidades if id is not None}
                    )
            manager.progresso_atual += 1
            manager.porcentagem = manager.progresso_atual * 100 // max(1, manager.total)
        with Session(engine) as sessao:
            finalizar(sessao, batch_id)
            batch = sessao.get(OpportunityEvaluationBatch, batch_id)
            assert batch is not None
            manager.status = (
                "partially_completed"
                if batch.estado == "parcialmente_concluido"
                else "failed"
                if batch.estado == "falhou"
                else "completed"
            )
            manager.mensagem = (
                f"Avaliacao local: {batch.estado}. Consulte o recibo persistido."
            )
    except BaseException:
        manager.status = "failed"
        with Session(engine) as sessao:
            finalizar(sessao, batch_id, interrompido=True)
        raise
    finally:
        manager.encerrado_em = agora_utc()
        manager.reserva_admissao = False
