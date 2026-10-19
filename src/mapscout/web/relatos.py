"""REST de relatos, com entradas estritas e erros sem eco de texto privado."""

from collections.abc import Callable, Coroutine, Iterator
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import OperationalError
from sqlmodel import Session

from mapscout.db.process_evidence import (
    avaliar_relato,
    consultar_avaliacao_humana,
    consultar_relato,
    consultar_relato_recibo,
    consultar_relatos,
    resolver_relato,
    root,
    salvar_relato,
)
from mapscout.opportunities.process_evidence import (
    ProcessEvaluationRequest,
    ProcessPage,
    ProcessRecord,
    ProcessRequest,
)
from mapscout.opportunities.schemas import AssessmentResponse
from mapscout.web.schemas import BloqueioRequest, ErroResponse


class ProcessRoute(APIRoute):
    """Nao devolve texto privado nos erros Pydantic ou SQLite."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        """Protege validacao dos contratos especificos de relato."""
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            allowed = (
                {"pagina", "limite"}
                if request.url.path.endswith(("/relatos", "/historico"))
                else {"revisao_id"}
                if request.url.path.endswith("/avaliacao")
                else set()
            )
            if set(request.query_params) - allowed or any(
                len(request.query_params.getlist(k)) != 1 for k in request.query_params
            ):
                raise HTTPException(422, "Parametros invalidos.")
            try:
                return await original(request)
            except RequestValidationError:
                raise HTTPException(
                    422, "Entrada de relato invalida; verifique campos e limites."
                ) from None
            except OperationalError:
                raise HTTPException(
                    503, "Banco ocupado; consulte o recibo antes de repetir."
                ) from None

        return handler


def criar_router_relatos(provedor: Callable[[], Iterator[Session]]) -> APIRouter:
    """Registra consultas puras e mutacoes humanas explicitas."""
    router = APIRouter(
        tags=["Relatos"],
        route_class=ProcessRoute,
        responses={c: {"model": ErroResponse} for c in (401, 403, 404, 409, 422, 503)},
    )
    dep = Depends(provedor)

    @router.get("/leads/{place_id}/relatos", response_model=ProcessPage)
    def lista(
        place_id: str,
        pagina: int = Query(1, ge=1),
        limite: int = Query(25, ge=1, le=100),
        sessao: Session = dep,
    ) -> ProcessPage:
        """Consulta pontas de necessidades sem avaliar."""
        return consultar_relatos(sessao, place_id, pagina, limite)

    @router.post(
        "/leads/{place_id}/relatos", response_model=ProcessRecord, status_code=201
    )
    def criar(
        place_id: str, dados: ProcessRequest, request: Request, sessao: Session = dep
    ) -> ProcessRecord:
        """Registra relato com UUID e autoria da sessao."""
        return salvar_relato(sessao, place_id, request.state.usuario, dados)

    @router.get(
        "/leads/{place_id}/relatos/recibos/{request_id}", response_model=ProcessRecord
    )
    def recibo(
        place_id: str, request_id: UUID, request: Request, sessao: Session = dep
    ) -> ProcessRecord:
        """Consulta apenas recibo do autor autenticado."""
        return consultar_relato_recibo(
            sessao, place_id, request_id, request.state.usuario
        )

    @router.post(
        "/leads/{place_id}/relatos/recibos/{request_id}/resolver-pendencia",
        response_model=ProcessRecord,
    )
    def resolver(
        place_id: str,
        request_id: UUID,
        dados: BloqueioRequest,
        request: Request,
        sessao: Session = dep,
    ) -> ProcessRecord:
        """Fecha admissao ausente atomicamente, sem cancelar registro salvo."""
        return resolver_relato(sessao, place_id, request_id, request.state.usuario)

    @router.get("/relatos/{id}", response_model=ProcessRecord)
    def detalhe(id: int, sessao: Session = dep) -> ProcessRecord:
        """Consulta a revisao vigente ou anulacao terminal."""
        return consultar_relato(sessao, id)

    @router.get("/relatos/{id}/historico", response_model=ProcessPage)
    def historico(
        id: int,
        pagina: int = Query(1, ge=1),
        limite: int = Query(25, ge=1, le=100),
        sessao: Session = dep,
    ) -> ProcessPage:
        """Consulta revisoes com total SQL incluindo anulacoes."""
        return consultar_relatos(sessao, root(sessao, id).place_id, pagina, limite, id)

    @router.post(
        "/relatos/{id}/revisoes", response_model=ProcessRecord, status_code=201
    )
    def revisar(
        id: int, dados: ProcessRequest, request: Request, sessao: Session = dep
    ) -> ProcessRecord:
        """Corrige/anula apenas a ponta vigente sob reserva."""
        return salvar_relato(
            sessao, root(sessao, id).place_id, request.state.usuario, dados, id
        )

    @router.get("/relatos/{id}/avaliacao", response_model=AssessmentResponse)
    def avaliacao(
        id: int, revisao_id: int | None = Query(None, ge=1), sessao: Session = dep
    ) -> AssessmentResponse:
        """Consulta assessment da revisao exata, inclusive apos resposta perdida."""
        return consultar_avaliacao_humana(sessao, id, revisao_id)

    @router.post("/relatos/{id}/avaliar", response_model=AssessmentResponse)
    def avaliar(
        id: int,
        dados: ProcessEvaluationRequest,
        request: Request,
        sessao: Session = dep,
    ) -> AssessmentResponse:
        """Avalia explicitamente sem rede, CRM ou geracao comercial."""
        return avaliar_relato(sessao, id, request.state.usuario, dados)

    return router
