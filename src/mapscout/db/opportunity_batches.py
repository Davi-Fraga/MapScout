"""Admissao idempotente, barreira de pendencia e recibos atomicos de lote."""

import hashlib
import json
import math
from uuid import UUID

from fastapi import HTTPException
from sqlmodel import Session, col, select

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    Place,
    agora_utc,
)
from mapscout.db.models import (
    OpportunityEvaluationBatch as Batch,
)
from mapscout.db.models import (
    OpportunityEvaluationBatchItem as Item,
)
from mapscout.db.opportunities import _avaliar_na_transacao, _escrita
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.repo import esta_bloqueado
from mapscout.opportunities.batch import BatchItemResponse, BatchRequest, BatchResponse
from mapscout.opportunities.rules import fingerprint
from mapscout.opportunities.schemas import RULES_VERSION, ler_snapshot


def _obter(sessao: Session, request_id: str, autor: str) -> Batch | None:
    return sessao.exec(
        select(Batch).where(Batch.request_id == request_id, Batch.autor == autor)
    ).first()


def admitir(
    sessao: Session, dados: BatchRequest, autor: str, processo: str
) -> tuple[int, bool]:
    """Congela a selecao sob reserva de escrita e valida a mesma intencao."""
    payload = dados.model_dump(mode="json")
    payload["place_ids"] = sorted(dados.place_ids)
    hash_payload = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()
    with _escrita(sessao):
        batch = _obter(sessao, str(dados.request_id), autor)
        if batch is not None:
            if batch.payload_hash != hash_payload or batch.estado == "nao_admitido":
                raise HTTPException(409, "UUID encerrada ou intencao diferente.")
            assert batch.id is not None
            return batch.id, False
        if sessao.exec(select(Batch).where(Batch.estado == "em_execucao")).first():
            raise HTTPException(409, "Existe lote nao encerrado. Consulte o recibo.")
        previa = cobertura(sessao, dados.place_ids)
        if (
            not previa.executavel
            or dados.rules_version != RULES_VERSION
            or previa.hash_previa != dados.hash_previa
        ):
            raise HTTPException(
                409, "Selecao alterada. Consulte e confirme nova previa."
            )
        batch = Batch(
            request_id=str(dados.request_id),
            autor=autor,
            payload_hash=hash_payload,
            rules_version=RULES_VERSION,
            processo_id=processo,
        )
        sessao.add(batch)
        sessao.flush()
        assert batch.id is not None
        for ordem, id in enumerate(sorted(dados.place_ids)):
            p = sessao.get(Place, id)
            assert p is not None
            sessao.add(
                Item(
                    batch_id=batch.id,
                    ordem=ordem,
                    place_id=id,
                    input_hash=fingerprint(p),
                )
            )
        return batch.id, True


def resolver_pendencia(sessao: Session, id: UUID, autor: str, processo: str) -> None:
    """Impede admissao tardia da UUID ausente, sem cancelar lote existente."""
    with _escrita(sessao):
        if _obter(sessao, str(id), autor) is None:
            sessao.add(
                Batch(
                    request_id=str(id),
                    autor=autor,
                    payload_hash="",
                    rules_version=RULES_VERSION,
                    processo_id=processo,
                    estado="nao_admitido",
                    encerrado_em=agora_utc(),
                )
            )


def consultar_lote(
    sessao: Session, id: UUID, autor: str, pagina: int = 1, limite: int = 25
) -> BatchResponse:
    """Le exclusivamente recibos persistidos, com pagina e contagens integrais."""
    batch = _obter(sessao, str(id), autor)
    if batch is None:
        raise HTTPException(404, "Recibo nao encontrado.")
    items = list(
        sessao.exec(
            select(Item).where(Item.batch_id == batch.id).order_by(col(Item.ordem))
        )
    )
    counts: dict[str, int] = {}
    for item in items:
        counts[item.estado] = counts.get(item.estado, 0) + 1
    paginas = max(1, math.ceil(len(items) / limite))
    pagina = min(pagina, paginas)
    alterados = [i.place_id for i in items if i.estado == "criada"]
    oportunidades = (
        list(
            sessao.exec(
                select(LeadOpportunity.id)
                .join(
                    OpportunityAssessment,
                    col(OpportunityAssessment.id) == col(LeadOpportunity.assessment_id),
                )
                .where(col(OpportunityAssessment.place_id).in_(alterados))
            )
        )
        if alterados
        else []
    )
    return BatchResponse(
        request_id=id,
        estado=batch.estado,
        processo_id=batch.processo_id,
        rules_version=batch.rules_version,
        iniciado_em=batch.iniciado_em,
        encerrado_em=batch.encerrado_em,
        total=len(items),
        resolvidos=len(items) - counts.get("pendente", 0),
        contagens=counts,
        leads_alterados=alterados,
        oportunidades_afetadas=[id for id in oportunidades if id is not None],
        pagina=pagina,
        paginas=paginas,
        items=[
            BatchItemResponse.model_validate(i)
            for i in items[(pagina - 1) * limite : pagina * limite]
        ],
    )


def processar_item(sessao: Session, item_id: int, autor: str) -> str | None:
    """Commita assessment e recibo juntos, revalidando sinais e blocklist."""
    with _escrita(sessao):
        item = sessao.get(Item, item_id)
        assert item is not None
        if item.estado != "pendente":
            return None
        p = sessao.get(Place, item.place_id)
        alterado = None
        if p is None:
            item.estado = "ignorado_inexistente"
        elif esta_bloqueado(sessao, p):
            item.estado = "ignorado_bloqueado"
        elif fingerprint(p) != item.input_hash:
            item.estado = "ignorado_contexto_alterado"
        else:
            a, criado = _avaliar_na_transacao(sessao, p, autor)
            item.assessment_id = a.id
            item.oportunidades = len(
                ler_snapshot(a.rules_version, a.snapshot_json).tipos
            )
            item.estado = "criada" if criado else "reutilizada"
            alterado = p.place_id if criado else None
        item.encerrado_em = agora_utc()
        sessao.add(item)
    return alterado


def falhar_item(sessao: Session, id: int) -> None:
    """Registra falha somente se nao existir recibo terminal confirmado."""
    with _escrita(sessao):
        item = sessao.get(Item, id)
        if item and item.estado == "pendente":
            item.estado = "falhou"
            item.encerrado_em = agora_utc()
            sessao.add(item)


def finalizar(sessao: Session, id: int, interrompido: bool = False) -> None:
    """Agrega somente resultados persistidos, preservando commits parciais."""
    with _escrita(sessao):
        batch = sessao.get(Batch, id)
        assert batch is not None
        items = list(sessao.exec(select(Item).where(Item.batch_id == id)))
        if interrompido:
            for item in items:
                if item.estado == "pendente":
                    item.estado = "nao_processado_interrupcao"
                    item.encerrado_em = agora_utc()
                    sessao.add(item)
        falhas = sum(i.estado == "falhou" for i in items)
        batch.estado = (
            "interrompido"
            if interrompido
            else (
                "falhou"
                if falhas == len(items) and items
                else "parcialmente_concluido"
                if falhas
                else "concluido"
            )
        )
        batch.encerrado_em = agora_utc()
        sessao.add(batch)


def reconciliar_restart(sessao: Session, processo: str) -> None:
    """Encerra recibos de outro processo no startup, nunca em GET."""
    ids = [
        b.id
        for b in sessao.exec(
            select(Batch).where(
                Batch.estado == "em_execucao", Batch.processo_id != processo
            )
        )
    ]
    sessao.rollback()
    for id in ids:
        assert id is not None
        finalizar(sessao, id, interrompido=True)
