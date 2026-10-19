"""Contratos read-only e execucao explicita das duas rotinas existentes."""

import math
import os
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.engine import Engine

from mapscout.config import (
    LIMIAR_SATURACAO,
    PASSO_PADRAO_M,
    RAIO_MINIMO_M,
    rate_limit_rps,
    teto_chamadas_dia,
)
from mapscout.tasks.scheduler import (
    DIAS_DADOS_ANTIGOS,
    LIMITE_ROTINA,
    EstadoRotina,
    RotinaId,
    consultar_automacoes,
    executar_rotina_manual,
)
from mapscout.web.operacoes import EnriquecimentoRequest, VarreduraRequest
from mapscout.web.schemas import BloqueioRequest, ErroResponse


class ConfiguracaoItemResponse(BaseModel):
    """Valor nao sensivel e sua origem, sem expor variaveis arbitrarias."""

    nome: str
    valor: float
    unidade: str
    origem: Literal["ambiente", "padrao", "codigo"]


class ConfiguracoesResponse(BaseModel):
    """Configuracoes existentes, sem endpoint de edicao ou persistencia nova."""

    items: list[ConfiguracaoItemResponse]
    editavel: Literal[False] = False
    refresh_google: Literal["nao_implementado"] = "nao_implementado"


class ExecucaoRotinaResponse(BaseModel):
    """Identidade, timestamps e resultado nao duravel de uma tentativa."""

    execucao_id: str
    processo_id: str
    rotina_id: RotinaId
    origem: Literal["manual", "agendada"]
    estado: EstadoRotina
    iniciado_em: datetime
    encerrado_em: datetime | None
    itens_avaliados: int
    itens_processados: int
    falhas: int
    pendencias: int
    observacao: (
        Literal[
            "refresh_pendente",
            "sem_pendencias",
            "reanalise",
            "interrompida",
            "falha_interna",
        ]
        | None
    )


class RotinaResponse(BaseModel):
    """Registro efetivo separado da execucao e do ultimo resultado em memoria."""

    id: RotinaId
    nome: str
    registrada: bool
    pendente_registro: bool
    pausada: bool
    intervalo_segundos: int | None
    proxima_execucao: datetime | None
    limite: int
    execucao: ExecucaoRotinaResponse | None
    ultimo_resultado: ExecucaoRotinaResponse | None


class AutomacoesResponse(BaseModel):
    """Estado do processo atual; ausencia de resultado nao prova nunca executado."""

    processo_id: str
    scheduler_estado: Literal["executando", "pausado", "parado"]
    operacao_incompativel: bool
    rotinas: list[RotinaResponse]
    historico_persistido: Literal[False]


class ExecutarRotinaRequest(BloqueioRequest):
    """Consentimento ligado ao processo observado, sem parametros alteraveis."""

    processo_id: str = Field(min_length=1, max_length=100, strict=True)


class ErroExecucaoRotinaResponse(ErroResponse):
    """Falha sanitizada com resultado consultavel quando houve tentativa."""

    resultado: ExecucaoRotinaResponse | None = None


def validar_execucao_rotina(job_id: str, processo_id: str) -> None:
    """Exige rotina registrada e identidade atual tanto no HTML quanto no REST."""
    estado = consultar_automacoes()
    rotina = next((r for r in estado["rotinas"] if r["id"] == job_id), None)
    if rotina is None:
        raise HTTPException(404, "Rotina nao encontrada.")
    if processo_id != estado["processo_id"]:
        raise HTTPException(
            409, "Processo alterado. Consulte o estado antes de confirmar novamente."
        )
    if not rotina["registrada"] or estado["scheduler_estado"] == "parado":
        raise HTTPException(503, "Agendamento indisponivel neste processo.")


def _origem(nome: str) -> Literal["ambiente", "padrao"]:
    bruto = os.environ.get(nome)
    if bruto:
        try:
            valor = int(bruto) if nome == "MAPSCOUT_TETO_CHAMADAS_DIA" else float(bruto)
            if math.isfinite(valor):
                return "ambiente"
        except ValueError:
            pass
    return "padrao"


def criar_router_automacoes(provedor_engine: Callable[[], Engine]) -> APIRouter:
    """Reutiliza scheduler/servicos atuais, sem novo executor ou fila."""
    router = APIRouter(
        prefix="/api/v1",
        tags=["Configuracoes e automacoes"],
        responses={code: {"model": ErroResponse} for code in (401, 403)},
    )
    engine_dep = Depends(provedor_engine)

    @router.get(
        "/configuracoes",
        response_model=ConfiguracoesResponse,
        responses={503: {"model": ErroResponse}},
    )
    def configuracoes() -> ConfiguracoesResponse:
        """Le apenas valores operacionais permitidos, sem secrets ou escrita."""
        teto, rps = teto_chamadas_dia(), rate_limit_rps()
        if not math.isfinite(teto) or not math.isfinite(rps):
            raise HTTPException(503, "Configuracao operacional invalida no servidor.")
        valores = [
            (
                "Teto Google Places",
                teto,
                "tentativas/dia UTC",
                _origem("MAPSCOUT_TETO_CHAMADAS_DIA"),
            ),
            (
                "Rate limit Google Places",
                rps,
                "req/s",
                _origem("MAPSCOUT_RATE_LIMIT_RPS"),
            ),
            ("Passo padrao da CLI", PASSO_PADRAO_M, "m", "codigo"),
            (
                "Passo padrao web",
                VarreduraRequest.model_fields["passo_m"].default,
                "m",
                "codigo",
            ),
            (
                "Raio padrao web",
                VarreduraRequest.model_fields["raio_km"].default,
                "km",
                "codigo",
            ),
            (
                "Concorrencia de enriquecimento",
                EnriquecimentoRequest.model_fields["concorrencia"].default,
                "por execucao",
                "codigo",
            ),
            ("Raio minimo do grid", RAIO_MINIMO_M, "m", "codigo"),
            ("Limiar de saturacao", LIMIAR_SATURACAO, "resultados", "codigo"),
            ("Limite de cada rotina", LIMITE_ROTINA, "leads/execucao", "codigo"),
            ("Dados antigos", DIAS_DADOS_ANTIGOS, "dias", "codigo"),
        ]
        return ConfiguracoesResponse(
            items=[
                ConfiguracaoItemResponse.model_validate(
                    dict(nome=nome, valor=valor, unidade=unidade, origem=origem)
                )
                for nome, valor, unidade, origem in valores
            ]
        )

    @router.get("/automacoes", response_model=AutomacoesResponse)
    def automacoes() -> AutomacoesResponse:
        """Consulta o scheduler existente sem instanciar, iniciar ou registrar."""
        return AutomacoesResponse.model_validate(consultar_automacoes())

    @router.post(
        "/automacoes/{job_id}/executar",
        response_model=ExecucaoRotinaResponse,
        responses={
            404: {"model": ErroResponse},
            409: {"model": ErroExecucaoRotinaResponse},
            503: {"model": ErroExecucaoRotinaResponse},
        },
    )
    async def executar(
        job_id: str,
        dados: ExecutarRotinaRequest,
        engine: Engine = engine_dep,
    ) -> ExecucaoRotinaResponse | JSONResponse:
        """Aguarda execucao confirmada; nenhum retry ou alteracao de agendamento."""
        validar_execucao_rotina(job_id, dados.processo_id)
        resultado = await executar_rotina_manual(job_id, engine)
        assert resultado is not None
        resposta = ExecucaoRotinaResponse.model_validate(asdict(resultado))
        if resultado.estado in ("ignorado_conflito", "falhou"):
            code = 409 if resultado.estado == "ignorado_conflito" else 503
            detalhe = (
                "Ignorado por conflito operacional."
                if code == 409
                else "Rotina falhou. Consulte o resultado antes de repetir."
            )
            return JSONResponse(
                status_code=code,
                content=ErroExecucaoRotinaResponse(
                    detail=detalhe, resultado=resposta
                ).model_dump(mode="json"),
            )
        return resposta

    return router
