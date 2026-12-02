"""Gerenciador de tarefas em background para varredura e enriquecimento."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.engine import Engine

from mapscout.collect.grid import gerar_grid
from mapscout.collect.jobs import EstadoJob
from mapscout.collect.runner import ResultadoVarredura, varrer
from mapscout.db.models import Place, agora_utc
from mapscout.db.repo import (
    criar_job,
    listar_places_para_enriquecer,
    marcar_job,
    registrar_zona_varrida,
    salvar_place_enriquecido,
)
from mapscout.db.session import abrir_sessao
from mapscout.enrichment.service import enriquecer_lote

logger = logging.getLogger(__name__)


async def _concluir_preparacao[T](tarefa: asyncio.Task[T]) -> tuple[T, bool]:
    cancelada = False
    while True:
        try:
            return await asyncio.shield(tarefa), cancelada
        except asyncio.CancelledError:
            if tarefa.cancelled():
                raise
            cancelada = True


class TaskManager:
    """Orquestra a execução assíncrona de varreduras e enriquecimentos em background."""

    def __init__(self) -> None:
        """Inicializa o gerenciador com estado ocioso."""
        self.tipo: str | None = None
        self.status: str = "idle"
        self.mensagem: str = "Nenhuma tarefa em execução"
        self.progresso_atual: int = 0
        self.total: int = 0
        self.porcentagem: int = 0
        self.detalhes: dict[str, Any] = {}
        self.job_id: int | None = None
        self._tarefa_async: asyncio.Task[Any] | None = None
        self._cancelamento_solicitado: bool = False
        self.execucao_id: str | None = None
        self.processo_id = str(uuid4())
        self.iniciado_em: datetime | None = None
        self.encerrado_em: datetime | None = None
        self.monitor_ativo = False
        self.revisao_dados = 0
        self.leads_alterados: set[str] = set()
        self.contatos_alterados: set[str] = set()
        self._revisoes_leads: dict[str, int] = {}
        self._revisoes_contatos: dict[str, int] = {}
        self.reserva_admissao = False
        self.admissao_lote: asyncio.Task[tuple[int, bool]] | None = None
        self.assessments_alterados: set[str] = set()
        self.revisao_assessments = 0
        self.oportunidades_assessments: set[int] = set()
        self._revisoes_assessments: dict[str, int] = {}
        self._revisoes_oportunidades: dict[int, int] = {}

    def registrar_assessments(self, lead: str, oportunidades: set[int]) -> None:
        """Publica apenas referencias afetadas pela nova avaliacao confirmada."""
        self.revisao_assessments += 1
        self.assessments_alterados.add(lead)
        self.oportunidades_assessments.update(oportunidades)
        self._revisoes_assessments[lead] = self.revisao_assessments
        for id in oportunidades:
            self._revisoes_oportunidades[id] = self.revisao_assessments

    def ocupado(self) -> bool:
        """Indica exclusao manual/monitor no processo, sem coordenar outros workers."""
        return self.esta_ativa() or self.monitor_ativo or self.reserva_admissao

    def iniciar_avaliacao_local(
        self, batch_id: int, autor: str, engine: Engine
    ) -> None:
        """Executa lote admitido usando a mesma exclusao operacional."""
        from mapscout.tasks.opportunity_batch import executar_lote

        self._reiniciar("avaliacao_local")
        self.mensagem = "Avaliacao local; acompanhe o recibo persistido."
        self._tarefa_async = asyncio.create_task(
            executar_lote(self, engine, batch_id, autor)
        )

    def reservar_monitor(self) -> bool:
        """Admite o monitor apenas se nao houver operacao incompatível ativa."""
        if self.ocupado():
            return False
        self.monitor_ativo = True
        return True

    def liberar_monitor(self, afetados: set[str]) -> None:
        """Libera o monitor e informa as mudancas realmente persistidas."""
        self.monitor_ativo = False
        self.registrar_alteracoes(afetados)

    def registrar_alteracoes(
        self, afetados: set[str], *, contatos: bool = False
    ) -> None:
        """Publica revisao de dados em memoria, sem criar historico persistente."""
        if afetados:
            self.revisao_dados += 1
            self.leads_alterados.update(afetados)
            for identificador in afetados:
                self._revisoes_leads[identificador] = self.revisao_dados
            if contatos:
                self.contatos_alterados.update(afetados)
                for identificador in afetados:
                    self._revisoes_contatos[identificador] = self.revisao_dados

    def _reiniciar(self, tipo: str) -> None:
        self.execucao_id = str(uuid4())
        self.tipo = tipo
        self.status = "running"
        self.iniciado_em = agora_utc()
        self.encerrado_em = None
        self.job_id = None
        self._tarefa_async = None
        self._cancelamento_solicitado = False
        self.progresso_atual = 0
        self.total = 0
        self.porcentagem = 0
        self.detalhes = {}

    def falhar_inicio(self) -> None:
        """Encerra estado parcial quando a operacao falha antes de agendar execucao."""
        if not self.esta_ativa() and self.status == "running":
            self.status = "failed"
            self.mensagem = "Nao foi possivel iniciar a operacao."
            self.encerrado_em = agora_utc()

    def esta_ativa(self) -> bool:
        """Indica se há uma tarefa sendo executada no momento."""
        return (
            self.status == "running"
            and self._tarefa_async is not None
            and not self._tarefa_async.done()
        )

    def obter_status(
        self, desde_revisao: int = 0, desde_assessments: int = 0
    ) -> dict[str, Any]:
        """Devolve um resumo estruturado do progresso da tarefa para a UI."""
        return {
            "ativa": self.esta_ativa(),
            "tipo": self.tipo,
            "status": self.status,
            "mensagem": self.mensagem,
            "progresso_atual": self.progresso_atual,
            "total": self.total,
            "porcentagem": self.porcentagem,
            "detalhes": self.detalhes,
            "job_id": self.job_id,
            "execucao_id": self.execucao_id,
            "processo_id": self.processo_id,
            "iniciado_em": self.iniciado_em,
            "encerrado_em": self.encerrado_em,
            "cancelamento_solicitado": self._cancelamento_solicitado,
            "pode_cancelar": self.esta_ativa()
            and self.tipo == "varredura"
            and not self._cancelamento_solicitado,
            "monitor_ativo": self.monitor_ativo,
            "revisao_dados": self.revisao_dados,
            "leads_alterados": sorted(
                identificador
                for identificador, revisao in self._revisoes_leads.items()
                if revisao > desde_revisao
            ),
            "contatos_alterados": sorted(
                identificador
                for identificador, revisao in self._revisoes_contatos.items()
                if revisao > desde_revisao
            ),
            "revisao_assessments": self.revisao_assessments,
            "assessments_alterados": sorted(
                id
                for id, rev in self._revisoes_assessments.items()
                if rev > desde_assessments
            ),
            "oportunidades_assessments": sorted(
                id
                for id, rev in self._revisoes_oportunidades.items()
                if rev > desde_assessments
            ),
        }

    def cancelar(self, execucao_id: str | None = None) -> bool:
        """Solicita o cancelamento cooperativo da tarefa em execução."""
        if (
            not self.esta_ativa()
            or self.tipo != "varredura"
            or (execucao_id is not None and execucao_id != self.execucao_id)
        ):
            return False
        self._cancelamento_solicitado = True
        self.mensagem = "Cancelamento solicitado..."
        return True

    async def iniciar_varredura(
        self,
        *,
        categoria: str,
        cidade: str,
        lat: float,
        lng: float,
        raio_km: float,
        passo_m: float,
        engine: Engine,
    ) -> bool:
        """Inicia varredura geográfica em background se não houver outra ativa."""
        if self.ocupado():
            return False
        self.reserva_admissao = True
        self._reiniciar("varredura")
        self.mensagem = f"Iniciando varredura para '{categoria}' em {cidade}..."
        self.progresso_atual = 0
        self.total = 0
        self.porcentagem = 0
        self.detalhes = {
            "categoria": categoria,
            "cidade": cidade,
            "novos": 0,
            "total_bruto": 0,
        }

        def preparar() -> int | None:
            with abrir_sessao(engine) as sessao:
                job = criar_job(sessao, query=f"{categoria} em {cidade}", cidade=cidade)
                return job.id

        try:
            self.job_id, cancelada = await _concluir_preparacao(
                asyncio.create_task(asyncio.to_thread(preparar))
            )
            self._tarefa_async = asyncio.create_task(
                self._executar_varredura(
                    categoria=categoria,
                    cidade=cidade,
                    lat=lat,
                    lng=lng,
                    raio_km=raio_km,
                    passo_m=passo_m,
                    engine=engine,
                    job_id=self.job_id,
                )
            )
            if cancelada:
                raise asyncio.CancelledError
            return True
        except Exception:
            self.falhar_inicio()
            raise
        finally:
            self.reserva_admissao = False

    async def _executar_varredura(
        self,
        *,
        categoria: str,
        cidade: str,
        lat: float,
        lng: float,
        raio_km: float,
        passo_m: float,
        engine: Engine,
        job_id: int | None,
    ) -> None:
        """Rotina interna que executa a varredura com acompanhamento de progresso."""
        afetados: set[str] = set()
        try:
            celulas = gerar_grid(lat, lng, raio_km, passo_m)
            self.total = len(celulas)

            def ao_progredir(
                atual: int, total_estimado: int, res: ResultadoVarredura
            ) -> None:
                self.progresso_atual = atual
                self.total = total_estimado
                self.porcentagem = (
                    int((atual / total_estimado) * 100) if total_estimado > 0 else 0
                )
                self.mensagem = (
                    f"Processando célula {atual}/{total_estimado} "
                    f"({res.novos} novos lugares encontrados)..."
                )
                self.detalhes["novos"] = res.novos
                self.detalhes["total_bruto"] = res.total_bruto
                self.detalhes["chamadas"] = res.chamadas
                afetados.update(res.leads_afetados)

            resultado = await varrer(
                categoria=categoria,
                cidade=cidade,
                celulas=celulas,
                engine=engine,
                job_id=job_id,
                deve_parar=lambda: self._cancelamento_solicitado,
                ao_progredir=ao_progredir,
            )
            afetados.update(resultado.leads_afetados)
            self.detalhes["chamadas"] = resultado.chamadas

            if resultado.estado is EstadoJob.CANCELLED:
                self.status = "cancelled"
                self.mensagem = (
                    f"Varredura cancelada. {resultado.novos} lugares novos salvos."
                )
            elif resultado.estado is EstadoJob.PAUSED_QUOTA:
                self.status = "paused_quota"
                self.mensagem = (
                    "Teto diário de chamadas da Places API atingido. Retome amanhã."
                )
            else:
                try:

                    def registrar() -> None:
                        with abrir_sessao(engine) as sessao:
                            registrar_zona_varrida(
                                sessao,
                                cidade=cidade,
                                categoria=categoria,
                                lat=lat,
                                lng=lng,
                                raio_km=raio_km,
                                passo_m=passo_m,
                                total_encontrados=resultado.novos,
                            )

                    _, cancelada = await _concluir_preparacao(
                        asyncio.create_task(asyncio.to_thread(registrar))
                    )
                    if cancelada:
                        raise asyncio.CancelledError
                except Exception:
                    logger.exception("Falha ao registrar zona da varredura")
                self.status = "completed"
                self.porcentagem = 100
                self.mensagem = (
                    f"Varredura concluída! {resultado.total_bruto} processados, "
                    f"{resultado.novos} novos cadastrados."
                )
        except Exception as erro:
            detalhe_erro = str(erro)
            self.mensagem = (
                "Falha na varredura. Os resultados ja salvos foram preservados."
            )
            logger.exception("Falha na varredura %s", self.execucao_id)

            def registrar_falha() -> None:
                if job_id is not None:
                    with abrir_sessao(engine) as sessao:
                        marcar_job(sessao, job_id, EstadoJob.FAILED, erro=detalhe_erro)
                        sessao.commit()

            try:
                await _concluir_preparacao(
                    asyncio.create_task(asyncio.to_thread(registrar_falha))
                )
            finally:
                self.status = "failed"
        finally:
            self.encerrado_em = agora_utc()
            self.registrar_alteracoes(afetados, contatos=True)

    async def iniciar_enriquecimento(
        self,
        *,
        engine: Engine,
        limite: int | None = None,
        concorrencia: int = 5,
        forcar: bool = False,
    ) -> bool:
        """Inicia o diagnóstico de presença digital em segundo plano."""
        if self.ocupado():
            return False
        self.reserva_admissao = True
        self._reiniciar("enriquecimento")

        def preparar() -> list[Place]:
            with abrir_sessao(engine) as sessao:
                return listar_places_para_enriquecer(
                    sessao, forcar=forcar, limite=limite
                )

        try:
            places, cancelada = await _concluir_preparacao(
                asyncio.create_task(asyncio.to_thread(preparar))
            )
            self._agendar_enriquecimento(engine, places, concorrencia)
            if cancelada:
                raise asyncio.CancelledError
            return True
        except Exception:
            self.falhar_inicio()
            raise
        finally:
            self.reserva_admissao = False

    def _agendar_enriquecimento(
        self, engine: Engine, places: list[Place], concorrencia: int
    ) -> None:
        if not places:
            self.status = "completed"
            self.mensagem = "Nenhum lead pendente de enriquecimento."
            self.progresso_atual = 0
            self.total = 0
            self.porcentagem = 100
            self.encerrado_em = agora_utc()
            return

        self.total = len(places)
        self.progresso_atual = 0
        self.porcentagem = 0
        self.mensagem = f"Iniciando diagnóstico de {len(places)} empresas..."
        self.detalhes = {"enriquecidos": 0, "total": len(places)}

        self._tarefa_async = asyncio.create_task(
            self._executar_enriquecimento(
                engine=engine,
                places=places,
                concorrencia=concorrencia,
            )
        )

    async def _executar_enriquecimento(
        self,
        *,
        engine: Engine,
        places: list[Place],
        concorrencia: int,
    ) -> None:
        """Rotina interna que diagnostica os sites com semáforo assíncrono."""
        afetados: set[str] = set()
        try:
            total = len(places)

            def ao_progredir(atual: int, _total: int) -> None:
                self.progresso_atual = atual
                self.porcentagem = int((atual / total) * 100) if total > 0 else 0
                self.mensagem = f"Diagnosticando site da empresa {atual}/{total}..."
                self.detalhes["enriquecidos"] = atual

            processados = await enriquecer_lote(
                places,
                concorrencia=concorrencia,
                ao_progredir=ao_progredir,
            )

            def salvar() -> tuple[set[str], Exception | None]:
                salvos: set[str] = set()
                try:
                    with abrir_sessao(engine) as sessao:
                        for p in processados:
                            salvar_place_enriquecido(sessao, p)
                            salvos.add(p.place_id)
                except Exception as erro:
                    return salvos, erro
                return salvos, None

            persistidos, cancelada = await _concluir_preparacao(
                asyncio.create_task(asyncio.to_thread(salvar))
            )
            salvos, erro_persistencia = persistidos
            afetados.update(salvos)
            if erro_persistencia is not None:
                raise erro_persistencia
            if cancelada:
                raise asyncio.CancelledError

            self.status = "completed"
            self.porcentagem = 100
            self.mensagem = (
                f"Diagnóstico concluído com sucesso para {len(processados)} empresas!"
            )
        except Exception:
            self.status = "failed"
            self.mensagem = (
                "Falha no enriquecimento. Consulte o estado antes de repetir."
            )
            logger.exception("Falha no enriquecimento %s", self.execucao_id)
        finally:
            self.encerrado_em = agora_utc()
            self.registrar_alteracoes(afetados)


gerenciador_tarefas = TaskManager()
