"""Destinos nativos das fixtures não podem ser substituídos pela query da URL."""

from importlib import import_module
from pathlib import Path

import pytest

# Estes executáveis têm sys.path próprio; não são módulos do pacote de domínio.
banco_preview = import_module("scripts.preview_frontend").banco_preview
postgres_transactions_engine = import_module(
    "test_postgres_transactions"
).postgres_transactions_engine

BASE = "postgresql+psycopg://fake:fake@127.0.0.1:15437/mapscout_test"
OVERRIDES = [
    "host=external.invalid",
    "hostaddr=192.0.2.1",
    "port=5432",
    "service=other",
    "options=-csearch_path%3Dpublic",
    "sslmode=verify-full",
]


@pytest.mark.parametrize("query", OVERRIDES)
@pytest.mark.parametrize("fixture", ["postgres_engine", "postgres_transactions_engine"])
def test_rejects_native_connection_overrides(
    query: str,
    fixture: str,
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    monkeypatch.setenv("MAPSCOUT_TEST_POSTGRES_URL", f"{BASE}?{query}")
    with pytest.raises(pytest.fail.Exception, match="PostgreSQL"):
        request.getfixturevalue(fixture)


@pytest.mark.parametrize("query", OVERRIDES)
def test_preview_rejects_native_connection_overrides(
    query: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MAPSCOUT_PREVIEW_POSTGRES_URL", f"{BASE}?{query}")
    with (
        pytest.raises(RuntimeError, match="fixture exclusiva"),
        banco_preview(tmp_path),
    ):
        pytest.fail("URL não deveria ter sido aceita")


@pytest.mark.parametrize("variable", ["PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"])
@pytest.mark.parametrize("fixture", ["postgres_engine", "postgres_transactions_engine"])
def test_rejects_libpq_environment_overrides(
    variable: str,
    fixture: str,
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    monkeypatch.setenv("MAPSCOUT_TEST_POSTGRES_URL", BASE)
    monkeypatch.setenv(variable, "artificial-override")
    with pytest.raises(pytest.fail.Exception, match="PostgreSQL"):
        request.getfixturevalue(fixture)


@pytest.mark.parametrize("variable", ["PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"])
def test_preview_rejects_libpq_environment_overrides(
    variable: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MAPSCOUT_PREVIEW_POSTGRES_URL", BASE)
    monkeypatch.setenv(variable, "artificial-override")
    with (
        pytest.raises(RuntimeError, match="fixture exclusiva"),
        banco_preview(tmp_path),
    ):
        pytest.fail("Ambiente não deveria ter sido aceito")
