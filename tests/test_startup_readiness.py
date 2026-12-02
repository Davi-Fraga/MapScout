"""Startup com SQLite artificial preparado explicitamente e serviços bloqueados."""

from __future__ import annotations

import ast
import asyncio
import socket
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session

import mapscout.db.opportunity_batches as batches
import mapscout.web.app as web
from mapscout.cli import main
from mapscout.config import scheduler_ativado
from mapscout.db.readiness import validar_banco_preparado
from mapscout.db.session import criar_engine


@pytest.fixture(autouse=True)
def sem_servicos(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Mocka apenas serviços nos testes; não muda o lifespan de produção."""

    def negar(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Serviço ou rede externa proibidos neste teste")

    start = Mock()
    monkeypatch.setattr(web, "iniciar_agendador", start)
    monkeypatch.setattr(web, "parar_agendador", Mock())
    monkeypatch.setattr(
        "apscheduler.schedulers.asyncio.AsyncIOScheduler.__init__", negar
    )
    monkeypatch.setattr(socket, "create_connection", negar)
    monkeypatch.setattr(socket, "getaddrinfo", negar)
    # O guard global permite apenas loopback efêmero do próprio teste,
    # necessário ao socketpair interno do event loop Windows.
    return start


def entrar_lifespan() -> None:
    """Exercita o lifecycle em memória, sem servidor de rede."""

    async def executar() -> None:
        async with web.lifespan(web.app):
            pass

    asyncio.run(executar())


@pytest.fixture
def destino(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    path = tmp_path / "startup.sqlite"
    engine = criar_engine(f"sqlite:///{path.as_posix()}")
    monkeypatch.setattr(web, "_engine", engine)
    try:
        yield path
    finally:
        engine.dispose()


def test_ausente_recusa_antes_de_conectar_ou_reconciliar(
    destino: Path,
    monkeypatch: pytest.MonkeyPatch,
    sem_servicos: Mock,
) -> None:
    def proibido(*_args: object) -> None:
        pytest.fail("Banco ausente chegou à conexão operacional ou reconciliação")

    event.listen(web._engine, "do_connect", proibido)
    monkeypatch.setattr(batches, "reconciliar_restart", proibido)
    with pytest.raises(RuntimeError, match="SQLite ausente"):
        entrar_lifespan()
    assert not destino.exists()
    sem_servicos.assert_not_called()


@pytest.mark.parametrize(
    "scenario", ["vazio", "ilegivel", "tabela", "coluna", "pk", "fk"]
)
def test_incompativel_recusa_sem_corrigir(
    destino: Path,
    scenario: str,
    monkeypatch: pytest.MonkeyPatch,
    sem_servicos: Mock,
) -> None:
    if scenario == "vazio":
        destino.touch()
    elif scenario == "ilegivel":
        destino.write_bytes(b"nao e um banco SQLite")
    else:
        assert main(["preparar-banco", "--arquivo", str(destino)]) == 0
        with closing(sqlite3.connect(destino)) as connection:
            if scenario == "tabela":
                connection.execute("DROP TABLE api_calls")
            elif scenario == "coluna":
                connection.execute("ALTER TABLE places DROP COLUMN formatted_address")
            elif scenario == "pk":
                connection.execute("DROP TABLE api_calls")
                connection.execute(
                    "CREATE TABLE api_calls (id INTEGER, endpoint VARCHAR, "
                    "timestamp DATETIME, qtd_resultados INTEGER, field_mask VARCHAR, "
                    "status_code INTEGER)"
                )
            else:
                # Mesmo shape/PK, mas sem a referência exigida pelo modelo.
                columns = connection.execute(
                    "PRAGMA table_info(lead_opportunities)"
                ).fetchall()
                connection.execute("DROP TABLE lead_opportunities")
                declarations = [
                    f'"{row[1]}" {row[2]}' + (" PRIMARY KEY" if row[5] else "")
                    for row in columns
                ]
                connection.execute(
                    "CREATE TABLE lead_opportunities (" + ",".join(declarations) + ")"
                )
            connection.commit()
    before = destino.read_bytes()

    def proibido(*_args: object) -> None:
        pytest.fail("Schema inválido chegou à reconciliação ou conexão operacional")

    event.listen(web._engine, "do_connect", proibido)
    monkeypatch.setattr(batches, "reconciliar_restart", proibido)
    with pytest.raises(RuntimeError, match="incompatível"):
        entrar_lifespan()
    assert destino.read_bytes() == before
    sem_servicos.assert_not_called()


def test_preparado_valida_antes_da_reconciliacao_e_agendamento(
    destino: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert main(["preparar-banco", "--arquivo", str(destino)]) == 0
    monkeypatch.setenv("MAPSCOUT_SCHEDULER", "ativado")
    monkeypatch.setattr(web, "SCHEDULER_ATIVADO", scheduler_ativado())
    before = destino.read_bytes()
    calls: list[str] = []
    real_reconcile = batches.reconciliar_restart

    def validar(engine: Engine) -> None:
        validar_banco_preparado(engine)
        calls.append("validar")

    def reconciliar(sessao: Session, processo: str) -> None:
        calls.append("reconciliar")
        real_reconcile(sessao, processo)

    monkeypatch.setattr(web, "validar_banco_preparado", validar)
    monkeypatch.setattr(batches, "reconciliar_restart", reconciliar)
    monkeypatch.setattr(
        web, "iniciar_agendador", lambda _engine: calls.append("iniciar")
    )
    monkeypatch.setattr(web, "parar_agendador", lambda: calls.append("parar"))
    entrar_lifespan()
    assert calls == ["validar", "reconciliar", "iniciar", "parar"]
    assert destino.read_bytes() == before


def test_http_autenticacao_e_leitura_nao_preparam_schema(destino: Path) -> None:
    assert main(["preparar-banco", "--arquivo", str(destino)]) == 0
    before = destino.read_bytes()
    statements: list[str] = []

    def observar(_conn: object, _cursor: object, sql: str, *_args: object) -> None:
        statements.append(sql)

    event.listen(web._engine, "before_cursor_execute", observar)
    with TestClient(web.app, headers={"Origin": "http://testserver"}) as client:
        assert client.get("/api/v1/leads").status_code == 401
        assert (
            client.post(
                "/api/v1/login", json={"usuario": "admin", "senha": "admin123"}
            ).status_code
            == 200
        )
        assert client.get("/api/v1/leads").status_code == 200
        assert client.get("/api/v1/oportunidades").status_code == 200
    assert destino.read_bytes() == before
    assert not any(
        sql.lstrip()
        .upper()
        .startswith(("CREATE", "ALTER", "UPDATE", "INSERT", "DELETE"))
        for sql in statements
    )


def test_seed_exige_preparo_previo_sem_migrar(
    destino: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.seed_deployment_validation import main as seed

    assert main(["preparar-banco", "--arquivo", str(destino)]) == 0
    engine = web._engine
    monkeypatch.setenv("MAPSCOUT_DEPLOYMENT_VALIDATION", "1")
    # A checagem de destino do seed é preservada; a engine é injetada só no teste.
    monkeypatch.setenv("DATABASE_URL", "sqlite:////data/validation-mapscout.db")
    monkeypatch.setattr("mapscout.db.session.criar_engine", lambda: engine)
    statements: list[str] = []

    def observar(_conn: object, _cursor: object, sql: str, *_args: object) -> None:
        statements.append(sql)

    event.listen(engine, "before_cursor_execute", observar)
    seed()
    with closing(sqlite3.connect(destino)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM places").fetchone() == (31,)
    assert not any(
        sql.lstrip().upper().startswith(("CREATE", "ALTER")) for sql in statements
    )


def test_fluxo_operacional_e_verificado_sem_executar_compose() -> None:
    root = Path(__file__).resolve().parents[1]
    docker = (root / "Dockerfile").read_text(encoding="utf-8")
    cmd = next(line for line in docker.splitlines() if line.startswith("CMD "))
    assert "uvicorn" in cmd and "preparar-banco" not in cmd
    compose = (root / "deploy/compose.yaml").read_text(encoding="utf-8")
    assert "DATABASE_URL: sqlite:///${MAPSCOUT_SQLITE_FILE:" in compose
    helper = (root / "scripts/start_local_validation.ps1").read_text(encoding="utf-8")
    prepare = helper.index("python -m mapscout.cli preparar-banco")
    seed = helper.index("backend python /app/scripts/seed_deployment_validation.py")
    up = helper.index("@files up -d")
    assert prepare < seed < up
    assert "$LASTEXITCODE -ne 0" in helper[prepare:seed]
    assert "$LASTEXITCODE -ne 0" in helper[seed:up]
    app_tree = ast.parse((root / "src/mapscout/web/app.py").read_text(encoding="utf-8"))
    calls = {
        node.func.id
        for node in ast.walk(app_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert not {"preparar_banco", "criar_tabelas", "garantir_colunas"} & calls
