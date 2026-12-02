"""Startup manual preserva reconciliacao e shutdown sem automacoes periodicas."""

from __future__ import annotations

import asyncio
import runpy
from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.engine import Engine
from sqlmodel import Session

from mapscout.db.models import OpportunityEvaluationBatch as Batch
from mapscout.tasks.manager import TaskManager
from mapscout.web import app as modulo_app


@pytest.mark.parametrize("valor", [None, "habilitadas", "desabilitadas"])
async def test_lifespan_reconcilia_e_cancela_tarefa_sem_exigir_scheduler(
    valor: str | None,
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
    rede_externa_bloqueada: None,
) -> None:
    import mapscout.db.session as db
    import mapscout.tasks.manager as manager
    import mapscout.tasks.scheduler as scheduler

    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "desativado")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.delenv("MAPSCOUT_SCHEDULER", raising=False)
    if valor is None:
        monkeypatch.delenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", raising=False)
    else:
        monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", valor)
    iniciar, parar = Mock(), Mock()
    monkeypatch.setattr(scheduler, "iniciar_agendador", iniciar)
    monkeypatch.setattr(scheduler, "parar_agendador", parar)
    tarefas = TaskManager()
    monkeypatch.setattr(manager, "gerenciador_tarefas", tarefas)
    monkeypatch.setattr(db, "criar_engine", lambda: engine_memoria)
    namespace: dict[str, Any] = runpy.run_path(str(modulo_app.__file__))
    engine: Engine = namespace["_engine"]
    tarefa: asyncio.Task[bool] | None = None
    try:
        with Session(engine) as sessao:
            batch = Batch(
                request_id=str(uuid4()),
                autor="teste",
                payload_hash="artificial",
                rules_version="teste",
                processo_id="processo-anterior",
            )
            sessao.add(batch)
            sessao.commit()
            batch_id = batch.id
            assert batch.estado == "em_execucao"
        async with namespace["lifespan"](namespace["app"]):
            with Session(engine) as sessao:
                reconciliado = sessao.get(Batch, batch_id)
                assert reconciliado is not None
                assert reconciliado.estado == "interrompido"
                assert reconciliado.encerrado_em is not None
            if valor != "habilitadas":
                iniciar.assert_not_called()
            else:
                iniciar.assert_called_once_with(engine)
            parar.assert_not_called()
            tarefa = asyncio.create_task(asyncio.Event().wait())
            tarefas.tipo = "avaliacao_local"
            tarefas.status = "running"
            tarefas._tarefa_async = tarefa
        assert tarefa.cancelled()
        if valor != "habilitadas":
            parar.assert_not_called()
        else:
            parar.assert_called_once_with()
    finally:
        if tarefa is not None and not tarefa.done():
            tarefa.cancel()
        engine.dispose()


@pytest.mark.parametrize(
    ("canonical", "valor", "error"),
    [
        ("desativado", value, "MAPSCOUT_AUTOMACOES_AUTOMATICAS")
        for value in ("", "false", "0", "HABILITADAS", "desabilitadas ")
    ]
    + [
        ("ativado", "desabilitadas", "MAPSCOUT_SCHEDULER.*MAPSCOUT_AUTOMACOES"),
        ("desativado", "habilitadas", "MAPSCOUT_SCHEDULER.*MAPSCOUT_AUTOMACOES"),
        ("ATIVADO", "habilitadas", "MAPSCOUT_SCHEDULER"),
    ],
)
def test_valor_invalido_recusado_antes_de_criar_engine(
    canonical: str,
    valor: str,
    error: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import mapscout.db.session as db

    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "desativado")
    monkeypatch.setenv("MAPSCOUT_SCHEDULER", canonical)
    monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", valor)
    criar = Mock(side_effect=AssertionError("Banco nao deve ser inicializado"))
    monkeypatch.setattr(db, "criar_engine", criar)
    with pytest.raises(ValueError, match=error):
        runpy.run_path(str(modulo_app.__file__))
    criar.assert_not_called()


@pytest.mark.parametrize("modo", ["consulta", "qualificacao"])
async def test_modos_restritos_continuam_exigindo_lifespan_off(
    modo: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(modulo_app, "MODO_REVISAO", modo)
    monkeypatch.setattr(modulo_app, "SCHEDULER_ATIVADO", False)
    with pytest.raises(RuntimeError, match="lifespan=off"):
        async with modulo_app.lifespan(modulo_app.app):
            pytest.fail("Modo restrito nao deve entrar no lifespan")
