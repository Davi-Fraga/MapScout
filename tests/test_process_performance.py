"""Medicoes locais descartaveis; nao representam SLA nem carga distribuida."""

from datetime import datetime
from pathlib import Path
from time import perf_counter
from uuid import UUID

import pytest
from sqlalchemy import insert, text
from sqlmodel import Session, SQLModel

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    Place,
    ProcessEvidenceRevision,
)
from mapscout.db.opportunity_discovery import BASE, consultar_descoberta
from mapscout.db.process_evidence import consultar_relatos
from mapscout.db.session import criar_engine
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.process_evidence import HUMAN_RULES_VERSION, ProcessContent
from mapscout.opportunities.process_rules import avaliar_processo, process_fingerprint
from mapscout.opportunities.schemas import RULES_VERSION


@pytest.mark.parametrize("leads", [1000, 10000])
@pytest.mark.parametrize("needs", [0, 2, 10])
def test_file_catalog_benchmark(tmp_path: Path, leads: int, needs: int) -> None:
    """Conta e pagina dados sinteticos, medindo base com ate100k relatos."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'load.db'}")
    SQLModel.metadata.create_all(engine)
    now = datetime(2026, 1, 1)
    content = ProcessContent(
        processo="Conferencia artificial",
        necessidade_relatada="Consolidacao declarada de pedidos",
        canal_fonte="telefone",
        servico_candidato="sistema_personalizado",
    )
    started = perf_counter()
    with Session(engine) as s:
        for start in range(0, leads, 1000):
            s.execute(
                insert(Place),
                [
                    {"place_id": f"load-{i}", "display_name": f"Artificial {i}"}
                    for i in range(start, min(leads, start + 1000))
                ],
            )
        s.commit()
        # Bulk insertion prepares fixtures only; public transactional writes are
        # measured separately in test_process_evidence.py.
        for start in range(0, leads, 100):
            revisions, assessments, opportunities = [], [], []
            for i in range(start, min(leads, start + 100)):
                for n in range(needs):
                    id = i * needs + n + 1
                    revisions.append(
                        {
                            "id": id,
                            "place_id": f"load-{i}",
                            "operacao": "registrar",
                            "request_id": str(UUID(int=id)),
                            "payload_hash": "a" * 64,
                            "autor": "fixture",
                            "conteudo_json": content.model_dump_json(),
                            "registrado_em": now,
                        }
                    )
                    snapshot = avaliar_processo(id, id, content, "fixture", now)
                    assessments.append(
                        {
                            "id": id,
                            "place_id": f"load-{i}",
                            "evidence_revision_id": id,
                            "rules_version": HUMAN_RULES_VERSION,
                            "input_hash": process_fingerprint(id, id, content),
                            "snapshot_json": snapshot.model_dump_json(),
                            "autor": "fixture",
                            "criado_em": now,
                        }
                    )
                    opportunities.append(
                        {
                            "id": id,
                            "assessment_id": id,
                            "tipo": "levantamento_sistema_sob_medida",
                        }
                    )
            if revisions:
                s.execute(insert(ProcessEvidenceRevision), revisions)
                s.execute(insert(OpportunityAssessment), assessments)
                s.execute(insert(LeadOpportunity), opportunities)
        s.commit()
        seed_ms = (perf_counter() - started) * 1000
        filters = DiscoveryFilters(origem_evidencia="relato_humano", pagina=2)
        started = perf_counter()
        catalog = consultar_descoberta(s, filters)
        catalog_ms = (perf_counter() - started) * 1000
        assert catalog.total == leads * needs
        started = perf_counter()
        page = consultar_relatos(s, "load-0", 1, 25)
        list_ms = (perf_counter() - started) * 1000
        assert page.total == needs
        params = {
            **filters.model_dump(),
            "version": RULES_VERSION,
            "human_version": HUMAN_RULES_VERSION,
        }
        plan = s.execute(
            text("EXPLAIN QUERY PLAN " + BASE + "SELECT COUNT(*) FROM filtered"), params
        ).all()
        assert any("INDEX" in str(row) for row in plan)
        assert not s.execute(text("PRAGMA foreign_key_check")).all()
        print(
            f"file leads={leads} needs={needs}: seed={seed_ms:.1f}ms "
            f"catalog={catalog_ms:.1f}ms heads={list_ms:.1f}ms "
            f"explain-indexes={sum('INDEX' in str(r) for r in plan)}"
        )
    engine.dispose()
