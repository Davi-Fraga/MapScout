"""Repositorio de snapshots e cache isolado, com reserva SQLite antes da leitura."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException
from pydantic import ValidationError
from sqlmodel import Session, col, select

from mapscout.ai.opportunities import (
    gerar_abordagem_oportunidade,
    hash_abordagem,
    validar_abordagem_oportunidade,
)
from mapscout.ai.schemas import AbordagemLead
from mapscout.db.models import LeadOpportunity, OpportunityAssessment, Place, agora_utc
from mapscout.db.repo import esta_bloqueado
from mapscout.db.transactions import reservar_escrita
from mapscout.opportunities.destinations import descrever_oportunidade
from mapscout.opportunities.rules import avaliar_conjunto, fingerprint
from mapscout.opportunities.schemas import (
    RULES_VERSION,
    SCHEMAS,
    AssessmentResponse,
    AssessmentSnapshot,
    ler_snapshot,
)


@contextmanager
def _escrita(sessao: Session) -> Iterator[None]:
    # Acquire SQLite's writer reservation before reading inputs or unique keys.
    try:
        reservar_escrita(sessao)
        yield
        sessao.commit()
    except BaseException:
        sessao.rollback()
        raise


def _lead(sessao: Session, place_id: str) -> Place:
    place = sessao.get(Place, place_id, populate_existing=True)
    if place is None:
        raise HTTPException(404, "Lead nao encontrado.")
    return place


def _atual(
    registro: OpportunityAssessment, place: Place, sessao: Session | None = None
) -> bool:
    if registro.evidence_revision_id is not None:
        from mapscout.db.process_evidence import human_current

        return sessao is not None and human_current(sessao, registro)
    try:
        snapshot = ler_snapshot(registro.rules_version, registro.snapshot_json)
    except (ValidationError, ValueError):
        return False
    return (
        registro.rules_version == RULES_VERSION
        and snapshot.schema_version == 3
        and registro.input_hash == fingerprint(place)
    )


def consultar_avaliacao(sessao: Session, place_id: str) -> AssessmentResponse:
    """Consulta snapshot compativel ou historico obsoleto sem escrita/rede."""
    place = _lead(sessao, place_id)
    base = select(OpportunityAssessment).where(
        col(OpportunityAssessment.place_id) == place_id,
        col(OpportunityAssessment.evidence_revision_id).is_(None),
    )
    registro = sessao.exec(
        base.where(
            col(OpportunityAssessment.input_hash) == fingerprint(place),
            col(OpportunityAssessment.rules_version) == RULES_VERSION,
        )
    ).first()
    if registro is None:
        registro = sessao.exec(
            base.order_by(col(OpportunityAssessment.id).desc())
        ).first()
    if registro is None:
        return AssessmentResponse(estado="nunca_avaliado")
    oportunidades = sessao.exec(
        select(LeadOpportunity)
        .where(col(LeadOpportunity.assessment_id) == registro.id)
        .order_by(col(LeadOpportunity.id))
    ).all()
    try:
        snapshot = ler_snapshot(registro.rules_version, registro.snapshot_json)
        descricoes = [
            descrever_oportunidade(o.id, o.tipo)
            for o in oportunidades
            if o.id is not None
        ]
    except (ValidationError, ValueError):
        return AssessmentResponse(
            estado="incompativel", id=registro.id, rules_version=registro.rules_version
        )
    if registro.rules_version not in SCHEMAS:
        return AssessmentResponse(
            estado="incompativel", id=registro.id, rules_version=registro.rules_version
        )
    return AssessmentResponse(
        estado="atual" if _atual(registro, place) else "obsoleta",
        id=registro.id,
        criado_em=registro.criado_em,
        autor=registro.autor,
        rules_version=registro.rules_version,
        snapshot=snapshot,
        oportunidades=descricoes,
    )


def avaliar_lead(sessao: Session, place_id: str, autor: str) -> AssessmentResponse:
    """Persiste atomicamente um retrato local, reutilizando snapshots identicos."""
    with _escrita(sessao):
        _avaliar_na_transacao(sessao, _lead(sessao, place_id), autor)
    return consultar_avaliacao(sessao, place_id)


def _avaliar_na_transacao(
    sessao: Session, place: Place, autor: str
) -> tuple[OpportunityAssessment, bool]:
    registro = sessao.exec(
        select(OpportunityAssessment).where(
            col(OpportunityAssessment.place_id) == place.place_id,
            col(OpportunityAssessment.evidence_revision_id).is_(None),
            col(OpportunityAssessment.rules_version) == RULES_VERSION,
            col(OpportunityAssessment.input_hash) == fingerprint(place),
        )
    ).first()
    if registro is not None:
        if not _atual(registro, place):
            raise HTTPException(409, "Assessment existente incompatível.")
        return registro, False
    avaliacao = avaliar_conjunto(place)
    snapshot = avaliacao.model_dump_json()
    if len(snapshot.encode("utf-8")) > 16384:
        raise HTTPException(422, "Snapshot excede o limite de 16 KiB.")
    registro = OpportunityAssessment(
        place_id=place.place_id,
        rules_version=RULES_VERSION,
        input_hash=fingerprint(place),
        snapshot_json=snapshot,
        autor=autor,
    )
    sessao.add(registro)
    sessao.flush()
    assert registro.id is not None
    for tipo in avaliacao.tipos:
        sessao.add(LeadOpportunity(assessment_id=registro.id, tipo=tipo))
    return registro, True


def consultar_texto(
    sessao: Session, oportunidade_id: int, *, gerar: bool = False
) -> tuple[str, AbordagemLead | None, Place]:
    """Valida contexto, blocklist e todos os textos antes de devolver cache/geracao."""
    oportunidade = sessao.get(LeadOpportunity, oportunidade_id, populate_existing=True)
    if oportunidade is None:
        raise HTTPException(404, "Oportunidade nao encontrada.")
    registro = sessao.get(OpportunityAssessment, oportunidade.assessment_id)
    assert registro is not None
    place = _lead(sessao, registro.place_id)
    if registro.evidence_revision_id is not None:
        from mapscout.ai.process_approach import consultar_abordagem_humana

        return consultar_abordagem_humana(sessao, oportunidade, registro, place, gerar)
    estado = "ausente"
    if not _atual(registro, place):
        estado = "obsoleta"
    elif (
        oportunidade.tipo
        not in AssessmentSnapshot.model_validate_json(registro.snapshot_json).tipos
    ):
        estado = "insuficiente"
    elif esta_bloqueado(sessao, place) is not None:
        estado = "bloqueada"
    if estado != "ausente":
        if gerar:
            raise HTTPException(409, f"Abordagem {estado}; consulte a avaliacao.")
        return estado, None, place
    entrada = hash_abordagem(place, oportunidade_id, oportunidade.tipo)
    if oportunidade.abordagem_json:
        try:
            cache = AbordagemLead.model_validate_json(oportunidade.abordagem_json)
            if (
                oportunidade.abordagem_hash == entrada
                and validar_abordagem_oportunidade(
                    cache,
                    place,
                    oportunidade.tipo,
                    tipos_avaliados=AssessmentSnapshot.model_validate_json(
                        registro.snapshot_json
                    ).tipos,
                )
            ):
                return "cache_valido", cache, place
        except ValidationError:
            pass
        estado = "cache_invalido"
    if not gerar:
        return estado, None, place
    abordagem = gerar_abordagem_oportunidade(place, oportunidade.tipo)
    if not validar_abordagem_oportunidade(abordagem, place, oportunidade.tipo):
        raise HTTPException(409, "Falha de ancoragem.")
    oportunidade.abordagem_json = abordagem.model_dump_json()
    oportunidade.abordagem_hash = entrada
    oportunidade.abordagem_em = agora_utc()
    sessao.add(oportunidade)
    return "gerada", abordagem, place


def gerar_texto(
    sessao: Session, oportunidade_id: int
) -> tuple[str, AbordagemLead | None, Place]:
    """Gera sob reserva de escrita, sem mudar snapshot, AiCache ou status."""
    with _escrita(sessao):
        return consultar_texto(sessao, oportunidade_id, gerar=True)
