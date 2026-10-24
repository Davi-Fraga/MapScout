"""Falhas do lifespan com banco descartável e recursos sentinela."""

from __future__ import annotations

import asyncio
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.pool import QueuePool

import mapscout.db.opportunity_batches as batches
import mapscout.tasks.scheduler as scheduler
import mapscout.web.app as web
from mapscout.tasks.manager import TaskManager


@pytest.mark.parametrize("ativado", [False, True])
@pytest.mark.parametrize(
    "falha", [None, "reconciliar", "iniciar", "corpo", "cancelar", "parar"]
)
def test_cleanup_em_todas_as_saidas(
    monkeypatch: pytest.MonkeyPatch,
    engine_memoria: Engine,
    ativado: bool,
    falha: str | None,
) -> None:
    pool = engine_memoria.pool
    assert isinstance(pool, QueuePool)
    manager = TaskManager()
    monkeypatch.setattr(web, "gerenciador_tarefas", manager)
    monkeypatch.setattr(web, "SCHEDULER_ATIVADO", ativado)
    estado = {"recurso": False}
    sessoes: list[object] = []

    def reconciliar(sessao: object, processo: str) -> None:
        sessoes.append(sessao)
        if falha == "reconciliar":
            raise RuntimeError("reconciliar")

    def iniciar(engine: Engine) -> None:
        assert engine is engine_memoria
        estado["recurso"] = True
        if falha == "iniciar":
            raise RuntimeError("iniciar")

    def parar() -> None:
        estado["recurso"] = False
        if falha == "parar":
            raise RuntimeError("parar")

    start = Mock(side_effect=iniciar)
    stop = Mock(side_effect=parar)
    monkeypatch.setattr(batches, "reconciliar_restart", reconciliar)
    monkeypatch.setattr(web, "iniciar_agendador", start)
    monkeypatch.setattr(web, "parar_agendador", stop)

    async def executar() -> None:
        finalizada = asyncio.Event()
        pronta = asyncio.Event()

        async def avaliar() -> None:
            try:
                pronta.set()
                await asyncio.Event().wait()
            finally:
                await asyncio.sleep(0)
                finalizada.set()

        task = asyncio.create_task(avaliar())
        manager.tipo = "avaliacao_local"
        manager.status = "running"
        manager._tarefa_async = task
        await pronta.wait()
        try:
            async with web.lifespan(web.app):
                assert pool.checkedout() == 0
                if falha == "corpo":
                    raise RuntimeError("corpo")
                if falha == "cancelar":
                    raise asyncio.CancelledError
        finally:
            assert task.done()
            assert task.cancelled()
            assert finalizada.is_set()
            assert not estado["recurso"]
            assert pool.checkedout() == 0
            assert len(sessoes) == 1
            esperado = ativado and falha != "reconciliar"
            assert start.call_count == int(esperado)
            assert stop.call_count == int(esperado)

    erro = falha in {"reconciliar", "corpo"} or (
        ativado and falha in {"iniciar", "parar"}
    )
    if falha == "cancelar":
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(executar())
    elif erro:
        with pytest.raises(RuntimeError, match=falha or ""):
            asyncio.run(executar())
    else:
        asyncio.run(executar())


@pytest.mark.parametrize("etapa", ["configurar", "start"])
def test_inicializacao_parcial_libera_instancia(
    monkeypatch: pytest.MonkeyPatch, etapa: str
) -> None:
    agendador = Mock()
    agendador.running = False
    monkeypatch.setattr(scheduler, "_agendador", None)
    monkeypatch.setattr(scheduler, "AsyncIOScheduler", lambda: agendador)
    monkeypatch.setattr(web, "SCHEDULER_ATIVADO", True)

    def configurar(*args: object) -> None:
        if etapa == "configurar":
            raise RuntimeError("configurar")

    def start() -> None:
        agendador.running = True
        raise RuntimeError("start")

    monkeypatch.setattr(scheduler, "configurar_tarefas_padrao", configurar)
    agendador.start.side_effect = start

    async def executar() -> None:
        async with web.lifespan(web.app):
            pytest.fail("Inicialização deveria falhar")

    with pytest.raises(RuntimeError, match=etapa):
        asyncio.run(executar())
    assert scheduler._agendador is None
    assert agendador.shutdown.call_count == int(etapa == "start")
