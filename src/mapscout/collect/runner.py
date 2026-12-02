"""Orquestra a varredura do grid: fila, rate limit, freio de custo e retomada."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace

import httpx
from sqlalchemy.engine import Engine

from mapscout.collect.grid import Celula, subdividir
from mapscout.collect.jobs import EstadoJob
from mapscout.collect.orcamento import OrcamentoPlaces
from mapscout.config import LIMIAR_SATURACAO, rate_limit_rps, teto_chamadas_dia
from mapscout.db.repo import (
    chamadas_hoje,
    marcar_job,
    obter_celula,
    place_de_resposta,
    registrar_celula,
    upsert_place,
)
from mapscout.db.session import abrir_sessao
from mapscout.sources.places_api import (
    Dormir,
    PlaceResposta,
    QuotaAtingidaError,
    buscar_texto,
)


@dataclass
class ResultadoVarredura:
    """Resumo de uma execução de varredura, para relatório e para os testes."""

    job_id: int | None
    estado: EstadoJob
    celulas_visitadas: int = 0
    celulas_puladas: int = 0
    celulas_subdivididas: int = 0
    total_bruto: int = 0
    novos: int = 0
    chamadas: int = 0
    celulas_saturadas: list[str] = field(default_factory=list)
    leads_afetados: set[str] = field(default_factory=set)


def _nunca_parar() -> bool:
    """Predicado padrão de interrupção: nunca pede para parar."""
    return False


def _consultar_celula(
    engine: Engine, celula: Celula, categoria: str, teto: int
) -> tuple[tuple[bool, int] | None, bool]:
    with abrir_sessao(engine) as sessao:
        registro = obter_celula(sessao, celula.id, categoria)
        if registro is not None:
            return (registro.saturada, registro.nivel), False
        return None, chamadas_hoje(sessao) >= teto


def _persistir_celula(
    engine: Engine,
    celula: Celula,
    categoria: str,
    cidade: str,
    job_id: int | None,
    places: list[PlaceResposta],
    saturada: bool,
) -> tuple[int, set[str]]:
    # Uma transacao por celula, incluindo materializacao antes de fechar.
    with abrir_sessao(engine) as sessao:
        novos = 0
        afetados = set()
        for resposta in places:
            afetados.add(resposta.id)
            if upsert_place(sessao, place_de_resposta(resposta, cidade)):
                novos += 1
        registrar_celula(
            sessao,
            celula_id=celula.id,
            categoria=categoria,
            job_id=job_id,
            qtd_resultados=len(places),
            saturada=saturada,
            nivel=celula.nivel,
        )
        sessao.commit()
        return novos, afetados


def _finalizar_job(engine: Engine, resultado: ResultadoVarredura) -> None:
    assert resultado.job_id is not None
    with abrir_sessao(engine) as sessao:
        marcar_job(
            sessao,
            resultado.job_id,
            resultado.estado,
            total_encontrado=resultado.total_bruto,
            total_processado=resultado.celulas_visitadas,
        )
        sessao.commit()


async def varrer(
    *,
    categoria: str,
    cidade: str,
    celulas: Sequence[Celula],
    engine: Engine,
    job_id: int | None = None,
    dormir: Dormir = asyncio.sleep,
    deve_parar: Callable[[], bool] = _nunca_parar,
    rps: float | None = None,
    teto_dia: int | None = None,
    cliente: httpx.AsyncClient | None = None,
    ao_progredir: Callable[[int, int, ResultadoVarredura], None] | None = None,
) -> ResultadoVarredura:
    """Percorre as células, subdividindo as saturadas e pulando as já executadas."""
    limite_rps = rps if rps is not None else rate_limit_rps()
    teto = teto_dia if teto_dia is not None else teto_chamadas_dia()
    orcamento = OrcamentoPlaces(engine, teto, limite_rps, dormir)

    resultado = ResultadoVarredura(job_id=job_id, estado=EstadoJob.RUNNING)
    fila: deque[Celula] = deque(celulas)
    enfileiradas = {celula.id for celula in celulas}

    def enfileirar_filhas(celula: Celula) -> None:
        for filha in subdividir(celula):
            if filha.id not in enfileiradas:
                enfileiradas.add(filha.id)
                fila.append(filha)

    while fila:
        if deve_parar():
            resultado.estado = EstadoJob.CANCELLED
            break

        celula = fila.popleft()

        leitura = asyncio.create_task(
            asyncio.to_thread(_consultar_celula, engine, celula, categoria, teto)
        )
        try:
            registro_celula, quota_atingida = await asyncio.shield(leitura)
        except asyncio.CancelledError:
            # Cancelar o await nao encerra a unidade SQL na thread.
            while not leitura.done():
                try:
                    await asyncio.shield(leitura)
                except asyncio.CancelledError:
                    continue
            leitura.result()
            raise
        if registro_celula is not None:
            saturada_anterior, nivel = registro_celula
            if saturada_anterior:
                enfileirar_filhas(replace(celula, nivel=nivel))
            resultado.celulas_puladas += 1
            if ao_progredir:
                ao_progredir(
                    resultado.celulas_visitadas + resultado.celulas_puladas,
                    resultado.celulas_visitadas + resultado.celulas_puladas + len(fila),
                    resultado,
                )
            continue
        if quota_atingida:
            resultado.estado = EstadoJob.PAUSED_QUOTA
            break

        try:
            busca = await buscar_texto(
                texto=f"{categoria} em {cidade}",
                retangulo=celula.para_retangulo(),
                cliente=cliente,
                dormir=dormir,
                controle=orcamento,
            )
        except QuotaAtingidaError:
            resultado.estado = EstadoJob.PAUSED_QUOTA
            break
        except KeyboardInterrupt:
            # A celula incompleta volta; tentativas HTTP permanecem na auditoria.
            resultado.estado = EstadoJob.CANCELLED
            break
        finally:
            resultado.chamadas = orcamento.chamadas
            if ao_progredir:
                ao_progredir(
                    resultado.celulas_visitadas + resultado.celulas_puladas,
                    resultado.celulas_visitadas
                    + resultado.celulas_puladas
                    + len(fila)
                    + 1,
                    resultado,
                )

        saturada = len(busca.places) >= LIMIAR_SATURACAO

        escrita = asyncio.create_task(
            asyncio.to_thread(
                _persistir_celula,
                engine,
                celula,
                categoria,
                cidade,
                job_id,
                busca.places,
                saturada,
            )
        )
        try:
            novos, afetados = await asyncio.shield(escrita)
        except asyncio.CancelledError:
            # Cancelar o await nao encerra a unidade SQL na thread.
            while not escrita.done():
                try:
                    await asyncio.shield(escrita)
                except asyncio.CancelledError:
                    continue
            novos, afetados = escrita.result()
            resultado.novos += novos
            resultado.leads_afetados.update(afetados)
            resultado.celulas_visitadas += 1
            resultado.total_bruto += len(busca.places)
            if ao_progredir:
                ao_progredir(
                    resultado.celulas_visitadas + resultado.celulas_puladas,
                    resultado.celulas_visitadas + resultado.celulas_puladas + len(fila),
                    resultado,
                )
            raise
        resultado.novos += novos
        resultado.leads_afetados.update(afetados)

        resultado.celulas_visitadas += 1
        resultado.total_bruto += len(busca.places)

        if saturada:
            filhas = subdividir(celula)
            if filhas:
                resultado.celulas_subdivididas += 1
                resultado.celulas_saturadas.append(celula.id)
                enfileirar_filhas(celula)

        if ao_progredir:
            ao_progredir(
                resultado.celulas_visitadas + resultado.celulas_puladas,
                resultado.celulas_visitadas + resultado.celulas_puladas + len(fila),
                resultado,
            )

    if resultado.estado is EstadoJob.RUNNING:
        resultado.estado = EstadoJob.COMPLETED

    if job_id is not None:
        fechamento = asyncio.create_task(
            asyncio.to_thread(_finalizar_job, engine, resultado)
        )
        try:
            await asyncio.shield(fechamento)
        except asyncio.CancelledError:
            # Cancelar o await nao encerra a unidade SQL na thread.
            while not fechamento.done():
                try:
                    await asyncio.shield(fechamento)
                except asyncio.CancelledError:
                    continue
            fechamento.result()
            raise

    return resultado
