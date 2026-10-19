"""Seguranca compartilhada sem rede, scheduler ou banco pessoal."""

from collections.abc import Iterator
from typing import cast

import pytest
from fastapi.testclient import TestClient
from selectolax.parser import HTMLParser
from sqlmodel import Session
from starlette.types import ASGIApp
from uvicorn._types import ASGI3Application
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import Place
from mapscout.web.app import app, obter_sessao
from mapscout.web.security import LoginLimiter, url_externa_segura


@pytest.fixture
def cli(sessao: Session) -> Iterator[TestClient]:
    app.dependency_overrides[obter_sessao] = lambda: sessao
    client = TestClient(app, follow_redirects=False)
    client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
    try:
        yield client
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "path",
    [
        "/login",
        "/logout",
        "/api/lead/a/status",
        "/api/leads/a/notas",
        "/api/leads/a/block",
        "/api/jobs/varrer",
        "/api/jobs/enriquecer",
        "/api/jobs/cancelar",
        "/api/automacoes/monitorar_sites_quebrados/executar",
        "/api/v1/login",
    ],
)
@pytest.mark.parametrize(
    "origin",
    [
        None,
        "null",
        "https://evil.example",
        "http://testserver.evil",
        "http://user@testserver",
        "http://testserver/path",
    ],
)
def test_origem_rejeitada(cli: TestClient, path: str, origin: str | None) -> None:
    response = cli.post(path, headers={"Origin": origin} if origin else {})
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_limitador_compartilhado_html_rest_e_header_falso() -> None:
    cli = TestClient(
        app, headers={"Origin": "http://testserver"}, follow_redirects=False
    )
    for i in range(10):
        if i % 2:
            response = cli.post("/login", data={"usuario": "admin", "senha": "errada"})
        else:
            response = cli.post(
                "/api/v1/login", json={"usuario": "admin", "senha": "errada"}
            )
        assert response.status_code == 401
    response = cli.post(
        "/api/v1/login",
        json={"usuario": "admin", "senha": "admin123"},
        headers={"X-Forwarded-For": "outro-ip"},
    )
    assert response.status_code == 429
    assert 1 <= int(response.headers["Retry-After"]) <= 60
    assert "set-cookie" not in response.headers


def test_limitador_memoria_janela_restart_e_ip_compartilhado() -> None:
    limiter = LoginLimiter(capacidade=2)
    assert [limiter.tentar("ip-compartilhado", 0) for _ in range(10)] == [0] * 10
    assert limiter.tentar("ip-compartilhado", 1) == 59
    assert limiter.tentar("outro", 1) == 0
    assert limiter.tentar("terceiro", 1) == 60
    assert len(limiter._tentativas) == 2
    assert limiter.tentar("ip-compartilhado", 60) == 0
    assert limiter.tentar("terceiro", 61) == 0
    assert LoginLimiter().tentar("ip-compartilhado", 1) == 0


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,x",
        "//evil.example",
        "https://user:pass@example.com",
        "https://example.com\\evil",
        "https://example.com\n",
        "https://example.com:bad",
    ],
)
def test_urls_inseguras(url: str, cli: TestClient, sessao: Session) -> None:
    assert url_externa_segura(url) is None
    sessao.add(
        Place(
            place_id="url", display_name="Empresa", website_uri=url, instagram_url=url
        )
    )
    sessao.commit()
    for path in ("/", "/partials/lead/url"):
        response = cli.get(path)
        assert response.status_code == 200
        for anchor in HTMLParser(response.text).css("a[href]"):
            assert anchor.attributes["href"] != url


@pytest.mark.parametrize(
    "data",
    [
        {"novo_status": "inventado"},
        {"novo_status": "contatado", "min_score": "NaN"},
        {"novo_status": "contatado", "nivel": "99"},
        {"novo_status": "contatado", "modo": "inventado"},
        {"novo_status": "contatado", "extra": "x"},
        {"status": "fechado", "novo_status": "contatado"},
    ],
)
def test_status_validado_antes_da_escrita(
    cli: TestClient, sessao: Session, data: dict[str, str]
) -> None:
    sessao.add(Place(place_id="a", display_name="Empresa", status_lead="novo"))
    sessao.commit()
    response = cli.post(
        "/api/lead/a/status", data=data, headers={"Origin": "http://testserver"}
    )
    assert response.status_code == 422
    sessao.expire_all()
    place = sessao.get(Place, "a")
    assert place and place.status_lead == "novo"


@pytest.mark.parametrize(
    "query",
    [
        "limite=0",
        "pagina=0",
        "nivel=10",
        "min_score=NaN",
        "status_lead=inventado",
        "pagina=1&pagina=2",
        "extra=x",
    ],
)
def test_filtros_invalidos(cli: TestClient, query: str) -> None:
    assert cli.get("/partials/leads?" + query).status_code == 422


def test_formulario_duplicado_limite_utf8_e_autoria(
    cli: TestClient, sessao: Session
) -> None:
    sessao.add(Place(place_id="a", display_name="Empresa"))
    sessao.commit()
    headers = {
        "Origin": "http://testserver",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    for content in (
        b"texto=a&texto=b",
        b"texto=ok&autor=outro",
        b"texto=%FF",
        b"texto=%ZZ",
        b"texto=",
        b"texto=" + b"x" * 5001,
    ):
        assert (
            cli.post("/api/leads/a/notas", content=content, headers=headers).status_code
            == 422
        )
    assert (
        cli.post(
            "/api/leads/a/notas", content=b"x" * 65537, headers=headers
        ).status_code
        == 413
    )
    assert (
        cli.post(
            "/api/leads/a/notas",
            json={"texto": "ok"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 415
    )
    assert (
        cli.post(
            "/api/leads/missing/notas", data={"texto": "ok"}, headers=headers
        ).status_code
        == 404
    )
    assert cli.post("/api/leads/missing/block", headers=headers).status_code == 404


@pytest.mark.parametrize("trusted", [True, False])
def test_proxy_autorizado_scheme_host_cookie_origin(trusted: bool) -> None:
    wrapped = ProxyHeadersMiddleware(
        cast(ASGI3Application, app), trusted_hosts=["proxy"]
    )
    cli = TestClient(
        cast(ASGIApp, wrapped),
        client=("proxy" if trusted else "intruso", 1234),
        base_url="http://public.example",
        follow_redirects=False,
    )
    headers = {
        "Origin": "https://public.example",
        "X-Forwarded-Proto": "https",
        "X-Forwarded-For": "192.0.2.10",
    }
    response = cli.post(
        "/api/v1/login", json={"usuario": "admin", "senha": "admin123"}, headers=headers
    )
    if trusted:
        assert response.status_code == 200
        assert "Secure" in response.headers["set-cookie"]
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=lax" in response.headers["set-cookie"]
        # HTTP TestClient cannot send Secure cookies over the internal HTTP hop.
        # A browser uses HTTPS to the proxy; here forward its cookie explicitly.
        assert (
            cli.post(
                "/api/v1/logout",
                headers={
                    **headers,
                    "Cookie": f"{COOKIE_NAME}={response.cookies[COOKIE_NAME]}",
                },
            ).status_code
            == 204
        )
    else:
        assert response.status_code == 403
