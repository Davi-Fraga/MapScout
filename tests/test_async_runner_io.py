"""Unidades SQL dos runners usam threads e mantem reservas ate encerrar."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Event, get_ident
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import ORMExecuteState
from sqlalchemy.pool import QueuePool
from sqlalchemy.pool.base import ConnectionPoolEntry
from sqlmodel import Session, create_engine, select

from mapscout.collect import runner
from mapscout.collect.grid import Celula
from mapscout.collect.jobs import EstadoJob, GridLog
from mapscout.collect.orcamento import OrcamentoPlaces
from mapscout.db import repo
from mapscout.db.models import ApiCall, OpportunityEvaluationBatch, Place, agora_utc
from mapscout.db.opportunity_batches import admitir
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.session import criar_tabelas
from mapscout.opportunities.batch import BatchRequest
from mapscout.sources.places_api import (
    ENDPOINT,
    PlaceResposta,
    RegistroChamada,
    ResultadoBusca,
)
from mapscout.tasks import opportunity_batch, scheduler
from mapscout.tasks.manager import TaskManager


def _admitir(engine: Engine) -> int:
    with Session(engine) as sessao:
        sessao.add(Place(place_id="a", display_name="Artificial"))
        sessao.commit()
        previa = cobertura(sessao, ["a"])
        sessao.rollback()
        assert previa.hash_previa
        dados = BatchRequest(
            request_id=uuid4(),
            place_ids=["a"],
            confirmar=True,
            hash_previa=previa.hash_previa,
            rules_version=previa.rules_version,
        )
        identificador, _ = admitir(sessao, dados, "admin", "teste")
        return identificador


def _vigiar_sessoes(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    loop_thread = get_ident()
    eventos: list[tuple[str, int]] = []

    class SessaoVigiada(Session):
        def __init__(self, bind: Engine) -> None:
            self.thread_criacao = get_ident()
            assert self.thread_criacao != loop_thread, "Session criada no event loop"
            eventos.append(("abrir", self.thread_criacao))
            super().__init__(bind)

        def close(self) -> None:
            assert get_ident() == self.thread_criacao
            eventos.append(("fechar", get_ident()))
            super().close()

    @event.listens_for(SessaoVigiada, "do_orm_execute")
    def usar(estado: ORMExecuteState) -> None:
        assert isinstance(estado.session, SessaoVigiada)
        assert get_ident() == estado.session.thread_criacao

    @contextmanager
    def abrir(engine: Engine) -> Iterator[Session]:
        with SessaoVigiada(engine) as sessao:
            yield sessao

    monkeypatch.setattr(opportunity_batch, "Session", SessaoVigiada)
    monkeypatch.setattr(scheduler, "abrir_sessao", abrir)
    monkeypatch.setattr(runner, "abrir_sessao", abrir)
    return eventos


async def test_lote_sql_e_sessoes_fora_do_loop(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    batch_id = _admitir(engine_memoria)
    eventos = _vigiar_sessoes(monkeypatch)
    manager = TaskManager()
    manager.reserva_admissao = True
    await opportunity_batch.executar_lote(manager, engine_memoria, batch_id, "admin")
    assert manager.status == "completed"
    assert manager.progresso_atual == 1
    assert not manager.reserva_admissao
    assert eventos and len(eventos) % 2 == 0
    assert [e[0] for e in eventos] == ["abrir", "fechar"] * (len(eventos) // 2)


@pytest.mark.parametrize("rotina", ["conformidade_google", "rechecar_sites_caidos"])
async def test_scheduler_materializa_e_persiste_fora_do_loop(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
    rotina: str,
) -> None:
    with Session(engine_memoria) as sessao:
        sessao.add(Place(place_id="a", display_name="Artificial", presence_level=2))
        sessao.commit()
    manager = TaskManager()
    monkeypatch.setattr(scheduler, "gerenciador_tarefas", manager)
    eventos = _vigiar_sessoes(monkeypatch)

    async def enriquecer(place: Place) -> Place:
        estado = inspect(place)
        assert estado is not None and estado.transient
        place.presence_level = 0
        return place

    monkeypatch.setattr(scheduler, "enriquecer_place", enriquecer)
    resultado = await scheduler.executar_rotina_manual(rotina, engine_memoria)
    assert resultado and resultado.estado == "concluido"
    assert not manager.ocupado()
    assert eventos
    if rotina == "rechecar_sites_caidos":
        assert resultado.itens_processados == 1
        with Session(engine_memoria) as sessao:
            place = sessao.get(Place, "a")
            assert place and place.presence_level == 0


async def test_coleta_sql_fora_do_loop_e_retomada_sem_http(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    eventos = _vigiar_sessoes(monkeypatch)
    chamadas = 0

    async def buscar(**kwargs: object) -> ResultadoBusca:
        nonlocal chamadas
        chamadas += 1
        return ResultadoBusca(
            [
                PlaceResposta.model_validate(
                    {"id": "a", "displayName": {"text": "Artificial"}}
                )
            ],
            [],
        )

    monkeypatch.setattr(runner, "buscar_texto", buscar)
    argumentos: dict[str, Any] = dict(
        categoria="teste",
        cidade="Artificial",
        engine=engine_memoria,
        celulas=[Celula(0, 0, 0.001, 0.001)],
        teto_dia=10,
        rps=0,
    )
    primeiro = await runner.varrer(**argumentos)
    segundo = await runner.varrer(**argumentos)
    assert primeiro.novos == 1 and primeiro.leads_afetados == {"a"}
    assert primeiro.estado == EstadoJob.COMPLETED
    assert segundo.celulas_puladas == 1
    assert chamadas == 1 and eventos


async def test_cancelamento_lote_aguarda_thread_antes_de_finalizar(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    batch_id = _admitir(engine_memoria)
    entrou, liberar = Event(), Event()
    processar = opportunity_batch._processar

    def lento(engine: Engine, id: int, autor: str) -> str | None:
        entrou.set()
        assert liberar.wait(5)
        return processar(engine, id, autor)

    monkeypatch.setattr(opportunity_batch, "_processar", lento)
    manager = TaskManager()
    manager.reserva_admissao = True
    tarefa = asyncio.create_task(
        opportunity_batch.executar_lote(manager, engine_memoria, batch_id, "admin")
    )
    try:
        assert await asyncio.to_thread(entrou.wait, 3)
        tarefa.cancel()
        await asyncio.sleep(0)
        assert not tarefa.done() and manager.reserva_admissao
        assert manager.encerrado_em is None
        tarefa.cancel()
        await asyncio.sleep(0)
        assert not tarefa.done() and manager.reserva_admissao
    finally:
        liberar.set()
        with pytest.raises(asyncio.CancelledError):
            await tarefa
    with Session(engine_memoria) as sessao:
        batch = sessao.get(OpportunityEvaluationBatch, batch_id)
        assert batch and batch.encerrado_em is not None
    assert not manager.ocupado()
    assert manager.assessments_alterados == {"a"}


@pytest.mark.parametrize("cancelar", [False, True])
@pytest.mark.parametrize("falhar_fechamento", [False, True])
async def test_lote_mantem_exclusao_durante_finalizacao_de_falha(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
    cancelar: bool,
    falhar_fechamento: bool,
) -> None:
    batch_id = _admitir(engine_memoria)
    entrou, liberar = Event(), Event()
    finalizar = opportunity_batch._finalizar
    fechamentos = 0

    def falhar_leitura(engine: Engine, id: int) -> list[int]:
        raise RuntimeError("falha de leitura")

    def fechar(engine: Engine, id: int, interrompido: bool = False) -> str:
        nonlocal fechamentos
        fechamentos += 1
        assert interrompido
        entrou.set()
        assert liberar.wait(5)
        if falhar_fechamento:
            raise RuntimeError("falha no fechamento")
        return finalizar(engine, id, interrompido)

    monkeypatch.setattr(opportunity_batch, "_listar_itens", falhar_leitura)
    monkeypatch.setattr(opportunity_batch, "_finalizar", fechar)
    manager = TaskManager()
    manager.iniciar_avaliacao_local(batch_id, "admin", engine_memoria)
    tarefa = manager._tarefa_async
    assert tarefa is not None
    try:
        assert await asyncio.to_thread(entrou.wait, 3)
        assert manager.esta_ativa() and manager.ocupado()
        assert manager.encerrado_em is None
        assert not manager.reservar_monitor()
        if cancelar:
            for _ in range(2):
                tarefa.cancel()
                await asyncio.sleep(0)
                assert manager.esta_ativa() and manager.ocupado()
                assert not manager.reservar_monitor()
                assert not tarefa.done()
    finally:
        liberar.set()
        resultados = await asyncio.gather(tarefa, return_exceptions=True)
    assert isinstance(resultados[0], BaseException)
    assert manager.status == "failed"
    assert vars(manager)["encerrado_em"] is not None
    assert not manager.ocupado()
    assert fechamentos == 1
    if falhar_fechamento:
        assert isinstance(resultados[0], RuntimeError)
        assert str(resultados[0]) == "falha no fechamento"
    elif cancelar:
        assert tarefa.cancelled()
    else:
        assert str(resultados[0]) == "falha de leitura"


async def test_cancelamento_coleta_aguarda_commit_sem_repetir_busca(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entrou, liberar = Event(), Event()
    chamadas = 0
    afetados: set[str] = set()
    loop_thread = get_ident()

    def bloquear(conn: object, cursor: object, statement: str, *args: object) -> None:
        if statement.startswith(f"INSERT INTO {GridLog.__tablename__}"):
            assert get_ident() != loop_thread, "Persistencia no event loop"
            entrou.set()
            assert liberar.wait(5)

    async def buscar(**kwargs: object) -> ResultadoBusca:
        nonlocal chamadas
        chamadas += 1
        return ResultadoBusca(
            [
                PlaceResposta.model_validate(
                    {"id": "a", "displayName": {"text": "Artificial"}}
                )
            ],
            [],
        )

    def progresso(atual: int, total: int, resultado: runner.ResultadoVarredura) -> None:
        afetados.update(resultado.leads_afetados)

    monkeypatch.setattr(runner, "buscar_texto", buscar)
    event.listen(engine_memoria, "before_cursor_execute", bloquear)
    tarefa = asyncio.create_task(
        runner.varrer(
            categoria="teste",
            cidade="Artificial",
            engine=engine_memoria,
            celulas=[Celula(0, 0, 0.001, 0.001)],
            teto_dia=10,
            rps=0,
            ao_progredir=progresso,
        )
    )
    try:
        assert await asyncio.to_thread(entrou.wait, 3)
        tarefa.cancel()
        await asyncio.sleep(0)
        assert not tarefa.done()
    finally:
        liberar.set()
        await asyncio.gather(tarefa, return_exceptions=True)
        event.remove(engine_memoria, "before_cursor_execute", bloquear)
    assert tarefa.cancelled() and chamadas == 1
    assert afetados == {"a"}
    with Session(engine_memoria) as sessao:
        assert len(sessao.exec(select(GridLog)).all()) == 1


async def test_orcamento_async_preserva_quota_auditoria_e_sessoes(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mapscout.sources.places_api import QuotaAtingidaError

    eventos = _vigiar_sessoes(monkeypatch)
    monkeypatch.setattr(repo, "Session", vars(opportunity_batch)["Session"])
    controle = OrcamentoPlaces(engine_memoria, 1, 0, asyncio.sleep)
    identificador = await controle.reservar_async("places.id")
    await controle.concluir_async(
        identificador, RegistroChamada(ENDPOINT, agora_utc(), 1, "places.id", 200)
    )
    with pytest.raises(QuotaAtingidaError):
        await controle.reservar_async("places.id")
    assert controle.chamadas == 1 and eventos
    with Session(engine_memoria) as sessao:
        registros = sessao.exec(select(ApiCall)).all()
        assert len(registros) == 1
        assert registros[0].status_code == 200


async def test_cancelamento_scheduler_aguarda_escrita_e_reserva_monitor(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with Session(engine_memoria) as sessao:
        sessao.add(Place(place_id="a", display_name="Artificial", presence_level=2))
        sessao.commit()
    manager = TaskManager()
    monkeypatch.setattr(scheduler, "gerenciador_tarefas", manager)
    entrou, liberar = Event(), Event()
    salvar = repo.salvar_place_enriquecido

    def lento(sessao: Session, place: Place) -> None:
        entrou.set()
        assert liberar.wait(5)
        salvar(sessao, place)

    async def enriquecer(place: Place) -> Place:
        place.presence_level = 0
        return place

    monkeypatch.setattr(scheduler, "salvar_place_enriquecido", lento)
    monkeypatch.setattr(scheduler, "enriquecer_place", enriquecer)
    tarefa = asyncio.create_task(scheduler.rotina_rechecar_sites_caidos(engine_memoria))
    try:
        assert await asyncio.to_thread(entrou.wait, 3)
        tarefa.cancel()
        await asyncio.sleep(0)
        assert manager.ocupado() and not tarefa.done()
        tarefa.cancel()
        await asyncio.sleep(0)
        assert manager.ocupado() and not tarefa.done()
    finally:
        liberar.set()
        await asyncio.gather(tarefa, return_exceptions=True)
    assert tarefa.cancelled() and not manager.monitor_ativo
    assert manager.leads_alterados == {"a"}
    with Session(engine_memoria) as sessao:
        place = sessao.get(Place, "a")
        assert place and place.presence_level == 0


@pytest.mark.parametrize("operacao", ["lote", "scheduler", "coleta"])
async def test_pool_cinco_ocupado_nao_bloqueia_loop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    operacao: str,
) -> None:
    esperando = Event()

    class PoolVigiado(QueuePool):
        def _do_get(self) -> ConnectionPoolEntry:
            if self.checkedout() == 5:
                esperando.set()
            return super()._do_get()

    engine = create_engine(
        f"sqlite:///{tmp_path / 'pool-artificial.db'}",
        connect_args={"check_same_thread": False},
        poolclass=PoolVigiado,
        pool_size=5,
        max_overflow=0,
    )
    criar_tabelas(engine)
    batch_id = _admitir(engine)
    manager = TaskManager()
    monkeypatch.setattr(scheduler, "gerenciador_tarefas", manager)

    async def buscar(**kwargs: object) -> ResultadoBusca:
        return ResultadoBusca([], [])

    monkeypatch.setattr(runner, "buscar_texto", buscar)
    conexoes = [engine.connect() for _ in range(5)]
    tarefa: asyncio.Task[Any]
    if operacao == "lote":
        manager.reserva_admissao = True
        tarefa = asyncio.create_task(
            opportunity_batch.executar_lote(manager, engine, batch_id, "admin")
        )
    elif operacao == "scheduler":
        tarefa = asyncio.create_task(scheduler.rotina_conformidade_google(engine))
    else:
        tarefa = asyncio.create_task(
            runner.varrer(
                categoria="teste",
                cidade="Artificial",
                engine=engine,
                celulas=[Celula(0, 0, 0.001, 0.001)],
                teto_dia=10,
                rps=0,
            )
        )
    try:
        assert await asyncio.to_thread(esperando.wait, 3)
        await asyncio.sleep(0)
        assert not tarefa.done()
        # A mesma task conclui quando uma das cinco conexoes volta ao pool.
        conexoes.pop().close()
        await asyncio.wait_for(tarefa, 3)
    finally:
        for conexao in conexoes:
            conexao.close()
        await asyncio.gather(tarefa, return_exceptions=True)
        engine.dispose()


@pytest.mark.parametrize("etapa", ["reserva", "auditoria"])
async def test_orcamento_cancelado_aguarda_unidade_persistida(
    engine_memoria: Engine,
    monkeypatch: pytest.MonkeyPatch,
    etapa: str,
) -> None:
    from mapscout.collect import orcamento

    entrou, liberar = Event(), Event()
    controle = OrcamentoPlaces(engine_memoria, 1, 0, asyncio.sleep)
    registro = RegistroChamada(ENDPOINT, agora_utc(), 1, "places.id", 200)
    reservar = repo.reservar_api_call
    concluir = repo.concluir_api_call

    def reserva(engine: Engine, teto: int, field_mask: str) -> int:
        entrou.set()
        assert liberar.wait(5)
        return reservar(engine, teto, field_mask)

    def auditoria(engine: Engine, id: int, chamada: RegistroChamada) -> None:
        entrou.set()
        assert liberar.wait(5)
        concluir(engine, id, chamada)

    tarefa: asyncio.Task[Any]
    if etapa == "reserva":
        monkeypatch.setattr(orcamento, "reservar_api_call", reserva)
        tarefa = asyncio.create_task(controle.reservar_async("places.id"))
    else:
        id = await controle.reservar_async("places.id")
        monkeypatch.setattr(orcamento, "concluir_api_call", auditoria)
        tarefa = asyncio.create_task(controle.concluir_async(id, registro))
    try:
        assert await asyncio.to_thread(entrou.wait, 3)
        for _ in range(2):
            tarefa.cancel()
            await asyncio.sleep(0)
            assert not tarefa.done()
    finally:
        liberar.set()
        await asyncio.gather(tarefa, return_exceptions=True)
    assert tarefa.cancelled() and controle.chamadas == 1
    with Session(engine_memoria) as sessao:
        linhas = sessao.exec(select(ApiCall)).all()
        assert len(linhas) == 1
        assert linhas[0].status_code == (0 if etapa == "reserva" else 200)
