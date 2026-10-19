"""Politica de instancia somente em fixtures SQLite e transportes artificiais."""

import sqlite3
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from starlette.types import ASGIApp
from tests.test_opportunity_history import request, setup_lead

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.config import ModoRevisao, modo_revisao
from mapscout.db.models import OpportunityHumanReview
from mapscout.db.opportunity_history import consultar_acompanhamento
from mapscout.db.session import criar_engine, preparar_banco
from mapscout.web.app import FRONTEND_DIR, app, obter_sessao
from mapscout.web.pilot_policy import (
    AUTH_ROUTES,
    READ_ROUTES,
    REVIEW_ROUTE,
    ReviewPolicyMiddleware,
    rotas_efetivas,
    validar_banco_revisao,
)

pytestmark = pytest.mark.usefixtures("rede_externa_bloqueada")


@pytest.mark.parametrize("mode", ["consulta", "qualificacao"])
def test_all_runtime_routes_denied_before_dependencies(
    mode: ModoRevisao,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cada metodo/rota fora da lista recusa sem consultar sequer a sessao DB."""
    calls: list[str] = []

    def forbidden() -> Session:
        calls.append("dependency")
        raise AssertionError("Dependencia executada em rota proibida")

    app.dependency_overrides[obter_sessao] = forbidden
    wrapped = ReviewPolicyMiddleware(
        app, modo=mode, routes=app.routes, frontend=FRONTEND_DIR
    )
    client = TestClient(cast(ASGIApp, wrapped), follow_redirects=False)
    client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
    try:
        for route in rotas_efetivas(app.routes):
            template = getattr(route, "path", "")
            path = template
            for parameter in ("place_id", "id", "job_id", "request_id", "execucao_id"):
                path = path.replace("{" + parameter + "}", "1")
            path = path.replace("{caminho:path}", "operacoes")
            for method in getattr(route, "methods", set()) or set():
                allowed = (
                    (method == "GET" and template in READ_ROUTES)
                    or (method == "POST" and template in AUTH_ROUTES)
                    or (
                        method == "POST"
                        and template == REVIEW_ROUTE
                        and mode == "qualificacao"
                    )
                    or (method == "GET" and template in {"/", "/app", "/login"})
                )
                if allowed:
                    continue
                response = client.request(
                    method, path, headers={"Origin": "http://testserver"}
                )
                assert response.status_code == 403, (mode, method, path, response.text)
        assert not calls
    finally:
        client.close()
        app.dependency_overrides.clear()


@pytest.mark.parametrize("mode", ["consulta", "qualificacao"])
@pytest.mark.parametrize(
    "method", ["HEAD", "OPTIONS", "PUT", "PATCH", "DELETE", "TRACE"]
)
def test_alternative_methods(mode: ModoRevisao, method: str) -> None:
    """Nenhum metodo alternativo herda autorizacao de GET ou POST."""
    wrapped = ReviewPolicyMiddleware(
        app, modo=mode, routes=app.routes, frontend=FRONTEND_DIR
    )
    client = TestClient(cast(ASGIApp, wrapped))
    try:
        assert client.request(method, "/api/v1/oportunidades").status_code == 403
    finally:
        client.close()


@pytest.mark.parametrize(
    "path",
    [
        "/api//v1/oportunidades",
        "/api/v1/oportunidades/",
        "/api/v1/%6fportunidades",
        "/api/v1/leads/a%2fb",
        "/api/v1/leads/a%252fb",
        "/api/v1/leads/a%5cb",
        "/app/operacoes",
        "/app/leads/x/status",
        "/app/assets/../index.html",
        "/__preview__/reset-login",
        "/api/lead/x/status",
        "/docs",
        "/static/x",
    ],
)
def test_alias_paths(path: str) -> None:
    """Alias/codificacao/fallback SPA nao ampliam as rotas permitidas."""
    wrapped = ReviewPolicyMiddleware(
        app, modo="consulta", routes=app.routes, frontend=FRONTEND_DIR
    )
    client = TestClient(cast(ASGIApp, wrapped), follow_redirects=False)
    try:
        assert client.get(path).status_code == 403
    finally:
        client.close()


@pytest.mark.parametrize(
    "header", ["X-Original-URL", "X-Rewrite-URL", "X-HTTP-Method-Override"]
)
def test_override_header(header: str) -> None:
    """Headers de reescrita nao substituem a rota efetiva."""
    wrapped = ReviewPolicyMiddleware(
        app, modo="consulta", routes=app.routes, frontend=FRONTEND_DIR
    )
    client = TestClient(cast(ASGIApp, wrapped))
    try:
        assert (
            client.get("/api/v1/sessao", headers={header: "/health"}).status_code == 403
        )
    finally:
        client.close()


def test_reads_auth_and_lifespan() -> None:
    """Leitura preserva401, entradas internas e recusa lifespan operacional."""
    wrapped = ReviewPolicyMiddleware(
        app, modo="consulta", routes=app.routes, frontend=FRONTEND_DIR
    )
    client = TestClient(cast(ASGIApp, wrapped), follow_redirects=False)
    try:
        assert client.get("/api/v1/oportunidades").status_code == 401
        assert client.get("/").headers["location"] == "/app/oportunidades"
        assert client.get("/health").status_code == 200
        assert client.get("/app/login").status_code in {200, 503}
    finally:
        client.close()
    with (
        pytest.raises(RuntimeError, match="lifespan=off"),
        TestClient(cast(ASGIApp, wrapped)),
    ):
        pass


@pytest.mark.parametrize("mode", ["consulta", "qualificacao"])
def test_review_mutation_modes_auth_origin_authority(
    sessao: Session,
    mode: ModoRevisao,
) -> None:
    """Qualificacao preserva autoria/origem/idempotencia; consulta nao escreve."""
    oid = setup_lead(sessao)
    payload = request(sessao, oid).model_dump(mode="json")
    wrapped = ReviewPolicyMiddleware(
        app, modo=mode, routes=app.routes, frontend=FRONTEND_DIR
    )
    app.dependency_overrides[obter_sessao] = lambda: sessao
    client = TestClient(cast(ASGIApp, wrapped))
    path = f"/api/v1/oportunidades/{oid}/revisoes"
    try:
        if mode == "qualificacao":
            assert (
                client.post(
                    path, json=payload, headers={"Origin": "http://testserver"}
                ).status_code
                == 401
            )
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        assert client.post(path, json=payload).status_code == 403
        response = client.post(
            path, json=payload, headers={"Origin": "http://testserver"}
        )
        if mode == "consulta":
            assert response.status_code == 403
            assert not sessao.exec(select(OpportunityHumanReview)).all()
        else:
            assert response.status_code == 200 and response.json()["autor"] == "admin"
            assert (
                client.post(
                    path, json=payload, headers={"Origin": "http://testserver"}
                ).json()["id"]
                == response.json()["id"]
            )
            assert (
                client.post(
                    path,
                    json={**payload, "autor": "fraude"},
                    headers={"Origin": "http://testserver"},
                ).status_code
                == 422
            )
            assert len(sessao.exec(select(OpportunityHumanReview)).all()) == 1
            quality = consultar_acompanhamento(sessao, oid, "admin").qualidade
            assert quality.consentimento == "desconhecido"
        assert (
            client.post(
                f"/api/v1/oportunidades/{oid}/eventos",
                json=payload,
                headers={"Origin": "http://testserver"},
            ).status_code
            == 403
        )
    finally:
        client.close()
        app.dependency_overrides.clear()


def test_unknown_mode_and_private_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Preflight nao migra banco nem tolera ambiente/schema/jobs ambiguos."""
    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "desconhecido")
    with pytest.raises(ValueError):
        modo_revisao()
    path = tmp_path / "piloto-artificial.db"
    engine = criar_engine(f"sqlite:///{path.as_posix()}")
    preparar_banco(engine)
    engine.dispose()
    path.chmod(0o600)
    tmp_path.chmod(0o700)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path.as_posix()}")
    validar_banco_revisao("consulta")
    before = path.read_bytes()
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "0")
    with pytest.raises(RuntimeError):
        validar_banco_revisao("consulta")
    assert path.read_bytes() == before
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO search_jobs "
            "(query,cidade,estado,total_encontrado,total_processado) "
            "VALUES ('artificial','artificial','pending',0,0)"
        )
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match="residuais"):
        validar_banco_revisao("qualificacao")
    assert path.read_bytes() == before


@pytest.mark.parametrize("scenario", ["schema", "fk", "batch", "item", "auth"])
def test_preflight_refuses_without_writing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
) -> None:
    """Schema/referencias/trabalho residual recusados preservam os bytes originais."""
    path = tmp_path / "piloto-preflight.db"
    engine = criar_engine(f"sqlite:///{path.as_posix()}")
    preparar_banco(engine)
    engine.dispose()
    path.chmod(0o600)
    tmp_path.chmod(0o700)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path.as_posix()}")
    with sqlite3.connect(path) as db:
        if scenario == "schema":
            db.execute("DROP TABLE api_calls")
        elif scenario == "fk":
            db.execute(
                "INSERT INTO lead_opportunities (assessment_id,tipo) "
                "VALUES (999,'artificial')"
            )
        elif scenario in {"batch", "item"}:
            db.execute(
                "INSERT INTO opportunity_evaluation_batches "
                "(request_id,autor,payload_hash,rules_version,processo_id,estado,"
                "iniciado_em) VALUES ('artificial','fixture','hash',"
                "'opportunities-v3','processo',?, '2026-01-01')",
                ("em_execucao" if scenario == "batch" else "concluido",),
            )
            if scenario == "item":
                db.execute(
                    "INSERT INTO places "
                    "(place_id,display_name,status_lead,coletado_em,checado_em) "
                    "VALUES ('fixture','Artificial','novo','2026-01-01','2026-01-01')"
                )
                db.execute(
                    "INSERT INTO opportunity_evaluation_batch_items "
                    "(batch_id,ordem,place_id,input_hash,estado,oportunidades) "
                    "VALUES (1,1,'fixture','hash','pendente',0)"
                )
    if scenario == "auth":
        monkeypatch.delenv("MAPSCOUT_SECRET_KEY")
    before = path.read_bytes()
    with pytest.raises(RuntimeError):
        validar_banco_revisao("consulta")
    assert before == path.read_bytes()
