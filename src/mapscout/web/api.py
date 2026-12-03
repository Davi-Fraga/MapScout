"""Adaptador REST de sessao, consultas e mutacoes do frontend incremental."""

import math
from collections.abc import Callable, Iterator
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlmodel import Session

from mapscout.ai.cache import consultar_abordagem_cache
from mapscout.ai.client import AncoragemError, obter_ou_gerar_abordagem
from mapscout.auth import COOKIE_NAME, gerar_token_sessao, verificar_credenciais
from mapscout.db.models import Blocklist, Place, StatusLead
from mapscout.db.repo import (
    adicionar_blocklist,
    adicionar_nota_lead,
    atualizar_status_lead,
    esta_bloqueado,
    listar_notas_lead,
)
from mapscout.dominios import e_compartilhado
from mapscout.export import (
    ConsentimentoError,
    construir_registros_exportacao,
    formatar_link_whatsapp,
    serializar_exportacao,
)
from mapscout.normalize.domain import dominio_registravel
from mapscout.normalize.phone import normalizar_telefone
from mapscout.web.cookies import cookie_seguro, definir_cookie_sessao
from mapscout.web.exportacao import preparar_exportacao
from mapscout.web.queries import (
    consultar_dashboard,
    filtrar_leads,
    listar_cidades,
    resolver_nivel_presenca,
    score_efetivo,
)
from mapscout.web.schemas import (
    AbordagemRequest,
    AbordagemResponse,
    BloqueioRequest,
    BloqueioResponse,
    DashboardResponse,
    ErroResponse,
    ExportacaoFiltros,
    ExportacaoPreviaResponse,
    ExportacaoRequest,
    FalhaComercialResponse,
    IdentificadoresBloqueioResponse,
    KanbanColunaResponse,
    KanbanFiltros,
    KanbanPaginaResponse,
    KanbanResponse,
    LeadDetalheResponse,
    LeadResponse,
    LeadsResponse,
    LoginRequest,
    NotaRequest,
    NotaResponse,
    NotasResponse,
    RegistroBloqueioResponse,
    SessaoResponse,
    StatusLeadRequest,
)


def _resposta_lead(place: Place, score: float, sessao: Session) -> LeadResponse:
    campos = place.model_dump(include=set(LeadResponse.model_fields))
    campos["score"] = score
    campos["presence_level"] = resolver_nivel_presenca(place)
    campos["bloqueado"] = esta_bloqueado(sessao, place) is not None
    return LeadResponse.model_validate(campos)


def _resposta_detalhe(place: Place, sessao: Session) -> LeadDetalheResponse:
    campos = place.model_dump(include=set(LeadDetalheResponse.model_fields))
    campos["score"] = score_efetivo(place)
    campos["score_registrado"] = place.score
    campos["presence_level_registrado"] = place.presence_level
    campos["presence_level"] = resolver_nivel_presenca(place)
    campos["bloqueado"] = esta_bloqueado(sessao, place) is not None
    return LeadDetalheResponse.model_validate(campos)


def _resposta_bloqueio(place: Place, registro: Blocklist | None) -> BloqueioResponse:
    dominio = dominio_registravel(place.website_uri)
    telefone, _ = normalizar_telefone(place.national_phone_number)
    return BloqueioResponse(
        bloqueado=registro is not None,
        registro=RegistroBloqueioResponse.model_validate(registro)
        if registro
        else None,
        identificadores=IdentificadoresBloqueioResponse(
            place_id=place.place_id,
            telefone_e164=telefone,
            dominio=dominio,
            dominio_aplicavel=bool(dominio and not e_compartilhado(dominio)),
        ),
    )


def criar_router(provedor_sessao: Callable[[], Iterator[Session]]) -> APIRouter:
    """Cria endpoints com a mesma dependencia de banco utilizada pelo legado."""
    router = APIRouter(
        prefix="/api/v1",
        tags=["Painel React"],
        responses={code: {"model": ErroResponse} for code in (401, 403, 503)},
    )
    dependencia = Depends(provedor_sessao)

    @router.get("/exportacoes/previa", response_model=ExportacaoPreviaResponse)
    def previa_exportacao(
        filtros: Annotated[ExportacaoFiltros, Query()],
        sessao: Session = dependencia,
    ) -> ExportacaoPreviaResponse:
        """Consulta filtros e elegibilidade sem gerar texto/cache ou arquivo."""
        _, previa = preparar_exportacao(sessao, filtros)
        return previa

    @router.post(
        "/exportacoes",
        response_class=Response,
        responses={
            200: {
                "content": {
                    tipo: {"schema": {"type": "string", "format": "binary"}}
                    for tipo in ("text/csv", "application/json")
                },
                "description": "Arquivo de leads, sem caminho interno.",
            },
            409: {"model": FalhaComercialResponse},
            503: {"model": FalhaComercialResponse},
        },
    )
    def exportar(dados: ExportacaoRequest, sessao: Session = dependencia) -> Response:
        """Gera download isolado, com consentimento verificado antes de geracao."""
        places, previa = preparar_exportacao(sessao, dados.filtros)
        if previa.sem_abordagem and (
            not dados.gerar_abordagens or previa.sem_abordagem > dados.max_geracoes
        ):
            return JSONResponse(
                status_code=409,
                content={
                    "codigo": "consentimento_necessario",
                    "detail": (
                        f"Existem {previa.sem_abordagem} leads sem abordagem valida. "
                        "Consulte a previa e autorize explicitamente a geracao."
                    ),
                },
            )
        try:
            registros = construir_registros_exportacao(
                sessao,
                places,
                gerar_abordagens=dados.gerar_abordagens,
                max_geracoes=dados.max_geracoes,
            )
            conteudo = serializar_exportacao(registros, formato=dados.formato)
        except ConsentimentoError:
            return JSONResponse(
                status_code=409,
                content={
                    "codigo": "consentimento_necessario",
                    "detail": "O cache mudou. Consulte a previa novamente.",
                },
            )
        except AncoragemError:
            return JSONResponse(
                status_code=409,
                content={
                    "codigo": "falha_ancoragem",
                    "detail": (
                        "Abordagem rejeitada pela validacao de ancoragem. "
                        "Nenhum arquivo foi entregue."
                    ),
                },
            )
        except Exception:
            return JSONResponse(
                status_code=503,
                content={
                    "codigo": "falha_geracao",
                    "detail": (
                        "Nao foi possivel concluir a exportacao. "
                        "Consulte a previa antes de tentar novamente."
                    ),
                },
            )
        return Response(
            conteudo,
            media_type="text/csv" if dados.formato == "csv" else "application/json",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="leads_mapscout.{dados.formato}"'
                ),
                "X-Export-Count": str(len(registros)),
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.get(
        "/leads/{place_id}/abordagem",
        response_model=AbordagemResponse,
        responses={404: {"model": ErroResponse}},
    )
    def consultar_abordagem(
        place_id: str, sessao: Session = dependencia
    ) -> AbordagemResponse:
        """Consulta somente cache compativel e ancorado, sem gerar ou escrever."""
        place = sessao.get(Place, place_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        cache = consultar_abordagem_cache(sessao, place)
        link = (
            formatar_link_whatsapp(
                place.national_phone_number, cache.abordagem.mensagem_whatsapp
            )
            if cache.abordagem
            else None
        )
        return AbordagemResponse(
            estado=cache.estado, abordagem=cache.abordagem, whatsapp_url=link or None
        )

    @router.post(
        "/leads/{place_id}/abordagem",
        response_model=AbordagemResponse,
        responses={
            404: {"model": ErroResponse},
            409: {"model": FalhaComercialResponse},
            503: {"model": FalhaComercialResponse},
        },
    )
    def gerar_abordagem(
        place_id: str,
        dados: AbordagemRequest,
        sessao: Session = dependencia,
    ) -> AbordagemResponse | JSONResponse:
        """Obtem/gera rascunho atual apenas por acao explicita do usuario."""
        place = sessao.get(Place, place_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        try:
            abordagem, estado = obter_ou_gerar_abordagem(place, sessao=sessao)
        except AncoragemError:
            return JSONResponse(
                status_code=409,
                content={
                    "codigo": "falha_ancoragem",
                    "detail": "Abordagem rejeitada pela validacao de ancoragem.",
                },
            )
        except Exception:
            return JSONResponse(
                status_code=503,
                content={
                    "codigo": "falha_geracao",
                    "detail": (
                        "Nao foi possivel gerar a abordagem. "
                        "Consulte o estado antes de tentar novamente."
                    ),
                },
            )
        return AbordagemResponse(
            estado=estado,
            abordagem=abordagem,
            whatsapp_url=formatar_link_whatsapp(
                place.national_phone_number, abordagem.mensagem_whatsapp
            )
            or None,
        )

    @router.post(
        "/login",
        response_model=SessaoResponse,
        responses={429: {"model": ErroResponse}},
    )
    def login(
        dados: LoginRequest, request: Request, response: Response
    ) -> SessaoResponse:
        """Autentica com as credenciais existentes e estabelece cookie HttpOnly."""
        usuario = dados.usuario.strip().lower()
        if not verificar_credenciais(usuario, dados.senha):
            raise HTTPException(status_code=401, detail="Usuario ou senha incorretos.")
        try:
            token = gerar_token_sessao(usuario)
        except RuntimeError as erro:
            raise HTTPException(
                status_code=503, detail="Autenticacao nao configurada."
            ) from erro
        definir_cookie_sessao(response, token, cookie_seguro(request))
        return SessaoResponse(usuario=usuario)

    @router.get("/sessao", response_model=SessaoResponse)
    def sessao(request: Request) -> SessaoResponse:
        """Retorna somente a identidade da sessao validada pelo middleware."""
        return SessaoResponse(usuario=request.state.usuario)

    @router.post("/logout", status_code=204)
    def logout() -> Response:
        """Encerra a sessao atual sem redirecionamento HTML."""
        response = Response(status_code=204)
        response.delete_cookie(COOKIE_NAME)
        return response

    @router.get("/dashboard", response_model=DashboardResponse)
    def dashboard(sessao: Session = dependencia) -> DashboardResponse:
        """Consulta metricas existentes sem disparar jobs ou chamadas externas."""
        return DashboardResponse.model_validate(
            {**consultar_dashboard(sessao), "cidades": listar_cidades(sessao)}
        )

    @router.get("/leads", response_model=LeadsResponse)
    def leads(
        sessao: Session = dependencia,
        busca: Annotated[str | None, Query(max_length=200)] = None,
        cidade: Annotated[str | None, Query(max_length=200)] = None,
        nivel: Annotated[int | None, Query(ge=0, le=9)] = None,
        status_lead: StatusLead | None = None,
        min_score: Annotated[float, Query(ge=0, allow_inf_nan=False)] = 0,
        pagina: Annotated[int, Query(ge=1)] = 1,
        limite: Annotated[int, Query(ge=1, le=100)] = 50,
        ordenacao: Literal["score_desc", "nome_asc", "recentes"] = "score_desc",
    ) -> LeadsResponse:
        """Filtra leads pela consulta compartilhada com a interface Jinja."""
        itens, total = filtrar_leads(
            sessao,
            busca=busca,
            cidade=cidade,
            nivel=nivel,
            status_lead=status_lead,
            min_score=min_score,
            pagina=pagina,
            limite=limite,
            ordenacao=ordenacao,
        )
        resultados = []
        for item in itens:
            place: Place = item["place"]
            resultados.append(_resposta_lead(place, item["score"], sessao))
        return LeadsResponse(
            items=resultados,
            total=total,
            pagina=pagina,
            limite=limite,
            total_paginas=max(1, math.ceil(total / limite)),
            ordenacao=ordenacao,
        )

    @router.get("/kanban", response_model=KanbanResponse)
    def kanban(
        filtros: Annotated[KanbanFiltros, Query()],
        sessao: Session = dependencia,
    ) -> KanbanResponse:
        """Seleciona uma vez e pagina as seis etapas sem escrita ou geracao."""
        itens, total = filtrar_leads(
            sessao,
            busca=filtros.busca,
            cidade=filtros.cidade,
            nivel=filtros.nivel,
            status_lead=filtros.status_lead,
            min_score=filtros.min_score,
            ordenacao=filtros.ordenacao,
            limite=None,
        )
        grupos: dict[str, list[dict[str, Any]]] = {
            status.value: [] for status in StatusLead
        }
        grupos["inconsistentes"] = []
        for item in itens:
            status = item["place"].status_lead
            grupos[status if status in grupos else "inconsistentes"].append(item)

        def pagina(grupo: str) -> KanbanPaginaResponse:
            selecionados = grupos[grupo]
            paginas = max(1, math.ceil(len(selecionados) / filtros.limite))
            atual = min(getattr(filtros, f"pagina_{grupo}"), paginas)
            inicio = (atual - 1) * filtros.limite
            return KanbanPaginaResponse(
                items=[
                    _resposta_lead(item["place"], item["score"], sessao)
                    for item in selecionados[inicio : inicio + filtros.limite]
                ],
                total=len(selecionados),
                pagina=atual,
                total_paginas=paginas,
            )

        return KanbanResponse(
            colunas=[
                KanbanColunaResponse(status=status, **pagina(status.value).model_dump())
                for status in StatusLead
            ],
            inconsistencias=pagina("inconsistentes"),
            total=total,
            limite=filtros.limite,
            ordenacao=filtros.ordenacao,
        )

    @router.get(
        "/leads/{place_id}",
        response_model=LeadDetalheResponse,
        responses={404: {"model": ErroResponse}},
    )
    def detalhe(place_id: str, sessao: Session = dependencia) -> LeadDetalheResponse:
        """Le apenas dados persistidos e score efetivo, sem gerar abordagem/cache."""
        place = sessao.get(Place, place_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        return _resposta_detalhe(place, sessao)

    @router.patch(
        "/leads/{place_id}/status",
        response_model=LeadDetalheResponse,
        responses={404: {"model": ErroResponse}},
    )
    def alterar_status(
        place_id: str, dados: StatusLeadRequest, sessao: Session = dependencia
    ) -> LeadDetalheResponse:
        """Persiste somente o status pelo repositorio existente e retorna o lead."""
        if not atualizar_status_lead(sessao, place_id, dados.status_lead.value):
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        place = sessao.get(Place, place_id)
        assert place is not None
        return _resposta_detalhe(place, sessao)

    @router.get(
        "/leads/{place_id}/block",
        response_model=BloqueioResponse,
        responses={404: {"model": ErroResponse}},
    )
    def bloqueio(place_id: str, sessao: Session = dependencia) -> BloqueioResponse:
        """Consulta bloqueio efetivo e identificadores sem gravar ou enriquecer."""
        place = sessao.get(Place, place_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        return _resposta_bloqueio(place, esta_bloqueado(sessao, place))

    @router.post(
        "/leads/{place_id}/block",
        response_model=BloqueioResponse,
        status_code=201,
        responses={404: {"model": ErroResponse}},
    )
    def registrar_bloqueio(
        place_id: str,
        dados: BloqueioRequest,
        sessao: Session = dependencia,
    ) -> BloqueioResponse:
        """Registra opt-out com a regra e o motivo existentes do painel web."""
        place = sessao.get(Place, place_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        registro = adicionar_blocklist(
            sessao,
            place_id=place.place_id,
            telefone=place.national_phone_number,
            dominio=place.website_uri,
            motivo="Opt-out pelo painel web",
        )
        sessao.commit()
        sessao.refresh(registro)
        return _resposta_bloqueio(place, registro)

    @router.get(
        "/leads/{place_id}/notas",
        response_model=NotasResponse,
        responses={404: {"model": ErroResponse}},
    )
    def notas(place_id: str, sessao: Session = dependencia) -> NotasResponse:
        """Consulta somente o historico persistido de um lead existente."""
        if sessao.get(Place, place_id) is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        return NotasResponse(
            items=[
                NotaResponse.model_validate(n)
                for n in listar_notas_lead(sessao, place_id)
            ]
        )

    @router.post(
        "/leads/{place_id}/notas",
        response_model=NotaResponse,
        status_code=201,
        responses={404: {"model": ErroResponse}},
    )
    def adicionar_nota(
        place_id: str,
        dados: NotaRequest,
        request: Request,
        sessao: Session = dependencia,
    ) -> NotaResponse:
        """Adiciona texto comum com autoria da sessao e timestamp do repositorio."""
        if sessao.get(Place, place_id) is None:
            raise HTTPException(status_code=404, detail="Lead nao encontrado.")
        nota = adicionar_nota_lead(
            sessao, place_id=place_id, texto=dados.texto, autor=request.state.usuario
        )
        return NotaResponse.model_validate(nota)

    return router
