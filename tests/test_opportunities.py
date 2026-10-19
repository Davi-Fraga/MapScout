"""Prova vertical em SQLite descartavel, sem coleta ou rede externa."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NoReturn

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect
from sqlmodel import Session, SQLModel, create_engine, select

from mapscout.ai.opportunities import (
    gerar_abordagem_oportunidade,
    validar_abordagem_oportunidade,
)
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    AiCache,
    LeadNote,
    LeadOpportunity,
    OpportunityAssessment,
    Place,
    agora_utc,
)
from mapscout.db.opportunities import avaliar_lead, consultar_avaliacao
from mapscout.db.repo import adicionar_blocklist, salvar_place_enriquecido, upsert_place
from mapscout.db.session import preparar_banco
from mapscout.opportunities.rules import avaliar, elegivel, fingerprint
from mapscout.web.app import app, obter_sessao

ORIGIN = {"Origin": "http://testserver"}
PATH = "/api/v1/leads/a/oportunidades"


@pytest.fixture(autouse=True)
def negar_rede(monkeypatch: pytest.MonkeyPatch) -> None:
    """Impede transports HTTP externos; TestClient usa transporte ASGI proprio."""

    def negar(*_args: object, **_kwargs: object) -> NoReturn:
        raise AssertionError("O MVP nao pode consultar rede externa")

    monkeypatch.setattr(httpx.AsyncClient, "request", negar)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", negar)


def lead() -> Place:
    """Devolve um registro artificial coerente, sem URL final comprovada."""
    return Place(
        place_id="a",
        display_name="Empresa <script>alert(1)</script>",
        website_uri="https://example.com",
        presence_level=2,
        website_status_code=404,
        enriquecido_em=agora_utc(),
        score=0,
        status_lead="proposta",
        national_phone_number="(11) 99999-8888",
        emails="contato@example.com",
    )


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    """Autentica sobre sessao descartavel sem substituir politicas de origem."""
    sessao.add(lead())
    sessao.commit()
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "campo,valor,resultado",
    [
        ("website_status_code", 200, "avaliado"),
        ("website_status_code", 403, "avaliado"),
        ("website_status_code", 500, "avaliado"),
        ("website_status_code", None, "insuficiente"),
        ("website_uri", None, "insuficiente"),
        ("website_uri", "javascript:alert(1)", "insuficiente"),
        ("website_uri", "https://user:pass@example.com", "insuficiente"),
        ("enriquecido_em", None, "insuficiente"),
        ("presence_level", 9, "inconclusivo"),
        ("presence_level", None, "inconclusivo"),
        ("website_uri", "https://instagram.com/empresa", "inconclusivo"),
    ],
)
def test_detector_nao_inventa(campo: str, valor: object, resultado: str) -> None:
    """Nao equipara timeout, outros HTTPs ou contradicoes a um 404 coerente."""
    place = lead()
    setattr(place, campo, valor)
    assert avaliar(place).resultado == resultado
    assert not elegivel(place)


def test_404_historico_e_fingerprint() -> None:
    """Fatos locais nao fabricam URL/data observadas nem desconhecidos negativos."""
    place = lead()
    snapshot = avaliar(place)
    assert elegivel(place)
    assert all(e.observado_em is None for e in snapshot.evidencias)
    assert "URL final" in " ".join(snapshot.limitacoes)
    original = fingerprint(place)
    place.status_lead = "fechado"
    place.score = None
    assert fingerprint(place) == original
    place.website_status_code = None
    assert fingerprint(place) != original
    assert avaliar(place).evidencias[0].origem == "cadastro_local"


def test_get_post_readonly_e_deduplicacao(cliente: TestClient, sessao: Session) -> None:
    """GET nao escreve; POST explicito conserva historico e autoria da sessao."""
    sql: list[str] = []

    def capturar(
        _conn: object,
        _cursor: object,
        statement: str,
        _params: object,
        _context: object,
        _many: bool,
    ) -> None:
        sql.append(statement)

    engine = sessao.get_bind()
    event.listen(engine, "before_cursor_execute", capturar)
    try:
        assert cliente.get(PATH).json()["estado"] == "nunca_avaliado"
        assert not any(
            s.lstrip()
            .upper()
            .startswith(("INSERT", "UPDATE", "DELETE", "BEGIN IMMEDIATE"))
            for s in sql
        )
        criada = cliente.post(
            PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
        )
        assert criada.status_code == 200
        data = criada.json()
        assert data["autor"] == "admin" and data["criado_em"]
        assert data["estado"] == "atual" and len(data["oportunidades"]) == 1
        assert (
            cliente.post(
                PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
            ).json()
            == data
        )
        sql.clear()
        assert cliente.get(PATH).json() == data
        assert not any(
            s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")) for s in sql
        )
        assert len(sessao.exec(select(OpportunityAssessment)).all()) == 1
        place = sessao.get(Place, "a")
        assert place is not None
        place.website_status_code = 200
        sessao.add(place)
        sessao.commit()
        assert cliente.get(PATH).json()["estado"] == "obsoleta"
        nova = cliente.post(
            PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
        ).json()
        assert nova["oportunidades"] == []
        assert len(sessao.exec(select(OpportunityAssessment)).all()) == 2
        place.website_status_code = 404
        sessao.add(place)
        sessao.commit()
        assert cliente.get(PATH).json()["id"] == data["id"]
    finally:
        event.remove(engine, "before_cursor_execute", capturar)


@pytest.mark.parametrize(
    "body", [{}, {"confirmar": False}, {"confirmar": True, "autor": "intruso"}]
)
def test_confirmacao_estrita(cliente: TestClient, body: dict[str, object]) -> None:
    """Cliente nao escolhe autor nem inicia mutacao sem confirmacao valida."""
    assert cliente.post(PATH + "/avaliar", json=body, headers=ORIGIN).status_code == 422


def test_auth_origem_404(cliente: TestClient) -> None:
    """Ambos GETs e POSTs respeitam sessao, origem e recursos inexistentes."""
    assert cliente.post(PATH + "/avaliar", json={"confirmar": True}).status_code == 403
    assert cliente.get("/api/v1/leads/inexistente/oportunidades").status_code == 404
    assert (
        cliente.post(
            "/api/v1/leads/inexistente/oportunidades/avaliar",
            json={"confirmar": True},
            headers=ORIGIN,
        ).status_code
        == 404
    )
    assert cliente.get("/api/v1/oportunidades/999/abordagem").status_code == 404
    assert (
        cliente.post(
            "/api/v1/oportunidades/999/abordagem",
            json={"confirmar": True},
            headers=ORIGIN,
        ).status_code
        == 404
    )
    cliente.cookies.clear()
    assert cliente.get(PATH).status_code == 401
    assert (
        cliente.post(
            PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
        ).status_code
        == 401
    )


def test_textos_cache_blocklist_e_obsolescencia(
    cliente: TestClient, sessao: Session
) -> None:
    """Texto canonico completo, cache isolado e opt-out autoritativo."""
    data = cliente.post(
        PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
    ).json()
    id = data["oportunidades"][0]["id"]
    path = f"/api/v1/oportunidades/{id}/abordagem"
    assert cliente.get(path).json()["estado"] == "ausente"
    inicial = sessao.get(LeadOpportunity, id)
    assert inicial is not None and inicial.abordagem_json is None
    assert cliente.post(path, json={"confirmar": True}).status_code == 403
    generated = cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()
    assert generated["estado"] == "gerada" and generated["whatsapp_url"].startswith(
        "https://wa.me/"
    )
    assert "historico" in generated["abordagem"]["mensagem_whatsapp"]
    assert cliente.get(path).json()["estado"] == "cache_valido"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()["estado"]
        == "cache_valido"
    )
    opportunity = sessao.get(LeadOpportunity, id)
    assert opportunity is not None and opportunity.abordagem_json is not None
    import json

    cache = json.loads(opportunity.abordagem_json)
    cache["mensagem_email"] += " Garantia de vendas."
    opportunity.abordagem_json = json.dumps(cache)
    sessao.add(opportunity)
    sessao.commit()
    assert cliente.get(path).json()["estado"] == "cache_invalido"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()["estado"]
        == "gerada"
    )
    adicionar_blocklist(sessao, place_id="a", motivo="Opt-out")
    sessao.commit()
    assert cliente.get(path).json()["estado"] == "bloqueada"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).status_code == 409
    )
    place = sessao.get(Place, "a")
    assert place is not None and place.status_lead == "proposta" and place.score == 0
    place.website_uri = "https://other.example.com"
    sessao.add(place)
    sessao.commit()
    assert cliente.get(path).json()["estado"] == "obsoleta"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).status_code == 409
    )
    assert sessao.exec(select(AiCache)).all() == []


@pytest.mark.parametrize(
    "campo",
    ["gancho_comercial", "justificativa", "mensagem_whatsapp", "mensagem_email"],
)
def test_ancoragem_todos_textos(campo: str) -> None:
    """Adulteracao em qualquer texto e rejeitada, nao apenas na justificativa."""
    place = lead()
    abordagem = gerar_abordagem_oportunidade(place)
    assert validar_abordagem_oportunidade(abordagem, place)
    setattr(abordagem, campo, "Empresa precisa contratar ERP e perdeu vendas.")
    assert not validar_abordagem_oportunidade(abordagem, place)


def test_upsert_preserva_e_invalida(sessao: Session) -> None:
    """Recoleta preserva CRM e diagnostico, salvo invalidacao por URL diferente."""
    place = lead()
    place.has_ssl = False
    place.has_mobile_viewport = False
    diagnostico_antigo = place.model_copy()
    sessao.add(place)
    sessao.flush()
    sessao.add(LeadNote(place_id="a", texto="Nota existente", autor="admin"))
    sessao.commit()
    upsert_place(
        sessao,
        Place(place_id="a", display_name="Novo nome", website_uri=place.website_uri),
    )
    sessao.commit()
    sessao.refresh(place)
    assert place.display_name == "Novo nome"
    assert place.status_lead == "proposta" and place.score == 0
    assert place.website_status_code == 404 and place.has_ssl is False
    upsert_place(
        sessao,
        Place(
            place_id="a",
            display_name="Novo nome",
            website_uri="https://new.example.com",
        ),
    )
    sessao.commit()
    sessao.refresh(place)
    persisted = place.model_dump()
    assert persisted["presence_level"] is None
    assert persisted["website_status_code"] is None
    assert persisted["enriquecido_em"] is None
    assert persisted["has_mobile_viewport"] is None
    with pytest.raises(ValueError, match="URL alterada"):
        salvar_place_enriquecido(sessao, diagnostico_antigo)
    assert place.emails is None and place.status_lead == "proposta" and place.score == 0
    assert len(sessao.exec(select(LeadNote)).all()) == 1
    upsert_place(sessao, Place(place_id="a", display_name="Novo nome"))
    sessao.commit()
    sessao.refresh(place)
    assert place.presence_level == 0


@pytest.mark.parametrize("score", [None, 0.0])
def test_upsert_preserva_score_null_zero(sessao: Session, score: float | None) -> None:
    """Recoleta nao recalcula nem substitui score NULL ou zero por default."""
    place = lead()
    place.score = score
    sessao.add(place)
    sessao.commit()
    upsert_place(
        sessao,
        Place(place_id="a", display_name="Recoletado", website_uri=place.website_uri),
    )
    sessao.commit()
    sessao.refresh(place)
    assert place.score == score


def test_migracao_restart_rollback_e_concorrencia(tmp_path: Path) -> None:
    """Schema aditivo, persistencia e POSTs paralelos sobre arquivo descartavel."""
    engine = create_engine(f"sqlite:///{tmp_path / 'discard.db'}")
    SQLModel.metadata.tables["places"].create(engine)
    with Session(engine) as sessao:
        sessao.add(lead())
        sessao.commit()
    preparar_banco(engine)
    assert inspect(engine).get_unique_constraints("opportunity_assessments")

    def executar(_i: int) -> int | None:
        with Session(engine) as sessao:
            return avaliar_lead(sessao, "a", "admin").id

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(executar, range(8)))
    assert len(set(ids)) == 1
    engine.dispose()
    engine = create_engine(f"sqlite:///{tmp_path / 'discard.db'}")
    with Session(engine) as sessao:
        assert consultar_avaliacao(sessao, "a").id == ids[0]
        assert len(sessao.exec(select(OpportunityAssessment)).all()) == 1
        assert len(sessao.exec(select(LeadOpportunity)).all()) == 1
    # An old binary can ignore the additive tables; no downgrade of real data.
    SQLModel.metadata.tables["lead_opportunities"].drop(engine)
    SQLModel.metadata.tables["opportunity_assessments"].drop(engine)
    with Session(engine) as sessao:
        place = sessao.get(Place, "a")
        assert place is not None and place.status_lead == "proposta"
    preparar_banco(engine)
    engine.dispose()


def test_snapshot_limite(cliente: TestClient, sessao: Session) -> None:
    """Snapshot maior que 16 KiB nao e persistido parcialmente."""
    place = sessao.get(Place, "a")
    assert place is not None
    place.website_uri = "https://example.com/" + "a" * 17000
    sessao.add(place)
    sessao.commit()
    assert (
        cliente.post(
            PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
        ).status_code
        == 422
    )
    assert sessao.exec(select(OpportunityAssessment)).all() == []


def test_post_http_concorrente(tmp_path: Path) -> None:
    """Requests independentes recebem o mesmo snapshot persistido e cache."""
    engine = create_engine(f"sqlite:///{tmp_path / 'requests.db'}")
    preparar_banco(engine)
    with Session(engine) as sessao:
        sessao.add(lead())
        sessao.commit()

    def dependencia() -> Iterator[Session]:
        with Session(engine) as sessao:
            yield sessao

    app.dependency_overrides[obter_sessao] = dependencia
    try:
        with TestClient(app) as client:
            client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))

            def executar(_i: int) -> int:
                response = client.post(
                    PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
                )
                assert response.status_code == 200
                return int(response.json()["oportunidades"][0]["id"])

            with ThreadPoolExecutor(max_workers=4) as pool:
                ids = list(pool.map(executar, range(8)))
            assert len(set(ids)) == 1

            def gerar(_i: int) -> str:
                response = client.post(
                    f"/api/v1/oportunidades/{ids[0]}/abordagem",
                    json={"confirmar": True},
                    headers=ORIGIN,
                )
                assert response.status_code == 200
                return str(response.json()["estado"])

            with ThreadPoolExecutor(max_workers=4) as pool:
                estados = list(pool.map(gerar, range(8)))
            assert estados.count("gerada") == 1
            assert estados.count("cache_valido") == 7
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.parametrize("identificador", ["place_id", "dominio", "telefone"])
def test_bloqueio_antes_de_gerar(
    cliente: TestClient, sessao: Session, identificador: str
) -> None:
    """Qualquer identificador de opt-out impede criar cache de oportunidade."""
    data = cliente.post(
        PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
    ).json()
    id = data["oportunidades"][0]["id"]
    adicionar_blocklist(
        sessao,
        motivo="Teste",
        **{
            identificador: {
                "place_id": "a",
                "dominio": "example.com",
                "telefone": "(11) 99999-8888",
            }[identificador]
        },
    )
    sessao.commit()
    assert (
        cliente.post(
            f"/api/v1/oportunidades/{id}/abordagem",
            json={"confirmar": True},
            headers=ORIGIN,
        ).status_code
        == 409
    )
    opportunity = sessao.get(LeadOpportunity, id)
    assert opportunity is not None and opportunity.abordagem_json is None


def test_falha_geracao_libera_reserva(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Falha nao persiste cache nem retém reserva; repetir exige nova acao."""
    data = cliente.post(
        PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
    ).json()
    id = data["oportunidades"][0]["id"]
    path = f"/api/v1/oportunidades/{id}/abordagem"
    import mapscout.db.opportunities as repo

    def falhar(_place: Place, _tipo: str) -> NoReturn:
        raise ValueError("Erro controlado")

    with monkeypatch.context() as contexto:
        contexto.setattr(repo, "gerar_abordagem_oportunidade", falhar)
        assert (
            cliente.post(path, json={"confirmar": True}, headers=ORIGIN).status_code
            == 503
        )
    assert cliente.get(path).json()["estado"] == "ausente"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).status_code == 200
    )
    with monkeypatch.context() as contexto:
        contexto.setattr(repo, "validar_abordagem_oportunidade", lambda *_, **__: False)
        assert (
            cliente.post(path, json={"confirmar": True}, headers=ORIGIN).status_code
            == 409
        )
    assert cliente.get(path).json()["estado"] == "cache_valido"


def test_cache_invalido_e_get_sem_escrita(cliente: TestClient, sessao: Session) -> None:
    """GET de cache rejeitado ou obsoleto nao repara banco nem gera texto."""
    data = cliente.post(
        PATH + "/avaliar", json={"confirmar": True}, headers=ORIGIN
    ).json()
    id = data["oportunidades"][0]["id"]
    opportunity = sessao.get(LeadOpportunity, id)
    assert opportunity is not None
    opportunity.abordagem_json = "{invalido"
    sessao.add(opportunity)
    sessao.commit()
    path = f"/api/v1/oportunidades/{id}/abordagem"
    statements: list[str] = []

    def registrar(
        _conn: object,
        _cursor: object,
        statement: str,
        _params: object,
        _context: object,
        _many: bool,
    ) -> None:
        statements.append(statement)

    event.listen(sessao.get_bind(), "before_cursor_execute", registrar)
    try:
        assert cliente.get(path).json()["estado"] == "cache_invalido"
        assert not any(
            s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
            for s in statements
        )
        assert opportunity.abordagem_json == "{invalido"
    finally:
        event.remove(sessao.get_bind(), "before_cursor_execute", registrar)
    registro = sessao.get(OpportunityAssessment, data["id"])
    assert registro is not None
    registro.rules_version = "incompativel"
    sessao.add(registro)
    sessao.commit()
    assert cliente.get(PATH).json()["estado"] == "incompativel"
    assert cliente.get(path).json()["estado"] == "obsoleta"
