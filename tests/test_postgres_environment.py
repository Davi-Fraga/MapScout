"""Bootstrap e preflight PostgreSQL apenas em schemas UUID artificiais."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import TimeoutError as PoolTimeout

from mapscout.db.session import criar_engine, preparar_banco, preparar_postgres_novo
from mapscout.web.pilot_policy import validar_banco_revisao


def test_check_signature_preserves_semantics() -> None:
    from mapscout.db.session import _check_canonico

    original = "x = ANY (ARRAY['a'::character varying, 'b'::character varying]::text[])"
    restored = (
        "x = ANY (ARRAY['a'::character varying::text, 'b'::character varying::text])"
    )
    assert _check_canonico(original) == _check_canonico(restored)
    assert _check_canonico(original.replace("'b'", "'c'")) != restored
    expression = "ARRAY[column::character varying]::text[]"
    assert _check_canonico(expression) == expression


def test_schema_startup_read_only(postgres_engine: Engine) -> None:
    statements: list[str] = []

    def capture(*args: object) -> None:
        statements.append(str(args[2]).strip().upper())

    event.listen(postgres_engine, "before_cursor_execute", capture)
    try:
        assert preparar_banco(postgres_engine) == []
    finally:
        event.remove(postgres_engine, "before_cursor_execute", capture)
    assert statements
    assert not any(
        s.startswith(("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER"))
        for s in statements
    )


def test_postgres_pool_queues_a_sixth_connection(postgres_engine: Engine) -> None:
    postgres_engine.pool._timeout = 0.2  # type: ignore[attr-defined]
    held = [postgres_engine.connect() for _ in range(5)]

    def read() -> int:
        with postgres_engine.connect() as connection:
            return int(connection.execute(text("SELECT 1")).scalar_one())

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            with pytest.raises(PoolTimeout):
                executor.submit(read).result(timeout=5)
            held.pop().close()
            assert executor.submit(read).result(timeout=5) == 1
    finally:
        for connection in held:
            connection.close()


def test_bootstrap_needs_consent_and_empty_schema(
    postgres_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(RuntimeError, match="autorizacao offline"):
        preparar_postgres_novo(postgres_engine)
    monkeypatch.setenv("MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT", "1")
    with pytest.raises(RuntimeError, match="schema exclusivo vazio"):
        preparar_postgres_novo(postgres_engine)


@pytest.mark.parametrize("mode", ["consulta", "qualificacao"])
@pytest.mark.parametrize(
    "scheme", ["postgresql+psycopg://", "postgresql://", "postgres://"]
)
def test_restricted_preflight_accepts_only_prepared_postgres(
    postgres_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    scheme: str,
) -> None:
    configured = os.environ["MAPSCOUT_TEST_POSTGRES_URL"].split("://", 1)[1]
    monkeypatch.setenv("DATABASE_URL", scheme + configured)
    validar_banco_revisao(mode)  # type: ignore[arg-type]


def test_schema_drift_refused_without_repair(postgres_engine: Engine) -> None:
    with postgres_engine.begin() as conn:
        conn.execute(text("ALTER TABLE places ADD COLUMN artificial_drift text"))
    with pytest.raises(RuntimeError, match="divergente"):
        preparar_banco(postgres_engine)


@pytest.mark.parametrize("mode", ["disable", "require", "verify-ca", ""])
def test_remote_postgres_requires_full_tls_without_connecting(mode: str) -> None:
    with pytest.raises(RuntimeError, match="sslmode=verify-full"):
        criar_engine(
            "postgresql+psycopg://fixture:fake@database.example.invalid/postgres"
            + ("?sslmode=" + mode if mode else "")
        )


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://fixture:fake@127.0.0.1/test?host=remote.example.invalid",
        "postgresql+psycopg://fixture:fake@127.0.0.1/test?hostaddr=192.0.2.1",
        "postgresql+psycopg://fixture:fake@127.0.0.1/test?hostaddr=invalid",
        "postgresql+psycopg://fixture:fake@/test",
    ],
)
def test_remote_transport_cannot_override_loopback_exception(url: str) -> None:
    with pytest.raises(RuntimeError, match="sslmode=verify-full"):
        criar_engine(url)
