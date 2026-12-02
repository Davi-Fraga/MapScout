"""Agendador de tarefas periódicas com APScheduler para conformidade e manutenção."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.schedulers.base import STATE_PAUSED, STATE_RUNNING
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.engine import Engine

from mapscout.db.models import Place, agora_utc
from mapscout.db.repo import (
    listar_places_para_rechecar,
    listar_places_por_nivel,
    salvar_place_enriquecido,
)
from mapscout.db.session import abrir_sessao, criar_engine
from mapscout.enrichment.service import enriquecer_place
from mapscout.tasks.manager import gerenciador_tarefas

logger = logging.getLogger(__name__)

_agendador: AsyncIOScheduler | None = None
RotinaId = Literal["conformidade_google", "rechecar_sites_caidos"]
EstadoRotina = Literal[
    "executando", "concluido", "parcialmente_concluido", "ignorado_conflito", "falhou"
]
LIMITE_ROTINA = 10
DIAS_DADOS_ANTIGOS = 60


@dataclass(frozen=True)
class ExecucaoRotina:
    """Snapshot de uma tentativa conhecida apenas neste processo."""

    execucao_id: str
    processo_id: str
    rotina_id: RotinaId
    origem: Literal["manual", "agendada"]
    estado: EstadoRotina
    iniciado_em: datetime
    encerrado_em: datetime | None = None
    itens_avaliados: int = 0
    itens_processados: int = 0
    falhas: int = 0
    pendencias: int = 0
    observacao: (
        Literal[
            "refresh_pendente",
            "sem_pendencias",
            "reanalise",
            "interrompida",
            "falha_interna",
        ]
        | None
    ) = None


_historico_rotinas: dict[str, ExecucaoRotina] = {}
_execucoes_ativas: dict[str, ExecucaoRotina] = {}


def obter_agendador() -> AsyncIOScheduler:
    """Devolve a instância única do agendador assíncrono."""
    global _agendador
    if _agendador is None:
        _agendador = AsyncIOScheduler()
    return _agendador


async def rotina_conformidade_google(engine: Engine | None = None) -> int:
    """Sinaliza dados antigos sem simular um refresh cadastral inexistente."""
    resultado = await _executar("conformidade_google", engine, "agendada")
    return resultado.itens_processados


async def rotina_rechecar_sites_caidos(engine: Engine | None = None) -> int:
    """Re-testa sites de nível 2 (fora do ar) para ver se voltaram a responder."""
    resultado = await _executar("rechecar_sites_caidos", engine, "agendada")
    return resultado.itens_processados


def _contar_pendencias(engine: Engine) -> int:
    with abrir_sessao(engine) as sessao:
        return len(
            listar_places_para_rechecar(
                sessao, dias=DIAS_DADOS_ANTIGOS, limite=LIMITE_ROTINA
            )
        )


def _carregar_caidos(engine: Engine) -> list[dict[str, Any]]:
    with abrir_sessao(engine) as sessao:
        return [
            place.model_dump()
            for place in listar_places_por_nivel(sessao, nivel=2, limite=LIMITE_ROTINA)
        ]


def _salvar_diagnostico(engine: Engine, dados: dict[str, Any]) -> None:
    with abrir_sessao(engine) as sessao:
        salvar_place_enriquecido(sessao, Place.model_validate(dados))


async def _executar(
    rotina_id: RotinaId,
    engine: Engine | None,
    origem: Literal["manual", "agendada"],
) -> ExecucaoRotina:
    execucao = ExecucaoRotina(
        str(uuid4()),
        gerenciador_tarefas.processo_id,
        rotina_id,
        origem,
        "executando",
        agora_utc(),
    )
    # Reserva compartilhada e sincronica, antes do primeiro await.
    if not gerenciador_tarefas.reservar_monitor():
        resultado = replace(
            execucao, estado="ignorado_conflito", encerrado_em=agora_utc()
        )
        _historico_rotinas[rotina_id] = resultado
        return resultado
    _execucoes_ativas[rotina_id] = execucao
    try:
        eng = engine or criar_engine()
        if rotina_id == "conformidade_google":
            leitura = asyncio.create_task(asyncio.to_thread(_contar_pendencias, eng))
            try:
                pendentes = await asyncio.shield(leitura)
            except asyncio.CancelledError:
                # Cancelar o await nao encerra a unidade SQL na thread.
                while not leitura.done():
                    try:
                        await asyncio.shield(leitura)
                    except asyncio.CancelledError:
                        continue
                leitura.result()
                raise
            execucao = replace(
                execucao,
                itens_avaliados=pendentes,
                pendencias=pendentes,
                observacao="refresh_pendente" if pendentes else "sem_pendencias",
            )
        else:
            consulta = asyncio.create_task(asyncio.to_thread(_carregar_caidos, eng))
            try:
                caidos = await asyncio.shield(consulta)
            except asyncio.CancelledError:
                # Cancelar o await nao encerra a unidade SQL na thread.
                while not consulta.done():
                    try:
                        await asyncio.shield(consulta)
                    except asyncio.CancelledError:
                        continue
                consulta.result()
                raise
            execucao = replace(execucao, observacao="reanalise")
            for dados in caidos:
                place = Place.model_validate(dados)
                try:
                    atualizado = await enriquecer_place(place)
                    escrita = asyncio.create_task(
                        asyncio.to_thread(
                            _salvar_diagnostico, eng, atualizado.model_dump()
                        )
                    )
                    try:
                        await asyncio.shield(escrita)
                    except asyncio.CancelledError:
                        # Cancelar o await nao encerra a unidade SQL na thread.
                        while not escrita.done():
                            try:
                                await asyncio.shield(escrita)
                            except asyncio.CancelledError:
                                continue
                        escrita.result()
                        gerenciador_tarefas.registrar_alteracoes({place.place_id})
                        execucao = replace(
                            execucao,
                            itens_processados=execucao.itens_processados + 1,
                            itens_avaliados=execucao.itens_avaliados + 1,
                        )
                        raise
                    gerenciador_tarefas.registrar_alteracoes({place.place_id})
                    execucao = replace(
                        execucao, itens_processados=execucao.itens_processados + 1
                    )
                except Exception:
                    logger.exception("Falha individual na rotina de sites")
                    execucao = replace(execucao, falhas=execucao.falhas + 1)
                execucao = replace(
                    execucao, itens_avaliados=execucao.itens_avaliados + 1
                )
                _execucoes_ativas[rotina_id] = execucao
        estado: EstadoRotina = (
            "parcialmente_concluido"
            if execucao.falhas and execucao.itens_processados
            else "falhou"
            if execucao.falhas
            else "concluido"
        )
        resultado = replace(execucao, estado=estado, encerrado_em=agora_utc())
        _historico_rotinas[rotina_id] = resultado
        return resultado
    except (Exception, asyncio.CancelledError) as erro:
        _historico_rotinas[rotina_id] = replace(
            execucao,
            estado="falhou",
            encerrado_em=agora_utc(),
            observacao="interrompida"
            if isinstance(erro, asyncio.CancelledError)
            else "falha_interna",
        )
        raise
    finally:
        _execucoes_ativas.pop(rotina_id, None)
        gerenciador_tarefas.liberar_monitor(set())


def configurar_tarefas_padrao(
    agendador: AsyncIOScheduler, engine: Engine | None = None
) -> None:
    """Configura as rotinas automáticas de manutenção no agendador."""
    if not agendador.get_job("conformidade_google"):
        agendador.add_job(
            rotina_conformidade_google,
            trigger=IntervalTrigger(hours=24),
            id="conformidade_google",
            name="Verificação de dados antigos (refresh pendente)",
            args=[engine],
            replace_existing=True,
        )

    if not agendador.get_job("rechecar_sites_caidos"):
        agendador.add_job(
            rotina_rechecar_sites_caidos,
            trigger=IntervalTrigger(hours=12),
            id="rechecar_sites_caidos",
            name="Monitor de Sites Fora do Ar (Nível 2)",
            args=[engine],
            replace_existing=True,
        )


def iniciar_agendador(engine: Engine | None = None) -> AsyncIOScheduler:
    """Inicia o APScheduler em segundo plano com as tarefas automáticas registradas."""
    agendador = obter_agendador()
    configurar_tarefas_padrao(agendador, engine)
    if not agendador.running:
        agendador.start()
    return agendador


def parar_agendador() -> None:
    """Encerra a execução do agendador e limpa as instâncias ativas."""
    global _agendador
    if _agendador is not None and _agendador.running:
        _agendador.shutdown(wait=False)
    _agendador = None


def consultar_automacoes() -> dict[str, Any]:
    """Le estado existente sem criar scheduler, jobs ou historico."""
    processo = gerenciador_tarefas.processo_id
    rotinas = []
    for identificador, nome in (
        ("conformidade_google", "Verificacao de dados antigos (refresh pendente)"),
        ("rechecar_sites_caidos", "Monitor de sites fora do ar (nivel 2)"),
    ):
        job = _agendador.get_job(identificador) if _agendador else None
        atual = _execucoes_ativas.get(identificador)
        ultimo = _historico_rotinas.get(identificador)
        rotinas.append(
            {
                "id": identificador,
                "nome": nome,
                "registrada": job is not None,
                "pendente_registro": bool(job and job.pending),
                "pausada": bool(job and not job.pending and job.next_run_time is None),
                "intervalo_segundos": int(job.trigger.interval.total_seconds())
                if job and isinstance(job.trigger, IntervalTrigger)
                else None,
                "proxima_execucao": getattr(job, "next_run_time", None),
                "limite": LIMITE_ROTINA,
                "execucao": asdict(atual)
                if atual and atual.processo_id == processo
                else None,
                "ultimo_resultado": asdict(ultimo)
                if ultimo and ultimo.processo_id == processo
                else None,
            }
        )
    return {
        "processo_id": processo,
        "scheduler_estado": "executando"
        if _agendador and _agendador.state == STATE_RUNNING
        else "pausado"
        if _agendador and _agendador.state == STATE_PAUSED
        else "parado",
        "operacao_incompativel": gerenciador_tarefas.ocupado(),
        "rotinas": rotinas,
        "historico_persistido": False,
    }


def listar_tarefas_agendadas() -> list[dict[str, Any]]:
    """Lista as tarefas registradas no APScheduler e seu histórico para a interface."""
    resultado: list[dict[str, Any]] = []
    for rotina in consultar_automacoes()["rotinas"]:
        if not rotina["registrada"]:
            continue
        prox_dt = rotina["proxima_execucao"]
        prox = prox_dt.strftime("%d/%m/%Y %H:%M") if prox_dt else "Nao disponivel"
        hist = rotina["ultimo_resultado"]
        ult_dt = hist["encerrado_em"] if hist else None
        ult = (
            ult_dt.strftime("%d/%m/%Y %H:%M")
            if ult_dt
            else "Desconhecida neste processo"
        )
        resultado.append(
            {
                "id": rotina["id"],
                "nome": rotina["nome"],
                "proxima_execucao": prox,
                "ultima_execucao": ult,
                "itens_processados": hist["itens_processados"] if hist else 0,
                "status": hist["observacao"] or hist["estado"] if hist else "agendado",
            }
        )
    return resultado


async def executar_tarefa_agora(job_id: str, engine: Engine | None = None) -> bool:
    """Dispara uma tarefa agendada imediatamente sob demanda."""
    resultado = await executar_rotina_manual(job_id, engine)
    return bool(resultado and resultado.estado == "concluido")


async def executar_rotina_manual(
    job_id: str, engine: Engine | None = None
) -> ExecucaoRotina | None:
    """Aguarda a rotina preservando resultado mesmo sem resposta HTTP."""
    if job_id not in ("conformidade_google", "rechecar_sites_caidos"):
        return None
    identificador: RotinaId = (
        "conformidade_google"
        if job_id == "conformidade_google"
        else "rechecar_sites_caidos"
    )
    try:
        return await _executar(identificador, engine, "manual")
    except Exception:
        logger.exception("Falha na execucao manual da rotina")
        return _historico_rotinas[identificador]
