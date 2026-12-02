"""Medicao local pareada de catalogo completo com historico artificial."""

import json
import os
from statistics import median
from time import perf_counter

from sqlalchemy.engine import Engine
from sqlmodel import Session
from tests.test_opportunity_quality import TYPES, opportunity, review
from tests.test_postgres_discovery import copy_fixture

from mapscout.db.opportunity_discovery import consultar_descoberta
from mapscout.opportunities.discovery import DiscoveryFilters


def test_full_catalog_mixed_1000(
    postgres_engine: Engine, engine_memoria: Engine
) -> None:
    with Session(engine_memoria) as s:
        for i in range(1000):
            o = opportunity(s, TYPES[i % len(TYPES)], f"benchmark-{i:04}")
            assert o.id is not None
            if i % 2 == 0:
                review(s, o.id, "confirmada" if i % 4 == 0 else "insuficiente")
    copy_fixture(engine_memoria, postgres_engine)
    cases = {
        "first": DiscoveryFilters(),
        "deep": DiscoveryFilters(pagina=40),
        "service": DiscoveryFilters(servico="automacao_processo"),
        "empty": DiscoveryFilters(cidade="Cidade artificial ausente"),
    }
    report: dict[str, object] = {"opportunities": 1000, "human_reviews": 500}
    for name, filters in cases.items():
        reference = None
        for label, engine in [
            ("sqlite", engine_memoria),
            ("postgres", postgres_engine),
        ]:
            times = []
            for iteration in range(4):
                start = perf_counter()
                with Session(engine) as s:
                    result = consultar_descoberta(s, filters)
                elapsed = (perf_counter() - start) * 1000
                if iteration:
                    times.append(elapsed)
                if reference is None:
                    reference = result
                assert result == reference
            report[f"{name}_{label}"] = {
                "median_ms": round(median(times), 3),
                "range_ms": [round(min(times), 3), round(max(times), 3)],
                "reads": len(times),
            }
    output = os.environ.get("MAPSCOUT_BENCHMARK_OUTPUT")
    if output:
        with open(output, "x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    print(json.dumps(report))
