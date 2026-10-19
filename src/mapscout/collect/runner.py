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
from mapscout.sources.places_api import Dormir, QuotaAtingidaError, buscar_texto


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

        with abrir_sessao(engine) as sessao:
            registro_celula = obter_celula(sessao, celula.id, categoria)
            if registro_celula is not None:
                if registro_celula.saturada:
                    enfileirar_filhas(replace(celula, nivel=registro_celula.nivel))
                resultado.celulas_puladas += 1
                if ao_progredir:
                    ao_progredir(
                        resultado.celulas_visitadas + resultado.celulas_puladas,
                        resultado.celulas_visitadas
                        + resultado.celulas_puladas
                        + len(fila),
                        resultado,
                    )
                continue
            if chamadas_hoje(sessao) >= teto:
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

        # Uma transação por célula: ou a célula inteira ficou registrada, ou nada.
        with abrir_sessao(engine) as sessao:
            for resposta in busca.places:
                resultado.leads_afetados.add(resposta.id)
                if upsert_place(sessao, place_de_resposta(resposta, cidade)):
                    resultado.novos += 1
            registrar_celula(
                sessao,
                celula_id=celula.id,
                categoria=categoria,
                job_id=job_id,
                qtd_resultados=len(busca.places),
                saturada=saturada,
                nivel=celula.nivel,
            )
            sessao.commit()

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
        with abrir_sessao(engine) as sessao:
            marcar_job(
                sessao,
                job_id,
                resultado.estado,
                total_encontrado=resultado.total_bruto,
                total_processado=resultado.celulas_visitadas,
            )
            sessao.commit()

    return resultado
