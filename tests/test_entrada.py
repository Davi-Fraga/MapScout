"""Entrada reversivel, bookmarks e seguranca sem alterar o banco pessoal."""

from collections.abc import Iterator
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session

import mapscout.web.app as web
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.config import interface_principal
from mapscout.db.models import Place
from mapscout.db.repo import upsert_place


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    """Isola dependencias e sessao autenticada para ambos os modos."""
    upsert_place(sessao, Place(place_id="entrada", display_name="Empresa entrada"))
    sessao.commit()
    web.app.dependency_overrides[web.obter_sessao] = lambda: sessao
    try:
        with TestClient(
            web.app, follow_redirects=False, headers={"Origin": "http://testserver"}
        ) as cli:
            cli.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
            yield cli
    finally:
        web.app.dependency_overrides.clear()


@pytest.mark.parametrize("valor", [None, "legado", "react"])
def test_configuracao(monkeypatch: pytest.MonkeyPatch, valor: str | None) -> None:
    """Default legado e valores explicitos nao alteram configuracoes duraveis."""
    if valor is None:
        monkeypatch.delenv("MAPSCOUT_INTERFACE_PRINCIPAL", raising=False)
    else:
        monkeypatch.setenv("MAPSCOUT_INTERFACE_PRINCIPAL", valor)
    assert interface_principal() == (valor or "legado")


@pytest.mark.parametrize("valor", ["", "React", "outro", "react ", "https://evil.test"])
def test_configuracao_invalida(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    """Configuracao invalida nao cai silenciosamente em outro modo."""
    monkeypatch.setenv("MAPSCOUT_INTERFACE_PRINCIPAL", valor)
    with pytest.raises(ValueError, match="MAPSCOUT_INTERFACE_PRINCIPAL"):
        interface_principal()


@pytest.mark.parametrize("modo", ["legado", "react"])
def test_modos_login_legado_e_links(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, modo: str
) -> None:
    """Preserva painel antigo, sessao e logout protegido em ambos os modos."""
    monkeypatch.setattr(web, "INTERFACE_PRINCIPAL", modo)
    resposta = cliente.get("/")
    assert resposta.status_code == (303 if modo == "react" else 200)
    if modo == "react":
        assert resposta.headers["location"] == "/app"
        assert resposta.headers["cache-control"] == "no-store"
    legado = cliente.get("/legado")
    assert legado.status_code == 200
    assert 'href="/legado"' in legado.text
    assert 'hx-get="/partials/leads"' in legado.text
    assert cliente.get("/login").headers["location"] == (
        "/legado" if modo == "react" else "/"
    )
    cliente.cookies.clear()
    assert cliente.get("/legado").headers["location"] == "/login"
    anonimo = cliente.get("/")
    assert anonimo.headers["location"] == ("/app" if modo == "react" else "/login")
    assert cliente.get("/api/v1/sessao").status_code == 401
    assert cliente.post(
        "/login", data={"usuario": "admin", "senha": "admin123"}
    ).headers["location"] == ("/legado" if modo == "react" else "/")
    assert cliente.get("/logout").status_code == 200
    assert cliente.get("/api/v1/sessao").status_code == 200
    assert (
        cliente.post("/logout", headers={"Origin": "https://evil.test"}).status_code
        == 403
    )
    assert cliente.get("/api/v1/sessao").status_code == 200
    assert cliente.post("/logout").status_code == 303
    assert cliente.get("/api/v1/sessao").status_code == 401


def test_bookmark_normalizado(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Preserva filtros, score zero, ordenacao e pagina com destino fixo."""
    monkeypatch.setattr(web, "INTERFACE_PRINCIPAL", "react")
    resultado = cliente.get(
        "/?busca=%20Empresa%20&cidade=Campinas&nivel=0&status_lead=novo"
        "&min_score=0&pagina=2&limite=25&ordenacao=nome_asc"
    )
    assert resultado.status_code == 303
    target = urlsplit(resultado.headers["location"])
    assert not target.netloc and target.path == "/app/leads"
    assert parse_qs(target.query) == {
        "busca": ["Empresa"],
        "cidade": ["Campinas"],
        "nivel": ["0"],
        "status_lead": ["novo"],
        "min_score": ["0.0"],
        "pagina": ["2"],
        "limite": ["25"],
        "ordenacao": ["nome_asc"],
    }
    assert (
        cliente.get("/?modo=kanban&pagina=8&cidade=Campinas").headers["location"]
        == "/app/kanban?cidade=Campinas"
    )
    assert cliente.get("/?nivel=&status_lead=&busca=%20").headers["location"] == "/app"


@pytest.mark.parametrize(
    "query",
    [
        "next=https://evil.test",
        "return=//evil.test",
        "url=https://evil.test",
        "busca=x&busca=y",
        "busca=%ZZ",
        "busca=%FF",
        "busca=x%0D%0Ay",
        "nivel=10",
        "status_lead=historico",
        "pagina=0",
        "limite=101",
        "min_score=NaN",
        "ordenacao=outro",
        "modo=https://evil.test",
    ],
)
@pytest.mark.parametrize("modo", ["react", "legado"])
def test_bookmarks_invalidos(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, query: str, modo: str
) -> None:
    """Recusa ambiguidades e entradas invalidas sem redirect externo."""
    monkeypatch.setattr(web, "INTERFACE_PRINCIPAL", modo)
    for path in ("/", "/legado"):
        resposta = cliente.get(f"{path}?{query}")
        assert resposta.status_code == 422
        assert "location" not in resposta.headers


def test_rollback_sem_escrita(
    cliente: TestClient, sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Troca de entrada nao escreve, gera cache ou muda o conteudo persistido."""
    escritas: list[str] = []

    def registrar(*args: object) -> None:
        sql = str(args[2]).strip().upper()
        if sql.startswith(("UPDATE", "INSERT", "DELETE", "CREATE", "ALTER", "DROP")):
            escritas.append(sql)

    engine = sessao.get_bind()
    event.listen(engine, "before_cursor_execute", registrar)
    try:
        for modo in ("react", "legado", "react"):
            monkeypatch.setattr(web, "INTERFACE_PRINCIPAL", modo)
            assert cliente.get("/").status_code == (303 if modo == "react" else 200)
            assert cliente.get("/legado?busca=Empresa&limite=1").status_code == 200
            assert (
                cliente.get("/api/v1/leads/entrada").json()["display_name"]
                == "Empresa entrada"
            )
    finally:
        event.remove(engine, "before_cursor_execute", registrar)
    assert escritas == []
