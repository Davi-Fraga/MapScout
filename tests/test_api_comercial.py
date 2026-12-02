"""Contratos comerciais existentes, sem rede ou banco pessoal."""

import csv
import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, create_engine, select

from mapscout.ai.cache import (
    ConsultaCache,
    calcular_hash_place,
    consultar_abordagem_cache,
)
from mapscout.ai.client import gerar_rascunho_abordagem
from mapscout.ai.schemas import AbordagemLead
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import AiCache, Place
from mapscout.db.repo import adicionar_blocklist
from mapscout.db.session import criar_tabelas
from mapscout.export import (
    ConsentimentoError,
    construir_registros_exportacao,
    exportar_leads_qualificados,
    serializar_exportacao,
)
from mapscout.web.app import app, obter_sessao

ORIGIN = {"Origin": "http://testserver"}


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app, follow_redirects=False) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


def test_abordagem_get_post_cache_e_telefone(
    cliente: TestClient, sessao: Session
) -> None:
    place = Place(
        place_id="a",
        display_name="Empresa",
        presence_level=0,
        national_phone_number="(11) 99999-8888",
    )
    sessao.add(place)
    sessao.commit()
    path = "/api/v1/leads/a/abordagem"
    assert cliente.get(path).json() == {
        "estado": "ausente",
        "abordagem": None,
        "whatsapp_url": None,
    }
    criado = cliente.post(path, json={"confirmar": True}, headers=ORIGIN)
    assert criado.status_code == 200
    assert criado.json()["estado"] == "gerada"
    assert criado.json()["whatsapp_url"].startswith("https://wa.me/5511999998888?text=")
    novamente = cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()
    assert novamente["estado"] == "cache_valido"
    assert novamente["abordagem"] == criado.json()["abordagem"]
    assert len(sessao.exec(select(AiCache)).all()) == 1
    assert cliente.get(path).json() == novamente
    place.national_phone_number = "invalido"
    sessao.add(place)
    sessao.commit()
    assert cliente.get(path).json()["whatsapp_url"] is None
    assert len(sessao.exec(select(AiCache)).all()) == 1


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("emails", "contato@empresa.com.br"),
        ("instagram_url", "https://instagram.com/empresa"),
        ("facebook_url", "https://facebook.com/empresa"),
        ("presence_evidence", "Nova evidencia"),
        ("display_name", "Outro nome"),
        ("cidade", "Santos"),
        ("website_uri", "https://empresa.com.br"),
        ("presence_level", 5),
        ("rating", 4.8),
        ("user_rating_count", 90),
    ],
)
def test_dados_relevantes_invalidam_cache(
    cliente: TestClient, sessao: Session, campo: str, valor: object
) -> None:
    place = Place(place_id="muda", display_name="Empresa", presence_level=0)
    sessao.add(place)
    sessao.commit()
    gerar_rascunho_abordagem(place, sessao=sessao)
    hash_antigo = calcular_hash_place(place)
    setattr(place, campo, valor)
    sessao.add(place)
    sessao.commit()
    assert calcular_hash_place(place) != hash_antigo
    path = "/api/v1/leads/muda/abordagem"
    dados = cliente.get(path).json()
    assert dados["estado"] == "cache_invalido" and dados["abordagem"] is None
    assert len(sessao.exec(select(AiCache)).all()) == 1
    assert (
        cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()["estado"]
        == "gerada"
    )
    assert len(sessao.exec(select(AiCache)).all()) == 2
    assert cliente.get(path).json()["estado"] == "cache_valido"


@pytest.mark.parametrize("tipo", ["antigo", "json", "ancoragem"])
def test_cache_invalido_nao_reutilizado(
    cliente: TestClient, sessao: Session, tipo: str
) -> None:
    place = Place(place_id="cache", display_name="Empresa", presence_level=0)
    sessao.add(place)
    sessao.commit()
    falso = AbordagemLead(
        gancho_comercial="Falso",
        justificativa="Vi no site da empresa",
        mensagem_whatsapp="Texto invalido",
    )
    sessao.add(
        AiCache(
            place_id=place.place_id,
            hash_entrada="hash-v1" if tipo == "antigo" else calcular_hash_place(place),
            resposta_json="{invalido" if tipo == "json" else falso.model_dump_json(),
        )
    )
    sessao.commit()
    path = "/api/v1/leads/cache/abordagem"
    assert cliente.get(path).json()["estado"] == "cache_invalido"
    dados = cliente.post(path, json={"confirmar": True}, headers=ORIGIN).json()
    assert (
        dados["estado"] == "gerada"
        and dados["abordagem"]["gancho_comercial"] != "Falso"
    )
    assert cliente.get(path).json()["estado"] == "cache_valido"
    assert len(sessao.exec(select(AiCache)).all()) == 2


def test_cache_hit_revalida_ancoragem(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    place = Place(place_id="ancora", display_name="Empresa", presence_level=0)
    gerar_rascunho_abordagem(place, sessao=sessao)
    chamadas: list[str] = []

    def rejeitar(abordagem: AbordagemLead, place: Place) -> bool:
        chamadas.append(place.place_id)
        return False

    monkeypatch.setattr("mapscout.ai.cache.validar_ancoragem", rejeitar)
    assert consultar_abordagem_cache(sessao, place).estado == "cache_invalido"
    assert chamadas == ["ancora"]


@pytest.mark.parametrize("falha", ["geracao", "ancoragem"])
def test_falhas_tipadas_sem_escrita(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch, falha: str
) -> None:
    sessao.add(Place(place_id="erro", display_name="Empresa", presence_level=0))
    sessao.commit()
    if falha == "ancoragem":
        monkeypatch.setattr("mapscout.ai.client.validar_ancoragem", lambda *args: False)
    else:

        def falhar(*args: object, **kwargs: object) -> None:
            raise RuntimeError("C:/segredo/caminho-interno")

        monkeypatch.setattr("mapscout.ai.client._gerar_copy_deterministica", falhar)
    response = cliente.post(
        "/api/v1/leads/erro/abordagem", json={"confirmar": True}, headers=ORIGIN
    )
    assert response.status_code == (409 if falha == "ancoragem" else 503)
    assert response.json()["codigo"] == f"falha_{falha}"
    assert "segredo" not in response.text
    assert sessao.exec(select(AiCache)).all() == []
    exported = cliente.post(
        "/api/v1/exportacoes",
        json={
            "filtros": {},
            "formato": "json",
            "gerar_abordagens": True,
            "max_geracoes": 1,
        },
        headers=ORIGIN,
    )
    assert exported.status_code == response.status_code
    assert exported.json()["codigo"] == response.json()["codigo"]
    assert "content-disposition" not in exported.headers


def test_gets_sem_geracao_ou_escrita(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessao.add(Place(place_id="leitura", display_name="Leitura", score=0))
    sessao.commit()

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("GET nao pode gerar/escrever")

    monkeypatch.setattr(sessao, "commit", falhar)
    monkeypatch.setattr("mapscout.ai.cache.salvar_abordagem_cache", falhar)
    monkeypatch.setattr("mapscout.web.api.obter_ou_gerar_abordagem", falhar)
    monkeypatch.setattr("mapscout.export.gerar_rascunho_abordagem", falhar)
    comandos: list[str] = []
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
            "/api/v1/leads/leitura",
            "/api/v1/leads/leitura/abordagem",
            "/api/v1/leads",
            "/api/v1/exportacoes/previa",
        ):
            assert cliente.get(path).status_code == 200
        assert set(comandos) == {"SELECT"}
        assert sessao.exec(select(AiCache)).all() == []
    finally:
        event.remove(connection, "before_cursor_execute", capturar)


@pytest.mark.parametrize("formato", ["csv", "json"])
def test_previa_filtros_todas_paginas_consentimento_download(
    cliente: TestClient, sessao: Session, formato: str
) -> None:
    for i in range(4):
        sessao.add(
            Place(
                place_id=f"a{i}",
                display_name=f"Alfa {i}",
                cidade="Campinas",
                presence_level=8,
                score=60,
                website_uri="https://empresa.com.br",
            )
        )
    sessao.add(Place(place_id="outra", display_name="Beta", cidade="Santos", score=100))
    sessao.commit()
    adicionar_blocklist(sessao, place_id="a3", motivo="Teste")
    sessao.commit()
    place = sessao.get(Place, "a0")
    assert place is not None
    gerar_rascunho_abordagem(place, sessao=sessao)
    filtros = {
        "busca": "Alfa",
        "cidade": "Campinas",
        "nivel": 8,
        "status_lead": "novo",
        "min_score": 50,
        "pagina": 2,
        "limite": 1,
        "ordenacao": "nome_asc",
    }
    response = cliente.get("/api/v1/exportacoes/previa", params=filtros)
    assert response.status_code == 200
    previa = response.json()
    assert {
        k: previa[k]
        for k in ("elegiveis", "bloqueados", "com_abordagem", "sem_abordagem")
    } == {"elegiveis": 3, "bloqueados": 1, "com_abordagem": 1, "sem_abordagem": 2}
    assert previa["filtros"] == filtros
    assert len(cliente.get("/api/v1/leads", params=filtros).json()["items"]) == 1
    pedido = {"filtros": previa["filtros"], "formato": formato}
    for consentimento, maximo in ((False, 99), (True, 1)):
        negado = cliente.post(
            "/api/v1/exportacoes",
            json={**pedido, "gerar_abordagens": consentimento, "max_geracoes": maximo},
            headers=ORIGIN,
        )
        assert negado.status_code == 409
        assert negado.json()["codigo"] == "consentimento_necessario"
        assert len(sessao.exec(select(AiCache)).all()) == 1
    arquivo = cliente.post(
        "/api/v1/exportacoes",
        json={**pedido, "gerar_abordagens": True, "max_geracoes": 2},
        headers=ORIGIN,
    )
    assert arquivo.status_code == 200
    assert (
        arquivo.headers["content-disposition"]
        == f'attachment; filename="leads_mapscout.{formato}"'
    )
    assert arquivo.headers["content-type"].startswith(
        "text/csv" if formato == "csv" else "application/json"
    )
    assert arquivo.headers["x-export-count"] == "3"
    assert "no-store" in arquivo.headers["cache-control"]
    conteudo = arquivo.content.decode("utf-8-sig")
    registros = (
        list(csv.DictReader(StringIO(conteudo), delimiter=";"))
        if formato == "csv"
        else json.loads(conteudo)
    )
    assert {r["Nome"] for r in registros} == {"Alfa 0", "Alfa 1", "Alfa 2"}
    assert len(sessao.exec(select(AiCache)).all()) == 3
    assert (
        cliente.post("/api/v1/exportacoes", json=pedido, headers=ORIGIN).status_code
        == 200
    )


def test_zero_vazio_e_isolamento(
    cliente: TestClient, sessao: Session, tmp_path: Path
) -> None:
    for id, score in (("zero", 0), ("outro", 80)):
        sessao.add(Place(place_id=id, display_name=id, score=score, presence_level=0))
    sessao.commit()

    def baixar(busca: str) -> bytes:
        response = cliente.post(
            "/api/v1/exportacoes",
            json={
                "filtros": {"busca": busca},
                "formato": "json",
                "gerar_abordagens": True,
                "max_geracoes": 1,
            },
            headers=ORIGIN,
        )
        assert response.status_code == 200
        return bytes(response.content)

    primeiro = baixar("zero")
    segundo = baixar("outro")
    assert json.loads(primeiro)[0]["Score"] == 0
    assert json.loads(segundo)[0]["Nome"] == "outro"
    assert primeiro == baixar("zero")
    vazio = baixar("inexistente")
    assert json.loads(vazio) == []
    assert (
        cliente.get("/api/v1/exportacoes/previa?busca=zero&min_score=1").json()[
            "elegiveis"
        ]
        == 0
    )
    for formato in ("csv", "json"):
        response = cliente.post(
            "/api/v1/exportacoes",
            json={"filtros": {"busca": "ausente"}, "formato": formato},
            headers=ORIGIN,
        )
        assert response.status_code == 200
        if formato == "csv":
            assert "Nome;Cidade;Telefone" in response.content.decode("utf-8-sig")
        caminho = tmp_path / f"legado.{formato}"
        exportar_leads_qualificados(sessao, caminho, formato=formato)
        if formato == "json":
            assert (
                next(
                    r
                    for r in json.loads(caminho.read_text(encoding="utf-8"))
                    if r["Nome"] == "zero"
                )["Score"]
                == 0
            )


def test_blocklist_antes_de_cache_geracao(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    places = [
        Place(
            place_id="origem",
            display_name="Origem",
            website_uri="https://empresa.com.br",
            national_phone_number="(11) 99999-8888",
        ),
        Place(
            place_id="dominio",
            display_name="Dominio",
            website_uri="https://sub.empresa.com.br",
        ),
        Place(
            place_id="telefone",
            display_name="Telefone",
            national_phone_number="+55 11 99999-8888",
        ),
        Place(
            place_id="social-a",
            display_name="Social A",
            website_uri="https://doctoralia.com.br/a",
        ),
        Place(
            place_id="social-b",
            display_name="Social B",
            website_uri="https://doctoralia.com.br/b",
        ),
    ]
    sessao.add_all(places)
    sessao.commit()
    for id in ("origem", "social-a"):
        assert (
            cliente.post(
                f"/api/v1/leads/{id}/block", json={"confirmar": True}, headers=ORIGIN
            ).status_code
            == 201
        )
    chamadas: list[str] = []
    original = consultar_abordagem_cache

    def consultar(sessao: Session, place: Place) -> ConsultaCache:
        chamadas.append(place.place_id)
        assert place.place_id == "social-b"
        return original(sessao, place)

    monkeypatch.setattr("mapscout.web.exportacao.consultar_abordagem_cache", consultar)
    previa = cliente.get("/api/v1/exportacoes/previa").json()
    assert previa["bloqueados"] == 4 and previa["elegiveis"] == 1
    response = cliente.post(
        "/api/v1/exportacoes",
        json={
            "filtros": {},
            "formato": "json",
            "gerar_abordagens": True,
            "max_geracoes": 1,
        },
        headers=ORIGIN,
    )
    assert response.status_code == 200
    assert [r["Nome"] for r in response.json()] == ["Social B"]
    assert {c.place_id for c in sessao.exec(select(AiCache)).all()} == {"social-b"}
    assert chamadas == ["social-b", "social-b"]


@pytest.mark.parametrize(
    "path,method,body",
    [
        ("/api/v1/leads/ausente/abordagem", "GET", None),
        ("/api/v1/leads/ausente/abordagem", "POST", {"confirmar": True}),
        ("/api/v1/exportacoes/previa", "GET", None),
        ("/api/v1/exportacoes", "POST", {"filtros": {}, "formato": "csv"}),
    ],
)
def test_autenticacao_origem_inexistente(
    cliente: TestClient, path: str, method: str, body: dict[str, object] | None
) -> None:
    if method == "POST":
        for origin in (None, "https://externo.example", "null"):
            assert (
                cliente.request(
                    method,
                    path,
                    json=body,
                    headers={"Origin": origin} if origin else {},
                ).status_code
                == 403
            )
    if "ausente" in path:
        assert (
            cliente.request(method, path, json=body, headers=ORIGIN).status_code == 404
        )
    cliente.cookies.clear()
    assert cliente.request(method, path, json=body, headers=ORIGIN).status_code == 401


@pytest.mark.parametrize(
    "dados",
    [
        {"filtros": {}, "formato": "exe"},
        {"filtros": {"nivel": 10}, "formato": "csv"},
        {"filtros": {"min_score": -1}, "formato": "csv"},
        {"filtros": {"desconhecido": 1}, "formato": "csv"},
        {"filtros": {}, "formato": "csv", "gerar_abordagens": "true"},
        {"filtros": {}, "formato": "csv", "gerar_abordagens": 1},
        {"filtros": {}, "formato": "csv", "caminho": "C:/segredo"},
    ],
)
def test_exportacao_validacao(cliente: TestClient, dados: dict[str, object]) -> None:
    assert (
        cliente.post("/api/v1/exportacoes", json=dados, headers=ORIGIN).status_code
        == 422
    )
    assert cliente.get("/api/v1/exportacoes/previa?desconhecido=1").status_code == 422


@pytest.mark.parametrize(
    "dados", [{}, {"confirmar": 1}, {"confirmar": True, "evidencia": "Inventada"}]
)
def test_abordagem_request_validado(
    cliente: TestClient, dados: dict[str, object]
) -> None:
    assert (
        cliente.post(
            "/api/v1/leads/ausente/abordagem", json=dados, headers=ORIGIN
        ).status_code
        == 422
    )


def test_csv_formula_e_html_como_texto(cliente: TestClient, sessao: Session) -> None:
    sessao.add(
        Place(
            place_id="formula",
            display_name='=HYPERLINK("https://externo")',
            presence_level=0,
            presence_evidence="<img onerror=alert(1)>",
        )
    )
    sessao.commit()
    response = cliente.post(
        "/api/v1/exportacoes",
        json={
            "filtros": {},
            "formato": "csv",
            "gerar_abordagens": True,
            "max_geracoes": 1,
        },
        headers=ORIGIN,
    )
    assert response.status_code == 200
    registros = list(
        csv.DictReader(StringIO(response.content.decode("utf-8-sig")), delimiter=";")
    )
    assert registros[0]["Nome"].startswith("'=HYPERLINK")
    assert registros[0]["Diagnostico"] == "<img onerror=alert(1)>"


def test_downloads_concorrentes_isolados(
    cliente: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    places = [
        Place(place_id=id, display_name=id, presence_level=0) for id in ("Um", "Dois")
    ]
    engine = create_engine(
        f"sqlite:///{tmp_path / 'concorrente.db'}",
        connect_args={"check_same_thread": False},
    )
    criar_tabelas(engine)
    with Session(engine) as sessao:
        sessao.add_all(places)
        sessao.commit()
        for place in places:
            gerar_rascunho_abordagem(place, sessao=sessao)

    def sessao_independente() -> Iterator[Session]:
        with Session(engine) as nova:
            yield nova

    app.dependency_overrides[obter_sessao] = sessao_independente
    barreira = Barrier(2)

    def serializar(
        registros: list[dict[str, object]], *, formato: str = "csv"
    ) -> bytes:
        barreira.wait(timeout=10)
        return serializar_exportacao(registros, formato=formato)

    monkeypatch.setattr("mapscout.web.api.serializar_exportacao", serializar)

    def baixar(nome: str) -> bytes:
        response = cliente.post(
            "/api/v1/exportacoes",
            json={"filtros": {"busca": nome}, "formato": "json"},
            headers=ORIGIN,
        )
        assert response.status_code == 200
        return bytes(response.content)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            respostas = list(executor.map(baixar, ("Um", "Dois")))
    finally:
        engine.dispose()
    assert [[r["Nome"] for r in json.loads(conteudo)] for conteudo in respostas] == [
        ["Um"],
        ["Dois"],
    ]


@pytest.mark.parametrize(
    "filtros,nomes",
    [
        ({"busca": "Norte"}, {"Alfa"}),
        ({"cidade": "Santos"}, {"Gama"}),
        ({"nivel": 8}, {"Beta"}),
        ({"nivel": 0}, {"Alfa"}),
        ({"status_lead": "contatado"}, {"Beta"}),
        ({"min_score": 1}, {"Beta", "Gama"}),
    ],
)
def test_filtros_individuais_paridade_lista(
    cliente: TestClient, sessao: Session, filtros: dict[str, object], nomes: set[str]
) -> None:
    sessao.add_all(
        [
            Place(
                place_id="alfa",
                display_name="Alfa",
                cidade="Campinas",
                formatted_address="Rua Norte",
                score=0,
            ),
            Place(
                place_id="beta",
                display_name="Beta",
                cidade="Campinas",
                presence_level=8,
                score=60,
                website_uri="https://empresa.com.br",
                status_lead="contatado",
            ),
            Place(
                place_id="gama",
                display_name="Gama",
                cidade="Santos",
                presence_level=9,
                score=10,
                website_uri="https://outra.com.br",
            ),
        ]
    )
    sessao.commit()
    lista = cliente.get("/api/v1/leads", params=filtros).json()
    assert {p["display_name"] for p in lista["items"]} == nomes
    previa = cliente.get("/api/v1/exportacoes/previa", params=filtros).json()
    assert previa["elegiveis"] == len(nomes)
    response = cliente.post(
        "/api/v1/exportacoes",
        json={
            "filtros": previa["filtros"],
            "formato": "json",
            "gerar_abordagens": True,
            "max_geracoes": len(nomes),
        },
        headers=ORIGIN,
    )
    assert response.status_code == 200
    assert {r["Nome"] for r in response.json()} == nomes


def test_limite_geracao_reverificado_pelo_exportador(sessao: Session) -> None:
    places = [
        Place(place_id=id, display_name=id, presence_level=0) for id in ("a", "b")
    ]
    with pytest.raises(ConsentimentoError):
        construir_registros_exportacao(
            sessao, places, gerar_abordagens=True, max_geracoes=1
        )
    assert len(sessao.exec(select(AiCache)).all()) == 1


def test_hash_e_cache_estaveis_apos_expiracao_orm(sessao: Session) -> None:
    place = Place(
        place_id="expirado",
        display_name="Expirado",
        emails="contato@empresa.com.br",
        presence_level=0,
    )
    sessao.add(place)
    sessao.commit()
    hash_original = calcular_hash_place(place)
    gerar_rascunho_abordagem(place, sessao=sessao)
    assert calcular_hash_place(place) == hash_original
    gerar_rascunho_abordagem(place, sessao=sessao)
    assert len(sessao.exec(select(AiCache)).all()) == 1


def test_fallback_sem_evidencia_nao_afirma_site_ausente(sessao: Session) -> None:
    place = Place(
        place_id="nao-analisado",
        display_name="Empresa",
        website_uri="https://empresa.com.br",
        presence_level=None,
    )
    abordagem = gerar_rascunho_abordagem(place, sessao=sessao)
    assert "O campo de site do cadastro local contém a URL:" in abordagem.justificativa
    assert "sem site cadastrado" not in abordagem.justificativa
    assert "não comprova ausência de site próprio" in abordagem.justificativa


def test_download_legado_sem_arquivo_compartilhado(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessao.add(Place(place_id="legado", display_name="Legado", presence_level=0))
    sessao.commit()
    place = sessao.get(Place, "legado")
    assert place is not None
    gerar_rascunho_abordagem(place, sessao=sessao)

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("Download web nao deve escrever arquivo no filesystem")

    monkeypatch.setattr(Path, "write_bytes", falhar)
    response = cliente.get("/exportar")
    assert response.status_code == 200
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="leads_mapscout.csv"'
    )
    assert "Legado" in response.content.decode("utf-8-sig")


def test_gets_legados_nao_geram_cache(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sessao.add(
        Place(place_id="somente-leitura", display_name="Leitura", presence_level=0)
    )
    sessao.commit()

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("GET legado nao deve gerar nem escrever")

    monkeypatch.setattr(sessao, "commit", falhar)
    monkeypatch.setattr("mapscout.ai.client._gerar_copy_deterministica", falhar)
    assert cliente.get("/exportar").status_code == 409
    modal = cliente.get("/partials/lead/somente-leitura")
    assert modal.status_code == 200
    assert "Abrir no painel React" in modal.text
    assert sessao.exec(select(AiCache)).all() == []


def test_filtros_normalizados_e_cache_completo_sem_gerar(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    place = Place(
        place_id="pronto", display_name="Pronto", cidade="Campinas", presence_level=0
    )
    sessao.add(place)
    sessao.commit()
    gerar_rascunho_abordagem(place, sessao=sessao)

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("Nao deve gerar nem fazer commit com cache completo")

    monkeypatch.setattr(sessao, "commit", falhar)
    monkeypatch.setattr("mapscout.export.gerar_rascunho_abordagem", falhar)
    previa = cliente.get(
        "/api/v1/exportacoes/previa?cidade=%20Campinas%20&busca=%20Pronto%20"
    ).json()
    assert previa["filtros"]["cidade"] == "Campinas"
    assert previa["filtros"]["busca"] == "Pronto"
    assert previa["com_abordagem"] == 1 and previa["sem_abordagem"] == 0
    assert (
        cliente.post(
            "/api/v1/exportacoes",
            json={"filtros": previa["filtros"], "formato": "json"},
            headers=ORIGIN,
        ).status_code
        == 200
    )
