"""Opt-in do scheduler com bancos artificiais e rotinas externas proibidas."""

from __future__ import annotations

import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

import mapscout.tasks.scheduler as scheduler
import mapscout.web.app as web
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.config import scheduler_ativado
from mapscout.tasks.manager import TaskManager


def configurar(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv("MAPSCOUT_SCHEDULER", raising=False)
    else:
        monkeypatch.setenv("MAPSCOUT_SCHEDULER", value)
    monkeypatch.setattr(web, "SCHEDULER_ATIVADO", scheduler_ativado())


@pytest.fixture(autouse=True)
def isolamento(monkeypatch: pytest.MonkeyPatch, manager: TaskManager) -> list[str]:
    """Nenhuma rotina pode disparar automaticamente, mesmo no caso ativado."""
    attempts: list[str] = []

    async def proibida(*_args: object, **_kwargs: object) -> int:
        attempts.append("job")
        raise AssertionError("Job periódico executado durante teste isolado")

    monkeypatch.setattr(web, "gerenciador_tarefas", manager)
    monkeypatch.setattr(scheduler, "gerenciador_tarefas", manager)
    monkeypatch.setattr(scheduler, "_agendador", None)
    monkeypatch.setattr(scheduler, "_historico_rotinas", {})
    monkeypatch.setattr(scheduler, "_execucoes_ativas", {})
    monkeypatch.setattr(scheduler, "rotina_conformidade_google", proibida)
    monkeypatch.setattr(scheduler, "rotina_rechecar_sites_caidos", proibida)
    return attempts


@pytest.fixture
def manager() -> TaskManager:
    return TaskManager()


@pytest.mark.parametrize("value", [None, "desativado", "ativado"])
def test_configuracao_estrita(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    configurar(monkeypatch, value)
    assert scheduler_ativado() is (value == "ativado")


@pytest.mark.parametrize(
    "value", ["", "true", "false", "1", "Ativado", " ativado", "ativado\n"]
)
def test_configuracao_invalida(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MAPSCOUT_SCHEDULER", value)
    with pytest.raises(ValueError, match="MAPSCOUT_SCHEDULER"):
        scheduler_ativado()


@pytest.mark.parametrize("value", [None, "desativado", "ativado"])
def test_reconciliacao_real_independe_do_scheduler(
    monkeypatch: pytest.MonkeyPatch,
    engine_memoria: Engine,
    isolamento: list[str],
    value: str | None,
) -> None:
    configurar(monkeypatch, value)
    path = engine_memoria.url.database
    assert path is not None
    request_id = str(uuid4())
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "INSERT INTO opportunity_evaluation_batches "
            "(request_id,autor,payload_hash,rules_version,processo_id,estado,"
            "iniciado_em) "
            "VALUES (?, 'artificial', 'hash', 'opportunities-v3', 'anterior', "
            "'em_execucao', '2026-01-01')",
            (request_id,),
        )
        connection.commit()
    if value != "ativado":

        def proibido(*_args: object, **_kwargs: object) -> None:
            pytest.fail("Scheduler desativado tentou instanciar ou registrar jobs")

        monkeypatch.setattr(scheduler, "obter_agendador", proibido)
        monkeypatch.setattr(scheduler, "configurar_tarefas_padrao", proibido)
        monkeypatch.setattr(
            "apscheduler.schedulers.asyncio.AsyncIOScheduler.__init__", proibido
        )

    async def executar() -> None:
        async with web.lifespan(web.app):
            with closing(sqlite3.connect(path)) as connection:
                assert connection.execute(
                    "SELECT estado FROM opportunity_evaluation_batches "
                    "WHERE request_id=?",
                    (request_id,),
                ).fetchone() == ("interrompido",)
            state = scheduler.consultar_automacoes()
            if value == "ativado":
                assert state["scheduler_estado"] == "executando"
                assert [r["intervalo_segundos"] for r in state["rotinas"]] == [
                    86400,
                    43200,
                ]
                assert all(
                    r["registrada"] and r["proxima_execucao"] for r in state["rotinas"]
                )
            else:
                assert scheduler._agendador is None
                assert state["scheduler_estado"] == "parado"
                assert all(
                    not r["registrada"] and r["execucao"] is None
                    for r in state["rotinas"]
                )
            await asyncio.sleep(0)
        await asyncio.sleep(0)  # Permite concluir shutdown do APScheduler em memória.
        assert scheduler._agendador is None

    asyncio.run(executar())
    assert isolamento == []


@pytest.mark.parametrize("value", [None, "desativado"])
def test_http_scheduler_indisponivel_sem_execucao(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    isolamento: list[str],
) -> None:
    configurar(monkeypatch, value)

    def proibido(*_args: object, **_kwargs: object) -> None:
        pytest.fail("HTTP com scheduler indisponível tentou executar rotina")

    monkeypatch.setattr(web, "executar_rotina_manual", proibido)
    monkeypatch.setattr("mapscout.web.automacoes.executar_rotina_manual", proibido)
    with TestClient(web.app, headers={"Origin": "http://testserver"}) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        state = client.get("/api/v1/automacoes").json()
        assert state["scheduler_estado"] == "parado"
        assert all(not r["registrada"] for r in state["rotinas"])
        assert client.get("/partials/automacoes").status_code == 200
        for routine in ("conformidade_google", "rechecar_sites_caidos"):
            assert (
                client.post(
                    f"/api/v1/automacoes/{routine}/executar",
                    json={"confirmar": True, "processo_id": state["processo_id"]},
                ).status_code
                == 503
            )
            assert (
                client.post(
                    f"/api/automacoes/{routine}/executar",
                    data={"confirmar": "true", "processo_id": state["processo_id"]},
                ).status_code
                == 503
            )
        assert (
            client.post(
                "/api/v1/automacoes/inexistente/executar",
                json={"confirmar": True, "processo_id": state["processo_id"]},
            ).status_code
            == 404
        )
    assert scheduler._agendador is None
    assert isolamento == []


@pytest.mark.parametrize("value", ["ativado", "desativado"])
def test_cleanup_avaliacao_local_preservado(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
    isolamento: list[str],
    manager: TaskManager,
) -> None:
    configurar(monkeypatch, value)

    async def executar() -> None:
        async with web.lifespan(web.app):
            manager.tipo = "avaliacao_local"
            manager.status = "running"
            task = asyncio.create_task(asyncio.Event().wait())
            manager._tarefa_async = task
            await asyncio.sleep(0)
        assert task.cancelled()
        await asyncio.sleep(0)
        assert scheduler._agendador is None

    asyncio.run(executar())
    assert isolamento == []


@pytest.mark.parametrize("mode", ["consulta", "qualificacao"])
def test_opt_in_nao_remove_recusa_de_lifespan_restrito(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    isolamento: list[str],
) -> None:
    configurar(monkeypatch, "ativado")
    monkeypatch.setattr(web, "MODO_REVISAO", mode)

    def proibido(*_args: object) -> None:
        pytest.fail("Modo restrito ultrapassou a recusa do lifespan")

    monkeypatch.setattr(web, "validar_banco_preparado", proibido)

    async def executar() -> None:
        async with web.lifespan(web.app):
            pytest.fail("Lifespan restrito foi aceito")

    with pytest.raises(RuntimeError, match="lifespan=off"):
        asyncio.run(executar())
    assert scheduler._agendador is None
    assert isolamento == []


def test_configuracoes_operacionais_nao_ativam_validacao() -> None:
    root = Path(__file__).resolve().parents[1]
    compose = (root / "deploy/compose.yaml").read_text(encoding="utf-8")
    assert "MAPSCOUT_SCHEDULER: ${MAPSCOUT_SCHEDULER-desativado}" in compose
    for name in (
        "compose.validation.yaml",
        "compose.local-validation.yaml",
        "compose.restore.yaml",
    ):
        text = (root / "deploy" / name).read_text(encoding="utf-8")
        assert "MAPSCOUT_SCHEDULER: desativado" in text
    for name in (
        "Dockerfile",
        "deploy/Dockerfile.piloto",
        "deploy/compose.piloto.yaml",
        "render.yaml",
    ):
        text = (root / name).read_text(encoding="utf-8")
        assert "MAPSCOUT_SCHEDULER=ativado" not in text
        assert "MAPSCOUT_SCHEDULER: ativado" not in text
    assert "MAPSCOUT_SCHEDULER=desativado" in (
        root / "deploy/config.example"
    ).read_text(encoding="utf-8")
