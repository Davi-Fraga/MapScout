"""Fixtures compartilhadas: rede externa negada, loopback artificial limitado."""

from __future__ import annotations

import copy
import json
import os
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy.engine import Engine
from sqlmodel import Session

from mapscout.db.session import criar_engine
from mapscout.sources.places_api import ENDPOINT, Dormir

# Keep import-time configuration artificial; schema is prepared by the fixture.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["MAPSCOUT_SCHEDULER"] = "desativado"

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def rede_externa_bloqueada(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bloqueia transportes externos nos testes locais de lotes."""
    import httpx

    def negar(*args: object, **kwargs: object) -> None:
        raise AssertionError("Rede externa proibida no lote local")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", negar)
    monkeypatch.setattr(httpx.AsyncClient, "request", negar)


@pytest.fixture
def pagina_places() -> dict[str, Any]:
    """Resposta real de places:searchText capturada da API."""
    with (FIXTURES / "places_searchtext.json").open(encoding="utf-8") as arquivo:
        dados: dict[str, Any] = json.load(arquivo)
    return dados


@pytest.fixture
def pagina_final(pagina_places: dict[str, Any]) -> dict[str, Any]:
    """A mesma resposta real, sem nextPageToken — última página."""
    ultima = copy.deepcopy(pagina_places)
    ultima.pop("nextPageToken", None)
    return ultima


@pytest.fixture
def dormidas() -> list[float]:
    """Acumula os intervalos que o cliente pediu para dormir."""
    return []


@pytest.fixture
def dormir_falso(dormidas: list[float]) -> Dormir:
    """Substituto de asyncio.sleep que registra o intervalo e não espera."""

    async def _dormir(segundos: float) -> None:
        dormidas.append(segundos)

    return _dormir


@pytest.fixture
def url_places() -> str:
    """Endpoint da Places API usado nos mocks de rede."""
    return ENDPOINT


@pytest.fixture
def engine_memoria(tmp_path: Path) -> Iterator[Engine]:
    """Preserva o nome histórico; prepara arquivo descartável pela CLI explícita."""
    from mapscout.cli import main

    path = (tmp_path / "fixture.sqlite").resolve()
    if main(["preparar-banco", "--arquivo", str(path)]) != 0:
        pytest.fail("Preparação explícita da fixture falhou")
    engine = criar_engine(f"sqlite:///{path.as_posix()}")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def sessao(engine_memoria: Engine) -> Iterator[Session]:
    """Sessão aberta sobre a engine em memória."""
    with Session(engine_memoria) as aberta:
        yield aberta


@pytest.fixture
def postgres_engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    """Prepara apenas schema UUID proprio no PostgreSQL artificial de loopback."""
    from uuid import uuid4

    from sqlalchemy import text
    from sqlalchemy.engine import make_url

    from mapscout.db.session import criar_engine, preparar_postgres_novo

    url = os.environ.get("MAPSCOUT_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("PostgreSQL artificial nao configurado")
    parsed = make_url(url)
    if (
        parsed.get_backend_name() != "postgresql"
        or parsed.host != "127.0.0.1"
        or parsed.port != 15437
        or bool(parsed.query)
        or any(name.upper().startswith("PG") for name in os.environ)
        or not (parsed.database or "").startswith("mapscout_")
    ):
        pytest.fail("Somente banco PostgreSQL artificial exclusivo e permitido")
    schema = "proof_" + uuid4().hex
    monkeypatch.setenv("MAPSCOUT_POSTGRES_SCHEMA", schema)
    monkeypatch.setenv("MAPSCOUT_POSTGRES_REVIEW_DATABASE", parsed.database or "")
    monkeypatch.setenv("MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT", "1")
    engine = criar_engine(url)
    preparar_postgres_novo(engine)
    monkeypatch.delenv("MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT")
    try:
        yield engine
    finally:
        # Only the generated schema in the guarded fixture database is removed.
        with engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


@pytest.fixture(autouse=True)
def api_key_falsa(monkeypatch: pytest.MonkeyPatch, engine_memoria: Engine) -> None:
    """Garante uma chave de API no ambiente sem tocar em .env."""
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "chave-de-teste")
    monkeypatch.setenv("MAPSCOUT_SECRET_KEY", "chave-de-sessao-exclusiva-dos-testes")
    monkeypatch.setenv("MAPSCOUT_USERS", "admin:admin123")
    from mapscout.web import app as modulo_app
    from mapscout.web.security import LoginLimiter

    monkeypatch.setattr(modulo_app, "login_limiter", LoginLimiter())
    monkeypatch.setattr(modulo_app, "_engine", engine_memoria)

    # PostgreSQL exclusivo da fixture e listeners efêmeros criados neste teste.
    # Não libera servidores arbitrários do host nem qualquer destino externo.
    ports = {15437}
    original_bind = socket.socket.bind
    original_connect = socket.socket.connect
    original_resolve = socket.getaddrinfo

    def allowed(address: object) -> bool:
        return (
            isinstance(address, tuple)
            and len(address) >= 2
            and address[0] in {"127.0.0.1", "::1"}
            and address[1] in ports
        )

    def bind(sock: socket.socket, address: object) -> None:
        if not (
            isinstance(address, tuple)
            and address[0] in {"127.0.0.1", "::1"}
            and address[1] == 0
        ):
            pytest.fail("Bind permitido somente em loopback efêmero artificial")
        original_bind(sock, address)
        ports.add(sock.getsockname()[1])

    def connect(sock: socket.socket, address: object) -> None:
        if not allowed(address):
            pytest.fail("Rede externa proibida nas fixtures locais")
        assert isinstance(address, tuple)
        original_connect(sock, address)

    def resolve(host: object, port: object, *args: object, **kwargs: object) -> object:
        if not allowed((host, port)):
            pytest.fail("DNS externo proibido nas fixtures locais")
        return cast(Callable[..., object], original_resolve)(
            host, port, *args, **kwargs
        )

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "bind", bind)
