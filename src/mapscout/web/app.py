"""Aplicação web FastAPI com painel interativo HTMX do MapScout."""

from __future__ import annotations

import math
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, suppress
from html import escape
from pathlib import Path
from typing import Annotated, Any, Literal

import dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BeforeValidator, Field
from sqlmodel import Session
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from mapscout.ai.cache import consultar_abordagem_cache
from mapscout.auth import (
    COOKIE_NAME,
    gerar_token_sessao,
    validar_token_sessao,
    verificar_credenciais,
)
from mapscout.config import (
    interface_principal,
    modo_revisao,
    origem_publica_fixa,
    scheduler_ativado,
)
from mapscout.db.models import Place, StatusLead
from mapscout.db.readiness import validar_banco_preparado
from mapscout.db.repo import (
    adicionar_blocklist,
    adicionar_nota_lead,
    atualizar_status_lead,
    listar_notas_lead,
    listar_zonas_varridas,
)
from mapscout.db.session import abrir_sessao, criar_engine
from mapscout.export import (
    ConsentimentoError,
    formatar_link_whatsapp,
    gerar_conteudo_qualificado,
)
from mapscout.geo.cidades import (
    CIDADES_BRASIL,
    buscar_cidades,
    calcular_deslocamento_coordenadas,
)
from mapscout.tasks.manager import gerenciador_tarefas
from mapscout.tasks.scheduler import (
    consultar_automacoes,
    executar_rotina_manual,
    iniciar_agendador,
    listar_tarefas_agendadas,
    parar_agendador,
)
from mapscout.web.api import criar_router
from mapscout.web.automacoes import (
    ExecutarRotinaRequest,
    criar_router_automacoes,
    validar_execucao_rotina,
)
from mapscout.web.cookies import cookie_seguro, definir_cookie_sessao
from mapscout.web.entrada import destino_react, filtros_entrada
from mapscout.web.ingress import PublicIngressMiddleware
from mapscout.web.operacoes import (
    EnriquecimentoRequest,
    VarreduraRequest,
    criar_router_operacoes,
)
from mapscout.web.oportunidades import criar_router_oportunidades
from mapscout.web.pilot_policy import ReviewPolicyMiddleware, validar_banco_revisao
from mapscout.web.queries import (
    consultar_dashboard,
    listar_cidades,
    score_efetivo,
)
from mapscout.web.queries import filtrar_leads as _filtrar_leads
from mapscout.web.queries import preparar_item_lead as _preparar_item_lead
from mapscout.web.schemas import (
    ExportacaoFiltros,
    LoginRequest,
    NotaRequest,
    StatusLeadRequest,
)
from mapscout.web.security import (
    ler_formulario,
    origem_valida,
    parametros_legados_validos,
    url_externa_segura,
    validar_formulario,
)
from mapscout.web.security import (
    login_limiter as login_limiter,
)

MODO_REVISAO = modo_revisao()
validar_banco_revisao(MODO_REVISAO)
dotenv.load_dotenv()
# A dotenv file cannot enable a restricted instance after its preflight was skipped.
if modo_revisao() != MODO_REVISAO:
    raise RuntimeError(
        "Modo de revisao deve ser definido no ambiente antes da importacao."
    )
INTERFACE_PRINCIPAL = interface_principal()
SCHEDULER_ATIVADO = scheduler_ativado()
ORIGEM_PUBLICA_FIXA = origem_publica_fixa()

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
FRONTEND_DIR = BASE_DIR.parents[2] / "frontend" / "dist"

_engine = criar_engine()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Gerencia ciclo de vida do servidor e do agendador APScheduler."""
    if MODO_REVISAO != "desativado":
        raise RuntimeError("Modo de revisao exige lifespan=off.")
    validar_banco_preparado(_engine)
    from mapscout.db.opportunity_batches import reconciliar_restart

    inicio_agendador_tentado = False
    try:
        with abrir_sessao(_engine) as sessao:
            reconciliar_restart(sessao, gerenciador_tarefas.processo_id)
        if SCHEDULER_ATIVADO:
            # A inicialização pode falhar depois de criar/iniciar a instância.
            inicio_agendador_tentado = True
            iniciar_agendador(_engine)
        yield
    finally:
        try:
            if inicio_agendador_tentado:
                parar_agendador()
        finally:
            if (
                gerenciador_tarefas.tipo == "avaliacao_local"
                and gerenciador_tarefas.esta_ativa()
            ):
                import asyncio

                tarefa = gerenciador_tarefas._tarefa_async
                assert tarefa is not None
                tarefa.cancel()
                with suppress(asyncio.CancelledError):
                    await tarefa


class AuthMiddleware(BaseHTTPMiddleware):
    """Protege o acesso à aplicação exigindo autenticação por cookie de sessão."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Verifica se a requisição possui sessão válida ou redireciona para login."""
        caminho = request.url.path
        api_json = caminho.startswith("/api/v1/")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not origem_valida(
            request
        ):
            return Response(
                content='{"detail":"Origem nao autorizada."}',
                status_code=403,
                media_type="application/json",
                headers={"Cache-Control": "no-store"},
            )
        if request.method == "POST" and caminho in {"/login", "/api/v1/login"}:
            ip = (
                "global-public-ingress"
                if request.scope.get("mapscout.public_origin")
                else request.client.host
                if request.client
                else "desconhecido"
            )
            espera = login_limiter.tentar(ip)
            if espera:
                return Response(
                    content='{"detail":"Muitas tentativas. Aguarde um minuto."}',
                    status_code=429,
                    media_type="application/json",
                    headers={"Cache-Control": "no-store", "Retry-After": str(espera)},
                )
        if not parametros_legados_validos(request):
            return Response(
                content='{"detail":"Parametros extras ou duplicados."}',
                status_code=422,
                media_type="application/json",
                headers={"Cache-Control": "no-store"},
            )
        if (
            caminho == "/login"
            or caminho == "/ping"
            or caminho == "/health"
            or caminho.startswith("/static")
            or caminho == "/favicon.ico"
            or caminho == "/api/v1/login"
            or caminho == "/app"
            or caminho.startswith("/app/")
            or (caminho == "/" and INTERFACE_PRINCIPAL == "react")
        ):
            response = await call_next(request)
            if api_json or caminho == "/login":
                response.headers["Cache-Control"] = "no-store"
            return response

        token = request.cookies.get(COOKIE_NAME)
        usuario = validar_token_sessao(token) if token else None

        if usuario is None:
            if api_json:
                return Response(
                    content='{"detail":"Sessao ausente ou expirada."}',
                    status_code=401,
                    media_type="application/json",
                    headers={"Cache-Control": "no-store"},
                )
            if request.headers.get("HX-Request") == "true":
                return Response(
                    content="",
                    status_code=200,
                    headers={"HX-Redirect": "/login"},
                )
            return RedirectResponse(url="/login", status_code=303)

        request.state.usuario = usuario
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response


app = FastAPI(title="MapScout — Radar de Prospecção", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(AuthMiddleware)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)
templates.env.filters["safe_external_url"] = url_externa_segura


def obter_sessao() -> Iterator[Session]:
    """Devolve uma nova sessão de banco de dados para os endpoints."""
    with abrir_sessao(_engine) as sessao:
        yield sessao


SessaoDep = Annotated[Session, Depends(obter_sessao)]
app.include_router(criar_router(obter_sessao))
app.include_router(criar_router_oportunidades(obter_sessao))
app.include_router(criar_router_operacoes(obter_sessao, lambda: _engine))
app.include_router(criar_router_automacoes(lambda: _engine))
app.add_middleware(
    ReviewPolicyMiddleware,
    modo=MODO_REVISAO,
    routes=app.routes,
    frontend=FRONTEND_DIR,
)
app.add_middleware(PublicIngressMiddleware, origin=ORIGEM_PUBLICA_FIXA)


@app.get("/app", include_in_schema=False)
@app.get("/app/{caminho:path}", include_in_schema=False)
def frontend_react(caminho: str = "") -> Response:
    """Serve assets e rotas SPA sob /app sem capturar API ou painel antigo."""
    raiz = FRONTEND_DIR.resolve()
    arquivo = (raiz / caminho).resolve()
    if not arquivo.is_relative_to(raiz):
        raise HTTPException(status_code=404)
    if arquivo.is_file():
        return FileResponse(arquivo)
    if caminho.startswith("assets/"):
        raise HTTPException(status_code=404)
    index_spa = raiz / "index.html"
    if not index_spa.is_file():
        raise HTTPException(status_code=503, detail="Build frontend indisponivel.")
    html = index_spa.read_text(encoding="utf-8")
    html = html.replace(
        "</head>",
        f'<meta name="mapscout-modo-revisao" content="{MODO_REVISAO}"></head>',
    )
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


def _normalizar_nivel_vazio(valor: object) -> object:
    return None if valor == "" else valor


NivelFiltro = Annotated[
    Annotated[int, Field(ge=0, le=9)] | None,
    BeforeValidator(_normalizar_nivel_vazio),
    Query(),
]


@app.get("/", include_in_schema=False)
def entrada(request: Request, sessao: SessaoDep) -> Response:
    """Seleciona a interface sem alterar dados nem aceitar URLs de retorno."""
    if INTERFACE_PRINCIPAL == "react":
        return RedirectResponse(
            destino_react(filtros_entrada(request)),
            status_code=303,
            headers={"Cache-Control": "no-store"},
        )
    return index(request, sessao)


@app.get("/legado", response_class=HTMLResponse, include_in_schema=False)
def index(request: Request, sessao: SessaoDep) -> HTMLResponse:
    """Renderiza o painel principal do MapScout com métricas agregadas."""
    stats = consultar_dashboard(sessao)
    cidades = listar_cidades(sessao)

    filtros = filtros_entrada(request)
    campos = filtros.model_dump(exclude={"modo"})
    leads, total_filtrado = _filtrar_leads(sessao, **campos)
    total_paginas = max(1, math.ceil(total_filtrado / filtros.limite))

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "leads": leads,
            "total_filtrado": total_filtrado,
            **campos,
            "filtros_entrada": campos,
            "total_paginas": total_paginas,
            "cidades": [c for c in cidades if c],
            "stats": stats,
            "task": gerenciador_tarefas.obter_status(),
        },
    )


@app.get("/partials/leads", response_class=HTMLResponse)
def filtrar_leads_endpoint(
    request: Request,
    sessao: SessaoDep,
    busca: str | None = Query(default=None, max_length=200),
    cidade: str | None = Query(default=None, max_length=200),
    nivel: NivelFiltro = None,
    status_lead: Annotated[
        StatusLead | None, BeforeValidator(_normalizar_nivel_vazio)
    ] = None,
    min_score: float = Query(default=0.0, ge=0, allow_inf_nan=False),
    pagina: int = Query(default=1, ge=1),
    limite: int = Query(default=50, ge=1, le=100),
) -> HTMLResponse:
    """Endpoint HTMX que retorna apenas a tabela de leads filtrada com paginação."""
    leads, total_filtrado = _filtrar_leads(
        sessao,
        busca=busca,
        cidade=cidade,
        nivel=nivel,
        status_lead=status_lead,
        min_score=min_score,
        pagina=pagina,
        limite=limite,
    )
    total_paginas = max(1, math.ceil(total_filtrado / limite))

    return templates.TemplateResponse(
        request=request,
        name="partials/tabela_leads.html",
        context={
            "leads": leads,
            "total_filtrado": total_filtrado,
            "pagina": pagina,
            "limite": limite,
            "total_paginas": total_paginas,
        },
    )


@app.get("/partials/lead/{place_id}", response_class=HTMLResponse)
def detalhar_lead_modal(
    request: Request,
    place_id: str,
    sessao: SessaoDep,
) -> HTMLResponse:
    """Carrega o modal com a auditoria completa, pitches e histórico de anotações."""
    place = sessao.get(Place, place_id)
    if not place:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    score = score_efetivo(place)
    abordagem = consultar_abordagem_cache(sessao, place).abordagem
    link_whats = (
        formatar_link_whatsapp(place.national_phone_number, abordagem.mensagem_whatsapp)
        if abordagem
        else ""
    )
    notas = listar_notas_lead(sessao, place_id)

    return templates.TemplateResponse(
        request=request,
        name="partials/lead_modal.html",
        context={
            "place": place,
            "score": score,
            "abordagem": abordagem,
            "link_whatsapp": link_whats,
            "notas": notas,
        },
    )


@app.get("/partials/kanban", response_class=HTMLResponse)
def kanban_endpoint(
    request: Request,
    sessao: SessaoDep,
    busca: str | None = Query(default=None, max_length=200),
    cidade: str | None = Query(default=None, max_length=200),
    nivel: NivelFiltro = None,
    min_score: float = Query(default=0.0, ge=0, allow_inf_nan=False),
    limite_por_coluna: int = Query(default=25, ge=1, le=100),
    status_lead: Annotated[
        StatusLead | None, BeforeValidator(_normalizar_nivel_vazio)
    ] = None,
) -> HTMLResponse:
    """Retorna o quadro Kanban com os top leads mais quentes de cada etapa comercial."""
    status_lista = [
        "novo",
        "contatado",
        "em_conversa",
        "proposta",
        "fechado",
        "perdido",
    ]
    leads_por_status: dict[str, list[dict[str, Any]]] = {}

    for st in status_lista:
        if status_lead is not None and status_lead.value != st:
            leads_por_status[st] = []
            continue
        leads_col, _ = _filtrar_leads(
            sessao,
            busca=busca,
            cidade=cidade,
            nivel=nivel,
            status_lead=st,
            min_score=min_score,
            pagina=1,
            limite=limite_por_coluna,
        )
        leads_por_status[st] = leads_col

    return templates.TemplateResponse(
        request=request,
        name="partials/kanban.html",
        context={"leads_por_status": leads_por_status},
    )


async def _formulario_status(request: Request) -> dict[str, str]:
    return await ler_formulario(
        request,
        {
            "status",
            "novo_status",
            "busca",
            "cidade",
            "nivel",
            "status_lead",
            "min_score",
            "modo",
            "pagina",
            "limite",
            "ordenacao",
        },
    )


@app.post("/api/leads/{place_id}/status", response_class=HTMLResponse)
@app.post("/api/lead/{place_id}/status", response_class=HTMLResponse)
def atualizar_status_lead_endpoint(
    request: Request,
    place_id: str,
    sessao: SessaoDep,
    parsed: Annotated[dict[str, str], Depends(_formulario_status)],
    status: str | None = Query(default=None),
) -> HTMLResponse:
    """Atualiza o estágio e devolve o fragmento correspondente ao alvo HTMX."""
    candidatos = [
        v for v in (status, parsed.get("status"), parsed.get("novo_status")) if v
    ]
    if len(set(candidatos)) != 1:
        raise HTTPException(422, "Status ausente ou ambiguo.")
    dados_status = validar_formulario(StatusLeadRequest, {"status_lead": candidatos[0]})
    filtros = validar_formulario(
        ExportacaoFiltros,
        {
            k: v
            for k, v in parsed.items()
            if k in ExportacaoFiltros.model_fields and v != ""
        },
    )
    modo = parsed.get("modo", "kanban")
    if modo not in {"kanban", "tabela"}:
        raise HTTPException(422, "Modo invalido.")
    if sessao.get(Place, place_id) is None:
        raise HTTPException(404, "Lead nao encontrado.")
    atualizar_status_lead(sessao, place_id, dados_status.status_lead.value)

    if request.headers.get("HX-Target") == f"lead-row-{place_id}":
        place = sessao.get(Place, place_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Lead não encontrado")
        return templates.TemplateResponse(
            request=request,
            name="partials/linha_lead.html",
            context={"item": _preparar_item_lead(sessao, place)},
        )

    nivel, min_score = filtros.nivel, filtros.min_score
    busca, cidade = filtros.busca, filtros.cidade
    if modo == "tabela":
        return filtrar_leads_endpoint(
            request,
            sessao,
            busca=busca,
            cidade=cidade,
            nivel=nivel,
            status_lead=filtros.status_lead,
            min_score=min_score,
            pagina=1,
            limite=50,
        )
    return kanban_endpoint(
        request,
        sessao,
        busca=busca,
        cidade=cidade,
        nivel=nivel,
        min_score=min_score,
        limite_por_coluna=25,
        status_lead=filtros.status_lead,
    )


async def _formulario_nota(request: Request) -> NotaRequest:
    return validar_formulario(
        NotaRequest, dict(await ler_formulario(request, {"texto"}))
    )


@app.post("/api/leads/{place_id}/notas", response_class=HTMLResponse)
def adicionar_nota_endpoint(
    request: Request,
    place_id: str,
    sessao: SessaoDep,
    dados: Annotated[NotaRequest, Depends(_formulario_nota)],
) -> HTMLResponse:
    """Adiciona anotação de contato e histórico ao lead."""
    if sessao.get(Place, place_id) is None:
        raise HTTPException(404, "Lead nao encontrado.")
    adicionar_nota_lead(
        sessao, place_id=place_id, texto=dados.texto, autor=request.state.usuario
    )

    notas = listar_notas_lead(sessao, place_id)
    html_itens = []
    for n in notas:
        dt_str = n.criado_em.strftime("%d/%m às %H:%M") if n.criado_em else ""
        html_itens.append(
            '<div style="background: rgba(255, 255, 255, 0.03); '
            "border: 1px solid rgba(255, 255, 255, 0.05); "
            'border-radius: 4px; padding: 6px 10px; font-size: 12px;">'
            f'<div style="display: flex; justify-content: space-between; '
            f'color: var(--text-dim); font-size: 10px; margin-bottom: 2px;">'
            f"<span>👤 {escape(n.autor)}</span><span>{dt_str}</span></div>"
            f'<div style="color: #fff;">{escape(n.texto)}</div></div>'
        )

    conteudo = "\n".join(html_itens) or (
        '<div style="font-size: 12px; color: var(--text-dim); '
        'text-align: center; padding: 6px;">Nenhuma anotação.</div>'
    )
    return HTMLResponse(content=conteudo)


async def _formulario_vazio(request: Request) -> dict[str, str]:
    return await ler_formulario(request, set())


@app.post("/api/leads/{place_id}/block", response_class=HTMLResponse)
@app.post("/api/lead/{place_id}/block", response_class=HTMLResponse)
def bloquear_lead_endpoint(
    request: Request,
    place_id: str,
    sessao: SessaoDep,
    _formulario: Annotated[dict[str, str], Depends(_formulario_vazio)],
) -> HTMLResponse:
    """Registra opt-out definitivo do lead e remove da visualização."""
    place = sessao.get(Place, place_id)
    if place is None:
        raise HTTPException(404, "Lead nao encontrado.")
    if place:
        adicionar_blocklist(
            sessao,
            place_id=place.place_id,
            telefone=place.national_phone_number,
            dominio=place.website_uri,
            motivo="Opt-out pelo painel web",
        )
        sessao.commit()

    return HTMLResponse(content="")


@app.get("/exportar")
def exportar_csv_endpoint(
    sessao: SessaoDep,
) -> Response:
    """Baixa CSV com cache valido sem gerar abordagens durante o GET."""
    try:
        conteudo, _ = gerar_conteudo_qualificado(
            sessao, formato="csv", gerar_abordagens=False
        )
    except ConsentimentoError:
        return HTMLResponse(
            "Existem abordagens ausentes ou invalidas. "
            '<a href="/app/leads">Abra a previa no painel React para autorizar '
            "explicitamente a geracao e exportar.</a>",
            status_code=409,
            headers={"Cache-Control": "no-store"},
        )
    return Response(
        conteudo,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="leads_mapscout.csv"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/partials/jobs/status", response_class=HTMLResponse)
def obter_status_job(request: Request) -> HTMLResponse:
    """Devolve o componente HTML com o progresso do job ativo em tempo real."""
    return templates.TemplateResponse(
        request=request,
        name="partials/job_status.html",
        context={"task": gerenciador_tarefas.obter_status()},
    )


@app.get("/favicon.ico")
def favicon_endpoint() -> HTMLResponse:
    """Devolve favicon SVG direto para evitar erros 404 no console."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<text y=".9em" font-size="90">🎯</text></svg>'
    )
    return HTMLResponse(content=svg, media_type="image/svg+xml")


@app.get("/api/cidades/busca")
def buscar_cidades_endpoint(
    q: str = Query(default="", max_length=200),
) -> list[dict[str, Any]]:
    """Busca cidades brasileiras por nome e devolve coordenadas geográficas."""
    return buscar_cidades(q)


@app.get("/api/geo/deslocamento")
def geo_deslocamento_endpoint(
    lat: float = Query(..., ge=-90, le=90, allow_inf_nan=False),
    lng: float = Query(..., ge=-180, le=180, allow_inf_nan=False),
    direcao: Literal[
        "norte", "sul", "leste", "oeste", "nordeste", "noroeste", "sudeste", "sudoeste"
    ] = Query(...),
    distancia_km: float = Query(default=5.0, gt=0, le=100, allow_inf_nan=False),
) -> dict[str, float]:
    """Calcula novo par lat/lng deslocando centro em km."""
    nova_lat, nova_lng = calcular_deslocamento_coordenadas(
        lat, lng, direcao, distancia_km
    )
    return {"lat": nova_lat, "lng": nova_lng}


@app.get("/partials/modal/varrer", response_class=HTMLResponse)
def modal_nova_varredura(request: Request, sessao: SessaoDep) -> HTMLResponse:
    """Retorna o modal de configuração para iniciar uma nova varredura."""
    zonas_recentes = listar_zonas_varridas(sessao, limite=6)
    return templates.TemplateResponse(
        request=request,
        name="partials/nova_varredura_modal.html",
        context={
            "cidades_brasil": CIDADES_BRASIL,
            "zonas_recentes": zonas_recentes,
        },
    )


@app.post("/api/jobs/varrer", response_class=HTMLResponse)
async def iniciar_varredura_endpoint(request: Request) -> HTMLResponse:
    """Dispara uma varredura geográfica em background e devolve o banner de status."""
    formulario = await ler_formulario(request, set(VarreduraRequest.model_fields))
    dados = validar_formulario(
        VarreduraRequest, {k: v for k, v in formulario.items() if v != ""}
    )
    try:
        sucesso = await gerenciador_tarefas.iniciar_varredura(
            **dados.model_dump(), engine=_engine
        )
    except Exception:
        gerenciador_tarefas.falhar_inicio()
        raise HTTPException(503, "Nao foi possivel iniciar a varredura.") from None
    if not sucesso:
        raise HTTPException(409, "Operacao incompatível em execucao.")
    return templates.TemplateResponse(
        request=request,
        name="partials/job_status.html",
        context={"task": gerenciador_tarefas.obter_status()},
    )


@app.post("/api/jobs/enriquecer", response_class=HTMLResponse)
async def iniciar_enriquecimento_endpoint(
    request: Request,
    limite: int | None = Query(default=None, ge=1),
    concorrencia: int = Query(default=5, ge=1, le=20),
) -> HTMLResponse:
    """Dispara o diagnóstico e enriquecimento de presença digital em background."""
    await ler_formulario(request, set())
    dados = validar_formulario(
        EnriquecimentoRequest, {"limite": limite, "concorrencia": concorrencia}
    )
    try:
        sucesso = await gerenciador_tarefas.iniciar_enriquecimento(
            engine=_engine, **dados.model_dump()
        )
    except Exception:
        gerenciador_tarefas.falhar_inicio()
        raise HTTPException(503, "Nao foi possivel iniciar o enriquecimento.") from None
    if not sucesso:
        raise HTTPException(409, "Operacao incompatível em execucao.")
    return templates.TemplateResponse(
        request=request,
        name="partials/job_status.html",
        context={"task": gerenciador_tarefas.obter_status()},
    )


@app.post("/api/jobs/cancelar", response_class=HTMLResponse)
async def cancelar_job_endpoint(request: Request) -> HTMLResponse:
    """Cancela a tarefa em segundo plano em execução."""
    dados = await ler_formulario(request, {"execucao_id"})
    identidade = dados.get("execucao_id")
    if not identidade or identidade != gerenciador_tarefas.execucao_id:
        raise HTTPException(404, "Execucao nao encontrada neste processo.")
    if not gerenciador_tarefas.cancelar(identidade):
        raise HTTPException(409, "Operacao nao admite cancelamento ou ja encerrou.")
    return templates.TemplateResponse(
        request=request,
        name="partials/job_status.html",
        context={"task": gerenciador_tarefas.obter_status()},
    )


@app.get("/partials/automacoes", response_class=HTMLResponse)
def modal_automacoes(request: Request) -> HTMLResponse:
    """Retorna o modal com as tarefas agendadas e histórico do APScheduler."""
    tarefas = listar_tarefas_agendadas()
    return templates.TemplateResponse(
        request=request,
        name="partials/automacoes_modal.html",
        context={
            "tarefas": tarefas,
            "processo_id": consultar_automacoes()["processo_id"],
        },
    )


@app.post("/api/automacoes/{job_id}/executar", response_class=HTMLResponse)
async def disparar_automacao_endpoint(request: Request, job_id: str) -> HTMLResponse:
    """Dispara a execução imediata sob demanda de uma rotina do APScheduler."""
    formulario = await ler_formulario(request, {"confirmar", "processo_id"})
    dados = validar_formulario(
        ExecutarRotinaRequest,
        {
            **formulario,
            "confirmar": formulario.get("confirmar") == "true",
        },
    )
    validar_execucao_rotina(job_id, dados.processo_id)
    resultado = await executar_rotina_manual(job_id, engine=_engine)
    if resultado and resultado.estado == "concluido":
        if job_id == "conformidade_google":
            return HTMLResponse(
                "Verificação concluída. Refresh cadastral não implementado; "
                "as datas de checagem foram preservadas."
            )
        return HTMLResponse(
            '<span style="color: var(--accent-green); '
            'font-size: 13px; font-weight: 600;">'
            "✓ Rotina executada com sucesso agora!</span>"
        )
    mensagem = (
        {
            "parcialmente_concluido": (
                "Rotina parcialmente concluida; houve falhas individuais."
            ),
            "ignorado_conflito": "Rotina ignorada por conflito operacional.",
            "falhou": "Rotina falhou. Consulte o estado antes de repetir.",
        }.get(resultado.estado, "Resultado desconhecido.")
        if resultado
        else "Rotina nao encontrada."
    )
    return HTMLResponse(
        mensagem,
        status_code=409
        if resultado and resultado.estado == "ignorado_conflito"
        else 503,
    )


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> Response:
    """Renderiza a página de login ou redireciona para o painel se já logado."""
    token = request.cookies.get(COOKIE_NAME)
    if token and validar_token_sessao(token):
        return RedirectResponse(
            url="/legado" if INTERFACE_PRINCIPAL == "react" else "/", status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"erro": None},
    )


@app.post("/login", response_class=HTMLResponse)
async def login_post(request: Request) -> Response:
    """Valida as credenciais enviadas e estabelece a sessão segura."""
    dados = validar_formulario(
        LoginRequest, dict(await ler_formulario(request, {"usuario", "senha"}))
    )
    usuario, senha = dados.usuario.strip(), dados.senha

    if verificar_credenciais(usuario, senha):
        try:
            token = gerar_token_sessao(usuario)
        except RuntimeError:
            return templates.TemplateResponse(
                request=request,
                name="login.html",
                context={
                    "erro": "Autenticação indisponível: configure a chave de sessão."
                },
                status_code=503,
            )
        resposta = RedirectResponse(
            url="/legado" if INTERFACE_PRINCIPAL == "react" else "/", status_code=303
        )
        definir_cookie_sessao(resposta, token, cookie_seguro(request))
        return resposta

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"erro": "Usuário ou senha incorretos."},
        status_code=401,
    )


@app.get("/logout")
def logout_confirmacao(request: Request) -> Response:
    """Exibe confirmacao sem alterar a sessao no GET."""
    return templates.TemplateResponse(request=request, name="logout.html", context={})


@app.post("/logout")
def logout_endpoint() -> RedirectResponse:
    """Encerra a sessão do usuário limpando o cookie seguro."""
    resposta = RedirectResponse(url="/login", status_code=303)
    resposta.delete_cookie(key=COOKIE_NAME)
    return resposta


@app.get("/ping")
@app.get("/health")
def ping_endpoint() -> dict[str, str]:
    """Endpoint de healthcheck para monitoramento e keep-alive do Render."""
    return {"status": "ok"}
