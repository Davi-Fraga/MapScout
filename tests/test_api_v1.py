"""Contratos, autenticacao e paridade do primeiro corte React."""

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from selectolax.parser import HTMLParser
from sqlalchemy import event
from sqlmodel import Session, select

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    AiCache,
    Blocklist,
    LeadNote,
    Place,
    StatusLead,
    agora_utc,
)
from mapscout.db.repo import upsert_place
from mapscout.dedupe.lote import deduplicar
from mapscout.export import exportar_leads_qualificados
from mapscout.scoring import calcular_score_lead
from mapscout.web.app import app, obter_sessao


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app, follow_redirects=False) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


def test_dashboard_e_lista_paridade(cliente: TestClient, sessao: Session) -> None:
    places = [
        Place(
            place_id="nulo", display_name="Alfa", cidade="Campinas", presence_level=0
        ),
        Place(
            place_id="fraco",
            display_name="Beta",
            cidade="Campinas",
            presence_level=8,
            website_uri="https://beta.example",
            score=60,
            status_lead="contatado",
        ),
        Place(place_id="zero", display_name="Gama", cidade="Santos", score=0),
    ]
    sessao.add_all(places)
    sessao.commit()
    dados = cliente.get("/api/v1/dashboard").json()
    assert dados == {
        "total_leads": 3,
        "sem_site": 2,
        "site_fraco_ou_fora": 1,
        "em_prospeccao": 1,
        "cidades": ["Campinas", "Santos"],
        "refresh_google": "nao_implementado",
    }
    html = HTMLParser(cliente.get("/").text)
    assert [n.text() for n in html.css(".stat-value")] == ["3", "2", "1", "1"]
    filtro = "cidade=Campinas&min_score=50&limite=1"
    api = cliente.get(f"/api/v1/leads?{filtro}").json()
    antigo = HTMLParser(cliente.get(f"/partials/leads?{filtro}").text)
    assert api["total"] == 2
    assert api["total_paginas"] == 2
    assert api["items"][0]["place_id"] == "nulo"
    assert api["items"][0]["score"] == calcular_score_lead(places[0])
    assert antigo.css_first("#lead-row-nulo") is not None
    assert (
        cliente.get(f"/api/v1/leads?{filtro}&pagina=2").json()["items"][0]["place_id"]
        == "fraco"
    )
    zero = cliente.get("/api/v1/leads?cidade=Santos").json()["items"][0]
    assert zero["score"] == 0


@pytest.mark.parametrize(
    "filtro",
    [
        "nivel=10",
        "nivel=-1",
        "pagina=0",
        "limite=0",
        "limite=101",
        "min_score=-1",
        "min_score=nan",
        "ordenacao=invalida",
        "status_lead=invalido",
    ],
)
def test_filtros_invalidos(cliente: TestClient, filtro: str) -> None:
    assert cliente.get(f"/api/v1/leads?{filtro}").status_code == 422


def test_ordenacao_e_filtros_combinados(cliente: TestClient, sessao: Session) -> None:
    sessao.add_all(
        [
            Place(place_id="b", display_name="Beta", cidade="Campinas", score=90),
            Place(place_id="a", display_name="Alfa", cidade="Campinas", score=60),
        ]
    )
    sessao.commit()
    assert (
        cliente.get("/api/v1/leads?ordenacao=nome_asc").json()["items"][0]["place_id"]
        == "a"
    )
    assert (
        cliente.get("/api/v1/leads?ordenacao=score_desc").json()["items"][0]["place_id"]
        == "b"
    )
    assert (
        cliente.get(
            "/api/v1/leads?busca=Alfa&cidade=Campinas&status_lead=novo&nivel=0"
        ).json()["total"]
        == 1
    )
    assert cliente.get("/api/v1/leads?busca=ausente").json()["items"] == []
    assert cliente.get("/api/v1/leads?pagina=99").json()["items"] == []


def test_sessao_login_logout_json(cliente: TestClient) -> None:
    cliente.cookies.clear()
    response = cliente.get("/api/v1/sessao")
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/json"
    response = cliente.post(
        "/api/v1/login",
        json={"usuario": "admin", "senha": "admin123"},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 200
    assert response.json() == {"usuario": "admin"}
    assert "HttpOnly" in response.headers["set-cookie"]
    assert cliente.get("/api/v1/sessao").json() == {"usuario": "admin"}
    assert (
        cliente.post(
            "/api/v1/logout", headers={"Origin": "http://testserver"}
        ).status_code
        == 204
    )
    assert cliente.get("/api/v1/dashboard").status_code == 401


@pytest.mark.parametrize("origin", ["https://outro.example", "null", "http://[", ""])
def test_origem_rejeitada(cliente: TestClient, origin: str) -> None:
    response = cliente.post(
        "/api/v1/login",
        json={"usuario": "admin", "senha": "admin123"},
        headers={"Origin": origin},
    )
    assert response.status_code == 403
    assert COOKIE_NAME not in response.cookies


def test_credenciais_e_sessao_invalidas(cliente: TestClient) -> None:
    cliente.cookies.clear()
    assert (
        cliente.post(
            "/api/v1/login",
            json={"usuario": "admin", "senha": "errada"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 401
    )
    cliente.cookies.set(COOKIE_NAME, "sessao-adulterada")
    assert cliente.get("/api/v1/leads").status_code == 401


@pytest.mark.parametrize("scheme", ["http", "https"])
def test_cookie_json_https(scheme: str) -> None:
    with TestClient(app, base_url=f"{scheme}://testserver") as client:
        response = client.post(
            "/api/v1/login",
            json={"usuario": "admin", "senha": "admin123"},
            headers={"Origin": f"{scheme}://testserver"},
        )
        cookie = response.headers["set-cookie"]
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
        assert ("Secure" in cookie) == (scheme == "https")


def test_login_json_sem_chave(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MAPSCOUT_SECRET_KEY", raising=False)
    response = cliente.post(
        "/api/v1/login",
        json={"usuario": "admin", "senha": "admin123"},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 503
    assert COOKIE_NAME not in response.cookies


def test_spa_nao_captura_api_ou_legado(
    cliente: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mapscout.web.app.FRONTEND_DIR", tmp_path)
    (tmp_path / "index.html").write_text("<html>React-test</html>", encoding="utf-8")
    assert "React-test" in cliente.get("/app/leads").text
    assert "MapScout" in cliente.get("/").text
    assert cliente.get("/app/assets/ausente.js").status_code == 404
    assert cliente.get("/app/%2e%2e/pyproject.toml").status_code == 404
    cliente.cookies.clear()
    assert cliente.get("/app/login").status_code == 200
    assert cliente.get("/api/v1/leads").status_code == 401
    assert cliente.get("/").status_code == 303


@pytest.mark.parametrize("score", [None, 0.0, 73.5])
def test_detalhe_score_e_paridade(
    cliente: TestClient, sessao: Session, score: float | None
) -> None:
    place = Place(
        place_id="auditoria",
        display_name="Empresa Auditada",
        website_uri="https://empresa.example",
        presence_level=8,
        presence_evidence="Viewport ausente no HTML coletado",
        has_ssl=True,
        has_mobile_viewport=False,
        website_status_code=200,
        copyright_year=2020,
        emails="contato@empresa.example",
        tech_detected="WordPress",
        score=score,
    )
    sessao.add(place)
    sessao.commit()
    response = cliente.get("/api/v1/leads/auditoria")
    assert response.status_code == 200
    dados = response.json()
    assert dados["score"] == (
        score if score is not None else calcular_score_lead(place)
    )
    assert dados["score_registrado"] == score
    assert dados["has_ssl"] is True
    assert dados["has_mobile_viewport"] is False
    assert dados["presence_evidence"] == place.presence_evidence
    assert dados["tech_detected"] == "WordPress"
    assert dados["website_status_code"] == 200
    lista = cliente.get("/api/v1/leads").json()["items"][0]
    assert {key: dados[key] for key in lista} == lista
    modal = cliente.get("/partials/lead/auditoria")
    assert modal.status_code == 200
    assert place.presence_evidence in modal.text
    assert f"Score de Oportunidade: {dados['score']}" in modal.text


@pytest.mark.parametrize("site", [None, "https://nao-analisado.example"])
def test_detalhe_opcionais_e_presenca_nao_analisada(
    cliente: TestClient, sessao: Session, site: str | None
) -> None:
    sessao.add(Place(place_id="opcional", display_name="Sem analise", website_uri=site))
    sessao.commit()
    dados = cliente.get("/api/v1/leads/opcional").json()
    assert dados["presence_level_registrado"] is None
    assert dados["presence_level"] == (0 if site is None else None)
    for campo in (
        "has_ssl",
        "has_mobile_viewport",
        "presence_evidence",
        "emails",
        "tech_detected",
        "enriquecido_em",
        "website_status_code",
        "whatsapp_url",
    ):
        assert dados[campo] is None


def test_detalhe_404_e_autenticacao(cliente: TestClient) -> None:
    response = cliente.get("/api/v1/leads/inexistente")
    assert response.status_code == 404
    assert response.json() == {"detail": "Lead nao encontrado."}
    cliente.cookies.clear()
    assert cliente.get("/api/v1/leads/inexistente").status_code == 401


def test_detalhe_get_sem_escritas(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessao.add(Place(place_id="leitura", display_name="Somente leitura"))
    sessao.commit()
    antes = sessao.get(Place, "leitura")
    assert antes is not None
    snapshot = antes.model_dump()
    comandos: list[str] = []

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("GET nao pode gerar abordagem ou persistir")

    monkeypatch.setattr("mapscout.ai.client._gerar_copy_deterministica", falhar)
    monkeypatch.setattr("mapscout.ai.client.gerar_rascunho_abordagem", falhar)
    monkeypatch.setattr("mapscout.ai.cache.salvar_abordagem_cache", falhar)
    monkeypatch.setattr(sessao, "commit", falhar)
    connection = sessao.connection()

    def capturar(
        conn: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        comandos.append(statement.strip().split()[0].upper())

    event.listen(connection, "before_cursor_execute", capturar)
    try:
        for _ in range(2):
            assert cliente.get("/api/v1/leads/leitura").status_code == 200
        assert sessao.exec(select(AiCache)).all() == []
        sessao.expire_all()
        depois = sessao.get(Place, "leitura")
        assert depois is not None
        assert depois.model_dump() == snapshot
        assert comandos and set(comandos) == {"SELECT"}
    finally:
        event.remove(connection, "before_cursor_execute", capturar)


@pytest.mark.parametrize("method", ["get", "post"])
def test_block_inexistente_e_autenticacao(cliente: TestClient, method: str) -> None:
    dados = {"confirmar": True} if method == "post" else None
    for autenticado, esperado in ((True, 404), (False, 401)):
        if not autenticado:
            cliente.cookies.clear()
        assert (
            cliente.request(
                method,
                "/api/v1/leads/ausente/block",
                json=dados,
                headers={"Origin": "http://testserver"},
            ).status_code
            == esperado
        )


@pytest.mark.parametrize("origin", ["", "null", "https://externo.example", "http://["])
def test_block_origem(cliente: TestClient, origin: str) -> None:
    assert (
        cliente.post(
            "/api/v1/leads/ausente/block",
            json={"confirmar": True},
            headers={"Origin": origin},
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "dados",
    [
        {},
        {"confirmar": False},
        {"confirmar": 1},
        {"confirmar": "true"},
        {"confirmar": None},
        {"confirmar": True, "motivo": "Outro"},
        {"confirmar": True, "place_id": "outro"},
        {"confirmar": True, "autor": "outro"},
        {"confirmar": True, "dominio": "arbitrario.com.br"},
    ],
)
def test_block_validacao(
    cliente: TestClient, sessao: Session, dados: dict[str, object]
) -> None:
    sessao.add(Place(place_id="validacao-block", display_name="Validacao"))
    sessao.commit()
    assert (
        cliente.post(
            "/api/v1/leads/validacao-block/block",
            json=dados,
            headers={"Origin": "http://testserver"},
        ).status_code
        == 422
    )
    assert sessao.exec(select(Blocklist)).all() == []


def test_block_registro_paridade_timestamp_e_nao_idempotencia(
    cliente: TestClient, sessao: Session
) -> None:
    place = Place(
        place_id="block",
        display_name="Bloqueio",
        website_uri="https://www.empresa.com.br/perfil?q=1",
        national_phone_number="(11) 99999-8888",
        status_lead="novo",
        score=0,
    )
    sessao.add(place)
    sessao.commit()
    sessao.refresh(place)
    snapshot = place.model_dump()
    antes = agora_utc()
    response = cliente.post(
        "/api/v1/leads/block/block",
        json={"confirmar": True},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 201
    dados = response.json()
    assert dados["bloqueado"] is True
    assert dados["identificadores"] == {
        "place_id": "block",
        "telefone_e164": "+5511999998888",
        "dominio": "empresa.com.br",
        "dominio_aplicavel": True,
    }
    registro = dados["registro"]
    assert antes <= datetime.fromisoformat(registro["data"]) <= agora_utc()
    assert registro["motivo"] == "Opt-out pelo painel web"
    sessao.refresh(place)
    assert place.model_dump() == snapshot
    assert cliente.get("/api/v1/leads/block/block").json() == dados
    assert cliente.get("/api/v1/leads/block").json()["bloqueado"] is True
    # The existing repository appends rows: never advertise retry/idempotency.
    assert (
        cliente.post(
            "/api/v1/leads/block/block",
            json={"confirmar": True},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 201
    )
    assert (
        cliente.post(
            "/api/leads/block/block", headers={"Origin": "http://testserver"}
        ).status_code
        == 200
    )
    registros = sessao.exec(select(Blocklist)).all()
    assert len(registros) == 3
    assert all(
        r.telefone_e164 == registro["telefone_e164"]
        and r.dominio == registro["dominio"]
        and r.motivo == registro["motivo"]
        for r in registros
    )


@pytest.mark.parametrize(
    "telefone,site",
    [
        (None, None),
        ("invalido", "invalido"),
        (None, "https://doctoralia.com.br/perfil"),
    ],
)
def test_block_identificadores_opcionais(
    cliente: TestClient, sessao: Session, telefone: str | None, site: str | None
) -> None:
    sessao.add(
        Place(
            place_id="opcional-block",
            display_name="Opcional",
            national_phone_number=telefone,
            website_uri=site,
        )
    )
    sessao.commit()
    dados = cliente.get("/api/v1/leads/opcional-block/block").json()
    assert dados["bloqueado"] is False
    assert dados["registro"] is None
    assert dados["identificadores"]["telefone_e164"] is None
    assert dados["identificadores"]["dominio_aplicavel"] is False
    assert (
        cliente.post(
            "/api/v1/leads/opcional-block/block",
            json={"confirmar": True},
            headers={"Origin": "http://testserver"},
        ).json()["bloqueado"]
        is True
    )


@pytest.mark.parametrize("formato", ["csv", "json"])
def test_block_exportacao_identificadores_lista_e_coleta(
    cliente: TestClient, sessao: Session, tmp_path: Path, formato: str
) -> None:
    places = [
        Place(
            place_id="origem",
            display_name="Origem",
            cidade="Campinas",
            website_uri="https://www.empresa.com.br/a",
            national_phone_number="(11) 99999-8888",
        ),
        Place(
            place_id="dominio",
            display_name="Mesmo dominio",
            website_uri="https://sub.empresa.com.br/b",
            cidade="Outra cidade",
        ),
        Place(
            place_id="telefone",
            display_name="Mesmo telefone",
            cidade="Santos",
            national_phone_number="+55 11 99999-8888",
        ),
        Place(
            place_id="livre", display_name="Livre", website_uri="https://outra.com.br"
        ),
        Place(
            place_id="plataforma-a",
            display_name="Perfil A",
            website_uri="https://doctoralia.com.br/a",
        ),
        Place(
            place_id="plataforma-b",
            display_name="Perfil B",
            website_uri="https://doctoralia.com.br/b",
        ),
    ]
    sessao.add_all(places)
    sessao.commit()
    dashboard = cliente.get("/api/v1/dashboard").json()
    dedupe = deduplicar(places)
    for id in ("origem", "plataforma-a"):
        assert (
            cliente.post(
                f"/api/v1/leads/{id}/block",
                json={"confirmar": True},
                headers={"Origin": "http://testserver"},
            ).status_code
            == 201
        )
    lista = cliente.get("/api/v1/leads?ordenacao=nome_asc&limite=100").json()
    assert lista["total"] == 6
    assert {p["place_id"] for p in lista["items"] if p["bloqueado"]} == {
        "origem",
        "dominio",
        "telefone",
        "plataforma-a",
    }
    assert cliente.get("/api/v1/dashboard").json() == dashboard
    assert deduplicar(places) == dedupe
    assert (
        cliente.get("/api/v1/leads/dominio/block").json()["registro"]["place_id"]
        == "origem"
    )
    caminho = tmp_path / f"export.{formato}"
    assert exportar_leads_qualificados(sessao, caminho, formato=formato) == 2
    conteudo = caminho.read_text(encoding="utf-8-sig")
    assert "Livre" in conteudo and "Perfil B" in conteudo
    for nome in ("Origem", "Mesmo dominio", "Mesmo telefone", "Perfil A"):
        assert nome not in conteudo
    assert all(
        c.place_id in {"livre", "plataforma-b"}
        for c in sessao.exec(select(AiCache)).all()
    )
    # Opt-out currently does not prevent collection/upsert or change membership.
    upsert_place(sessao, Place(place_id="origem", display_name="Origem atualizada"))
    sessao.commit()
    assert sessao.get(Place, "origem") is not None
    assert cliente.get("/api/v1/leads/origem/block").json()["bloqueado"] is True


def test_block_get_sem_escrita(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessao.add(Place(place_id="leitura-block", display_name="Leitura"))
    sessao.commit()
    comandos: list[str] = []

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("GET nao pode escrever")

    monkeypatch.setattr(sessao, "commit", falhar)
    monkeypatch.setattr("mapscout.web.api.adicionar_blocklist", falhar)
    monkeypatch.setattr("mapscout.ai.client._gerar_copy_deterministica", falhar)
    connection = sessao.connection()

    def capturar(
        conn: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        comandos.append(statement.strip().split()[0].upper())

    event.listen(connection, "before_cursor_execute", capturar)
    try:
        for path in (
            "/api/v1/leads/leitura-block/block",
            "/api/v1/leads/leitura-block",
            "/api/v1/leads",
        ):
            assert cliente.get(path).status_code == 200
        assert set(comandos) == {"SELECT"}
        assert sessao.exec(select(Blocklist)).all() == []
        assert sessao.exec(select(AiCache)).all() == []
    finally:
        event.remove(connection, "before_cursor_execute", capturar)


@pytest.mark.parametrize("status", list(StatusLead))
def test_patch_status_persiste_somente_status(
    cliente: TestClient, sessao: Session, status: StatusLead
) -> None:
    place = Place(place_id="mutacao", display_name="Alterar status", score=0)
    sessao.add(place)
    sessao.commit()
    sessao.refresh(place)
    snapshot = place.model_dump()
    response = cliente.patch(
        "/api/v1/leads/mutacao/status",
        json={"status_lead": status.value},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 200
    assert response.json()["status_lead"] == status.value
    assert response.json()["score"] == 0
    assert response.json() == cliente.get("/api/v1/leads/mutacao").json()
    with Session(sessao.get_bind()) as verificador:
        atualizado = verificador.get(Place, "mutacao")
        assert atualizado is not None
        assert atualizado.model_dump() == {**snapshot, "status_lead": status.value}
        assert verificador.exec(select(AiCache)).all() == []


@pytest.mark.parametrize(
    "dados",
    [
        {"status_lead": "inexistente"},
        {"status_lead": None},
        {},
        {"status_lead": "contatado", "score": 999},
    ],
)
def test_patch_status_invalido_sem_escrita(
    cliente: TestClient, sessao: Session, dados: dict[str, object]
) -> None:
    sessao.add(Place(place_id="valido", display_name="Validacao"))
    sessao.commit()
    response = cliente.patch(
        "/api/v1/leads/valido/status",
        json=dados,
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 422
    assert cliente.get("/api/v1/leads/valido").json()["status_lead"] == "novo"


@pytest.mark.parametrize("origin", ["", "null", "https://externo.example", "http://["])
def test_patch_status_origem_rejeitada(cliente: TestClient, origin: str) -> None:
    response = cliente.patch(
        "/api/v1/leads/qualquer/status",
        json={"status_lead": "contatado"},
        headers={"Origin": origin},
    )
    assert response.status_code == 403


def test_patch_status_autenticacao_e_404(cliente: TestClient) -> None:
    headers = {"Origin": "http://testserver"}
    response = cliente.patch(
        "/api/v1/leads/inexistente/status",
        json={"status_lead": "novo"},
        headers=headers,
    )
    assert response.status_code == 404
    cliente.cookies.clear()
    assert (
        cliente.patch(
            "/api/v1/leads/inexistente/status",
            json={"status_lead": "novo"},
            headers=headers,
        ).status_code
        == 401
    )


def test_patch_status_paridade_legado_filtros_dashboard(
    cliente: TestClient, sessao: Session
) -> None:
    for id_ in ("react", "legado"):
        sessao.add(Place(place_id=id_, display_name=id_, score=None))
    sessao.commit()
    response = cliente.patch(
        "/api/v1/leads/react/status",
        json={"status_lead": "contatado"},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 200
    assert response.json()["score_registrado"] is None
    assert cliente.get("/api/v1/leads?status_lead=novo").json()["total"] == 1
    assert cliente.get("/api/v1/dashboard").json()["em_prospeccao"] == 1
    antigo = cliente.post(
        "/api/leads/legado/status",
        data={"status": "contatado"},
        headers={"HX-Target": "lead-row-legado", "Origin": "http://testserver"},
    )
    assert antigo.status_code == 200
    assert (
        cliente.get("/api/v1/leads/legado").json()["status_lead"]
        == response.json()["status_lead"]
    )
    assert cliente.get("/api/v1/leads?status_lead=novo").json()["items"] == []
    assert cliente.get("/api/v1/dashboard").json()["em_prospeccao"] == 2


def test_notas_criacao_autoria_timestamp_persistencia(
    cliente: TestClient, sessao: Session
) -> None:
    sessao.add(Place(place_id="notas", display_name="Notas"))
    sessao.commit()
    assert cliente.get("/api/v1/leads/notas/notas").json() == {"items": []}
    place = sessao.get(Place, "notas")
    assert place is not None
    snapshot = place.model_dump()
    antes = agora_utc()
    response = cliente.post(
        "/api/v1/leads/notas/notas",
        json={"texto": "  Primeira nota\nSegunda linha  "},
        headers={"Origin": "http://testserver"},
    )
    depois = agora_utc()
    assert response.status_code == 201
    nota = response.json()
    assert nota["autor"] == "admin"
    assert nota["texto"] == "Primeira nota\nSegunda linha"
    assert nota["place_id"] == "notas"
    assert isinstance(nota["id"], int)
    assert antes <= datetime.fromisoformat(nota["criado_em"]) <= depois
    assert cliente.get("/api/v1/leads/notas/notas").json() == {"items": [nota]}
    with Session(sessao.get_bind()) as verificador:
        salva = verificador.get(LeadNote, nota["id"])
        assert salva is not None
        assert salva.autor == "admin"
        assert salva.texto == nota["texto"]
        depois_place = verificador.get(Place, "notas")
        assert depois_place is not None
        assert depois_place.model_dump() == snapshot
        assert verificador.exec(select(AiCache)).all() == []


@pytest.mark.parametrize(
    "dados",
    [
        {},
        {"texto": ""},
        {"texto": " \t\n "},
        {"texto": None},
        {"texto": 123},
        {"texto": []},
        {"texto": "a" * 5001},
        {"texto": "a\x00b"},
        {"texto": "a\x1bb"},
        {"texto": "ok", "autor": "outro"},
        {"texto": "ok", "criado_em": "2000-01-01"},
        {"texto": "ok", "id": 99},
    ],
)
def test_notas_invalidas_sem_escrita(
    cliente: TestClient, sessao: Session, dados: dict[str, object]
) -> None:
    sessao.add(Place(place_id="notas", display_name="Notas"))
    sessao.commit()
    assert (
        cliente.post(
            "/api/v1/leads/notas/notas",
            json=dados,
            headers={"Origin": "http://testserver"},
        ).status_code
        == 422
    )
    assert sessao.exec(select(LeadNote)).all() == []


def test_notas_limite_exato(cliente: TestClient, sessao: Session) -> None:
    sessao.add(Place(place_id="limite", display_name="Limite"))
    sessao.commit()
    response = cliente.post(
        "/api/v1/leads/limite/notas",
        json={"texto": "a" * 5000},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 201
    assert len(response.json()["texto"]) == 5000


def test_notas_html_texto_e_paridade_legado(
    cliente: TestClient, sessao: Session
) -> None:
    sessao.add(Place(place_id="seguro", display_name="Seguro"))
    sessao.commit()
    texto = '<script>alert(1)</script><img src=x onerror="alert(2)">'
    response = cliente.post(
        "/api/v1/leads/seguro/notas",
        json={"texto": texto},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 201
    assert response.json()["texto"] == texto
    antigo = cliente.post(
        "/api/leads/seguro/notas",
        data={"texto": "Nota do legado"},
        headers={"Origin": "http://testserver"},
    )
    assert antigo.status_code == 200
    assert "&lt;script&gt;" in antigo.text
    html = HTMLParser(antigo.text)
    assert html.css("script, img") == []
    notas = cliente.get("/api/v1/leads/seguro/notas").json()["items"]
    assert [n["texto"] for n in notas] == ["Nota do legado", texto]
    assert all(n["autor"] == "admin" for n in notas)


@pytest.mark.parametrize("method", ["get", "post"])
def test_notas_inexistente_e_401(cliente: TestClient, method: str) -> None:
    headers = {"Origin": "http://testserver"}
    dados = {"texto": "Teste"} if method == "post" else None
    response = cliente.request(
        method, "/api/v1/leads/ausente/notas", headers=headers, json=dados
    )
    assert response.status_code == 404
    cliente.cookies.clear()
    response = cliente.request(
        method, "/api/v1/leads/ausente/notas", headers=headers, json=dados
    )
    assert response.status_code == 401


@pytest.mark.parametrize("origin", ["", "null", "https://externo.example", "http://["])
def test_notas_origem_403(cliente: TestClient, origin: str) -> None:
    assert (
        cliente.post(
            "/api/v1/leads/ausente/notas",
            json={"texto": "Teste"},
            headers={"Origin": origin},
        ).status_code
        == 403
    )


def test_notas_get_sem_efeitos_e_ordem_estavel(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessao.add(Place(place_id="leitura-notas", display_name="Leitura"))
    sessao.commit()
    instante = agora_utc()
    for texto in ("Antiga", "Mais recente"):
        sessao.add(
            LeadNote(
                place_id="leitura-notas", texto=texto, autor="admin", criado_em=instante
            )
        )
    sessao.commit()
    comandos: list[str] = []

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("GET de notas nao pode persistir ou gerar abordagem")

    monkeypatch.setattr(sessao, "commit", falhar)
    monkeypatch.setattr("mapscout.web.api.adicionar_nota_lead", falhar)
    monkeypatch.setattr("mapscout.ai.client._gerar_copy_deterministica", falhar)
    connection = sessao.connection()

    def capturar(
        conn: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        comandos.append(statement.strip().split()[0].upper())

    event.listen(connection, "before_cursor_execute", capturar)
    try:
        for _ in range(2):
            response = cliente.get("/api/v1/leads/leitura-notas/notas")
            assert response.status_code == 200
            assert [n["texto"] for n in response.json()["items"]] == [
                "Mais recente",
                "Antiga",
            ]
        assert set(comandos) == {"SELECT"}
        assert len(sessao.exec(select(LeadNote)).all()) == 2
        assert sessao.exec(select(AiCache)).all() == []
    finally:
        event.remove(connection, "before_cursor_execute", capturar)
