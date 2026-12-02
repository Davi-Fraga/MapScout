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


def _listar_itens(engine: Engine, batch_id: int) -> list[int]:
    with Session(engine) as sessao:
        return [
            id
            for id in sessao.exec(
                select(OpportunityEvaluationBatchItem.id)
                .where(OpportunityEvaluationBatchItem.batch_id == batch_id)
                .order_by(col(OpportunityEvaluationBatchItem.ordem))
            )
            if id is not None
        ]


def _processar_e_consultar(
    engine: Engine, id: int, autor: str
) -> tuple[str | None, set[int]]:
    afetado = _processar(engine, id, autor)
    if not afetado:
        return None, set()
    with Session(engine) as sessao:
        ids = sessao.exec(
            select(LeadOpportunity.id)
            .join(
                OpportunityAssessment,
                col(OpportunityAssessment.id) == col(LeadOpportunity.assessment_id),
            )
            .where(OpportunityAssessment.place_id == afetado)
        )
        return afetado, {id for id in ids if id is not None}


def _finalizar(engine: Engine, batch_id: int, interrompido: bool = False) -> str:
    with Session(engine) as sessao:
        finalizar(sessao, batch_id, interrompido=interrompido)
        batch = sessao.get(OpportunityEvaluationBatch, batch_id)
        assert batch is not None
        return batch.estado


async def executar_lote(
    manager: TaskManager, engine: Engine, batch_id: int, autor: str
) -> None:
    """Processa um item por thread/sessao, sem rede ou repeticao automatica."""
    try:
        leitura = asyncio.create_task(
            asyncio.to_thread(_listar_itens, engine, batch_id)
        )
        try:
            ids = await asyncio.shield(leitura)
        except asyncio.CancelledError:
            # Cancelar o await nao encerra a unidade SQL na thread.
            while not leitura.done():
                try:
                    await asyncio.shield(leitura)
                except asyncio.CancelledError:
                    continue
            leitura.result()
            raise
        manager.total = len(ids)
        for id in ids:
            assert id is not None
            thread = asyncio.create_task(
                asyncio.to_thread(_processar_e_consultar, engine, id, autor)
            )
            try:
                afetado, oportunidades = await asyncio.shield(thread)
            except asyncio.CancelledError:
                # Cancelar o await nao encerra a unidade SQL na thread.
                while not thread.done():
                    try:
                        await asyncio.shield(thread)
                    except asyncio.CancelledError:
                        continue
                afetado, oportunidades = thread.result()
                if afetado:
                    manager.registrar_assessments(afetado, oportunidades)
                raise
            if afetado:
                manager.registrar_assessments(afetado, oportunidades)
            manager.progresso_atual += 1
            manager.porcentagem = manager.progresso_atual * 100 // max(1, manager.total)
        fechamento = asyncio.create_task(
            asyncio.to_thread(_finalizar, engine, batch_id)
        )
        try:
            estado = await asyncio.shield(fechamento)
        except asyncio.CancelledError:
            # Cancelar o await nao encerra a unidade SQL na thread.
            while not fechamento.done():
                try:
                    await asyncio.shield(fechamento)
                except asyncio.CancelledError:
                    continue
            fechamento.result()
            raise
        manager.status = (
            "partially_completed"
            if estado == "parcialmente_concluido"
            else "failed"
            if estado == "falhou"
            else "completed"
        )
        manager.mensagem = f"Avaliacao local: {estado}. Consulte o recibo persistido."
    except BaseException:
        try:
            fechamento = asyncio.create_task(
                asyncio.to_thread(_finalizar, engine, batch_id, True)
            )
            try:
                await asyncio.shield(fechamento)
            except asyncio.CancelledError:
                # Cancelar o await nao encerra a unidade SQL na thread.
                while not fechamento.done():
                    try:
                        await asyncio.shield(fechamento)
                    except asyncio.CancelledError:
                        continue
                fechamento.result()
                raise
        finally:
            # O estado terminal tambem libera a exclusao operacional do manager.
            manager.status = "failed"
        raise
    finally:
        manager.encerrado_em = agora_utc()
        manager.reserva_admissao = False
