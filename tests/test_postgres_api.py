"""Contratos existentes exercitados em PostgreSQL descartavel e sem rede paga."""

from collections.abc import Iterator
from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session

from mapscout.db.models import Place
from mapscout.web.app import app, obter_sessao

ORIGIN = {"Origin": "https://testserver"}


@pytest.fixture
def pg_client(postgres_engine: Engine) -> Iterator[TestClient]:
    def session() -> Iterator[Session]:
        with Session(postgres_engine) as s:
            yield s

    app.dependency_overrides[obter_sessao] = session
    with Session(postgres_engine) as s:
        s.add(
            Place(
                place_id="artificial",
                display_name="Fixture PostgreSQL",
                score=0,
                cidade="Cidade artificial",
                website_uri="https://example.invalid",
                website_status_code=404,
                presence_level=2,
                enriquecido_em=datetime(2026, 1, 1),
                has_mobile_viewport=False,
            )
        )
        s.commit()
    client = TestClient(app, base_url="https://testserver")
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()


def login(client: TestClient) -> None:
    """Autentica somente a identidade artificial definida pelas fixtures."""
    data = {"usuario": "admin", "senha": "admin123"}
    assert client.post("/api/v1/login", json=data).status_code == 403
    assert client.post("/api/v1/login", json=data, headers=ORIGIN).status_code == 200


def test_api_notes_status_assessment_history_cache_and_blocklist(
    pg_client: TestClient,
    postgres_engine: Engine,
    rede_externa_bloqueada: None,
) -> None:
    c = pg_client
    assert c.get("/api/v1/leads").status_code == 401
    login(c)
    data = c.get("/api/v1/leads/artificial").json()
    assert data["score"] == 0 and data["has_mobile_viewport"] is False
    path = "/api/v1/leads/artificial"
    note = '<img src=x onerror="alert(1)"> fixture artificial'
    assert (
        c.post(
            path + "/notas", json={"texto": note, "autor": "forjado"}, headers=ORIGIN
        ).status_code
        == 422
    )
    assert (
        c.post(path + "/notas", json={"texto": note}, headers=ORIGIN).status_code == 201
    )
    assert c.get(path + "/notas").json()["items"][0]["texto"] == note
    assert (
        c.patch(
            path + "/status", json={"status_lead": "contatado"}, headers=ORIGIN
        ).status_code
        == 200
    )
    assessed = c.post(
        path + "/oportunidades/avaliar", json={"confirmar": True}, headers=ORIGIN
    )
    assert assessed.status_code == 200, assessed.text
    id = assessed.json()["oportunidades"][0]["id"]
    track_path = f"/api/v1/oportunidades/{id}/acompanhamento"
    current = c.get(track_path).json()
    decision = {
        "request_id": str(uuid4()),
        "contexto": current["contexto"],
        "confirmar": True,
        "decisao": "confirmada",
        "observacao": "Confirmacao exclusivamente artificial",
    }
    review_path = f"/api/v1/oportunidades/{id}/revisoes"
    first = c.post(review_path, json=decision, headers=ORIGIN)
    assert first.status_code == 200, first.text
    assert c.post(review_path, json=decision, headers=ORIGIN).json() == first.json()
    now = c.get(track_path).json()
    assert now["qualidade"]["proximo_passo"] == "considerar_abordagem"
    assert c.get(path).json()["status_lead"] == "contatado"
    generated = c.post(path + "/abordagem", json={"confirmar": True}, headers=ORIGIN)
    assert generated.status_code == 200
    assert (
        "não comprova ausência de site próprio"
        in generated.json()["abordagem"]["mensagem_whatsapp"]
    )
    assert c.get(path + "/abordagem").json()["estado"] == "cache_valido"
    assert (
        c.post(path + "/block", json={"confirmar": True}, headers=ORIGIN).status_code
        == 201
    )
    catalog = c.get("/api/v1/oportunidades").json()
    assert catalog["items"][0]["qualidade"]["proximo_passo"] == "nao_abordar"
    assert c.get("/api/v1/exportacoes/previa").json()["bloqueados"] == 1
    statements: list[str] = []

    def capture(*args: object) -> None:
        statements.append(str(args[2]).strip().upper())

    event.listen(postgres_engine, "before_cursor_execute", capture)
    try:
        assert c.get(track_path).status_code == 200
        assert c.get("/api/v1/oportunidades").status_code == 200
        assert c.get(path + "/abordagem").status_code == 200
    finally:
        event.remove(postgres_engine, "before_cursor_execute", capture)
    assert not any(
        s.startswith(("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER"))
        for s in statements
    )
