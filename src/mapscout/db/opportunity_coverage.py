"""Cobertura de assessments, incluindo avaliacoes que nao produziram tipos."""

import hashlib
import json

from sqlalchemy import case, func
from sqlmodel import Session, col, select

from mapscout.db.models import OpportunityAssessment, Place
from mapscout.db.opportunities import _atual
from mapscout.db.repo import esta_bloqueado, indexar_bloqueios
from mapscout.opportunities.batch import CoverageItem, CoverageResponse
from mapscout.opportunities.rules import fingerprint
from mapscout.opportunities.schemas import RULES_VERSION, ler_snapshot


def cobertura(sessao: Session, ids: list[str]) -> CoverageResponse:
    """Conta estados em leitura, sem classificar ou reparar assessments."""
    ids = sorted(set(ids))
    bloqueios = indexar_bloqueios(sessao)
    places = {
        p.place_id: p
        for p in sessao.exec(select(Place).where(col(Place.place_id).in_(ids)))
    }
    atual_sql = (col(OpportunityAssessment.rules_version) == RULES_VERSION) & (
        col(OpportunityAssessment.input_hash)
        == func.op_fingerprint_v3(
            Place.website_uri,
            Place.website_status_code,
            Place.presence_level,
            Place.enriquecido_em,
            Place.has_mobile_viewport,
            OpportunityAssessment.snapshot_json,
        )
    )
    ranking = (
        select(
            OpportunityAssessment.id,
            func.row_number()
            .over(
                partition_by=OpportunityAssessment.place_id,
                order_by=(
                    case((atual_sql, 1), else_=0).desc(),
                    col(OpportunityAssessment.id).desc(),
                ),
            )
            .label("posicao"),
        )
        .join(Place, col(Place.place_id) == col(OpportunityAssessment.place_id))
        .where(
            col(OpportunityAssessment.place_id).in_(ids),
            col(OpportunityAssessment.evidence_revision_id).is_(None),
        )
        .subquery()
    )
    registros = (
        list(
            sessao.exec(
                select(OpportunityAssessment)
                .join(ranking, col(OpportunityAssessment.id) == ranking.c.id)
                .where(ranking.c.posicao == 1)
            )
        )
        if sessao.get_bind().dialect.name == "sqlite"
        else list(
            sessao.exec(
                select(OpportunityAssessment)
                .where(
                    col(OpportunityAssessment.place_id).in_(ids),
                    col(OpportunityAssessment.evidence_revision_id).is_(None),
                )
                .order_by(col(OpportunityAssessment.id).desc())
            )
        )
    )
    historico: dict[str, list[OpportunityAssessment]] = {}
    for registro in registros:
        historico.setdefault(registro.place_id, []).append(registro)
    nomes = (
        "atual",
        "nunca_avaliado",
        "obsoleta",
        "incompativel",
        "bloqueados",
        "com_oportunidades",
        "sem_tipo_detectado",
        "inconclusivos",
    )
    counts = dict.fromkeys(nomes, 0)
    elegiveis = dict.fromkeys(nomes, 0)
    items = []
    assinatura = []
    for id in ids:
        p = places.get(id)
        if p is None:
            continue
        anteriores = historico.get(id, [])
        atual = next((a for a in anteriores if _atual(a, p)), None)
        a = atual or (anteriores[0] if anteriores else None)
        estado = "nunca_avaliado" if a is None else "atual" if atual else "obsoleta"
        resultado = None
        if a is not None:
            try:
                snapshot = ler_snapshot(a.rules_version, a.snapshot_json)
                if atual:
                    resultado = (
                        "com_oportunidades"
                        if snapshot.tipos
                        else (
                            "sem_tipo_detectado"
                            if snapshot.resultado == "avaliado"
                            else "inconclusivos"
                        )
                    )
            except ValueError:
                estado = "incompativel"
        bloqueado = esta_bloqueado(sessao, p, indices=bloqueios) is not None
        counts[estado] += 1
        counts["bloqueados"] += int(bloqueado)
        if not bloqueado:
            elegiveis[estado] += 1
        if resultado:
            counts[resultado] += 1
            if not bloqueado:
                elegiveis[resultado] += 1
        if len(ids) <= 100:
            items.append(
                CoverageItem.model_validate(
                    dict(
                        place_id=id,
                        nome=p.display_name,
                        estado=estado,
                        bloqueado=bloqueado,
                    )
                )
            )
        assinatura.append([id, fingerprint(p), a.id if a else None, estado, bloqueado])
    ausentes = [id for id in ids if id not in places]
    digest = hashlib.sha256(
        json.dumps([RULES_VERSION, assinatura, ausentes], sort_keys=True).encode()
    ).hexdigest()
    return CoverageResponse(
        rules_version=RULES_VERSION,
        total=len(places),
        ausentes=ausentes,
        contagens=counts,
        elegiveis=elegiveis,
        executavel=0 < len(ids) <= 100 and not ausentes,
        hash_previa=digest if len(ids) <= 100 else None,
        items=items,
    )
