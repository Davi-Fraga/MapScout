"""Fixture de lotes somente no preview isolado, sem dados externos."""

from collections.abc import Callable, Iterator
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from sqlmodel import Session, col, delete, select

from mapscout.db.models import (
    Blocklist,
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityEvaluationBatch,
    OpportunityEvaluationBatchItem,
    OpportunityHumanReview,
    Place,
)
from mapscout.db.opportunities import _escrita
from mapscout.web.security import origem_valida


def _prefixo(request: Request) -> str:
    """Escolhe somente um dos dois prefixos artificiais fixos do preview."""
    if set(request.query_params) - {"mobile"} or request.query_params.get(
        "mobile"
    ) not in {None, "1"}:
        raise HTTPException(422)
    return "mobile-teste" if request.query_params.get("mobile") == "1" else "lote-teste"


def registrar_lotes_preview(
    app: FastAPI, provedor: Callable[[], Iterator[Session]]
) -> None:
    """Registra apenas fixture fixa no banco descartavel de loopback."""
    dep = Depends(provedor)

    @app.post("/__preview__/lotes/iniciar", include_in_schema=False)
    def iniciar(request: Request, sessao: Session = dep) -> Response:
        """Adiciona31 leads sem assessment e um bloqueio artificial."""
        if not origem_valida(request):
            raise HTTPException(403)
        prefixo = _prefixo(request)
        mobile = prefixo == "mobile-teste"
        nome = "Mobile" if mobile else "Lote"
        with _escrita(sessao):
            for i in range(31):
                id = f"{prefixo}-{i:02}"
                if not sessao.get(Place, id):
                    sessao.add(
                        Place(
                            place_id=id,
                            display_name=f"{nome} teste {i:02}",
                            cidade="MobileTeste" if mobile else "LoteTeste",
                            website_uri=f"https://empresa-{i}.example"
                            if mobile
                            else None,
                            website_status_code=200 if mobile else None,
                            presence_level=8 if mobile else None,
                            has_mobile_viewport=False if mobile else None,
                            enriquecido_em=datetime(2026, 10, 8, 12)
                            if mobile
                            else None,
                            national_phone_number="(11) 99999-8888" if mobile else None,
                            score=0,
                        )
                    )
            sessao.add(
                Blocklist(place_id=f"{prefixo}-30", motivo="bloqueio artificial")
            )
        return Response(status_code=204)

    @app.post("/__preview__/lotes/limpar", include_in_schema=False)
    def limpar(request: Request, sessao: Session = dep) -> Response:
        """Remove somente prefixo artificial fixo e seus recibos de teste."""
        if not origem_valida(request):
            raise HTTPException(403)
        prefixo = _prefixo(request)
        with _escrita(sessao):
            batches = list(
                sessao.exec(
                    select(OpportunityEvaluationBatchItem.batch_id).where(
                        col(OpportunityEvaluationBatchItem.place_id).like(
                            f"{prefixo}-%"
                        )
                    )
                )
            )
            sessao.exec(
                delete(OpportunityEvaluationBatchItem).where(
                    col(OpportunityEvaluationBatchItem.batch_id).in_(batches)
                )
            )
            sessao.exec(
                delete(OpportunityEvaluationBatch).where(
                    col(OpportunityEvaluationBatch.id).in_(batches)
                )
            )
            assessments = select(OpportunityAssessment.id).where(
                col(OpportunityAssessment.place_id).like(f"{prefixo}-%")
            )
            oportunidades = select(LeadOpportunity.id).where(
                col(LeadOpportunity.assessment_id).in_(assessments)
            )
            for model in (OpportunityHumanReview, OpportunityCommercialEvent):
                sessao.exec(
                    delete(model).where(col(model.opportunity_id).in_(oportunidades))
                )
            sessao.exec(
                delete(LeadOpportunity).where(
                    col(LeadOpportunity.assessment_id).in_(assessments)
                )
            )
            sessao.exec(
                delete(OpportunityAssessment).where(
                    col(OpportunityAssessment.place_id).like(f"{prefixo}-%")
                )
            )
            sessao.exec(
                delete(Blocklist).where(col(Blocklist.place_id).like(f"{prefixo}-%"))
            )
            sessao.exec(delete(Place).where(col(Place.place_id).like(f"{prefixo}-%")))
        return Response(status_code=204)
