"""Testes dos endpoints web para background jobs e automações do MapScout."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.web.app import app, obter_sessao

client = TestClient(app)


@pytest.fixture(autouse=True)
def configurar_sessao_teste(
    sessao: Session, engine_memoria: Engine, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Sobrescreve a dependência de sessão do FastAPI para usar a fixture em memória."""
    app.dependency_overrides[obter_sessao] = lambda: sessao
    monkeypatch.setattr("mapscout.web.app._engine", engine_memoria)
    client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
    client.headers["Origin"] = "http://testserver"
    yield
    client.cookies.clear()
    app.dependency_overrides.clear()


def test_status_job_endpoint() -> None:
    """Verifica retorno do endpoint HTMX de status do job."""
    response = client.get("/partials/jobs/status")
    assert response.status_code == 200
    assert "job-status-banner" in response.text


def test_modal_nova_varredura_endpoint() -> None:
    """Verifica retorno do modal de nova varredura com campos e presets."""
    response = client.get("/partials/modal/varrer")
    assert response.status_code == 200
    assert "Nova Varredura" in response.text
    assert "Campinas" in response.text
    assert "input-categoria" in response.text


def test_modal_automacoes_endpoint() -> None:
    """Verifica retorno do modal com tarefas agendadas do APScheduler."""
    response = client.get("/partials/automacoes")
    assert response.status_code == 200
    assert "Automações em Segundo Plano" in response.text
    assert "APScheduler" in response.text


def test_enriquecer_job_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifica disparo de enriquecimento via requisição POST."""
    monkeypatch.setattr(
        "mapscout.web.app.gerenciador_tarefas.iniciar_enriquecimento",
        AsyncMock(return_value=True),
    )
    response = client.post("/api/jobs/enriquecer")
    assert response.status_code == 200
    assert "job-status-banner" in response.text


def test_cancelar_job_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifica cancelamento de job via requisição POST."""
    monkeypatch.setattr("mapscout.web.app.gerenciador_tarefas.execucao_id", "teste")
    monkeypatch.setattr(
        "mapscout.web.app.gerenciador_tarefas.cancelar", lambda identidade: True
    )
    response = client.post("/api/jobs/cancelar", data={"execucao_id": "teste"})
    assert response.status_code == 200
    assert "job-status-banner" in response.text


def test_disparar_automacao_endpoint(
    engine_memoria: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifica execução manual de rotina de conformidade."""
    from mapscout.config import scheduler_ativado
    from mapscout.tasks.scheduler import consultar_automacoes

    # O cenário valida o endpoint no modo operacional artificial. A fixture
    # global mantém o scheduler desativado para os demais testes.
    monkeypatch.setenv("MAPSCOUT_SCHEDULER", "ativado")
    monkeypatch.setattr("mapscout.web.app.SCHEDULER_ATIVADO", scheduler_ativado())
    monkeypatch.setattr("mapscout.tasks.scheduler._agendador", None)
    with TestClient(app, headers={"Origin": "http://testserver"}) as cli:
        cli.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        response = cli.post(
            "/api/automacoes/conformidade_google/executar",
            data={
                "confirmar": "true",
                "processo_id": consultar_automacoes()["processo_id"],
            },
        )
    assert response.status_code == 200
    assert "Refresh cadastral não implementado" in response.text
    assert "datas de checagem foram preservadas" in response.text


def test_favicon_endpoint() -> None:
    """Verifica que /favicon.ico responde com 200 OK e imagem SVG."""
    response = client.get("/favicon.ico")
    assert response.status_code == 200
    assert "svg" in response.headers.get("content-type", "")


def test_buscar_cidades_endpoint() -> None:
    """Verifica endpoint de autocompletar de cidades brasileiras."""
    response = client.get("/api/cidades/busca?q=Campinas")
    assert response.status_code == 200
    dados = response.json()
    assert len(dados) > 0
    assert dados[0]["nome"] == "Campinas"
    assert dados[0]["uf"] == "SP"
