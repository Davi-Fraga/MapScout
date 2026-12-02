"""Relatos e avaliacoes humanas sob a reserva transacional SQLite existente."""

import math
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlmodel import Session, col, select

from mapscout.db.models import LeadOpportunity, OpportunityAssessment
from mapscout.db.models import ProcessEvidenceRevision as Revision
from mapscout.db.repo import esta_bloqueado
from mapscout.opportunities.process_evidence import (
    HUMAN_RULES_VERSION,
    HumanProcessSnapshot,
    ProcessContent,
    ProcessEvaluationRequest,
    ProcessPage,
    ProcessRecord,
    ProcessRequest,
    canonical_hash,
)
from mapscout.opportunities.process_rules import avaliar_processo, process_fingerprint
from mapscout.opportunities.schemas import AssessmentResponse, ler_snapshot


def root(sessao: Session, id: int) -> Revision:
    """Exige uma raiz real, nunca barreira de admissao ou revisao avulsa."""
    row = sessao.get(Revision, id, populate_existing=True)
    if row is None or row.operacao != "registrar" or row.raiz_id is not None:
        raise HTTPException(404, "Relato nao encontrado.")
    return row


def head(sessao: Session, id: int) -> Revision:
    """Resolve ponta de toda a cadeia, inclusive anulacao terminal."""
    original = root(sessao, id)
    row = sessao.exec(
        select(Revision)
        .where((col(Revision.id) == original.id) | (col(Revision.raiz_id) == id))
        .order_by(col(Revision.id).desc())
    ).first()
    assert row is not None
    return row


def process_context(row: Revision) -> str:
    """Identifica a ponta sem armazenar texto no cliente."""
    return canonical_hash([row.raiz_id or row.id, row.id, row.operacao])


def record(sessao: Session, row: Revision) -> ProcessRecord:
    """Serializa conteudo seguro sem expor hash de intencao."""
    ponta = (
        head(sessao, row.raiz_id or row.id)
        if row.operacao != "nao_admitido" and row.id
        else row
    )
    return ProcessRecord(
        **row.model_dump(exclude={"payload_hash", "conteudo_json", "raiz_id"}),
        raiz_id=None if row.operacao == "nao_admitido" else row.raiz_id or row.id,
        conteudo=ProcessContent.model_validate_json(row.conteudo_json)
        if row.conteudo_json
        else None,
        contexto=process_context(ponta),
        vigente=row.id == ponta.id and row.operacao not in {"anular", "nao_admitido"},
    )


def consultar_relato(sessao: Session, id: int) -> ProcessRecord:
    """Consulta somente a ponta persistida, sem avaliar."""
    return record(sessao, head(sessao, id))


def consultar_relato_recibo(
    sessao: Session, place_id: str, uuid: UUID, autor: str
) -> ProcessRecord:
    """Consulta UUID apenas da identidade autenticada e do lead correto."""
    row = sessao.exec(
        select(Revision).where(
            Revision.autor == autor, Revision.request_id == str(uuid)
        )
    ).first()
    if row is None or row.place_id != place_id:
        raise HTTPException(404, "Recibo nao encontrado.")
    return record(sessao, row)


def consultar_relatos(
    sessao: Session, place_id: str, pagina: int, limite: int, raiz: int | None = None
) -> ProcessPage:
    """Pagina pontas/historico em SQL com contagens da mesma leitura."""
    from mapscout.db.opportunities import _lead

    _lead(sessao, place_id)
    if raiz is not None and root(sessao, raiz).place_id != place_id:
        raise HTTPException(404, "Relato fora deste lead.")
    sql = """WITH ranked AS (
      SELECT id,ROW_NUMBER() OVER(
      PARTITION BY COALESCE(raiz_id,id) ORDER BY id DESC) pos
      FROM process_evidence_revisions
      WHERE place_id=:lead AND operacao<>'nao_admitido'
      AND (:root IS NULL OR COALESCE(raiz_id,id)=:root)
    ), eligible AS (SELECT id FROM ranked WHERE :root IS NOT NULL OR pos=1),
    totals AS (SELECT COUNT(*) total FROM eligible), page AS (
      SELECT id FROM eligible ORDER BY id DESC LIMIT :limit OFFSET
      (SELECT (MIN(:page,MAX(1,(total+:limit-1)/:limit))-1)*:limit FROM totals))
    SELECT page.id,totals.total FROM totals LEFT JOIN page ON 1=1
    ORDER BY page.id DESC"""
    if sessao.get_bind().dialect.name == "postgresql":
        sql = sql.replace("MIN(:page,MAX(1,", "LEAST(:page,GREATEST(1,")
        sql = sql.replace(":root", "CAST(:root AS integer)")
    rows = list(
        sessao.execute(
            text(sql), {"lead": place_id, "root": raiz, "limit": limite, "page": pagina}
        ).mappings()
    )
    total = rows[0]["total"]
    paginas = max(1, math.ceil(total / limite))
    items = []
    for item in rows:
        if item["id"] is not None:
            row = sessao.get(Revision, item["id"])
            assert row is not None
            items.append(record(sessao, row))
    return ProcessPage(
        items=items, total=total, pagina=min(pagina, paginas), paginas=paginas
    )


def salvar_relato(
    sessao: Session,
    place_id: str,
    autor: str,
    dados: ProcessRequest,
    raiz: int | None = None,
) -> ProcessRecord:
    """Salva/reproduz uma intencao, impedindo bifurcacao ou POST tardio encerrado."""
    from mapscout.db.opportunities import _escrita, _lead

    digest = canonical_hash([place_id, raiz, dados.model_dump(mode="json")])
    with _escrita(sessao):
        _lead(sessao, place_id)
        old = sessao.exec(
            select(Revision).where(
                Revision.autor == autor, Revision.request_id == str(dados.request_id)
            )
        ).first()
        if old:
            if old.payload_hash != digest or old.place_id != place_id:
                raise HTTPException(
                    409, "UUID encerrada ou utilizada com outra intencao."
                )
            return record(sessao, old)
        if (raiz is None) != (dados.operacao == "registrar"):
            raise HTTPException(422, "Operacao fora da rota correta.")
        if raiz is not None:
            original = root(sessao, raiz)
            ponta = head(sessao, raiz)
            if original.place_id != place_id:
                raise HTTPException(404, "Relato fora deste lead.")
            if (
                ponta.operacao == "anular"
                or dados.alvo_id != ponta.id
                or dados.contexto != process_context(ponta)
            ):
                raise HTTPException(409, "Ponta alterada/anulada; consulte o relato.")
        row = Revision(
            place_id=place_id,
            raiz_id=raiz,
            alvo_id=dados.alvo_id,
            operacao=dados.operacao,
            request_id=str(dados.request_id),
            payload_hash=digest,
            motivo=dados.motivo,
            conteudo_json=dados.conteudo.model_dump_json() if dados.conteudo else None,
            autor=autor,
        )
        sessao.add(row)
        sessao.flush()
        return record(sessao, row)


def resolver_relato(
    sessao: Session, place_id: str, uuid: UUID, autor: str
) -> ProcessRecord:
    """Fecha UUID nao admitida; nao cancela nem modifica relato persistido."""
    from mapscout.db.opportunities import _escrita, _lead

    with _escrita(sessao):
        _lead(sessao, place_id)
        row = sessao.exec(
            select(Revision).where(
                Revision.autor == autor, Revision.request_id == str(uuid)
            )
        ).first()
        if row is None:
            row = Revision(
                place_id=place_id,
                request_id=str(uuid),
                autor=autor,
                payload_hash="",
                operacao="nao_admitido",
            )
            sessao.add(row)
            sessao.flush()
        if row.place_id != place_id:
            raise HTTPException(409, "UUID utilizada em outro lead.")
        return record(sessao, row)


def human_current(sessao: Session, assessment: OpportunityAssessment) -> bool:
    """Compara snapshot e ponta imutavel sem detector ou escrita."""
    if (
        assessment.rules_version != HUMAN_RULES_VERSION
        or assessment.evidence_revision_id is None
    ):
        return False
    row = sessao.get(Revision, assessment.evidence_revision_id)
    if (
        row is None
        or row.place_id != assessment.place_id
        or not row.conteudo_json
        or row.id is None
    ):
        return False
    try:
        snapshot = ler_snapshot(assessment.rules_version, assessment.snapshot_json)
        conteudo = ProcessContent.model_validate_json(row.conteudo_json)
        ponta = head(sessao, row.raiz_id or row.id)
    except (ValueError, HTTPException):
        return False
    return (
        isinstance(snapshot, HumanProcessSnapshot)
        and ponta.id == row.id
        and snapshot.revisao_id == row.id
        and snapshot.raiz_id == (row.raiz_id or row.id)
        and snapshot.conteudo == conteudo
        and assessment.input_hash
        == process_fingerprint(row.raiz_id or row.id, row.id, conteudo)
    )


def consultar_avaliacao_humana(
    sessao: Session, raiz: int, revisao: int | None = None
) -> AssessmentResponse:
    """Reconcilia a revisao exata, sem criar assessment ou oportunidade."""
    from mapscout.opportunities.destinations import descrever_oportunidade

    ponta = head(sessao, raiz)
    row = sessao.get(Revision, revisao) if revisao else ponta
    if row is None or (row.raiz_id or row.id) != raiz:
        raise HTTPException(404, "Revisao nao encontrada neste relato.")
    assessment = sessao.exec(
        select(OpportunityAssessment)
        .where(OpportunityAssessment.evidence_revision_id == row.id)
        .order_by(col(OpportunityAssessment.id).desc())
    ).first()
    if assessment is None:
        return AssessmentResponse(estado="nunca_avaliado")
    try:
        snapshot = ler_snapshot(assessment.rules_version, assessment.snapshot_json)
        oportunidades = [
            descrever_oportunidade(o.id, o.tipo)
            for o in sessao.exec(
                select(LeadOpportunity).where(
                    LeadOpportunity.assessment_id == assessment.id
                )
            )
            if o.id is not None
        ]
    except ValueError:
        return AssessmentResponse(
            estado="incompativel",
            id=assessment.id,
            rules_version=assessment.rules_version,
        )
    return AssessmentResponse(
        estado="atual" if human_current(sessao, assessment) else "obsoleta",
        id=assessment.id,
        criado_em=assessment.criado_em,
        autor=assessment.autor,
        rules_version=assessment.rules_version,
        snapshot=snapshot,
        oportunidades=oportunidades,
    )


def avaliar_relato(
    sessao: Session, raiz: int, autor: str, dados: ProcessEvaluationRequest
) -> AssessmentResponse:
    """Persiste avaliacao idempotente por revisao; blocklist impede nova admissao."""
    from mapscout.db.opportunities import _escrita, _lead

    with _escrita(sessao):
        ponta = head(sessao, raiz)
        row = sessao.get(Revision, dados.revisao_id)
        if (
            row is None
            or (row.raiz_id or row.id) != raiz
            or not row.conteudo_json
            or row.id is None
        ):
            raise HTTPException(404, "Revisao nao encontrada.")
        conteudo = ProcessContent.model_validate_json(row.conteudo_json)
        digest = process_fingerprint(raiz, row.id, conteudo)
        existing = sessao.exec(
            select(OpportunityAssessment).where(
                OpportunityAssessment.place_id == row.place_id,
                OpportunityAssessment.rules_version == HUMAN_RULES_VERSION,
                OpportunityAssessment.input_hash == digest,
            )
        ).first()
        if existing is None:
            if (
                dados.revisao_id != ponta.id
                or dados.contexto != process_context(ponta)
                or ponta.operacao == "anular"
            ):
                raise HTTPException(409, "Contexto alterado; consulte o relato.")
            if esta_bloqueado(sessao, _lead(sessao, row.place_id)):
                raise HTTPException(409, "Lead bloqueado; avaliacao nao admitida.")
            snapshot = avaliar_processo(
                raiz, row.id, conteudo, row.autor, row.registrado_em
            )
            encoded = snapshot.model_dump_json()
            if len(encoded.encode()) > 16384:
                raise HTTPException(422, "Snapshot excede 16 KiB.")
            existing = OpportunityAssessment(
                place_id=row.place_id,
                evidence_revision_id=row.id,
                rules_version=HUMAN_RULES_VERSION,
                input_hash=digest,
                snapshot_json=encoded,
                autor=autor,
            )
            sessao.add(existing)
            sessao.flush()
            assert existing.id is not None
            for tipo in snapshot.tipos:
                sessao.add(LeadOpportunity(assessment_id=existing.id, tipo=tipo))
    return consultar_avaliacao_humana(sessao, raiz, row.id)
