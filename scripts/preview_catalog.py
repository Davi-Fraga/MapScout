"""Fixtures de catalogo exclusivas do preview temporario, nunca do app real."""

from collections.abc import Callable, Iterator

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from sqlmodel import Session, col, delete, select

from mapscout.db.models import (
    Blocklist,
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityHumanReview,
    Place,
)
from mapscout.db.opportunities import _escrita
from mapscout.opportunities.rules import avaliar_conjunto, fingerprint
from mapscout.opportunities.schemas import RULES_VERSION
from mapscout.web.security import origem_valida


def registrar_catalogo_preview(
    app: FastAPI, provedor: Callable[[], Iterator[Session]]
) -> None:
    """Registra fixture fixa apenas no servidor de loopback e banco temporario."""
    dependencia = Depends(provedor)

    @app.post("/__preview__/catalogo/iniciar", include_in_schema=False)
    def iniciar(request: Request, sessao: Session = dependencia) -> Response:
        """Adiciona 31 leads artificiais isolados dos demais cenarios E2E."""
        if not origem_valida(request):
            raise HTTPException(403)
        with _escrita(sessao):
            for i in range(31):
                id = f"catalogo-teste-{i}"
                if sessao.get(Place, id):
                    continue
                place = Place(
                    place_id=id,
                    display_name=f"Catalogo teste {i:02}",
                    website_uri="https://instagram.com/empresa",
                    cidade="CatalogoTeste",
                    national_phone_number="(11) 99999-8888",
                    score=0,
                )
                sessao.add(place)
                sessao.flush()
                assessment = OpportunityAssessment(
                    place_id=id,
                    rules_version=RULES_VERSION,
                    input_hash=fingerprint(place),
                    snapshot_json=avaliar_conjunto(place).model_dump_json(),
                    autor="preview",
                )
                sessao.add(assessment)
                sessao.flush()
                assert assessment.id is not None
                sessao.add(
                    LeadOpportunity(
                        assessment_id=assessment.id, tipo="revisao_destino_social"
                    )
                )
        return Response(status_code=204)

    @app.post("/__preview__/catalogo/limpar", include_in_schema=False)
    def limpar(request: Request, sessao: Session = dependencia) -> Response:
        """Remove somente fixtures do prefixo fixo, no SQLite temporario do preview."""
        if not origem_valida(request):
            raise HTTPException(403)
        with _escrita(sessao):
            assessments = select(OpportunityAssessment.id).where(
                col(OpportunityAssessment.place_id).like("catalogo-teste-%")
            )
            opportunities = select(LeadOpportunity.id).where(
                col(LeadOpportunity.assessment_id).in_(assessments)
            )
            sessao.exec(
                delete(Blocklist).where(
                    col(Blocklist.place_id).like("catalogo-teste-%")
                )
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
                    col(OpportunityAssessment.place_id).like("catalogo-teste-%")
                )
            )
            sessao.exec(
                delete(Place).where(col(Place.place_id).like("catalogo-teste-%"))
            )
        return Response(status_code=204)
