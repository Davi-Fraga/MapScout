"""Medicoes locais em arquivos SQLite descartaveis, sem garantia de SLA."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from time import perf_counter, sleep

import pytest
from sqlalchemy import event
from sqlmodel import Session

from mapscout.db.models import Place
from mapscout.db.opportunities import avaliar_lead
from mapscout.db.opportunity_batches import admitir
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.session import criar_engine, criar_tabelas
from mapscout.opportunities.batch import BatchRequest
from mapscout.web.queries import filtrar_leads

pytestmark = pytest.mark.usefixtures("rede_externa_bloqueada")


@pytest.mark.parametrize("n", [1000, 10000])
def test_benchmark_selecao(tmp_path: Path, n: int) -> None:
    """Mede selecao compartilhada/cobertura completa sem truncar candidatos."""
    path = tmp_path / "selecao.db"
    engine = criar_engine(f"sqlite:///{path}")
    criar_tabelas(engine)
    with Session(engine) as s:
        s.add_all(
            [
                Place(
                    place_id=f"selecao-{i}",
                    display_name=f"Empresa {i}",
                    cidade="Teste",
                    score=0,
                    website_uri=f"https://empresa-{i}.example",
                    website_status_code=200,
                    presence_level=8,
                    has_mobile_viewport=False,
                    enriquecido_em=datetime(2026, 10, 8),
                )
                for i in range(n)
            ]
        )
        s.commit()
        for i in range(10):
            avaliar_lead(s, f"selecao-{i}", "admin")
        queries: list[tuple[str, object]] = []

        def capturar(
            conn: object, cursor: object, statement: str, params: object, *args: object
        ) -> None:
            if statement.startswith("SELECT"):
                queries.append((statement, params))

        event.listen(engine, "before_cursor_execute", capturar)
        start = perf_counter()
        itens, total = filtrar_leads(s, cidade="Teste", limite=None)
        r = cobertura(s, [i["place"].place_id for i in itens])
        duracao = perf_counter() - start
        event.remove(engine, "before_cursor_execute", capturar)
        assert total == r.total == n and not r.executavel and r.items == []
        assert r.contagens["atual"] == 10
        assert r.contagens["nunca_avaliado"] == n - 10
        ranking = next((sql, params) for sql, params in queries if "row_number" in sql)
        assert isinstance(ranking[1], tuple)
        with engine.connect() as conn:
            plano = conn.exec_driver_sql(
                "EXPLAIN QUERY PLAN " + ranking[0], ranking[1]
            ).all()
        print(
            f"BENCH selecao={n} cobertura_ms={duracao * 1000:.2f} "
            f"SELECTs={len(queries)} bytes={path.stat().st_size}"
        )
        print(f"EXPLAIN selecao={n} {plano}")
    engine.dispose()


def test_contencao_e_get_durante_reserva(tmp_path: Path) -> None:
    """GET continua leitura; admissao aguarda reserva real de outra conexao."""
    from uuid import uuid4

    engine = criar_engine(f"sqlite:///{tmp_path / 'reserva.db'}")
    criar_tabelas(engine)
    with Session(engine) as s:
        s.add(Place(place_id="a", display_name="Teste"))
        s.commit()
        previa = cobertura(s, ["a"])
        assert previa.hash_previa
        dados = BatchRequest(
            request_id=uuid4(),
            place_ids=["a"],
            confirmar=True,
            hash_previa=previa.hash_previa,
            rules_version=previa.rules_version,
        )

    def admissao() -> tuple[int, bool]:
        with Session(engine) as s:
            return admitir(s, dados, "admin", "p")

    with engine.connect() as reserva, ThreadPoolExecutor(1) as pool:
        reserva.exec_driver_sql("BEGIN IMMEDIATE")
        start = perf_counter()
        future = pool.submit(admissao)
        with Session(engine) as s:
            read_start = perf_counter()
            assert cobertura(s, dados.place_ids).total == 1
            leitura = perf_counter() - read_start
        sleep(0.12)
        assert not future.done()
        reserva.rollback()
        assert future.result()[1]
        espera = perf_counter() - start
    print(f"BENCH reserva_ms={espera * 1000:.2f} GET_ms={leitura * 1000:.2f}")
    engine.dispose()


def test_cobertura_historico_extenso(tmp_path: Path) -> None:
    """Hidrata apenas assessment escolhido, preservando1000 registros anteriores."""
    from mapscout.db.models import OpportunityAssessment
    from mapscout.opportunities.rules import avaliar

    engine = criar_engine(f"sqlite:///{tmp_path / 'historico.db'}")
    criar_tabelas(engine)
    with Session(engine) as s:
        p = Place(place_id="a", display_name="Teste")
        s.add(p)
        s.commit()
        atual = avaliar_lead(s, "a", "original")
        s.add_all(
            [
                OpportunityAssessment(
                    place_id="a",
                    rules_version="http404-v1",
                    input_hash=f"{i:064x}",
                    snapshot_json=avaliar(p).model_dump_json(),
                    autor="historico",
                )
                for i in range(1000)
            ]
        )
        s.commit()
        start = perf_counter()
        r = cobertura(s, ["a"])
        duracao = perf_counter() - start
        assert r.contagens["atual"] == 1
        assert s.get(OpportunityAssessment, atual.id).autor == "original"  # type: ignore[union-attr]
        print(f"BENCH historico1000_ms={duracao * 1000:.2f}")
    engine.dispose()
