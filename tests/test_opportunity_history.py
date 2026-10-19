"""Corte 2 em SQLite descartavel; sem chamadas externas ou dados pessoais."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityHumanReview,
    Place,
    agora_utc,
)
from mapscout.db.opportunities import avaliar_lead
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    consultar_historico_oportunidades,
    registrar_acompanhamento,
)
from mapscout.db.repo import adicionar_blocklist
from mapscout.db.session import preparar_banco
from mapscout.opportunities.qualification import (
    CommercialEventRequest,
    Event,
    HumanReviewRequest,
)
from mapscout.web.app import app, obter_sessao


@pytest.fixture(autouse=True)
def deny_external_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Impede chamadas HTTP externas; TestClient usa transporte ASGI isolado."""

    def deny(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Corte 2 nao consulta rede externa")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", deny)
    monkeypatch.setattr(httpx.AsyncClient, "request", deny)


def setup_lead(session: Session) -> int:
    """Cria oportunidade artificial sem alterar cache ou CRM."""
    session.add(
        Place(
            place_id="cut2",
            display_name="Artificial",
            website_uri="https://example.com",
            website_status_code=404,
            presence_level=2,
            enriquecido_em=agora_utc(),
            status_lead="proposta",
            score=0,
        )
    )
    session.commit()
    return avaliar_lead(session, "cut2", "admin").oportunidades[0].id


def request(session: Session, id: int, **kwargs: object) -> HumanReviewRequest:
    """Constroi uma intencao nova com o contexto autoritativo."""
    return HumanReviewRequest.model_validate(
        {
            "request_id": str(uuid4()),
            "confirmar": True,
            "decisao": "confirmada",
            "observacao": "Verifiquei o cadastro manualmente.",
            "contexto": consultar_acompanhamento(session, id, "admin").contexto,
            **kwargs,
        }
    )


def test_logical_order_annulment_and_replay(sessao: Session) -> None:
    """Corrigir antiga nao muda a ultima; anular ultima nao ressuscita anterior."""
    id = setup_lead(sessao)
    first = registrar_acompanhamento(sessao, id, "admin", request(sessao, id))
    last = registrar_acompanhamento(
        sessao, id, "admin", request(sessao, id, decisao="insuficiente")
    )
    correction = request(
        sessao,
        id,
        operacao="corrigir",
        alvo_id=first.id,
        motivo="Erro de registro",
        decisao="descartada",
    )
    fixed = registrar_acompanhamento(sessao, id, "admin", correction)
    assert fixed.raiz_id == first.id and fixed.id != first.id
    current = consultar_acompanhamento(sessao, id, "admin").qualificacao
    assert current is not None and current.id == last.id
    tombstone = request(
        sessao,
        id,
        operacao="anular",
        alvo_id=last.id,
        motivo="Registro incorreto",
        decisao=None,
        observacao=None,
    )
    annulled = registrar_acompanhamento(sessao, id, "admin", tombstone)
    assert not annulled.vigente
    assert consultar_acompanhamento(sessao, id, "admin").qualificacao is None
    replay = registrar_acompanhamento(sessao, id, "admin", correction)
    assert replay.id == fixed.id and replay.registrado_em == fixed.registrado_em
    with pytest.raises(HTTPException) as exc:
        registrar_acompanhamento(
            sessao,
            id,
            "admin",
            correction.model_copy(update={"observacao": "Outro payload"}),
        )
    assert exc.value.status_code == 409
    with pytest.raises(HTTPException) as exc:
        registrar_acompanhamento(
            sessao,
            id,
            "admin",
            request(
                sessao, id, operacao="corrigir", alvo_id=first.id, motivo="Concorrente"
            ),
        )
    assert exc.value.status_code == 409


def test_context_a_b_a_and_history(sessao: Session) -> None:
    """A reutilizado nao herda confirmacao; correcao historica nao a revalida."""
    id = setup_lead(sessao)
    intent = request(sessao, id)
    first = registrar_acompanhamento(sessao, id, "admin", intent)
    place = sessao.get(Place, "cut2")
    assert place is not None
    place.website_uri = "https://example.org"
    sessao.add(place)
    sessao.commit()
    b = avaliar_lead(sessao, "cut2", "admin").oportunidades[0].id
    assert consultar_acompanhamento(sessao, b, "admin").qualificacao is None
    with pytest.raises(HTTPException):
        registrar_acompanhamento(sessao, id, "admin", request(sessao, id))
    place.website_uri = "https://example.com"
    sessao.add(place)
    sessao.commit()
    assert avaliar_lead(sessao, "cut2", "admin").oportunidades[0].id == id
    state = consultar_acompanhamento(sessao, id, "admin")
    assert (
        state.atual and state.qualificacao is None and state.revisoes.items[0].historico
    )
    assert registrar_acompanhamento(sessao, id, "admin", intent).id == first.id
    with pytest.raises(HTTPException):
        registrar_acompanhamento(
            sessao,
            id,
            "admin",
            request(
                sessao,
                id,
                operacao="corrigir",
                alvo_id=first.id,
                motivo="Corrigir historico",
            ),
        )
    registrar_acompanhamento(
        sessao,
        id,
        "admin",
        request(
            sessao,
            id,
            operacao="corrigir",
            alvo_id=first.id,
            motivo="Corrigir historico",
            confirmar_historico=True,
        ),
    )
    assert consultar_acompanhamento(sessao, id, "admin").qualificacao is None
    registrar_acompanhamento(sessao, id, "admin", request(sessao, id))
    assert consultar_acompanhamento(sessao, id, "admin").qualificacao is not None
    archive = consultar_historico_oportunidades(sessao, "cut2", 1, 1)
    assert archive.total == 2 and archive.paginas == 2


@pytest.mark.parametrize(
    "tipo",
    [
        "contato_realizado",
        "resposta_recebida",
        "conversa_comercial",
        "proposta_apresentada",
        "negocio_fechado",
        "oportunidade_perdida",
    ],
)
def test_events_are_independent(sessao: Session, tipo: Event) -> None:
    """Cada declaracao independe de funil, qualificacao e status CRM."""
    id = setup_lead(sessao)
    payload = CommercialEventRequest(
        request_id=uuid4(),
        confirmar=True,
        contexto=consultar_acompanhamento(sessao, id, "admin").contexto,
        tipo=tipo,
        canal="email",
        observacao="<img onerror=alert(1)> declaração manual",
    )
    row = registrar_acompanhamento(sessao, id, "admin", payload)
    assert row.tipo == tipo and row.autor == "admin" and row.registrado_em
    place = sessao.get(Place, "cut2")
    opportunity = sessao.get(LeadOpportunity, id)
    assert place is not None and opportunity is not None
    assert place.status_lead == "proposta"
    assert place.score == 0
    assert opportunity.abordagem_json is None
    assert consultar_acompanhamento(sessao, id, "admin").qualificacao is None
    annul = CommercialEventRequest(
        request_id=uuid4(),
        confirmar=True,
        contexto=payload.contexto,
        operacao="anular",
        alvo_id=row.id,
        motivo="Registro incorreto",
    )
    registrar_acompanhamento(sessao, id, "admin", annul)
    assert not any(
        r.vigente for r in consultar_acompanhamento(sessao, id, "admin").eventos.items
    )


def test_pagination_reconciliation_readonly(sessao: Session) -> None:
    """Projeta todos os registros e reconcilia UUID fora da pagina sem escrita."""
    id = setup_lead(sessao)
    first = None
    for _ in range(27):
        row = registrar_acompanhamento(sessao, id, "admin", request(sessao, id))
        first = first or row
    assert first is not None
    statements: list[str] = []

    def capture(
        _c: object, _cu: object, sql: str, _p: object, _co: object, _m: object
    ) -> None:
        statements.append(sql)

    event.listen(sessao.get_bind(), "before_cursor_execute", capture)
    try:
        state = consultar_acompanhamento(
            sessao, id, "admin", pagina_revisoes=2, request_id=first.request_id
        )
        assert state.revisoes.total == 27 and len(state.revisoes.items) == 2
        assert state.qualificacao is not None and state.reconciliado is not None
        assert state.qualificacao.id == row.id and state.reconciliado.id == first.id
        assert (
            consultar_acompanhamento(
                sessao, id, "outro", request_id=first.request_id
            ).reconciliado
            is None
        )
        assert not any(
            sql.lstrip()
            .upper()
            .startswith(("INSERT", "UPDATE", "DELETE", "BEGIN IMMEDIATE"))
            for sql in statements
        )
    finally:
        event.remove(sessao.get_bind(), "before_cursor_execute", capture)


def test_rest_security_validation(sessao: Session) -> None:
    """Autoria, origem, enums, extras e validacao sao autoridade do servidor."""
    id = setup_lead(sessao)
    app.dependency_overrides[obter_sessao] = lambda: sessao
    try:
        with TestClient(app) as client:
            path = f"/api/v1/oportunidades/{id}"
            payload = request(sessao, id).model_dump(mode="json")
            assert client.get(path + "/acompanhamento").status_code == 401
            client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
            assert client.post(path + "/revisoes", json=payload).status_code == 403
            headers = {"Origin": "http://testserver"}
            for bad in (
                {"autor": "fraude"},
                {"observacao": "  "},
                {"decisao": "vendida"},
                {"confirmar": False},
                {"request_id": "invalid"},
                {"registrado_em": "2020-01-01"},
                {"observacao": "a" * 2001},
            ):
                assert (
                    client.post(
                        path + "/revisoes", json={**payload, **bad}, headers=headers
                    ).status_code
                    == 422
                )
            response = client.post(path + "/revisoes", json=payload, headers=headers)
            assert response.status_code == 200 and response.json()["autor"] == "admin"
            assert (
                client.post(path + "/revisoes", json=payload, headers=headers).json()[
                    "id"
                ]
                == response.json()["id"]
            )
            assert (
                client.get("/api/v1/oportunidades/999/acompanhamento").status_code
                == 404
            )
            assert client.get(path + "/acompanhamento?tamanho=101").status_code == 422
            commercial = {**payload, "tipo": "contato_realizado"}
            commercial.pop("decisao")
            assert (
                client.post(
                    path + "/eventos", json=commercial, headers=headers
                ).status_code
                == 422
            )
            commercial["canal"] = "whatsapp"
            assert (
                client.post(
                    path + "/eventos", json=commercial, headers=headers
                ).status_code
                == 409
            )
    finally:
        app.dependency_overrides.clear()


def test_concurrent_correction_restart_and_fk(tmp_path: Path) -> None:
    """Uma unica ponta ganha; reserva libera e historico persiste apos reabrir."""
    url = f"sqlite:///{tmp_path / 'history.db'}"
    engine = create_engine(url, connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        id = setup_lead(session)
        original = registrar_acompanhamento(session, id, "admin", request(session, id))
        payloads = [
            request(
                session,
                id,
                operacao="corrigir",
                alvo_id=original.id,
                motivo="Corrigir erro",
            )
            for _ in range(2)
        ]

    def execute(payload: HumanReviewRequest) -> int:
        with Session(engine) as session:
            try:
                registrar_acompanhamento(session, id, "admin", payload)
                return 200
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(execute, payloads)) == [200, 409]
    engine.dispose()
    reopened = create_engine(url)
    try:
        preparar_banco(reopened)
        with Session(reopened) as session:
            state = consultar_acompanhamento(session, id, "admin")
            assert state.revisoes.total == 2 and state.qualificacao
            winner = next(
                p for p in payloads if p.request_id == state.qualificacao.request_id
            )
            receipt = registrar_acompanhamento(session, id, "admin", winner)
            assert receipt.id == state.qualificacao.id
            registrar_acompanhamento(session, id, "admin", request(session, id))
            session.execute(text("PRAGMA foreign_keys=ON"))
            session.add(
                OpportunityHumanReview(
                    opportunity_id=999,
                    request_id=str(uuid4()),
                    payload_hash="x",
                    operacao="registrar",
                    decisao="confirmada",
                    observacao="Artificial",
                    contexto="x",
                    autor="admin",
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
            assert len(session.exec(select(OpportunityHumanReview)).all()) == 3
            assert session.exec(select(OpportunityCommercialEvent)).first() is None
            assert len(inspect(reopened).get_table_names()) >= 2
    finally:
        reopened.dispose()


def test_stale_intent_and_historical_events(sessao: Session) -> None:
    """Contexto antigo bloqueia intencao; evento historico exige consentimento."""
    id = setup_lead(sessao)
    intent = request(sessao, id)
    place = sessao.get(Place, "cut2")
    assert place is not None
    place.website_status_code = 200
    sessao.add(place)
    sessao.commit()
    with pytest.raises(HTTPException) as exc:
        registrar_acompanhamento(sessao, id, "admin", intent)
    assert exc.value.status_code == 409
    data = CommercialEventRequest(
        request_id=uuid4(),
        confirmar=True,
        contexto=consultar_acompanhamento(sessao, id, "admin").contexto,
        tipo="negocio_fechado",
        observacao="Aceite manual do escopo",
    )
    with pytest.raises(HTTPException):
        registrar_acompanhamento(sessao, id, "admin", data)
    row = registrar_acompanhamento(
        sessao, id, "admin", data.model_copy(update={"confirmar_historico": True})
    )
    assert row.historico
    receipt = consultar_acompanhamento(
        sessao, id, "admin", request_id=UUID(str(row.request_id))
    ).reconciliado
    assert receipt is not None and receipt.id == row.id


@pytest.mark.parametrize("decisao", ["confirmada", "descartada", "insuficiente"])
def test_decisions_and_normalized_payload(sessao: Session, decisao: str) -> None:
    """Decisoes exigem motivo humano; whitespace equivalente reproduz recibo."""
    id = setup_lead(sessao)
    payload = request(sessao, id, decisao=decisao, observacao="  Inspecao humana  ")
    result = registrar_acompanhamento(sessao, id, "admin", payload)
    replay = HumanReviewRequest.model_validate(
        {**payload.model_dump(), "observacao": "Inspecao humana"}
    )
    assert registrar_acompanhamento(sessao, id, "admin", replay).id == result.id
    assert result.observacao == "Inspecao humana"


@pytest.mark.parametrize(
    "invalid",
    [
        {"observacao": None},
        {"observacao": []},
        {"observacao": "ab"},
        {"operacao": "corrigir"},
        {"operacao": "anular", "alvo_id": 1, "motivo": "Erro"},
        {"alvo_id": 1},
        {"motivo": "Inesperado"},
        {"contexto": "x" * 64},
        {"confirmar": 1},
        {"confirmar_historico": "true"},
        {"alvo_id": True},
    ],
)
def test_strict_decision_payload(sessao: Session, invalid: dict[str, object]) -> None:
    """Rejeita intent incompleto/ambiguo antes da escrita."""
    id = setup_lead(sessao)
    with pytest.raises(ValidationError):
        request(sessao, id, **invalid)
    assert consultar_acompanhamento(sessao, id, "admin").revisoes.total == 0


def test_cross_opportunity_target_and_author_isolation(sessao: Session) -> None:
    """Outra oportunidade nao pode corrigir cadeia; autoria isola idempotencia."""
    id = setup_lead(sessao)
    payload = request(sessao, id)
    first = registrar_acompanhamento(sessao, id, "admin", payload)
    another_author = registrar_acompanhamento(sessao, id, "outro", payload)
    assert another_author.id != first.id and another_author.autor == "outro"
    place = sessao.get(Place, "cut2")
    assert place is not None
    place.website_uri = "https://example.org"
    sessao.add(place)
    sessao.commit()
    other = avaliar_lead(sessao, "cut2", "admin").oportunidades[0].id
    with pytest.raises(HTTPException) as exc:
        registrar_acompanhamento(
            sessao,
            other,
            "admin",
            request(
                sessao,
                other,
                operacao="corrigir",
                alvo_id=first.id,
                motivo="Alvo de outra oportunidade",
            ),
        )
    assert exc.value.status_code == 404
    assert consultar_acompanhamento(sessao, other, "admin").revisoes.total == 0


def test_blocklist_and_original_data_untouched(sessao: Session) -> None:
    """Resultado passado pode ser declarado sem relaxar opt-out/cache/evidencia."""
    id = setup_lead(sessao)
    assessment = sessao.exec(select(OpportunityAssessment)).one()
    original = assessment.model_dump()
    adicionar_blocklist(sessao, place_id="cut2", motivo="Opt-out artificial")
    sessao.commit()
    payload = CommercialEventRequest(
        request_id=uuid4(),
        confirmar=True,
        contexto=consultar_acompanhamento(sessao, id, "admin").contexto,
        tipo="negocio_fechado",
        observacao="Aceite anterior ao opt-out, escopo revisao de link",
    )
    registrar_acompanhamento(sessao, id, "admin", payload)
    unchanged = sessao.get(OpportunityAssessment, assessment.id)
    assert unchanged is not None and unchanged.model_dump() == original
    from mapscout.db.opportunities import consultar_texto

    assert consultar_texto(sessao, id)[0] == "bloqueada"


def test_failure_rolls_back_and_releases_reservation(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Falha antes do commit nao deixa linha ou reserva residual."""
    id = setup_lead(sessao)
    payload = request(sessao, id)
    original_flush = sessao.flush

    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("Falha artificial")

    with monkeypatch.context() as patch:
        patch.setattr(sessao, "flush", fail)
        with pytest.raises(RuntimeError):
            registrar_acompanhamento(sessao, id, "admin", payload)
    assert sessao.flush == original_flush
    assert consultar_acompanhamento(sessao, id, "admin").revisoes.total == 0
    registrar_acompanhamento(sessao, id, "admin", payload)
    assert consultar_acompanhamento(sessao, id, "admin").revisoes.total == 1


def test_additive_schema_and_code_rollback(tmp_path: Path) -> None:
    """Schema antigo artificial recebe duas tabelas sem alterar snapshot/CRM."""
    engine = create_engine(f"sqlite:///{tmp_path / 'additive.db'}")
    new_tables = {"opportunity_human_reviews", "opportunity_commercial_events"}
    old_tables = [
        table
        for table in SQLModel.metadata.sorted_tables
        if table.name not in new_tables
    ]
    SQLModel.metadata.create_all(engine, tables=old_tables)
    try:
        with Session(engine) as session:
            id = setup_lead(session)
            snapshot = session.exec(select(OpportunityAssessment)).one().snapshot_json
        assert not new_tables.intersection(inspect(engine).get_table_names())
        preparar_banco(engine)
        assert new_tables.issubset(inspect(engine).get_table_names())
        with Session(engine) as session:
            registrar_acompanhamento(session, id, "admin", request(session, id))
        engine.dispose()
        # Older code can still read its original tables without restoring SQLite.
        with Session(engine) as session:
            place = session.get(Place, "cut2")
            assert (
                place is not None
                and place.status_lead == "proposta"
                and place.score == 0
            )
            assert (
                session.exec(select(OpportunityAssessment)).one().snapshot_json
                == snapshot
            )
            assert consultar_acompanhamento(session, id, "admin").revisoes.total == 1
    finally:
        engine.dispose()
