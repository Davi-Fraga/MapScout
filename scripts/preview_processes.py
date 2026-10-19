"""Leads artificiais exclusivos do preview descartavel, sem servicos externos."""

from collections.abc import Callable, Iterator

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from sqlmodel import Session, col, delete, select

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityHumanReview,
    Place,
    ProcessEvidenceRevision,
)
from mapscout.db.opportunities import _escrita
from mapscout.web.security import origem_valida


def registrar_processos_preview(
    app: FastAPI, provedor: Callable[[], Iterator[Session]]
) -> None:
    """Registra fixtures somente no servidor privado e banco temporario."""
    dependencia = Depends(provedor)

    @app.post("/__preview__/processos/iniciar", include_in_schema=False)
    def iniciar(request: Request, sessao: Session = dependencia) -> Response:
        if not origem_valida(request):
            raise HTTPException(403)
        with _escrita(sessao):
            for i in range(31):
                id = f"processo-teste-{i:02}"
                if not sessao.get(Place, id):
                    sessao.add(
                        Place(
                            place_id=id,
                            display_name=f"Processo teste {i:02}",
                            cidade="ProcessoTeste",
                            national_phone_number="(11) 99999-8888",
                            website_uri="https://example.com",
                            score=0,
                        )
                    )
        return Response(status_code=204)

    @app.post("/__preview__/processos/limpar", include_in_schema=False)
    def limpar(request: Request, sessao: Session = dependencia) -> Response:
        if not origem_valida(request):
            raise HTTPException(403)
        with _escrita(sessao):
            assessments = select(OpportunityAssessment.id).where(
                col(OpportunityAssessment.place_id).like("processo-teste-%")
            )
            opportunities = select(LeadOpportunity.id).where(
                col(LeadOpportunity.assessment_id).in_(assessments)
            )
            for model in (OpportunityHumanReview, OpportunityCommercialEvent):
                sessao.exec(
                    delete(model).where(col(model.opportunity_id).in_(opportunities))
                )
            sessao.exec(
                delete(LeadOpportunity).where(
                    col(LeadOpportunity.assessment_id).in_(assessments)
                )
            )
            sessao.exec(
                delete(OpportunityAssessment).where(
                    col(OpportunityAssessment.place_id).like("processo-teste-%")
                )
            )
            sessao.exec(
                delete(ProcessEvidenceRevision).where(
                    col(ProcessEvidenceRevision.place_id).like("processo-teste-%")
                )
            )
            sessao.exec(
                delete(Place).where(col(Place.place_id).like("processo-teste-%"))
            )
        return Response(status_code=204)
