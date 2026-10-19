"""Segunda familia e catalogo SQL somente sobre SQLite descartavel."""

from collections.abc import Iterator
from time import perf_counter
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlmodel import Session

from mapscout.ai.opportunities import gerar_abordagem_oportunidade
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityHumanReview,
    Place,
)
from mapscout.db.opportunities import avaliar_lead, consultar_avaliacao
from mapscout.db.opportunity_discovery import BASE, consultar_descoberta
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    registrar_acompanhamento,
)
from mapscout.db.opportunity_sql import fingerprint_sql_v3
from mapscout.db.repo import adicionar_blocklist
from mapscout.opportunities.destinations import detectar_destino
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.qualification import HumanReviewRequest
from mapscout.opportunities.rules import avaliar_conjunto, fingerprint
from mapscout.opportunities.schemas import RULES_VERSION, AssessmentSnapshot
from mapscout.web.app import app, obter_sessao

ORIGIN = {"Origin": "http://testserver"}


@pytest.fixture(autouse=True)
def negar_rede(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proibe HTTP externo; transporte ASGI do TestClient permanece local."""

    def negar(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Rede externa proibida neste corte")

    monkeypatch.setattr(httpx.AsyncClient, "request", negar)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", negar)


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    """Usa sessao descartavel, autenticacao e middleware reais."""
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "url,suffix",
    [
        (None, "sem_url"),
        ("", "sem_url"),
        ("  ", "sem_url"),
        ("https://wa.me/5511999998888", "whatsapp"),
        ("https://api.whatsapp.com/send?phone=55", "whatsapp"),
        ("https://chat.whatsapp.com/code", "whatsapp"),
        ("https://www.whatsapp.com/send", "whatsapp"),
        ("https://INSTAGRAM.com/empresa", "social"),
        ("https://www.facebook.com/empresa", "social"),
        ("https://linktr.ee/empresa", "agregador"),
        ("https://www.doctoralia.com.br/empresa", "marketplace"),
        ("https://empresa.wixsite.com/empresa", "subdominio"),
        ("https://empresa.netlify.app", "subdominio"),
        ("https://empresa.github.io", "subdominio"),
    ],
)
def test_destinos_fundamentados(url: str | None, suffix: str) -> None:
    """O host observado nao comprova site ausente, gratuidade ou necessidade."""
    tipo = f"revisao_destino_{suffix}"
    assert detectar_destino(url) == tipo
    place = Place(place_id="a", display_name="Empresa", website_uri=url)
    snapshot = avaliar_conjunto(place)
    assert snapshot.schema_version == 3 and tipo in snapshot.tipos
    assert all("404" not in limite for limite in snapshot.limitacoes)
    texto = gerar_abordagem_oportunidade(place, tipo)
    assert "nao comprova ausencia de site proprio" in texto.justificativa
    assert "gratuidade" in texto.justificativa
    assert "verificar" in texto.mensagem_whatsapp
    assert place.presence_level is None and place.score is None


@pytest.mark.parametrize(
    "url",
    [
        "https://instagram.com.evil.example/a",
        "https://evilinstagram.com/a",
        "https://evil.example/instagram.com",
        "https://evil.example?url=wa.me",
        "https://wa.me.evil.example/55",
        "https://evil.example#doctoralia.com.br",
        "https://instagram.com@evil.example",
        "https://user:pass@instagram.com/a",
        "https://api.instagram.com/a",
        "https://wixsite.com",
        "https://www.wixsite.com",
        "https://api.netlify.app",
        "https://a.b.netlify.app",
        "https://empresa.netlify.app.evil.example",
        "https://whatsapp.com/about",
        "https://instagram.com:99999/a",
        "https://instagram.com:8443/a",
        "//instagram.com/a",
        "instagram.com/a",
        "javascript:alert(1)",
        "data:text/html,instagram.com",
        "https://instagram.com\\@evil.example",
        "https://instagr\u0430m.com/a",
        "https://instagram.com./a",
        "https://a..netlify.app",
        "https://-a.netlify.app",
        "https://xn--a.netlify.app",
        "https://business.site/a",
        "https://example.com",
    ],
)
def test_urls_inconclusivas(url: str) -> None:
    """URLs enganosas nao sao classificadas por substring nem usadas em mensagem."""
    assert detectar_destino(url) is None


@pytest.mark.parametrize(
    "data", [None, "2026-10-08 12:00:00", "2026-10-08T12:00:00.123456"]
)
def test_fingerprint_sql_python(data: str | None) -> None:
    """Datas SQLite/Pydantic, zero e NULL mantem serializacao identica."""
    from datetime import datetime

    place = Place(
        place_id="a",
        display_name="A",
        website_uri=None,
        website_status_code=0,
        presence_level=0,
        enriquecido_em=datetime.fromisoformat(data) if data else None,
    )
    assert fingerprint(place) == fingerprint_sql_v3(None, 0, 0, data, None)
    assert fingerprint_sql_v3(None, None, None, data, None) != fingerprint(place)


def seed(sessao: Session, count: int = 31) -> None:
    """Persiste explicitamente fixtures avaliadas sem rede ou dados pessoais."""
    for i in range(count):
        place = Place(
            place_id=f"d-{i}",
            display_name=f"Empresa {i:04}",
            cidade="Campinas",
            website_uri="https://instagram.com/empresa",
            score=0 if i % 2 else None,
        )
        sessao.add(place)
        sessao.flush()
        assessment = OpportunityAssessment(
            place_id=place.place_id,
            rules_version=RULES_VERSION,
            input_hash=fingerprint(place),
            snapshot_json=avaliar_conjunto(place).model_dump_json(),
            autor="admin",
        )
        sessao.add(assessment)
        sessao.flush()
        assert assessment.id is not None
        sessao.add(
            LeadOpportunity(assessment_id=assessment.id, tipo="revisao_destino_social")
        )
    sessao.commit()


def test_catalogo_paginado_readonly(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """COUNT e LIMIT em SQL preservam todos os resultados, sem detector em GET."""
    seed(sessao)
    import mapscout.db.opportunities as repo
    import mapscout.opportunities.destinations as destinations
    import mapscout.opportunities.rules as rules

    def negar(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("GET chamou detector/gerador")

    monkeypatch.setattr(rules, "avaliar_conjunto", negar)
    monkeypatch.setattr(repo, "avaliar_conjunto", negar)
    monkeypatch.setattr(destinations, "detectar_destino", negar)
    statements: list[str] = []

    def capturar(
        _conn: object, _cursor: object, sql: str, _p: object, _c: object, _m: object
    ) -> None:
        statements.append(sql)

    event.listen(sessao.get_bind(), "before_cursor_execute", capturar)
    try:
        one = cliente.get(
            "/api/v1/oportunidades?servico=revisao_destino&cidade=Campinas"
        ).json()
        two = cliente.get("/api/v1/oportunidades?pagina=2").json()
        assert one["total"] == 31 and one["leads_distintos"] == 31
        assert len(one["items"]) == 25 and len(two["items"]) == 6
        assert set(i["oportunidade"]["id"] for i in one["items"]).isdisjoint(
            i["oportunidade"]["id"] for i in two["items"]
        )
        assert cliente.get("/api/v1/oportunidades?pagina=999").json()["pagina"] == 2
        assert (
            cliente.get("/api/v1/oportunidades?servico=revisao_link").json()["total"]
            == 0
        )
        assert (
            cliente.get(
                "/api/v1/oportunidades?busca=0000&tipo=revisao_destino_social"
            ).json()["total"]
            == 1
        )
        assert all(
            not s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "CREATE"))
            for s in statements
        )
        assert any("LIMIT" in s and "COUNT" in s for s in statements)
    finally:
        event.remove(sessao.get_bind(), "before_cursor_execute", capturar)


def test_qualificacao_sql_equivale_cadeias(sessao: Session) -> None:
    """Corrigir raiz antiga/anular ultima nao promove decisoes anteriores."""
    seed(sessao, 1)

    def action(**fields: object) -> int:
        context = consultar_acompanhamento(sessao, 1, "admin").contexto
        result = registrar_acompanhamento(
            sessao,
            1,
            "admin",
            HumanReviewRequest.model_validate(
                {
                    "request_id": str(uuid4()),
                    "confirmar": True,
                    "contexto": context,
                    "decisao": "confirmada",
                    "observacao": "Confirmacao manual",
                    **fields,
                }
            ),
        )
        return result.id

    def equivalent() -> None:
        tracking = consultar_acompanhamento(sessao, 1, "admin")
        catalog = consultar_descoberta(sessao, DiscoveryFilters()).items[0]
        expected = (
            tracking.qualificacao.decisao
            if tracking.qualificacao
            else "sem_decisao_atual"
            if tracking.revisoes.total
            else "nao_avaliada"
        )
        assert catalog.qualificacao == expected

    equivalent()
    first = action()
    second = action(decisao="descartada")
    action(operacao="corrigir", alvo_id=first, motivo="Corrigir contexto antigo")
    equivalent()
    action(
        operacao="anular",
        alvo_id=second,
        motivo="Anular declaracao",
        decisao=None,
        observacao=None,
    )
    equivalent()
    assert (
        consultar_descoberta(sessao, DiscoveryFilters(qualificacao="confirmada")).total
        == 0
    )


def test_v1_v2_historico_e_contexto(sessao: Session) -> None:
    """Nova versao nao herda confirmacao nem reescreve snapshot anterior."""
    seed(sessao, 1)
    assessment = sessao.get(OpportunityAssessment, 1)
    assert assessment is not None
    original = AssessmentSnapshot(
        schema_version=1, resultado="avaliado", motivo="Original", evidencias=[]
    ).model_dump_json()
    assessment.rules_version = "http404-v1"
    assessment.snapshot_json = original
    sessao.add(assessment)
    sessao.add(
        OpportunityHumanReview(
            opportunity_id=1,
            request_id=str(uuid4()),
            payload_hash="a" * 64,
            operacao="registrar",
            decisao="confirmada",
            observacao="Confirmacao historica v1",
            contexto="b" * 64,
            autor="autor-original",
        )
    )
    sessao.commit()
    assert consultar_avaliacao(sessao, "d-0").estado == "obsoleta"
    assert consultar_descoberta(sessao, DiscoveryFilters()).total == 0
    result = avaliar_lead(sessao, "d-0", "admin")
    assert result.id != 1 and result.snapshot and result.snapshot.schema_version == 3
    preserved = sessao.get(OpportunityAssessment, 1)
    assert preserved is not None and preserved.snapshot_json == original
    history = consultar_acompanhamento(sessao, 1, "admin")
    assert history.revisoes.items[0].autor == "autor-original"
    assert history.qualificacao is None
    assert (
        consultar_acompanhamento(
            sessao, result.oportunidades[0].id, "admin"
        ).qualificacao
        is None
    )
    place = sessao.get(Place, "d-0")
    assert place is not None
    place.website_uri = "https://wa.me/55"
    sessao.add(place)
    sessao.commit()
    assert consultar_descoberta(sessao, DiscoveryFilters()).total == 0
    avaliar_lead(sessao, "d-0", "admin")
    place.website_uri = "https://instagram.com/empresa"
    sessao.add(place)
    sessao.commit()
    assert avaliar_lead(sessao, "d-0", "admin").id == result.id
    assert consultar_descoberta(sessao, DiscoveryFilters()).total == 1


def test_cache_bloqueio_e_unknown(cliente: TestClient, sessao: Session) -> None:
    """Cache canonico, opt-out e versao desconhecida preservam autoridade."""
    seed(sessao, 1)
    path = "/api/v1/oportunidades/1/abordagem"
    assert cliente.get(path).json()["estado"] == "ausente"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()["estado"]
        == "gerada"
    )
    assert cliente.get(path).json()["estado"] == "cache_valido"
    op = sessao.get(LeadOpportunity, 1)
    assert op is not None
    op.abordagem_json = (
        op.abordagem_json.replace("Qual endereco", "Seu site e ruim. Qual endereco")
        if op.abordagem_json
        else None
    )
    sessao.add(op)
    sessao.commit()
    assert cliente.get(path).json()["estado"] == "cache_invalido"
    adicionar_blocklist(sessao, place_id="d-0", motivo="Opt-out de teste")
    sessao.commit()
    assert cliente.get(path).json()["estado"] == "bloqueada"
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).status_code == 409
    )
    a = sessao.get(OpportunityAssessment, 1)
    assert a is not None
    a.rules_version = "futura-desconhecida"
    sessao.add(a)
    sessao.commit()
    assert (
        cliente.get("/api/v1/leads/d-0/oportunidades").json()["estado"]
        == "incompativel"
    )
    assert (
        cliente.get("/api/v1/oportunidades?estado=todos").json()["items"][0]["estado"]
        == "incompativel"
    )
    assert (
        cliente.get("/api/v1/oportunidades?estado=todos").json()["items"][0][
            "oportunidade"
        ]["servico_id"]
        == "revisao_destino"
    )
    assert cliente.get("/api/v1/oportunidades/1/acompanhamento").json()[
        "incompatibilidade"
    ]


def test_auth_inputs(cliente: TestClient) -> None:
    """Enums, extras, duplicados e acesso sem sessao sao rejeitados."""
    for query in (
        "limite=101",
        "pagina=0",
        "familia=erp",
        "qualificacao=fechado",
        "extra=1",
        "pagina=1&pagina=2",
        "pagina=999999999999999999999999999",
    ):
        assert cliente.get(f"/api/v1/oportunidades?{query}").status_code == 422
    assert (
        cliente.post(
            "/api/v1/leads/ausente/oportunidades/avaliar",
            json={"confirmar": True},
            headers={"Origin": "https://evil.example"},
        ).status_code
        == 403
    )
    assert (
        cliente.post(
            "/api/v1/leads/ausente/oportunidades/avaliar",
            json={"confirmar": True},
            headers=ORIGIN,
        ).status_code
        == 404
    )
    cliente.cookies.clear()
    assert cliente.get("/api/v1/oportunidades").status_code == 401


def test_volume_explain(sessao: Session) -> None:
    """Mede consulta e plano em base artificial, sem metas temporais flakeis."""
    seed(sessao, 1000)
    for pagina in (1, 40):
        start = perf_counter()
        result = consultar_descoberta(sessao, DiscoveryFilters(pagina=pagina))
        print(f"catalog 1000 page={pagina}: {(perf_counter() - start) * 1000:.2f}ms")
        assert result.total == 1000 and len(result.items) == 25
    params = DiscoveryFilters(tipo="revisao_destino_social").model_dump()
    params.update(version=RULES_VERSION, human_version="human-process-v1")
    plan = sessao.execute(
        text("EXPLAIN QUERY PLAN " + BASE + "SELECT * FROM filtered LIMIT :limite"),
        params,
    ).all()
    print("EXPLAIN:", [p[3] for p in plan])
    assert any("INDEX" in p[3] for p in plan)


def test_historico_extenso_e_paginacao(sessao: Session) -> None:
    """Consulta 1000 correcoes sem confundir ponta vigente com pagina do historico."""
    seed(sessao, 1)
    context = consultar_acompanhamento(sessao, 1, "admin").contexto
    for i in range(1000):
        sessao.add(
            OpportunityHumanReview(
                opportunity_id=1,
                request_id=str(uuid4()),
                payload_hash="a" * 64,
                operacao="registrar" if i == 0 else "corrigir",
                alvo_id=None if i == 0 else i,
                motivo=None if i == 0 else "Correcao de fixture",
                observacao="Observacao de fixture",
                decisao="confirmada",
                contexto=context,
                autor="admin",
            )
        )
        sessao.flush()
    sessao.commit()
    start = perf_counter()
    result = consultar_descoberta(sessao, DiscoveryFilters())
    print(f"catalog 1000 corrections: {(perf_counter() - start) * 1000:.2f}ms")
    assert result.items[0].qualificacao == "confirmada"
    tracking = consultar_acompanhamento(sessao, 1, "admin", pagina_revisoes=40)
    assert tracking.qualificacao and tracking.qualificacao.id == 1000
    assert tracking.revisoes.total == 1000 and len(tracking.revisoes.items) == 25


def test_multiplos_tipos_unicidade(sessao: Session) -> None:
    """Estrutura suporta tipos distintos sem permitir duplicacao por assessment."""
    from sqlalchemy.exc import IntegrityError

    seed(sessao, 1)
    sessao.add(LeadOpportunity(assessment_id=1, tipo="revisao_link_http404"))
    sessao.commit()
    assert len(consultar_avaliacao(sessao, "d-0").oportunidades) == 2
    sessao.add(LeadOpportunity(assessment_id=1, tipo="revisao_destino_social"))
    with pytest.raises(IntegrityError):
        sessao.commit()
    sessao.rollback()


def test_get_cache_sem_detector(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cache e validado canonicamente sem rodar detector ou gerador em GET."""
    seed(sessao, 1)
    path = "/api/v1/oportunidades/1/abordagem"
    assert (
        cliente.post(path, headers=ORIGIN, json={"confirmar": True}).status_code == 200
    )
    import mapscout.ai.opportunities as ai
    import mapscout.db.opportunities as repo

    def negar(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("GET executou detector/gerador")

    monkeypatch.setattr(ai, "detectar_destino", negar)
    monkeypatch.setattr(ai, "gerar_abordagem_oportunidade", negar)
    monkeypatch.setattr(repo, "gerar_abordagem_oportunidade", negar)
    monkeypatch.setattr(repo, "avaliar_conjunto", negar)
    assert cliente.get(path).json()["estado"] == "cache_valido"


def test_versao_hosts_invalida_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    """Alteracao da politica de host invalida snapshot e hash sem tocar score."""
    import mapscout.opportunities.rules as rules

    place = Place(place_id="a", display_name="A", website_uri="https://instagram.com/a")
    original = fingerprint(place)
    monkeypatch.setattr(rules, "HOST_RULES_HASH", "politica-nova")
    assert original != fingerprint(place)
    assert fingerprint(place) == fingerprint_sql_v3(
        place.website_uri, None, None, None, None
    )


@pytest.mark.parametrize(
    "snapshot",
    ["{invalido", '{"schema_version":99}', '{"schema_version":2,"resultado":"errado"}'],
)
def test_snapshot_invalido_nao_confirma_catalogo(
    sessao: Session, snapshot: str
) -> None:
    """Fingerprint identico nao torna snapshot incompatível atual no catalogo."""
    seed(sessao, 1)
    record = sessao.get(OpportunityAssessment, 1)
    assert record is not None
    record.snapshot_json = snapshot
    sessao.add(record)
    sessao.commit()
    assert consultar_descoberta(sessao, DiscoveryFilters()).total == 0
    item = consultar_descoberta(sessao, DiscoveryFilters(estado="todos")).items[0]
    assert item.estado == "incompativel"
    assert not consultar_acompanhamento(sessao, 1, "admin").atual
