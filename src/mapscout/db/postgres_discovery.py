"""Read-only PostgreSQL bridge for the authoritative discovery SQL projection.

Pure SQLite UDFs run once per selected persisted input in Python. Their ephemeral
results travel as a bound JSON recordset; filters, chains, counts and LIMIT remain
in BASE. Preparation costs O(n) time/memory, not just the returned page size.
The caller's transaction must use REPEATABLE READ (or SERIALIZABLE) so both reads
observe the same snapshot. No DDL, temporary tables, extensions or writes occur.
"""

import json
import re
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlmodel import Session

from mapscout.db.opportunity_sql import (
    block_domain_sql,
    block_phone_sql,
    fingerprint_sql_v3,
    process_input_sql,
    snapshot_quality_sql,
)
from mapscout.opportunities.rules import contexto_hash

_RECORDSET = """prepared AS MATERIALIZED (
 SELECT * FROM jsonb_to_recordset(CAST(:discovery_inputs AS jsonb)) AS d(
 id bigint, meta jsonb, entrada text, contexto text,
 block_domain text, block_phone text)
), """


def ascii_lower(sql: str) -> str:
    """Conserva lower ASCII e ordenacao binaria do SQLite para nomes Unicode."""
    return re.sub(
        r"lower\(([^()]*)\)",
        lambda m: (
            "translate(" + m[1] + ", 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
            "'abcdefghijklmnopqrstuvwxyz') COLLATE \"C\""
        ),
        sql,
    )


def _functions(sql: str, replacements: dict[str, str]) -> str:
    """Replace only balanced calls in our trusted SQL, never parameter values."""
    for name, replacement in replacements.items():
        while (match := re.search(r"\b" + name + r"\(", sql)) is not None:
            end, depth = match.end(), 1
            while depth:
                depth += (sql[end] == "(") - (sql[end] == ")")
                end += 1
            sql = sql[: match.start()] + replacement + sql[end:]
    return sql


def _text_parameters(sql: str) -> str:
    """Give nullable psycopg parameters explicit types at every occurrence."""
    return re.sub(
        r":([a-z_]+)\b",
        lambda m: (
            m[0]
            if m[1] in {"pagina", "limite", "quality_id", "discovery_inputs"}
            else f"CAST({m[0]} AS text)"
        ),
        sql,
    )


def prepare_projection(session: Session, base: str, params: dict[str, Any]) -> str:
    """Prepare bound UDF values in the same snapshot and translate BASE syntax."""
    if session.connection().get_isolation_level() not in {
        "REPEATABLE READ",
        "SERIALIZABLE",
    }:
        raise RuntimeError("PostgreSQL discovery requires REPEATABLE READ")
    # Reuse BASE's exact early selection (including the optional quality ID).
    raw = base.split(", inputs AS MATERIALIZED", 1)[0]
    raw = _functions(raw, {"op_snapshot_quality": "a.snapshot_json"})
    block_start = raw.index(" CASE WHEN EXISTS(SELECT 1 FROM blocklist)")
    block_end = raw.index(" END bloqueio_id", block_start) + len(" END bloqueio_id")
    raw = raw[:block_start] + " p.national_phone_number" + raw[block_end:]
    rows = session.execute(
        text(_text_parameters(ascii_lower(raw + " SELECT * FROM selected"))), params
    ).mappings()
    prepared = []
    # Shared inputs (multiple opportunity types/assessments) are hashed once.
    fingerprints: dict[tuple[Any, ...], str] = {}
    processes: dict[tuple[Any, ...], str] = {}
    domains: dict[str | None, str | None] = {}
    phones: dict[str | None, str | None] = {}
    for row in rows:
        if row["evidence_revision_id"] is None:
            date = row["enriquecido_em"]
            fields = (
                row["website_uri"],
                row["website_status_code"],
                row["presence_level"],
                date.isoformat() if isinstance(date, datetime) else date,
                None
                if row["has_mobile_viewport"] is None
                else int(row["has_mobile_viewport"]),
            )
            if fields not in fingerprints:
                fingerprints[fields] = fingerprint_sql_v3(*fields)
            entrada = fingerprints[fields]
            context_input = entrada
        else:
            human_fields = (
                row["relato_raiz"],
                row["relato_revisao"],
                row["conteudo_json"],
                row["relato_operacao"],
            )
            if human_fields not in processes:
                processes[human_fields] = process_input_sql(*human_fields)
            entrada = processes[human_fields]
            head = (
                row["relato_raiz"],
                row["head_id"],
                row["head_conteudo"],
                row["head_operacao"],
            )
            if head not in processes:
                processes[head] = process_input_sql(*head)
            context_input = (
                entrada if row["head_id"] == row["relato_revisao"] else processes[head]
            )
        url, phone = row["website_uri"], row["national_phone_number"]
        if url not in domains:
            domains[url] = block_domain_sql(url)
        if phone not in phones:
            phones[phone] = block_phone_sql(phone)
        prepared.append(
            dict(
                id=row["id"],
                meta=json.loads(
                    snapshot_quality_sql(row["rules_version"], row["meta"], row["tipo"])
                ),
                entrada=entrada,
                contexto=contexto_hash(
                    row["assessment_id"],
                    row["rules_version"],
                    context_input,
                    row["ultimo"],
                ),
                block_domain=domains[url],
                block_phone=phones[phone],
            )
        )
    params["discovery_inputs"] = json.dumps(prepared)
    sql = base.replace("WITH RECURSIVE ", "WITH RECURSIVE " + _RECORDSET, 1)
    sql = sql.replace(
        "FROM lead_opportunities o JOIN",
        "FROM lead_opportunities o JOIN prepared d ON d.id=o.id JOIN",
        1,
    )
    sql = sql.replace(
        "p.has_mobile_viewport,",
        "p.has_mobile_viewport,d.entrada prepared_entrada,"
        "d.contexto prepared_contexto,",
        1,
    )
    sql = _functions(
        sql,
        {
            "op_snapshot_quality": "d.meta",
            "op_block_domain": "d.block_domain",
            "op_block_phone": "d.block_phone",
            "op_fingerprint_v3": "prepared_entrada",
            "op_process_input": "prepared_entrada",
            "op_context": "prepared_contexto",
        },
    )
    sql = re.sub(
        r"json_extract\(meta,'\$\.([a-z]+)'\)",
        lambda m: (
            f"CAST(meta->>'{m[1]}' AS bigint)"
            if m[1] in {"valido", "contradicao", "raiz", "revisao"}
            else f"(meta->>'{m[1]}')"
        ),
        sql,
    )
    sql = sql.replace("resultado_terminal=1", "resultado_terminal")
    sql = sql.replace("evento_filtrado=1", "evento_filtrado")
    return _text_parameters(ascii_lower(sql))


EVENTS = """
 COALESCE((SELECT CAST(json_agg(json_build_object('id',e.id,'tipo',e.tipo,
 'registrado_em',to_char(e.registrado_em,'YYYY-MM-DD HH24:MI:SS.US'))
 ORDER BY e.id) AS text) FROM event_leaves e WHERE e.opportunity_id=q.id
 AND q.atual=1 AND q.compativel=1 AND e.contexto=q.contexto),'[]')
"""
