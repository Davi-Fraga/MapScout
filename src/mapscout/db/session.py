"""Engines locais e PostgreSQL com bootstrap explicito e startup sem DDL remoto."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable
from sqlmodel import Session, SQLModel, create_engine

from mapscout.collect import jobs as _jobs
from mapscout.db import models as _models
from mapscout.db import opportunity_sql as _opportunity_sql
from mapscout.db.migrations import garantir_colunas

DATABASE_URL_PADRAO = "sqlite:///./mapscout.db"

__all__ = [
    "abrir_sessao",
    "criar_engine",
    "criar_tabelas",
    "normalizar_database_url",
    "obter_database_url",
    "preparar_banco",
    "preparar_postgres_novo",
    "validar_schema_postgres",
]

# Importados só para registrar as tabelas em SQLModel.metadata.
_ = (_models, _jobs, _opportunity_sql)


def obter_database_url() -> str:
    """Lê DATABASE_URL do ambiente, caindo no SQLite local por padrão."""
    return os.environ.get("DATABASE_URL") or DATABASE_URL_PADRAO


def normalizar_database_url(url: str) -> str:
    """Normaliza o esquema da URL de banco para drivers SQLAlchemy compatíveis."""
    url_limpa = url.strip()
    if url_limpa.startswith("postgres://"):
        return url_limpa.replace("postgres://", "postgresql+psycopg://", 1)
    if url_limpa.startswith("postgresql://") and "+psycopg" not in url_limpa:
        return url_limpa.replace("postgresql://", "postgresql+psycopg://", 1)
    return url_limpa


def criar_engine(url: str | None = None) -> Engine:
    """Cria a engine SQLAlchemy para a URL informada ou a do ambiente."""
    db_url = normalizar_database_url(url or obter_database_url())
    is_sqlite = db_url.startswith("sqlite")
    kwargs: dict[str, Any] = {}
    if db_url in {"sqlite://", "sqlite:///:memory:"}:
        kwargs.update(poolclass=StaticPool, connect_args={"check_same_thread": False})
    if not is_sqlite:
        kwargs["pool_pre_ping"] = True
    if db_url.startswith("postgresql"):
        parsed = make_url(db_url)
        hosts = [parsed.host, parsed.query.get("host", parsed.host)]
        local = all(h in {"127.0.0.1", "localhost", "::1"} for h in hosts)
        hostaddr = parsed.query.get("hostaddr")
        if hostaddr is not None:
            try:
                local = (
                    local
                    and isinstance(hostaddr, str)
                    and ipaddress.ip_address(hostaddr).is_loopback
                )
            except ValueError:
                local = False
        if not local and parsed.query.get("sslmode") != "verify-full":
            raise RuntimeError("PostgreSQL remoto exige TLS sslmode=verify-full.")
        kwargs["isolation_level"] = "REPEATABLE READ"
        kwargs["hide_parameters"] = True
        # One operational worker: bound concurrent DB sessions instead of
        # default QueuePool overflow exceeding the managed role's budget.
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 0
        schema = os.environ.get("MAPSCOUT_POSTGRES_SCHEMA")
        if schema:
            _validar_nome_schema(schema)
            kwargs["connect_args"] = {"options": f"-csearch_path={schema},pg_catalog"}
    return create_engine(db_url, **kwargs)


def criar_tabelas(engine: Engine) -> None:
    """Cria as tabelas que ainda não existirem no banco."""
    if engine.dialect.name == "postgresql":
        preparar_postgres_novo(engine)
        return
    SQLModel.metadata.create_all(engine)


def preparar_banco(engine: Engine) -> list[str]:
    """Cria tabelas faltantes e adiciona colunas novas às que já existem."""
    if engine.dialect.name == "postgresql":
        with engine.connect() as connection, connection.begin():
            connection.execute(text("SET TRANSACTION READ ONLY"))
            validar_schema_postgres(connection)
        return []
    criar_tabelas(engine)
    return garantir_colunas(engine)


def _validar_nome_schema(schema: str) -> None:
    if (
        not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", schema)
        or schema
        in {
            "public",
            "information_schema",
        }
        or schema.startswith("pg_")
    ):
        raise RuntimeError("PostgreSQL exige schema privado explicito valido.")


def _configuracao_postgres(engine: Engine) -> tuple[str, str]:
    schema = os.environ.get("MAPSCOUT_POSTGRES_SCHEMA", "")
    _validar_nome_schema(schema)
    database = os.environ.get("MAPSCOUT_POSTGRES_REVIEW_DATABASE", "")
    if not database or database != engine.url.database:
        raise RuntimeError(
            "PostgreSQL exige banco exclusivo explicitamente identificado."
        )
    return database, schema


def _assinatura_modelos(connection: Connection) -> str:
    ddl = "\n".join(
        "\n".join(
            sorted(
                str(CreateTable(table).compile(dialect=connection.dialect)).splitlines()
            )
        )
        for table in SQLModel.metadata.sorted_tables
    )
    return hashlib.sha256(ddl.encode()).hexdigest()


def _check_canonico(sql: str) -> str:
    # pg_dump expands an array-wide varchar->text cast into per-element casts.
    # Normalize only literal varchar arrays: no arbitrary expressions/casts.
    literal = r"'(?:[^']|'')*'::character varying"
    pattern = rf"ARRAY\[({literal}(?:, {literal})*)\]::text\[\]"
    return re.sub(
        pattern,
        lambda m: (
            "ARRAY["
            + m[1].replace("::character varying", "::character varying::text")
            + "]"
        ),
        sql,
    )


def _assinatura_schema(connection: Connection, schema: str) -> str:
    inspector = inspect(connection)
    structure: dict[str, Any] = {}
    for table in SQLModel.metadata.sorted_tables:
        name = table.name
        structure[name] = {
            "columns": [
                {**column, "type": str(column["type"])}
                for column in inspector.get_columns(name, schema=schema)
            ],
            "pk": inspector.get_pk_constraint(name, schema=schema),
            "fk": inspector.get_foreign_keys(name, schema=schema),
            "unique": inspector.get_unique_constraints(name, schema=schema),
            "checks": [
                {**check, "sqltext": _check_canonico(check["sqltext"])}
                for check in inspector.get_check_constraints(name, schema=schema)
            ],
            "indexes": inspector.get_indexes(name, schema=schema),
        }
    return hashlib.sha256(
        json.dumps(structure, sort_keys=True, default=str).encode()
    ).hexdigest()


def validar_schema_postgres(connection: Connection) -> None:
    """Valida identidade, marcador e constraints do schema sem executar DDL/DML."""
    database, schema = _configuracao_postgres(connection.engine)
    identity = connection.execute(
        text("SELECT current_database(), current_schema(), current_schemas(false)")
    ).one()
    if (
        identity[0] != database
        or identity[1] != schema
        or list(identity[2])
        != [
            schema,
            "pg_catalog",
        ]
    ):
        raise RuntimeError("PostgreSQL possui banco/schema/search_path ambiguo.")
    inspector = inspect(connection)
    names = set(inspector.get_table_names(schema=schema))
    if names != {*SQLModel.metadata.tables, "_mapscout_schema"}:
        raise RuntimeError("Schema PostgreSQL requer preparacao offline exclusiva.")
    marker = [
        tuple(row)
        for row in connection.execute(
            text("SELECT version, models_hash, schema_hash FROM _mapscout_schema")
        ).all()
    ]
    if marker != [
        (2, _assinatura_modelos(connection), _assinatura_schema(connection, schema))
    ]:
        raise RuntimeError("Schema PostgreSQL divergente; requer preparacao offline.")
    invalid = connection.execute(
        text(
            "SELECT 1 FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace "
            "WHERE n.nspname=:schema "
            "AND (NOT c.convalidated OR c.condeferrable) LIMIT 1"
        ),
        {"schema": schema},
    ).first()
    if invalid:
        raise RuntimeError(
            "Schema PostgreSQL possui constraints nao validadas/imediatas."
        )


def preparar_postgres_novo(engine: Engine) -> None:
    """Prepara apenas schema vazio offline; nunca e chamada pelo startup PostgreSQL."""
    if engine.dialect.name != "postgresql":
        raise RuntimeError("Preparacao exclusiva para PostgreSQL.")
    database, schema = _configuracao_postgres(engine)
    if os.environ.get("MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT") != "1":
        raise RuntimeError("Bootstrap PostgreSQL exige autorizacao offline explicita.")
    with engine.begin() as connection:
        configured = connection.execute(text("SHOW search_path")).scalar_one()
        if configured.replace(" ", "") != f"{schema},pg_catalog":
            raise RuntimeError("Engine PostgreSQL nao corresponde ao schema explicito.")
        identity = connection.execute(text("SELECT current_database()")).scalar_one()
        if identity != database:
            raise RuntimeError("Bootstrap conectado ao banco incorreto.")
        # Identifier is restricted above; neither URLs nor arbitrary SQL enter DDL.
        connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        schema_owner = connection.execute(
            text(
                "SELECT current_user = pg_get_userbyid(nspowner) "
                "FROM pg_namespace WHERE nspname=:schema"
            ),
            {"schema": schema},
        ).scalar_one()
        inspector = inspect(connection)
        if (
            not schema_owner
            or inspector.get_table_names(schema=schema)
            or (
                inspector.get_view_names(schema=schema)
                or inspector.get_sequence_names(schema=schema)
            )
        ):
            raise RuntimeError(
                "Bootstrap exige schema exclusivo vazio do proprietario."
            )
        connection.execute(text(f'REVOKE ALL ON SCHEMA "{schema}" FROM PUBLIC'))
        SQLModel.metadata.create_all(connection)
        connection.execute(
            text(f'REVOKE ALL ON ALL TABLES IN SCHEMA "{schema}" FROM PUBLIC')
        )
        connection.execute(
            text(f'REVOKE ALL ON ALL SEQUENCES IN SCHEMA "{schema}" FROM PUBLIC')
        )
        connection.execute(
            text(
                "CREATE TABLE _mapscout_schema (version integer PRIMARY KEY, "
                "models_hash text NOT NULL, schema_hash text NOT NULL)"
            )
        )
        connection.execute(
            text("INSERT INTO _mapscout_schema VALUES (2, :models, :schema)"),
            {
                "models": _assinatura_modelos(connection),
                "schema": _assinatura_schema(connection, schema),
            },
        )


def abrir_sessao(engine: Engine) -> Session:
    """Abre uma sessão de banco ligada à engine."""
    return Session(engine)
