"""Benchmark completo, pareado e instrumentacao separada, so em fixtures."""

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable
from statistics import median
from time import perf_counter
from typing import Any, cast

from sqlalchemy import event
from sqlmodel import Session
from tests import reference_quality_sql as baseline_udf
from tests.reference_quality_catalog import consultar_descoberta as reference_catalog

from mapscout.db import opportunity_sql as optimized_udf
from mapscout.db.opportunity_discovery import consultar_descoberta
from mapscout.opportunities.discovery import DiscoveryFilters, DiscoveryResponse

Reader = Callable[[Session, DiscoveryFilters], DiscoveryResponse]


def instalar(sessao: Session, original: bool) -> sqlite3.Connection:
    """Seleciona funcoes antigas/atuais explicitamente, sem listener global extra."""
    raw = sessao.connection().connection.driver_connection
    assert isinstance(raw, sqlite3.Connection)
    module = baseline_udf if original else optimized_udf
    module.registrar_hashes(raw, None)
    return raw


def comparar(sessao: Session, filtros: DiscoveryFilters) -> None:
    """Compara DTOs inteiros com SQL e UDFs originais congelados."""
    try:
        instalar(sessao, True)
        before = reference_catalog(sessao, filtros)
    finally:
        instalar(sessao, False)
    assert before == consultar_descoberta(sessao, filtros)


def medir(sessao: Session, filtros: DiscoveryFilters) -> dict[str, Any]:
    """Alterna tres leituras completas por versao e registra plano/calls separados."""
    start = perf_counter()
    readers: list[Reader] = [reference_catalog, consultar_descoberta]
    samples: list[list[float]] = [[], []]
    # Warm both versions once; acceptance timings never run under a profiler.
    for i, reader in enumerate(readers):
        instalar(sessao, i == 0)
        reader(sessao, filtros)
    outputs = []
    for iteration in range(3):
        for i in [0, 1] if iteration % 2 == 0 else [1, 0]:
            instalar(sessao, i == 0)
            t = perf_counter()
            result = readers[i](sessao, filtros)
            samples[i].append((perf_counter() - t) * 1000)
            outputs.append(result.model_dump_json())
    assert len(set(outputs)) == 1, "Resposta completa divergiu"
    measurement: dict[str, Any] = {
        "filters": filtros.model_dump(),
        "total": result.total,
        "distinct": result.leads_distintos,
        "page": result.pagina,
        "equivalent": True,
        "duration_seconds": perf_counter() - start,
    }
    for i, reader in enumerate(readers):
        version = "before" if i == 0 else "after"
        module = baseline_udf if i == 0 else optimized_udf
        raw = instalar(sessao, i == 0)
        calls: Counter[str] = Counter()
        elapsed: dict[str, float] = defaultdict(float)

        def wrap(
            name: str,
            fn: Callable[..., str | int | None],
            counts: Counter[str],
            times: dict[str, float],
        ) -> Callable[..., str | int | None]:
            def counted(*args: object) -> str | int | None:
                t = perf_counter()
                try:
                    return fn(*args)
                finally:
                    counts[name] += 1
                    times[name] += (perf_counter() - t) * 1000

            return counted

        functions: list[tuple[str, int, Callable[..., str | int | None]]] = [
            ("op_fingerprint_v3", 5, module.fingerprint_sql_v3),
            ("op_context", 4, module.contexto_hash),
            ("op_process_input", 4, module.process_input_sql),
            ("op_snapshot_quality", 3, module.snapshot_quality_sql),
            ("op_block_domain", 1, module.block_domain_sql),
            ("op_block_phone", 1, module.block_phone_sql),
        ]
        for name, arity, fn in functions:
            raw.create_function(
                name, arity, wrap(name, fn, calls, elapsed), deterministic=True
            )
        captured: list[tuple[str, object]] = []

        def capture(
            _c: object,
            _cursor: object,
            sql: str,
            params: object,
            *_args: object,
            statements: list[tuple[str, object]] = captured,
        ) -> None:
            statements.append((sql, params))

        bind = sessao.get_bind()
        event.listen(bind, "before_cursor_execute", capture)
        try:
            reader(sessao, filtros)
        finally:
            event.remove(bind, "before_cursor_execute", capture)
            instalar(sessao, i == 0)
        sql, params = captured[-1]
        plan = raw.execute(
            "EXPLAIN QUERY PLAN " + sql, cast(tuple[Any, ...], params)
        ).fetchall()
        measurement[version] = {
            "median_ms": median(samples[i]),
            "min_ms": min(samples[i]),
            "max_ms": max(samples[i]),
            "samples_ms": samples[i],
            "calls": dict(calls),
            "instrumented_udf_ms": dict(elapsed),
            "explain": plan,
        }
    instalar(sessao, False)
    measurement["ratio"] = median(samples[1]) / median(samples[0])
    measurement["instrumentation_note"] = (
        "UDF counters/timers collected in separate reads, not acceptance timings"
    )
    # Ensure the report can be persisted without custom object serialization.
    json.dumps(measurement)
    return measurement
