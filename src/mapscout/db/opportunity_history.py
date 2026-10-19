"""Historicos humanos append-only sob a reserva SQLite compartilhada."""

import hashlib
import math
from typing import cast
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError
from sqlmodel import Session, col, select

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityHumanReview,
    Place,
)
from mapscout.db.opportunities import _atual, _escrita, _lead
from mapscout.db.opportunity_discovery import consultar_qualidade
from mapscout.opportunities.qualification import (
    CommercialEventRequest,
    HistoricalOpportunities,
    HistoricalOpportunity,
    HistoryPage,
    HistoryRecord,
    HumanReviewRequest,
    TrackingResponse,
)
from mapscout.opportunities.rules import contexto_hash, fingerprint
from mapscout.opportunities.schemas import ler_snapshot

Row = OpportunityHumanReview | OpportunityCommercialEvent


def _context(sessao: Session, id: int) -> tuple[OpportunityAssessment, str, bool]:
    opportunity = sessao.get(LeadOpportunity, id, populate_existing=True)
    if opportunity is None:
        raise HTTPException(404, "Oportunidade nao encontrada.")
    assessment = sessao.get(OpportunityAssessment, opportunity.assessment_id)
    if assessment is None:
        raise HTTPException(404, "Avaliacao nao encontrada.")
    place = _lead(sessao, assessment.place_id)
    if assessment.evidence_revision_id is not None:
        from mapscout.db.models import ProcessEvidenceRevision
        from mapscout.db.process_evidence import head, human_current
        from mapscout.opportunities.process_evidence import (
            ProcessContent,
            canonical_hash,
        )
        from mapscout.opportunities.process_rules import process_fingerprint

        revision = sessao.get(ProcessEvidenceRevision, assessment.evidence_revision_id)
        if (
            revision is None
            or revision.id is None
            or revision.place_id != assessment.place_id
        ):
            raise HTTPException(409, "Vinculo de relato incompatível.")
        raiz = revision.raiz_id or revision.id
        ponta = head(sessao, raiz)
        digest = (
            process_fingerprint(
                raiz,
                ponta.id or 0,
                ProcessContent.model_validate_json(ponta.conteudo_json),
            )
            if ponta.conteudo_json
            else canonical_hash([raiz, ponta.id, ponta.operacao])
        )
        latest_human = sessao.exec(
            select(OpportunityAssessment)
            .join(
                ProcessEvidenceRevision,
                col(OpportunityAssessment.evidence_revision_id)
                == col(ProcessEvidenceRevision.id),
            )
            .where(
                (col(ProcessEvidenceRevision.id) == raiz)
                | (col(ProcessEvidenceRevision.raiz_id) == raiz)
            )
            .order_by(col(OpportunityAssessment.id).desc())
        ).first()
        return (
            assessment,
            contexto_hash(
                assessment.id or 0,
                assessment.rules_version,
                digest,
                latest_human.id or 0 if latest_human else 0,
            ),
            human_current(sessao, assessment),
        )
    latest = sessao.exec(
        select(OpportunityAssessment)
        .where(
            col(OpportunityAssessment.place_id) == place.place_id,
            col(OpportunityAssessment.evidence_revision_id).is_(None),
        )
        .order_by(col(OpportunityAssessment.id).desc())
    ).first()
    assert assessment.id is not None
    token = contexto_hash(
        assessment.id,
        assessment.rules_version,
        fingerprint(place),
        latest.id if latest and latest.id else 0,
    )
    return assessment, token, _atual(assessment, place)


def _records(
    rows: list[Row],
    assessment: OpportunityAssessment,
    token: str,
    atual: bool,
) -> list[HistoryRecord]:
    roots: dict[int, int] = {}
    replaced = {row.alvo_id for row in rows if row.alvo_id is not None}
    result = []
    for row in rows:
        assert row.id is not None
        root = roots[row.alvo_id] if row.alvo_id is not None else row.id
        roots[row.id] = root
        result.append(
            HistoryRecord.model_validate(
                {
                    **row.model_dump(exclude={"payload_hash"}),
                    "assessment_id": assessment.id,
                    "place_id": assessment.place_id,
                    "raiz_id": root,
                    "vigente": row.id not in replaced and row.operacao != "anular",
                    "historico": not atual or row.contexto != token,
                }
            )
        )
    return result


def _page(records: list[HistoryRecord], pagina: int, tamanho: int) -> HistoryPage:
    paginas = max(1, math.ceil(len(records) / tamanho))
    pagina = min(pagina, paginas)
    ordered = list(reversed(records))
    return HistoryPage(
        items=ordered[(pagina - 1) * tamanho : pagina * tamanho],
        total=len(records),
        pagina=pagina,
        paginas=paginas,
    )


def consultar_acompanhamento(
    sessao: Session,
    id: int,
    autor: str,
    *,
    pagina_revisoes: int = 1,
    pagina_eventos: int = 1,
    tamanho: int = 25,
    request_id: UUID | None = None,
) -> TrackingResponse:
    """Consulta projecao completa, paginas e recibo do autor sem escrever."""
    assessment, token, atual = _context(sessao, id)
    reviews = _records(
        list(
            sessao.exec(
                select(OpportunityHumanReview)
                .where(col(OpportunityHumanReview.opportunity_id) == id)
                .order_by(col(OpportunityHumanReview.id))
            ).all()
        ),
        assessment,
        token,
        atual,
    )
    events = _records(
        list(
            sessao.exec(
                select(OpportunityCommercialEvent)
                .where(col(OpportunityCommercialEvent.opportunity_id) == id)
                .order_by(col(OpportunityCommercialEvent.id))
            ).all()
        ),
        assessment,
        token,
        atual,
    )
    # The newest logical root wins, even if its leaf is annulled/historical.
    last_root = max((r.raiz_id for r in reviews), default=0)
    current = next((r for r in reversed(reviews) if r.raiz_id == last_root), None)
    if current and (not current.vigente or current.historico):
        current = None
    reconciled = next(
        (
            r
            for r in reviews + events
            if str(r.request_id) == str(request_id) and r.autor == autor
        ),
        None,
    )
    assert assessment.id is not None
    try:
        snapshot = ler_snapshot(assessment.rules_version, assessment.snapshot_json)
    except (ValidationError, ValueError):
        snapshot = None
    incompatible = snapshot is None
    return TrackingResponse(
        opportunity_id=id,
        assessment_id=assessment.id,
        place_id=assessment.place_id,
        contexto=token,
        atual=atual,
        snapshot=snapshot if not incompatible else None,
        incompatibilidade=incompatible,
        qualificacao=current,
        revisoes=_page(reviews, pagina_revisoes, tamanho),
        eventos=_page(events, pagina_eventos, tamanho),
        reconciliado=reconciled,
        qualidade=consultar_qualidade(sessao, id),
    )


def registrar_acompanhamento(
    sessao: Session,
    id: int,
    autor: str,
    dados: HumanReviewRequest | CommercialEventRequest,
) -> HistoryRecord:
    """Insere/reproduz recibo atomicamente, impedindo bifurcacao de correcoes."""
    model = (
        OpportunityHumanReview
        if isinstance(dados, HumanReviewRequest)
        else OpportunityCommercialEvent
    )
    digest = hashlib.sha256(dados.model_dump_json().encode()).hexdigest()
    with _escrita(sessao):
        replay = cast(
            Row | None,
            sessao.exec(
                select(model).where(
                    col(model.autor) == autor,
                    col(model.request_id) == str(dados.request_id),
                )
            ).first(),
        )
        if replay:
            if replay.opportunity_id != id or replay.payload_hash != digest:
                raise HTTPException(
                    409, "UUID ja utilizada para outra intencao/payload."
                )
            result = consultar_acompanhamento(
                sessao, id, autor, request_id=dados.request_id
            ).reconciliado
            assert result is not None
            return result
        # A UUID denotes one action, even across the two histories.
        other = (
            OpportunityCommercialEvent
            if model is OpportunityHumanReview
            else OpportunityHumanReview
        )
        if sessao.exec(
            select(other).where(
                col(other.autor) == autor,
                col(other.request_id) == str(dados.request_id),
            )
        ).first():
            raise HTTPException(409, "UUID ja utilizada para outra acao.")
        _assessment, token, atual = _context(sessao, id)
        if token != dados.contexto:
            raise HTTPException(409, "Contexto alterado. Consulte antes de salvar.")
        target: Row | None = None
        if dados.alvo_id is not None:
            target = cast(
                Row | None, sessao.get(model, dados.alvo_id, populate_existing=True)
            )
            if target is None or target.opportunity_id != id:
                raise HTTPException(
                    404, "Registro alvo nao encontrado nesta oportunidade."
                )
            if (
                target.operacao == "anular"
                or sessao.exec(
                    select(model).where(col(model.alvo_id) == target.id)
                ).first()
            ):
                raise HTTPException(
                    409, "Registro substituido/anulado. Consulte a ponta vigente."
                )
        historical = not atual or (target is not None and target.contexto != token)
        if (
            isinstance(dados, HumanReviewRequest)
            and dados.operacao == "registrar"
            and not atual
        ):
            raise HTTPException(409, "Nova qualificacao exige avaliacao atual.")
        if historical and not dados.confirmar_historico:
            raise HTTPException(409, "Confirme explicitamente a atribuicao historica.")
        common = dados.model_dump(
            mode="json", exclude={"confirmar", "confirmar_historico"}
        )
        # Corrections retain the original epoch, not a new technical validation.
        if target is not None:
            common["contexto"] = target.contexto
        row = model.model_validate(
            {**common, "opportunity_id": id, "autor": autor, "payload_hash": digest}
        )
        sessao.add(row)
        sessao.flush()
        result = consultar_acompanhamento(
            sessao, id, autor, request_id=dados.request_id
        ).reconciliado
        assert result is not None
        return result


def consultar_historico_oportunidades(
    sessao: Session,
    place_id: str,
    pagina: int,
    tamanho: int,
) -> HistoricalOpportunities:
    """Consulta referencias antigas em paginas sem gerar novas oportunidades."""
    place: Place = _lead(sessao, place_id)
    rows = sessao.exec(
        select(LeadOpportunity, OpportunityAssessment)
        .join(
            OpportunityAssessment,
            col(LeadOpportunity.assessment_id) == col(OpportunityAssessment.id),
        )
        .where(col(OpportunityAssessment.place_id) == place_id)
        .order_by(col(LeadOpportunity.id).desc())
    ).all()
    paginas = max(1, math.ceil(len(rows) / tamanho))
    pagina = min(pagina, paginas)
    return HistoricalOpportunities(
        items=[
            HistoricalOpportunity(
                id=o.id,
                assessment_id=a.id,
                criado_em=a.criado_em,
                atual=_atual(a, place, sessao),
                tipo=o.tipo,
            )
            for o, a in rows[(pagina - 1) * tamanho : pagina * tamanho]
            if o.id is not None and a.id is not None
        ],
        total=len(rows),
        pagina=pagina,
        paginas=paginas,
    )
