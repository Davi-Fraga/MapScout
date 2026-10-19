"""Migração mínima: adiciona colunas novas e normaliza dados existentes."""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlmodel import SQLModel


def garantir_colunas(engine: Engine) -> list[str]:
    """Adiciona por ALTER TABLE as colunas do modelo que faltam no banco existente."""
    inspetor = inspect(engine)
    adicionadas: list[str] = []

    for nome_tabela, tabela in SQLModel.metadata.tables.items():
        if not inspetor.has_table(nome_tabela):
            continue
        existentes = {coluna["name"] for coluna in inspetor.get_columns(nome_tabela)}
        for coluna in tabela.columns:
            if coluna.name in existentes:
                continue
            tipo = coluna.type.compile(engine.dialect)
            comando = f"ALTER TABLE {nome_tabela} ADD COLUMN {coluna.name} {tipo}"
            if (
                nome_tabela == "opportunity_assessments"
                and coluna.name == "evidence_revision_id"
            ):
                comando += " REFERENCES process_evidence_revisions(id)"
            with engine.begin() as conexao:
                conexao.execute(text(comando))
                if (
                    nome_tabela == "opportunity_assessments"
                    and coluna.name == "evidence_revision_id"
                ):
                    conexao.execute(
                        text(
                            "CREATE INDEX IF NOT EXISTS "
                            "ix_opportunity_assessments_evidence_revision_id "
                            "ON opportunity_assessments(evidence_revision_id)"
                        )
                    )
            adicionadas.append(f"{nome_tabela}.{coluna.name}")

    if inspetor.has_table("places"):
        with engine.begin() as conexao:
            conexao.execute(
                text(
                    "UPDATE places SET presence_level = 0 "
                    "WHERE (website_uri IS NULL OR website_uri = '') "
                    "AND presence_level IS NULL"
                )
            )

    return adicionadas
