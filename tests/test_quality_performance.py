"""Comparacao pareada do SQL anterior e quality-v1 em bases artificiais."""

from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import UUID

import pytest
from sqlalchemy import insert, text
from sqlmodel import Session, SQLModel
from tests.reference_quality_catalog import BASE

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityHumanReview,
    Place,
    ProcessEvidenceRevision,
)
from mapscout.db.session import criar_engine
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.process_evidence import HUMAN_RULES_VERSION, ProcessContent
from mapscout.opportunities.process_rules import avaliar_processo, process_fingerprint
from mapscout.opportunities.rules import avaliar_conjunto, contexto_hash, fingerprint
from mapscout.opportunities.schemas import RULES_VERSION


def baseline_sql() -> str:
    """Reconstroi a consulta pre-Corte7 removendo somente as adicoes consultivas."""
    prefix, rest = BASE.split("), candidates AS MATERIALIZED (", 1)
    _, chains = rest.split("), chains(id,opportunity_id,root) AS (", 1)
    prefix = prefix.replace("records AS MATERIALIZED", "candidates AS MATERIALIZED")
    prefix = prefix.replace(
        " a.input_hash, r.id relato_revisao, COALESCE(r.raiz_id,r.id) relato_raiz,\n"
        " r.place_id relato_place,\n"
        " op_process_input(COALESCE(r.raiz_id,r.id),r.id,r.conteudo_json,r.operacao)\n"
        " relato_input,\n",
        "",
    ).replace(
        "op_process_input(COALESCE(r.raiz_id,r.id),r.id,r.conteudo_json,r.operacao)\n"
        " THEN 1",
        "op_process_input(COALESCE(r.raiz_id,r.id),r.id,r.conteudo_json,r.operacao)\n"
        " AND op_human_snapshot(a.snapshot_json,r.conteudo_json,"
        "COALESCE(r.raiz_id,r.id),r.id)=1\n THEN 1",
    )
    start = prefix.index(",\n op_snapshot_quality")
    end = prefix.index("\n FROM lead_opportunities", start)
    prefix = prefix[:start] + prefix[end:]
    chains = chains.split("), event_leaves AS MATERIALIZED", 1)[0]
    chains = chains.replace("l.id revisao_id,", "").replace(" OR c.compativel=0", "")
    chains = chains.replace(
        "), latest_roots AS MATERIALIZED (\n"
        " SELECT opportunity_id,MAX(root) root FROM chains GROUP BY opportunity_id\n",
        "",
    ).replace(
        " JOIN latest_roots lr ON lr.opportunity_id=ch.opportunity_id "
        "AND lr.root=ch.root\n",
        "",
    )
    chains = chains.replace(
        "), projected AS (",
        " AND ch.root=(SELECT MAX(ch2.root) FROM chains ch2 "
        "WHERE ch2.opportunity_id=ch.opportunity_id)\n), projected AS (",
    )
    prefix = prefix.replace(
        "p.enriquecido_em,p.has_mobile_viewport)\n THEN 1",
        "p.enriquecido_em,p.has_mobile_viewport,a.snapshot_json)\n THEN 1",
    )
    return (
        prefix
        + "), chains(id,opportunity_id,root) AS ("
        + chains
        + """
), filtered AS (
 SELECT * FROM projected WHERE (:estado='todos' OR (:estado='atual' AND atual=1)
 OR (:estado='obsoleta' AND atual=0))
 AND (:qualificacao IS NULL OR qualificacao=:qualificacao)
)
"""
    )


@pytest.mark.parametrize(
    "volume,history,mixed",
    [
        (1000, 0, False),
        (1000, 10, False),
        (1000, 100, False),
        (10000, 2, False),
        (1000, 10, True),
    ],
)
def test_paired_quality(tmp_path: Path, volume: int, history: int, mixed: bool) -> None:
    """Mede tres leituras por filtro e explica planos sem criar indices."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'paired.db'}")
    SQLModel.metadata.create_all(engine)
    now = datetime(2026, 1, 1)
    p = Place(
        place_id="fixture",
        display_name="Artificial",
        website_uri="https://instagram.com/artificial",
    )
    snapshot, digest = avaliar_conjunto(p).model_dump_json(), fingerprint(p)
    contexts: dict[int, str] = {}
    revisions, assessments, opportunities = [], [], []
    content = ProcessContent(
        processo="Processo artificial",
        necessidade_relatada="Necessidade declarada",
        canal_fonte="telefone",
        servico_candidato="sistema_personalizado",
    )
    for i in range(volume):
        human = mixed and i % 2 == 1
        version = HUMAN_RULES_VERSION if human else RULES_VERSION
        input_hash = process_fingerprint(i + 1, i + 1, content) if human else digest
        stored = (
            avaliar_processo(i + 1, i + 1, content, "fixture", now).model_dump_json()
            if human
            else snapshot
        )
        if human:
            revisions.append(
                dict(
                    id=i + 1,
                    place_id=f"bench-{i}",
                    operacao="registrar",
                    request_id=str(UUID(int=i + 1)),
                    payload_hash="a" * 64,
                    conteudo_json=content.model_dump_json(),
                    autor="fixture",
                    registrado_em=now,
                )
            )
        assessments.append(
            dict(
                id=i + 1,
                place_id=f"bench-{i}",
                rules_version=version,
                input_hash=input_hash,
                snapshot_json=stored,
                autor="fixture",
                criado_em=now,
                evidence_revision_id=i + 1 if human else None,
            )
        )
        opportunities.append(
            dict(
                id=i + 1,
                assessment_id=i + 1,
                tipo="levantamento_sistema_sob_medida"
                if human
                else "revisao_destino_social",
            )
        )
        contexts[i] = contexto_hash(i + 1, version, input_hash, i + 1)
    with Session(engine) as s:
        s.execute(
            insert(Place),
            [
                {
                    "place_id": f"bench-{i}",
                    "display_name": f"Artificial {i}",
                    "cidade": "A" if i % 10 else "B",
                    "website_uri": p.website_uri,
                }
                for i in range(volume)
            ],
        )
        if revisions:
            s.execute(insert(ProcessEvidenceRevision), revisions)
        s.execute(insert(OpportunityAssessment), assessments)
        s.execute(insert(LeadOpportunity), opportunities)
        s.commit()
        for start in range(0, volume, 100):
            reviews, events = [], []
            for i in range(start, min(volume, start + 100)):
                context = contexts[i]
                for h in range(history):
                    id = i * history + h + 1
                    common = dict(
                        id=id,
                        opportunity_id=i + 1,
                        request_id=str(UUID(int=id)),
                        payload_hash="a" * 64,
                        operacao="registrar",
                        contexto=context,
                        autor="fixture",
                        registrado_em=now,
                        observacao="Artificial",
                    )
                    reviews.append({**common, "decisao": "confirmada"})
                    events.append(
                        {**common, "tipo": "proposta_apresentada", "canal": "email"}
                    )
            if reviews:
                s.execute(insert(OpportunityHumanReview), reviews)
                s.execute(insert(OpportunityCommercialEvent), events)
        s.commit()
        for city, page in [(None, 2), ("B", 20)]:
            params = DiscoveryFilters(cidade=city, pagina=page).model_dump()
            params.update(version=RULES_VERSION, human_version=HUMAN_RULES_VERSION)
            suffix = """
 SELECT (SELECT COUNT(*) FROM filtered) total,id FROM filtered
 ORDER BY criado_em DESC,id DESC LIMIT :limite OFFSET (:pagina-1)*:limite
"""
            timings, results = [], []
            for sql in [baseline_sql(), BASE]:
                samples = []
                for _ in range(3):
                    t = perf_counter()
                    rows = s.execute(text(sql + suffix), params).all()
                    samples.append((perf_counter() - t) * 1000)
                timings.append(median(samples))
                results.append(rows)
            assert results[0] == results[1]
            plan = s.execute(text("EXPLAIN QUERY PLAN " + BASE + suffix), params).all()
            assert any("INDEX" in str(r) for r in plan)
            print(
                f"paired volume={volume} mixed={mixed} history/events={history} "
                f"city={city} "
                f"page={page}: before={timings[0]:.1f}ms after={timings[1]:.1f}ms "
                f"ratio={timings[1] / max(timings[0], 0.01):.2f}"
            )
    engine.dispose()
