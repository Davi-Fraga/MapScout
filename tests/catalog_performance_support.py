"""Fixtures artificiais compartilhadas do benchmark corretivo."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import insert
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityHumanReview,
    Place,
    ProcessEvidenceRevision,
)
from mapscout.opportunities.process_evidence import HUMAN_RULES_VERSION, ProcessContent
from mapscout.opportunities.process_rules import avaliar_processo, process_fingerprint
from mapscout.opportunities.rules import avaliar_conjunto, contexto_hash, fingerprint
from mapscout.opportunities.schemas import RULES_VERSION


def preparar_catalogo(engine: Engine, volume: int, history: int, mixed: bool) -> None:
    """Cria somente dados artificiais em engine fornecido pelo teste."""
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
