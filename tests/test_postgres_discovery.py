"""Equivalencia de projecao entre SQLite e PostgreSQL artificiais."""

from collections.abc import Callable

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel
from tests import test_opportunity_batches as batch_cases
from tests import test_opportunity_history as history_cases
from tests import test_opportunity_quality as quality_cases
from tests import test_process_evidence as human_cases
from tests.test_opportunity_quality import TYPES, opportunity

from mapscout.db.models import Place
from mapscout.db.opportunity_discovery import consultar_descoberta, consultar_qualidade
from mapscout.db.repo import adicionar_blocklist
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.qualification import Decision
from mapscout.opportunities.quality import NextStep


def copy_fixture(source: Engine, target: Engine) -> None:
    """Copia somente linhas artificiais para o schema UUID da fixture PostgreSQL."""
    with source.connect() as source_conn, target.begin() as target_conn:
        for table in SQLModel.metadata.sorted_tables:
            rows = [dict(r) for r in source_conn.execute(table.select()).mappings()]
            if rows:
                target_conn.execute(table.insert(), rows)
                if "id" in table.c and all(isinstance(r["id"], int) for r in rows):
                    target_conn.execute(
                        text(
                            "SELECT setval("
                            "pg_get_serial_sequence(:table, 'id'), :id, true)"
                        ),
                        {"table": table.name, "id": max(r["id"] for r in rows)},
                    )


def test_all_types_catalog_and_detail_equivalence(
    postgres_engine: Engine,
    engine_memoria: Engine,
) -> None:
    with Session(engine_memoria) as s:
        for index, tipo in enumerate(TYPES):
            opportunity(s, tipo, f"fixture-{index}")
        s.commit()
    copy_fixture(engine_memoria, postgres_engine)
    filters = DiscoveryFilters(estado="todos", limite=100)
    with Session(engine_memoria) as reference, Session(postgres_engine) as actual:
        before = consultar_descoberta(reference, filters)
        after = consultar_descoberta(actual, filters)
        assert after == before
        assert after.total == 12
        for item in before.items:
            id = item.oportunidade.id
            assert consultar_qualidade(actual, id) == consultar_qualidade(reference, id)


@pytest.mark.parametrize("tipo", TYPES)
@pytest.mark.parametrize(
    "decision,step",
    [
        (None, "verificar"),
        ("confirmada", "considerar_abordagem"),
        ("descartada", "nao_abordar"),
        ("insuficiente", "qualificar"),
    ],
)
def test_existing_quality_cases_on_postgres(
    postgres_engine: Engine,
    tipo: str,
    decision: Decision | None,
    step: NextStep,
) -> None:
    with Session(postgres_engine) as s:
        quality_cases.test_pilot_48(s, tipo, decision, step)


@pytest.mark.parametrize(
    "case",
    [
        quality_cases.test_events_annulment_context_and_sql_paging,
        history_cases.test_logical_order_annulment_and_replay,
        history_cases.test_context_a_b_a_and_history,
        history_cases.test_pagination_reconciliation_readonly,
        history_cases.test_stale_intent_and_historical_events,
        history_cases.test_cross_opportunity_target_and_author_isolation,
        history_cases.test_blocklist_and_original_data_untouched,
        human_cases.test_isolation_history_and_a_b_a,
        human_cases.test_events_isolated_in_current_and_historical_catalog,
        human_cases.test_idempotent_replay_and_barrier,
        human_cases.test_blocklist_and_unknown_version,
        human_cases.test_catalog_pagination_sql_and_context,
        human_cases.test_paginated_revision_heads,
        batch_cases.test_uuid_recibo_resposta_perdida_e_barreira,
        batch_cases.test_restart_bloqueio_contexto_e_reuso,
    ],
)
def test_existing_history_cases_on_postgres(
    postgres_engine: Engine,
    case: Callable[[Session], None],
) -> None:
    with Session(postgres_engine) as s:
        case(s)


def test_catalog_snapshot_is_stable_during_concurrent_change(
    postgres_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import mapscout.db.postgres_discovery as adapter

    with Session(postgres_engine) as s:
        opportunity(s, "revisao_link_http404", "concurrent-fixture")
    with Session(postgres_engine) as s:
        before = consultar_descoberta(s, DiscoveryFilters())
    original = adapter.prepare_projection
    changed = False

    def prepare(session: Session, base: str, params: dict[str, object]) -> str:
        nonlocal changed
        sql = original(session, base, params)
        if not changed:
            with Session(postgres_engine) as writer:
                p = writer.get(Place, "concurrent-fixture")
                assert p is not None
                p.website_uri = "https://changed.example.invalid"
                writer.add(p)
                writer.commit()
            changed = True
        return sql

    monkeypatch.setattr(adapter, "prepare_projection", prepare)
    with Session(postgres_engine) as reader:
        reader.execute(text("SET TRANSACTION READ ONLY"))
        assert consultar_descoberta(reader, DiscoveryFilters()) == before
    with Session(postgres_engine) as reader:
        assert consultar_descoberta(reader, DiscoveryFilters()).total == 0


def test_filters_pages_and_unicode_match_sqlite(
    postgres_engine: Engine,
    engine_memoria: Engine,
) -> None:
    with Session(engine_memoria) as s:
        for i in range(31):
            o = opportunity(s, TYPES[i % 12], f"filter-{i}")
            p = s.get(Place, f"filter-{i}")
            assert p is not None and o.id is not None
            p.display_name = ["Árvore", "árvore", "ALFA", "alfa", "Zebra"][i % 5]
            p.cidade = "Cidade artificial A" if i % 2 else "Cidade artificial B"
            s.add(p)
            s.commit()
            if i % 3 == 0:
                quality_cases.review(s, o.id, "confirmada")
            elif i % 3 == 1:
                quality_cases.review(s, o.id, "descartada")
        adicionar_blocklist(s, motivo="Fixture artificial", place_id="filter-2")
        s.commit()
    copy_fixture(engine_memoria, postgres_engine)
    queries = [
        DiscoveryFilters(),
        DiscoveryFilters(pagina=2),
        DiscoveryFilters(pagina=9007199254740991),
        DiscoveryFilters(ordenacao="nome_asc"),
        DiscoveryFilters(busca="ÁRVORE", ordenacao="nome_asc"),
        DiscoveryFilters(busca="árvore", ordenacao="nome_asc"),
        DiscoveryFilters(busca="aLFa", cidade="Cidade artificial A"),
        DiscoveryFilters(servico="revisao_mobile"),
        DiscoveryFilters(familia="destino_digital"),
        DiscoveryFilters(tipo="levantamento_automacao_tarefa"),
        DiscoveryFilters(origem_evidencia="relato_humano"),
        DiscoveryFilters(disponibilidade_operacional="bloqueada"),
        DiscoveryFilters(qualificacao="descartada"),
        DiscoveryFilters(proximo_passo="considerar_abordagem"),
        DiscoveryFilters(evento_declarado="negocio_fechado"),
        DiscoveryFilters(cidade="Cidade inexistente"),
    ]
    with Session(engine_memoria) as reference, Session(postgres_engine) as actual:
        for filters in queries:
            assert consultar_descoberta(actual, filters) == consultar_descoberta(
                reference, filters
            )
