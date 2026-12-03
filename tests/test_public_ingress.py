"""Ingresso HTTPS externo com HTTP interno e headers de proxy nao confiaveis."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from starlette.types import Receive, Scope, Send

import mapscout.web.app as web
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.config import RENDER_PUBLIC_ORIGIN, origem_publica_fixa
from mapscout.web.ingress import PublicIngressMiddleware
from mapscout.web.security import LoginLimiter


@pytest.fixture
def client() -> Iterator[TestClient]:
    ingress = PublicIngressMiddleware(web.app, origin=RENDER_PUBLIC_ORIGIN)
    peers = [0]

    async def internal_http(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            scope["scheme"] = "http"
            peers[0] += 1
            scope["client"] = (f"192.0.2.{peers[0] % 254 + 1}", 12000)
        await ingress(scope, receive, send)

    with TestClient(
        internal_http,
        base_url=RENDER_PUBLIC_ORIGIN,
        follow_redirects=False,
        headers={"Origin": RENDER_PUBLIC_ORIGIN},
    ) as connected:
        yield connected


@pytest.mark.parametrize("path", ["/login", "/api/v1/login"])
def test_login_cookie_session_and_logout(client: TestClient, path: str) -> None:
    kwargs = (
        {"json": {"usuario": "admin", "senha": "admin123"}}
        if path.startswith("/api/")
        else {"data": {"usuario": "admin", "senha": "admin123"}}
    )
    response = client.post(path, **kwargs)
    assert response.status_code in {200, 303}
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/v1/sessao").status_code == 200
    assert client.get("/logout").status_code == 200
    assert client.get("/api/v1/sessao").status_code == 200
    assert client.post("/api/v1/logout").status_code == 204
    assert client.get("/api/v1/sessao").status_code == 401


@pytest.mark.parametrize(
    "host",
    ["evil.invalid", "localhost", "mapscout.onrender.com:443", "MAPSCOUT.onrender.com"],
)
@pytest.mark.parametrize("path", ["/health", "/app", "/api/v1/login", "/legado"])
def test_host_is_literal_even_with_forwarded_headers(
    client: TestClient, host: str, path: str
) -> None:
    result = client.get(
        path,
        headers={
            "Host": host,
            "X-Forwarded-Host": "mapscout.onrender.com",
            "X-Forwarded-Proto": "https",
            "Forwarded": 'host="mapscout.onrender.com";proto=https',
        },
    )
    assert result.status_code == 400
    assert "set-cookie" not in result.headers


def test_duplicate_host_is_denied(client: TestClient) -> None:
    result = client.get("/health", headers=[("Host", "mapscout.onrender.com")] * 2)
    assert result.status_code == 400


@pytest.mark.parametrize(
    "origin",
    [
        "http://mapscout.onrender.com",
        "https://evil.invalid",
        "https://mapscout.onrender.com:443",
        "null",
        "https://mapscout.onrender.com.evil.invalid",
        "https://mapscout.onrender.com/",
        "https://mapscout.onrender.com?",
        "https://mapscout.onrender.com#",
        "HTTPS://mapscout.onrender.com",
    ],
)
def test_bad_origin_cannot_be_repaired_by_forwarded_headers(
    client: TestClient, origin: str
) -> None:
    response = client.post(
        "/api/v1/login",
        json={"usuario": "admin", "senha": "admin123"},
        headers={"Origin": origin, "X-Forwarded-Proto": "https"},
    )
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_missing_or_duplicate_origin_is_denied(client: TestClient) -> None:
    del client.headers["Origin"]
    assert client.post("/api/v1/login").status_code == 403
    assert (
        client.post(
            "/api/v1/login", headers=[("Origin", RENDER_PUBLIC_ORIGIN)] * 2
        ).status_code
        == 403
    )


def test_global_limit_shared_between_ips_and_html_rest(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [100.0]
    original = LoginLimiter.tentar

    def attempt(self: LoginLimiter, ip: str, agora: float | None = None) -> int:
        return original(self, ip, now[0])

    monkeypatch.setattr(LoginLimiter, "tentar", attempt)
    for index in range(10):
        path = "/login" if index % 2 else "/api/v1/login"
        assert (
            client.post(
                path, headers={"X-Forwarded-For": f"192.0.2.{index}"}
            ).status_code
            != 429
        )
    response = client.post(
        "/api/v1/login", headers={"X-Forwarded-For": "198.51.100.10"}
    )
    assert response.status_code == 429 and response.headers["Retry-After"] == "60"
    assert len(web.login_limiter._tentativas) == 1
    now[0] = 160.0
    assert client.post("/login").status_code != 429


def test_safe_gets_and_authentication_still_work(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/app/leads?cidade=Artificial").status_code == 200
    assert client.get("/api/v1/leads").status_code == 401
    client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
    assert client.get("/api/v1/leads").status_code == 200
    assert client.get("/api/v1/oportunidades").status_code == 200


def test_consulta_allowlist_cannot_be_bypassed_by_public_ingress() -> None:
    from mapscout.web.pilot_policy import ReviewPolicyMiddleware

    policy = ReviewPolicyMiddleware(
        web.app, modo="consulta", routes=web.app.routes, frontend=web.FRONTEND_DIR
    )
    ingress = PublicIngressMiddleware(policy, origin=RENDER_PUBLIC_ORIGIN)
    client = TestClient(ingress, base_url=RENDER_PUBLIC_ORIGIN)
    try:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/oportunidades").status_code == 200
        for path in (
            "/api/v1/varreduras",
            "/api/v1/leads/artificial/notas",
            "/api/v1/leads/artificial/abordagem",
            "/api/v1/oportunidades/1/revisoes",
            "/api/jobs/varrer",
            "/login",
        ):
            assert client.post(
                path, headers={"Origin": RENDER_PUBLIC_ORIGIN}
            ).status_code in {403, 404, 405}
    finally:
        client.close()


@pytest.mark.parametrize(
    ("policy", "origin", "mode"),
    [
        (None, RENDER_PUBLIC_ORIGIN, "consulta"),
        ("fixed-origin-no-forwarded-v1", None, "consulta"),
        ("validated-for-existing-service", RENDER_PUBLIC_ORIGIN, "consulta"),
        ("fixed-origin-no-forwarded-v1", "https://evil.invalid", "consulta"),
        ("fixed-origin-no-forwarded-v1", RENDER_PUBLIC_ORIGIN, "desativado"),
    ],
)
def test_partial_or_wrong_profile_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
    policy: str | None,
    origin: str | None,
    mode: str,
) -> None:
    for key, value in {
        "MAPSCOUT_RENDER_PROXY_POLICY": policy,
        "MAPSCOUT_PUBLIC_ORIGIN": origin,
        "MAPSCOUT_MODO_REVISAO": mode,
    }.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match="ingresso publico"):
        origem_publica_fixa()
