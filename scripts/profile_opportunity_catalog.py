"""Perfila catalogo completo somente em SQLite temporario com dados artificiais."""

import argparse
import json
import os
import platform
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlmodel import Session
from tests.catalog_benchmark import medir
from tests.catalog_performance_support import preparar_catalogo

from mapscout.db.session import criar_engine
from mapscout.opportunities.discovery import DiscoveryFilters


def main() -> None:
    """Cria bases descartaveis e escreve somente um relatorio no destino explicito."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--include-100k", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Destino ja existe; escolha outro arquivo para nao sobrescrever")
    scenarios = [
        (1000, 0, False),
        (1000, 10, False),
        (1000, 100, False),
        (1000, 10, True),
        (1000, 100, True),
        (10000, 2, True),
        (20000, 2, True),
    ]
    if args.include_100k:
        scenarios.append((100000, 2, True))
    report: dict[str, object] = {
        "python": sys.version,
        "platform": platform.platform(),
        "sqlite": sqlite3.sqlite_version,
        "data": "exclusively artificial; ephemeral SQLite; no external services",
        "scenarios": [],
    }
    results = []
    start = perf_counter()
    temporary_root = Path(__file__).resolve().parents[1] / ".pytest_cache"
    temporary_root.mkdir(exist_ok=True)
    for volume, history, mixed in scenarios:
        with TemporaryDirectory(prefix="mapscout-catalog-", dir=temporary_root) as tmp:
            engine = criar_engine(f"sqlite:///{Path(tmp) / 'artificial.db'}")
            t = perf_counter()
            preparar_catalogo(engine, volume, history, mixed)
            setup_seconds = perf_counter() - t
            try:
                with Session(engine) as session:
                    session.connection().exec_driver_sql("PRAGMA query_only=ON")
                    for city in [None, "B"]:
                        for page in [1, max(1, volume // (250 if city else 25))]:
                            result = medir(
                                session, DiscoveryFilters(cidade=city, pagina=page)
                            )
                            result.update(
                                volume=volume,
                                history=history,
                                mixed=mixed,
                                setup_seconds=setup_seconds,
                            )
                            results.append(result)
                            print(
                                f"{volume=} {history=} {mixed=} {city=} {page=} "
                                f"{result['before']['median_ms']:.1f} -> "
                                f"{result['after']['median_ms']:.1f}ms "
                                f"ratio={result['ratio']:.2f}",
                                flush=True,
                            )
                            report["scenarios"] = results
                            report["duration_seconds"] = perf_counter() - start
                            args.output.parent.mkdir(parents=True, exist_ok=True)
                            args.output.write_text(
                                json.dumps(report, indent=2), encoding="utf-8"
                            )
                    # Filter/quality facts must remain independent of pagination.
                    for filters in [
                        DiscoveryFilters(evento_declarado="proposta_apresentada"),
                        DiscoveryFilters(
                            proximo_passo="considerar_abordagem",
                            familia="sistemas_personalizados",
                        ),
                    ]:
                        result = medir(session, filters)
                        result.update(
                            volume=volume,
                            history=history,
                            mixed=mixed,
                            setup_seconds=setup_seconds,
                        )
                        results.append(result)
                        print(
                            f"{volume=} {history=} {mixed=} {filters=} "
                            f"{result['before']['median_ms']:.1f} -> "
                            f"{result['after']['median_ms']:.1f}ms",
                            flush=True,
                        )
                        report["scenarios"] = results
                        report["duration_seconds"] = perf_counter() - start
                        args.output.write_text(
                            json.dumps(report, indent=2), encoding="utf-8"
                        )
            finally:
                engine.dispose()


if __name__ == "__main__":
    main()
