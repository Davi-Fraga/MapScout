"""Validação de schema antes do startup, sem preparar ou corrigir o banco."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import SQLModel

from mapscout.db.session import criar_engine

ORIENTACAO = (
    "Prepare o SQLite explicitamente com 'mapscout preparar-banco' antes de iniciar. "
    "Banco existente exige preservação prévia e atualização expressamente autorizada."
)


def validar_banco_preparado(engine: Engine) -> None:
    """Exige tabelas, colunas, chaves primárias e referências já preparadas.

    SQLite em arquivo é inspecionado por outra engine em mode=ro, sem conectar a
    engine operacional ou criar arquivo ausente. Engines em memória e outros
    dialetos usam sua conexão existente, apenas com consultas de introspecção.
    Não verifica índices, CHECKs ou equivalência completa de tipos/defaults.

    Args:
        engine: Engine que será usada pela aplicação.

    Raises:
        RuntimeError: Banco ausente, ilegível ou sem o schema necessário.
    """
    if engine.dialect.name == "postgresql":
        from mapscout.db.session import validar_schema_postgres

        with engine.connect() as connection, connection.begin():
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            validar_schema_postgres(connection)
        return
    leitura = engine
    url = engine.url
    if url.get_backend_name() == "sqlite":
        database = url.database
        memoria = (
            database in {None, "", ":memory:"} or url.query.get("mode") == "memory"
        )
        if not memoria:
            assert database is not None
            if url.query.get("uri") == "true" and database.startswith("file:"):
                database = url2pathname(urlsplit(database).path)
            path = Path(database).absolute()
            if not path.is_file():
                raise RuntimeError(f"SQLite ausente ou não regular. {ORIENTACAO}")
            leitura = criar_engine(f"sqlite:///{path.as_uri()}?mode=ro&uri=true")
    try:
        with leitura.connect() as connection:
            inspector = inspect(connection)
            tables = set(inspector.get_table_names())
            for table in SQLModel.metadata.sorted_tables:
                if table.name not in tables:
                    raise RuntimeError(
                        f"Schema incompatível: tabela {table.name} ausente. "
                        f"{ORIENTACAO}"
                    )
                columns = {c["name"] for c in inspector.get_columns(table.name)}
                primary = inspector.get_pk_constraint(table.name)["constrained_columns"]
                expected_primary = [c.name for c in table.primary_key.columns]
                expected_keys = {
                    (
                        tuple(c.parent.name for c in fk.elements),
                        fk.referred_table.name,
                        tuple(c.column.name for c in fk.elements),
                    )
                    for fk in table.foreign_key_constraints
                }
                keys = {
                    (
                        tuple(fk["constrained_columns"]),
                        fk["referred_table"],
                        tuple(fk["referred_columns"]),
                    )
                    for fk in inspector.get_foreign_keys(table.name)
                }
                if (
                    not set(table.columns.keys()).issubset(columns)
                    or primary != expected_primary
                    or not expected_keys.issubset(keys)
                ):
                    raise RuntimeError(
                        f"Schema incompatível na tabela {table.name}. {ORIENTACAO}"
                    )
    except SQLAlchemyError:
        raise RuntimeError(f"Banco ilegível ou incompatível. {ORIENTACAO}") from None
    finally:
        if leitura is not engine:
            leitura.dispose()
