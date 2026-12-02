"""Contratos REST das operacoes manuais existentes e historico de varreduras."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.engine import Engine
from sqlmodel import Session

from mapscout.collect.jobs import SearchJob
from mapscout.config import rate_limit_rps, teto_chamadas_dia
from mapscout.db.models import agora_utc
from mapscout.db.repo import (
    chamadas_hoje,
    listar_jobs,
    listar_zonas_varridas,
    obter_job,
)
from mapscout.geo.cidades import CIDADES_BRASIL, obter_coordenadas_cidade
from mapscout.tasks.manager import TaskManager, gerenciador_tarefas
from mapscout.web.schemas import BloqueioRequest, ErroResponse


class VarreduraRequest(BaseModel):
    """Parametros atuais do formulario com validacao geografica no backend."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    categoria: str = Field(min_length=1, max_length=200)
    cidade: str = Field(min_length=1, max_length=200)
    lat: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    lng: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    raio_km: float = Field(default=5, ge=1, le=25, allow_inf_nan=False)
    passo_m: float = Field(default=1000, ge=100, le=50000, allow_inf_nan=False)

    @model_validator(mode="after")
    def resolver_centro(self) -> VarreduraRequest:
        """Resolve cidade conhecida ou exige centro manual completo e explicito."""
        if self.lat is None and self.lng is None:
            coords = obter_coordenadas_cidade(self.cidade)
            if coords is None:
                raise ValueError("Informe latitude/longitude para cidade desconhecida")
            self.lat, self.lng = coords
        elif self.lat is None or self.lng is None:
            raise ValueError("Latitude e longitude devem ser informadas juntas")
        return self


class EnriquecimentoRequest(BaseModel):
    """Enriquecimento manual dos pendentes, sem adicionar modo forcar do CLI."""

    model_config = ConfigDict(extra="forbid")
    limite: int | None = Field(default=None, ge=1, strict=True)
    concorrencia: int = Field(default=5, ge=1, le=20, strict=True)


class OperacaoResponse(BaseModel):
    """Estado real da ultima operacao em memoria neste processo."""

    execucao_id: str | None
    processo_id: str
    job_id: int | None
    tipo: Literal["varredura", "enriquecimento", "avaliacao_local"] | None
    status: Literal[
        "idle",
        "running",
        "completed",
        "partially_completed",
        "failed",
        "cancelled",
        "paused_quota",
    ]
    ativa: bool
    mensagem: str
    progresso_atual: int
    total: int
    porcentagem: int
    detalhes: dict[str, str | int]
    iniciado_em: datetime | None
    encerrado_em: datetime | None
    cancelamento_solicitado: bool
    pode_cancelar: bool
    monitor_ativo: bool
    revisao_dados: int
    leads_alterados: list[str]
    contatos_alterados: list[str]
    revisao_assessments: int = 0
    assessments_alterados: list[str] = Field(default_factory=list)
    oportunidades_assessments: list[int] = Field(default_factory=list)


class VarreduraResponse(BaseModel):
    """Registro persistido, independente de existir execucao neste processo."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    query: str
    cidade: str
    estado: str
    total_encontrado: int
    total_processado: int
    iniciado_em: datetime | None
    concluido_em: datetime | None
    execucao_ativa: bool
    erro: str | None


class QuotaResponse(BaseModel):
    """Contagem autoritativa do dia UTC e limite configurado."""

    chamadas_hoje: int
    teto_diario: int
    restantes: int
    rate_limit_rps: float
    dia_utc: str


class OperacoesResponse(BaseModel):
    """Operacao em memoria, registros disponiveis e quota da base atual."""

    operacao: OperacaoResponse
    varreduras: list[VarreduraResponse]
    quota: QuotaResponse


class CidadeResponse(BaseModel):
    """Coordenadas locais de cidades ja oferecidas pelo formulario legado."""

    nome: str
    uf: str
    lat: float
    lng: float


class ZonaResponse(BaseModel):
    """Resumo persistido da memoria geografica ja exibida no legado."""

    model_config = ConfigDict(from_attributes=True)
    cidade: str
    categoria: str
    total_encontrados: int


class ConfiguracaoOperacionalResponse(BaseModel):
    """Cidades e zonas existentes, sem adicionar geocodificacao externa."""

    cidades: list[CidadeResponse]
    zonas: list[ZonaResponse]


def obter_gerenciador() -> TaskManager:
    """Compartilha a mesma instancia usada pelo legado e pelo monitor."""
    return gerenciador_tarefas


def resposta_varredura(job: SearchJob, manager: TaskManager) -> VarreduraResponse:
    """Nao revela erro interno nem infere atividade pelo estado persistido."""
    campos = job.model_dump()
    campos["execucao_ativa"] = (
        manager.esta_ativa()
        and manager.tipo == "varredura"
        and manager.job_id == job.id
    )
    campos["erro"] = (
        "Falha na varredura. Consulte os logs operacionais." if job.erro else None
    )
    return VarreduraResponse.model_validate(campos)


def criar_router_operacoes(
    provedor_sessao: Callable[[], Iterator[Session]],
    provedor_engine: Callable[[], Engine],
) -> APIRouter:
    """Adapta acoes existentes, sem fila ou recuperacao automatica."""
    router = APIRouter(
        prefix="/api/v1",
        tags=["Operacoes"],
        responses={code: {"model": ErroResponse} for code in (401, 403, 404, 409, 503)},
    )
    sessao_dep = Depends(provedor_sessao)
    engine_dep = Depends(provedor_engine)
    manager_dep = Depends(obter_gerenciador)

    @router.get("/operacoes", response_model=OperacoesResponse)
    def consultar(
        sessao: Session = sessao_dep,
        manager: TaskManager = manager_dep,
        limite: int = Query(default=10, ge=1, le=100),
        desde_revisao: int = Query(default=0, ge=0),
        desde_assessments: int = Query(default=0, ge=0),
        processo_id: str | None = Query(default=None, max_length=100),
    ) -> OperacoesResponse:
        """Consulta somente estado, registros e quota, sem gerar trabalho/escritas."""
        total = chamadas_hoje(sessao)
        teto = teto_chamadas_dia()
        return OperacoesResponse(
            operacao=OperacaoResponse.model_validate(
                manager.obter_status(
                    desde_revisao
                    if processo_id == manager.processo_id
                    and desde_revisao <= manager.revisao_dados
                    else 0,
                    desde_assessments
                    if processo_id == manager.processo_id
                    and desde_assessments <= manager.revisao_assessments
                    else 0,
                )
            ),
            varreduras=[
                resposta_varredura(job, manager) for job in listar_jobs(sessao, limite)
            ],
            quota=QuotaResponse(
                chamadas_hoje=total,
                teto_diario=teto,
                restantes=max(0, teto - total),
                rate_limit_rps=rate_limit_rps(),
                dia_utc=agora_utc().date().isoformat(),
            ),
        )

    @router.get(
        "/operacoes/configuracao", response_model=ConfiguracaoOperacionalResponse
    )
    def configuracao(sessao: Session = sessao_dep) -> ConfiguracaoOperacionalResponse:
        """Consulta cidades locais e zonas recentes sem acessar rede."""
        return ConfiguracaoOperacionalResponse(
            cidades=[CidadeResponse.model_validate(c) for c in CIDADES_BRASIL],
            zonas=[
                ZonaResponse.model_validate(z)
                for z in listar_zonas_varridas(sessao, limite=6)
            ],
        )

    @router.get("/varreduras/{job_id}", response_model=VarreduraResponse)
    def detalhe(
        job_id: int, sessao: Session = sessao_dep, manager: TaskManager = manager_dep
    ) -> VarreduraResponse:
        """Consulta registro historico sem reiniciar nem simular progresso perdido."""
        job = obter_job(sessao, job_id)
        if job is None:
            raise HTTPException(404, "Varredura nao encontrada.")
        return resposta_varredura(job, manager)

    @router.post("/varreduras", response_model=OperacaoResponse, status_code=202)
    async def iniciar_varredura(
        dados: VarreduraRequest,
        manager: TaskManager = manager_dep,
        engine: Engine = engine_dep,
    ) -> OperacaoResponse:
        """Inicia varredura existente com quota e exclusao compartilhadas."""
        assert dados.lat is not None and dados.lng is not None
        try:
            sucesso = await manager.iniciar_varredura(
                **dados.model_dump(), engine=engine
            )
        except Exception:
            manager.falhar_inicio()
            logging.getLogger(__name__).exception("Falha ao iniciar varredura")
            raise HTTPException(503, "Nao foi possivel iniciar a varredura.") from None
        if not sucesso:
            raise HTTPException(
                409, "Existe uma operacao manual ou monitor incompatível em execucao."
            )
        return OperacaoResponse.model_validate(manager.obter_status())

    @router.post("/enriquecimentos", response_model=OperacaoResponse, status_code=202)
    async def iniciar_enriquecimento(
        dados: EnriquecimentoRequest,
        manager: TaskManager = manager_dep,
        engine: Engine = engine_dep,
    ) -> OperacaoResponse:
        """Inicia apenas o enriquecimento ja existente de leads pendentes."""
        try:
            sucesso = await manager.iniciar_enriquecimento(
                **dados.model_dump(), engine=engine
            )
        except Exception:
            manager.falhar_inicio()
            logging.getLogger(__name__).exception("Falha ao iniciar enriquecimento")
            raise HTTPException(
                503, "Nao foi possivel iniciar o enriquecimento."
            ) from None
        if not sucesso:
            raise HTTPException(
                409, "Existe uma operacao manual ou monitor incompatível em execucao."
            )
        return OperacaoResponse.model_validate(manager.obter_status())

    @router.post(
        "/operacoes/{execucao_id}/cancelamento",
        response_model=OperacaoResponse,
        status_code=202,
    )
    async def cancelar(
        execucao_id: str, dados: BloqueioRequest, manager: TaskManager = manager_dep
    ) -> OperacaoResponse:
        """Solicita cancelamento cooperativo somente da varredura identificada."""
        if execucao_id != manager.execucao_id:
            raise HTTPException(404, "Execucao nao encontrada neste processo.")
        if not manager.cancelar(execucao_id):
            raise HTTPException(
                409, "Esta operacao nao admite cancelamento ou ja encerrou."
            )
        return OperacaoResponse.model_validate(manager.obter_status())

    return router
