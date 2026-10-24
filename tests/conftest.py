"""Fixtures compartilhadas. Testes nunca acessam a rede."""

from __future__ import annotations

import copy
import json
import os
import socket
from collections.abc import Iterator
from pathlib import Path
from typing import Any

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

    def negar_rede(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Rede externa proibida nas fixtures locais")

    monkeypatch.setattr(socket, "create_connection", negar_rede)
    monkeypatch.setattr(socket, "getaddrinfo", negar_rede)
    monkeypatch.setattr(socket.socket, "connect", negar_rede)
    monkeypatch.setattr(socket.socket, "bind", negar_rede)
