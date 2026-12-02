"""REST explicito de oportunidades, protegido pela politica compartilhada do app."""

import asyncio
from collections.abc import Callable, Iterator
from contextlib import suppress
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlmodel import Session

from mapscout.ai.schemas import AbordagemLead
from mapscout.db.opportunities import (
    avaliar_lead,
    consultar_avaliacao,
    consultar_texto,
    gerar_texto,
)
from mapscout.db.opportunity_batches import (
    admitir,
    consultar_lote,
    finalizar,
    resolver_pendencia,
)
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.opportunity_discovery import consultar_descoberta
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    consultar_historico_oportunidades,
    registrar_acompanhamento,
)
from mapscout.export import formatar_link_whatsapp
from mapscout.opportunities.batch import (
    BatchRequest,
    BatchResponse,
    CoverageQuery,
    CoverageResponse,
)
from mapscout.opportunities.discovery import DiscoveryFilters, DiscoveryResponse
from mapscout.opportunities.qualification import (
    CommercialEventRequest,
    HistoricalOpportunities,
    HistoryRecord,
    HumanReviewRequest,
    TrackingResponse,
)
from mapscout.opportunities.schemas import AssessmentResponse
from mapscout.tasks.manager import _concluir_preparacao, gerenciador_tarefas
from mapscout.web.queries import filtrar_leads
from mapscout.web.schemas import BloqueioRequest, ErroResponse


class OpportunityApproachResponse(BaseModel):
    """Estados de cache e elegibilidade da abordagem isolada."""

    estado: Literal[
        "ausente",
        "cache_valido",
        "cache_invalido",
        "gerada",
        "obsoleta",
        "insuficiente",
        "bloqueada",
    ]
    abordagem: AbordagemLead | None = None
    whatsapp_url: str | None = None


def criar_router_oportunidades(provedor: Callable[[], Iterator[Session]]) -> APIRouter:
    """Registra consultas read-only e mutacoes explicitamente confirmadas."""
    router = APIRouter(
        prefix="/api/v1",
        tags=["Oportunidades"],
        responses={
            code: {"model": ErroResponse} for code in (401, 403, 404, 409, 422, 503)
        },
    )
    dependencia = Depends(provedor)
    filtros_query = Query()
    cobertura_query = Query()

    @router.get("/oportunidades/cobertura", response_model=CoverageResponse)
    def consultar_cobertura(
        request: Request,
        filtros: CoverageQuery = cobertura_query,
        sessao: Session = dependencia,
    ) -> CoverageResponse:
        """Consulta o recorte completo ou IDs explicitos, sem detector/escrita."""
        params = request.query_params
        if filtros.place_ids is not None:
            if set(params) != {"place_ids"}:
                raise HTTPException(422, "IDs e filtros nao podem ser combinados.")
            ids = filtros.place_ids
        else:
            if any(len(params.getlist(k)) != 1 for k in params):
                raise HTTPException(422, "Parametros duplicados.")
            valores = filtros.model_dump(exclude={"pagina", "limite", "place_ids"})
            itens, _ = filtrar_leads(sessao, **valores, limite=None)
            ids = [item["place"].place_id for item in itens]
        return cobertura(sessao, ids)

    @router.get(
        "/oportunidades/avaliacoes/lotes/{request_id}", response_model=BatchResponse
    )
    def recibo(
        request_id: UUID,
        request: Request,
        pagina: int = Query(1, ge=1),
        limite: int = Query(25, ge=1, le=100),
        sessao: Session = dependencia,
    ) -> BatchResponse:
        """Reconstrói recibo do autor por leitura exclusiva do SQLite."""
        return consultar_lote(sessao, request_id, request.state.usuario, pagina, limite)

    @router.post(
        "/oportunidades/avaliacoes/lotes/{request_id}/resolver-pendencia",
        response_model=BatchResponse,
    )
    def resolver(
        request_id: UUID,
        dados: BloqueioRequest,
        request: Request,
        sessao: Session = dependencia,
    ) -> BatchResponse:
        """Fecha UUID ausente sem cancelar ou iniciar uma execucao."""
        resolver_pendencia(
            sessao, request_id, request.state.usuario, gerenciador_tarefas.processo_id
        )
        return consultar_lote(sessao, request_id, request.state.usuario)

    @router.post(
        "/oportunidades/avaliacoes/lotes", response_model=BatchResponse, status_code=202
    )
    async def iniciar_lote(
        dados: BatchRequest,
        request: Request,
        response: Response,
        sessao: Session = dependencia,
    ) -> BatchResponse:
        """Admite intencao idempotente e agenda no manager unico do processo."""
        autor = request.state.usuario
        engine = sessao.get_bind()
        assert isinstance(engine, Engine)
        manager = gerenciador_tarefas
        if manager.admissao_lote is not None:
            with suppress(Exception):
                await asyncio.shield(manager.admissao_lote)
        permitir_novo = not manager.ocupado()
        if permitir_novo:
            manager.reserva_admissao = True

        def preparar() -> tuple[int, bool]:
            with Session(engine) as trabalho:
                try:
                    consultar_lote(trabalho, dados.request_id, autor)
                except HTTPException as exc:
                    if exc.status_code != 404:
                        raise
                    if not permitir_novo:
                        raise HTTPException(
                            409, "Operacao incompatível em andamento."
                        ) from None
                trabalho.rollback()
                return admitir(trabalho, dados, autor, manager.processo_id)

        def resposta() -> BatchResponse:
            with Session(engine) as trabalho:
                return consultar_lote(trabalho, dados.request_id, autor)

        preparacao = asyncio.create_task(asyncio.to_thread(preparar))
        if permitir_novo:
            manager.admissao_lote = preparacao
        batch_id: int | None = None
        novo = False
        try:
            preparado = await _concluir_preparacao(preparacao)
            (batch_id, novo), cancelada = preparado
            if novo:
                manager.iniciar_avaliacao_local(batch_id, autor, engine)
            else:
                response.status_code = 200
            if cancelada:
                raise asyncio.CancelledError
        except Exception:
            if novo and batch_id is not None:

                def interromper() -> None:
                    with Session(engine) as trabalho:
                        finalizar(trabalho, batch_id, interrompido=True)

                await _concluir_preparacao(
                    asyncio.create_task(asyncio.to_thread(interromper))
                )
            raise
        finally:
            if permitir_novo:
                manager.reserva_admissao = False
                if manager.admissao_lote is preparacao:
                    manager.admissao_lote = None
        return await asyncio.to_thread(resposta)

    @router.get("/oportunidades", response_model=DiscoveryResponse)
    def descoberta(
        request: Request,
        filtros: DiscoveryFilters = filtros_query,
        sessao: Session = dependencia,
    ) -> DiscoveryResponse:
        """Consulta catalogo persistido sem avaliar leads nem inicializar rotinas."""
        if any(len(request.query_params.getlist(k)) != 1 for k in request.query_params):
            raise HTTPException(422, "Parametros duplicados.")
        try:
            return consultar_descoberta(sessao, filtros)
        except OperationalError as exc:
            raise HTTPException(
                503, "Banco indisponivel. Tente consultar novamente."
            ) from exc

    @router.get(
        "/leads/{place_id}/oportunidades/historico",
        response_model=HistoricalOpportunities,
    )
    def historico(
        place_id: str,
        pagina: int = Query(1, ge=1),
        tamanho: int = Query(25, ge=1, le=100),
        sessao: Session = dependencia,
    ) -> HistoricalOpportunities:
        """Lista oportunidades persistidas, inclusive assessments antigos."""
        return consultar_historico_oportunidades(sessao, place_id, pagina, tamanho)

    @router.get("/oportunidades/{id}/acompanhamento", response_model=TrackingResponse)
    def acompanhamento(
        id: int,
        request: Request,
        pagina_revisoes: int = Query(1, ge=1),
        pagina_eventos: int = Query(1, ge=1),
        tamanho: int = Query(25, ge=1, le=100),
        request_id: UUID | None = None,
        sessao: Session = dependencia,
    ) -> TrackingResponse:
        """Le qualificacao/historico e recibo do usuario sem efeitos colaterais."""
        return consultar_acompanhamento(
            sessao,
            id,
            request.state.usuario,
            pagina_revisoes=pagina_revisoes,
            pagina_eventos=pagina_eventos,
            tamanho=tamanho,
            request_id=request_id,
        )

    @router.post("/oportunidades/{id}/revisoes", response_model=HistoryRecord)
    def revisao(
        id: int,
        dados: HumanReviewRequest,
        request: Request,
        sessao: Session = dependencia,
    ) -> HistoryRecord:
        """Registra decisao/correcao/anulacao explicita pela sessao."""
        try:
            return registrar_acompanhamento(sessao, id, request.state.usuario, dados)
        except OperationalError as exc:
            raise HTTPException(
                503, "Banco ocupado. Consulte a UUID antes de repetir."
            ) from exc

    @router.post("/oportunidades/{id}/eventos", response_model=HistoryRecord)
    def evento(
        id: int,
        dados: CommercialEventRequest,
        request: Request,
        sessao: Session = dependencia,
    ) -> HistoryRecord:
        """Registra declaracao comercial sem alterar CRM ou abordagem."""
        try:
            return registrar_acompanhamento(sessao, id, request.state.usuario, dados)
        except OperationalError as exc:
            raise HTTPException(
                503, "Banco ocupado. Consulte a UUID antes de repetir."
            ) from exc

    @router.get("/leads/{place_id}/oportunidades", response_model=AssessmentResponse)
    def consultar(place_id: str, sessao: Session = dependencia) -> AssessmentResponse:
        """Le avaliacao existente sem iniciar processamento."""
        return consultar_avaliacao(sessao, place_id)

    @router.post(
        "/leads/{place_id}/oportunidades/avaliar", response_model=AssessmentResponse
    )
    def executar(
        place_id: str,
        dados: BloqueioRequest,
        request: Request,
        sessao: Session = dependencia,
    ) -> AssessmentResponse:
        """Avalia apenas os dados armazenados, com autor derivado da sessao."""
        try:
            return avaliar_lead(sessao, place_id, request.state.usuario)
        except OperationalError as exc:
            raise HTTPException(
                503, "Banco ocupado. Consulte o estado antes de repetir."
            ) from exc

    def resposta(sessao: Session, id: int, gerar: bool) -> OpportunityApproachResponse:
        try:
            estado, abordagem, place = (
                gerar_texto(sessao, id) if gerar else consultar_texto(sessao, id)
            )
        except OperationalError as exc:
            raise HTTPException(
                503, "Banco ocupado. Consulte o estado antes de repetir."
            ) from exc
        except ValueError as exc:
            raise HTTPException(503, "Falha de geracao. Consulte a avaliacao.") from exc
        return OpportunityApproachResponse.model_validate(
            {
                "estado": estado,
                "abordagem": abordagem,
                "whatsapp_url": (
                    formatar_link_whatsapp(
                        place.national_phone_number, abordagem.mensagem_whatsapp
                    )
                    or None
                )
                if abordagem and place.national_phone_number
                else None,
            }
        )

    @router.get(
        "/oportunidades/{id}/abordagem", response_model=OpportunityApproachResponse
    )
    def consultar_abordagem(
        id: int, sessao: Session = dependencia
    ) -> OpportunityApproachResponse:
        """Le somente cache compativel e ainda permitido."""
        return resposta(sessao, id, False)

    @router.post(
        "/oportunidades/{id}/abordagem", response_model=OpportunityApproachResponse
    )
    def gerar_abordagem(
        id: int, dados: BloqueioRequest, sessao: Session = dependencia
    ) -> OpportunityApproachResponse:
        """Gera explicitamente sob reserva, sem retries ou chamadas externas."""
        return resposta(sessao, id, True)

    from mapscout.web.relatos import criar_router_relatos

    router.include_router(criar_router_relatos(provedor))
    return router
