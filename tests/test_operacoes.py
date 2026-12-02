"""Fluxos operacionais reais sobre banco isolado e HTTP totalmente mockado."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from mapscout.ai.cache import consultar_abordagem_cache
from mapscout.ai.client import gerar_rascunho_abordagem
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.collect.grid import Celula, subdividir
from mapscout.collect.jobs import EstadoJob
from mapscout.collect.orcamento import OrcamentoPlaces
from mapscout.collect.runner import ResultadoVarredura, varrer
from mapscout.db.models import ApiCall, Place, agora_utc
from mapscout.db.repo import (
    chamadas_hoje,
    criar_job,
    listar_celulas,
    marcar_job,
    registrar_celula,
    reservar_api_call,
    salvar_place_enriquecido,
)
from mapscout.db.session import criar_engine, criar_tabelas
from mapscout.enrichment.service import enriquecer_lote
from mapscout.sources.places_api import (
    ENDPOINT,
    Dormir,
    QuotaAtingidaError,
    buscar_texto,
)
from mapscout.tasks.manager import TaskManager
from mapscout.tasks.scheduler import rotina_rechecar_sites_caidos
from mapscout.web.app import app, obter_sessao
from mapscout.web.operacoes import obter_gerenciador

ORIGIN = {"Origin": "http://testserver"}


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[Engine]:
    """Usa conexoes SQLite independentes para exercitar transacoes reais."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'operacoes.db'}")
    criar_tabelas(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def manager() -> TaskManager:
    """Isola estado de execucao do singleton de producao."""
    return TaskManager()


@pytest.fixture
def cliente(
    banco: Engine, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    """Mantem event loop vivo entre requests, com banco e scheduler isolados."""

    def sessao() -> Iterator[Session]:
        with Session(banco) as aberta:
            yield aberta

    monkeypatch.setattr("mapscout.web.app._engine", banco)
    monkeypatch.setattr("mapscout.tasks.scheduler.gerenciador_tarefas", manager)
    app.dependency_overrides[obter_sessao] = sessao
    app.dependency_overrides[obter_gerenciador] = lambda: manager
    with TestClient(app) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


def aguardar(cliente: TestClient, estado: str) -> dict[str, Any]:
    """Espera estado confirmado pelo backend, sem depender de um sleep fixo."""
    prazo = time.monotonic() + 3
    while time.monotonic() < prazo:
        operacao: dict[str, Any] = cliente.get("/api/v1/operacoes").json()["operacao"]
        if operacao["status"] == estado:
            return operacao
        time.sleep(0.01)
    raise AssertionError(f"Estado nao confirmado: {estado}")


def test_consulta_restart_historico_sem_escrita(
    cliente: TestClient,
    banco: Engine,
    manager: TaskManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with Session(banco) as sessao:
        job = criar_job(sessao, "dentista em Campinas", "Campinas")
        identificador = job.id
        marcar_job(
            sessao, job.id or 0, EstadoJob.FAILED, erro="SEGREDO C:/interno traceback"
        )
        sessao.commit()
        criar_job(sessao, "registro antigo running", "Campinas")

    def falhar(*args: object, **kwargs: object) -> None:
        raise AssertionError("GET nao deve escrever ou iniciar operacao")

    monkeypatch.setattr(manager, "iniciar_varredura", falhar)
    monkeypatch.setattr(Session, "commit", falhar)
    response = cliente.get("/api/v1/operacoes")
    assert response.status_code == 200
    data = response.json()
    assert data["operacao"]["status"] == "idle"
    assert all(not job["execucao_ativa"] for job in data["varreduras"])
    assert data["varreduras"][0]["estado"] == "running"
    assert "SEGREDO" not in response.text and "traceback" not in response.text
    assert cliente.get(f"/api/v1/varreduras/{identificador}").status_code == 200
    assert cliente.get("/api/v1/varreduras/9999").status_code == 404
    assert cliente.get("/api/v1/operacoes/configuracao").status_code == 200


def test_varredura_progresso_refresh_conflito_cancelamento(
    cliente: TestClient, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def executar(
        *,
        job_id: int | None,
        ao_progredir: Callable[[int, int, ResultadoVarredura], None],
        deve_parar: Callable[[], bool],
        **kwargs: object,
    ) -> ResultadoVarredura:
        resultado = ResultadoVarredura(job_id, EstadoJob.RUNNING)
        ao_progredir(1, 4, resultado)
        while not deve_parar():
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.1)
        resultado.estado = EstadoJob.CANCELLED
        return resultado

    monkeypatch.setattr("mapscout.tasks.manager.varrer", executar)
    dados = {"categoria": "dentista", "cidade": "Campinas"}
    response = cliente.post("/api/v1/varreduras", json=dados, headers=ORIGIN)
    assert response.status_code == 202
    identificador = response.json()["execucao_id"]
    snapshot = aguardar(cliente, "running")
    assert snapshot["execucao_id"] == identificador
    assert snapshot["ativa"] and snapshot["iniciado_em"]
    assert snapshot["total"] == 4 and snapshot["porcentagem"] == 25
    assert (
        cliente.post("/api/v1/enriquecimentos", json={}, headers=ORIGIN).status_code
        == 409
    )
    assert (
        cliente.post("/api/v1/varreduras", json=dados, headers=ORIGIN).status_code
        == 409
    )
    assert (
        cliente.post(
            "/api/v1/operacoes/errada/cancelamento",
            json={"confirmar": True},
            headers=ORIGIN,
        ).status_code
        == 404
    )
    cancelado = cliente.post(
        f"/api/v1/operacoes/{identificador}/cancelamento",
        json={"confirmar": True},
        headers=ORIGIN,
    )
    assert cancelado.status_code == 202
    assert cancelado.json()["status"] == "running"
    assert cancelado.json()["cancelamento_solicitado"]
    fim = aguardar(cliente, "cancelled")
    assert not fim["ativa"] and fim["encerrado_em"]
    segundo = cliente.post("/api/v1/enriquecimentos", json={}, headers=ORIGIN).json()
    assert segundo["status"] == "completed"
    assert segundo["execucao_id"] != identificador
    assert segundo["job_id"] is None
    assert not segundo["cancelamento_solicitado"]
    assert segundo["detalhes"] == {} and segundo["total"] == 0


def test_enriquecimento_conclusao_sem_falso_cancelamento(
    cliente: TestClient, banco: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    release = Event()
    with Session(banco) as sessao:
        sessao.add(
            Place(place_id="enriquecer", display_name="Enriquecer", presence_level=0)
        )
        sessao.commit()
        place = sessao.get(Place, "enriquecer")
        assert place is not None
        gerar_rascunho_abordagem(place, sessao=sessao)

    async def enriquecer(
        places: list[Place],
        *,
        ao_progredir: Callable[[int, int], None],
        **kwargs: object,
    ) -> list[Place]:
        while not release.is_set():
            await asyncio.sleep(0.01)
        places[0].presence_evidence = "Evidencia atualizada"
        places[0].enriquecido_em = agora_utc()
        ao_progredir(1, 1)
        return places

    monkeypatch.setattr("mapscout.tasks.manager.enriquecer_lote", enriquecer)
    response = cliente.post(
        "/api/v1/enriquecimentos", json={"limite": 1, "concorrencia": 1}, headers=ORIGIN
    )
    assert response.status_code == 202
    identificador = response.json()["execucao_id"]
    assert not response.json()["pode_cancelar"]
    assert (
        cliente.post(
            f"/api/v1/operacoes/{identificador}/cancelamento",
            json={"confirmar": True},
            headers=ORIGIN,
        ).status_code
        == 409
    )
    release.set()
    fim = aguardar(cliente, "completed")
    assert fim["revisao_dados"] == 1 and fim["leads_alterados"] == ["enriquecer"]
    with Session(banco) as sessao:
        place = sessao.get(Place, "enriquecer")
        assert place is not None and place.enriquecido_em
        assert consultar_abordagem_cache(sessao, place).estado == "cache_invalido"


@pytest.mark.parametrize("tipo", ["varredura", "enriquecimento"])
def test_falhas_publicas_sanitizadas(
    tipo: str, cliente: TestClient, banco: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def falhar(*args: object, **kwargs: object) -> None:
        raise RuntimeError("SEGREDO /interno token traceback")

    if tipo == "varredura":
        monkeypatch.setattr("mapscout.tasks.manager.varrer", falhar)
        response = cliente.post(
            "/api/v1/varreduras",
            json={"categoria": "dentista", "cidade": "Campinas"},
            headers=ORIGIN,
        )
    else:
        with Session(banco) as sessao:
            sessao.add(Place(place_id="falha", display_name="Falha"))
            sessao.commit()
        monkeypatch.setattr("mapscout.tasks.manager.enriquecer_lote", falhar)
        response = cliente.post("/api/v1/enriquecimentos", json={}, headers=ORIGIN)
    assert response.status_code == 202
    fim = aguardar(cliente, "failed")
    assert "SEGREDO" not in str(fim) and fim["encerrado_em"]
    assert "SEGREDO" not in cliente.get("/api/v1/operacoes").text


@pytest.mark.parametrize(
    "dados",
    [
        {"categoria": "", "cidade": "Campinas"},
        {"categoria": "dentista", "cidade": "desconhecida"},
        {"categoria": "dentista", "cidade": "Campinas", "lat": 1},
        {"categoria": "dentista", "cidade": "Campinas", "passo_m": 0},
        {"categoria": "dentista", "cidade": "Campinas", "lat": 91, "lng": 0},
        {"categoria": "dentista", "cidade": "Campinas", "teto_dia": 999999},
    ],
)
def test_varredura_parametros_invalidos(
    cliente: TestClient, dados: dict[str, Any]
) -> None:
    assert (
        cliente.post("/api/v1/varreduras", json=dados, headers=ORIGIN).status_code
        == 422
    )


@pytest.mark.parametrize(
    "dados",
    [{"concorrencia": 0}, {"limite": 0}, {"forcar": True}, {"concorrencia": True}],
)
def test_enriquecimento_parametros_invalidos(
    cliente: TestClient, dados: dict[str, Any]
) -> None:
    assert (
        cliente.post("/api/v1/enriquecimentos", json=dados, headers=ORIGIN).status_code
        == 422
    )


def test_autenticacao_origem(cliente: TestClient) -> None:
    assert (
        cliente.post(
            "/api/v1/enriquecimentos",
            json={},
            headers={"Origin": "https://inseguro.example"},
        ).status_code
        == 403
    )
    assert cliente.post("/api/v1/enriquecimentos", json={}).status_code == 403
    cliente.cookies.clear()
    assert cliente.get("/api/v1/operacoes").status_code == 401
    assert (
        cliente.post("/api/v1/varreduras", json={}, headers=ORIGIN).status_code == 401
    )


def test_quota_atomicamente_concorrente(banco: Engine) -> None:
    barrier = Barrier(2)

    def reservar() -> bool:
        barrier.wait()
        try:
            reservar_api_call(banco, 1, "places.id")
            return True
        except QuotaAtingidaError:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(lambda _: reservar(), range(2)))
    assert sorted(resultados) == [False, True]
    with Session(banco) as sessao:
        assert chamadas_hoje(sessao) == 1
        assert sessao.exec(select(ApiCall)).one().status_code == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("falha", [False, True])
@respx.mock
async def test_auditoria_retries_e_falha_final(
    banco: Engine,
    pagina_final: dict[str, Any],
    dormir_falso: Dormir,
    monkeypatch: pytest.MonkeyPatch,
    falha: bool,
) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "somente-teste")
    responses = [
        httpx.Response(429),
        httpx.Response(503 if falha else 200, json=pagina_final),
    ]
    if falha:
        responses.append(httpx.Response(503))
    respx.post(ENDPOINT).mock(side_effect=responses)
    controle = OrcamentoPlaces(banco, 10, 2, dormir_falso)
    if falha:
        with pytest.raises(httpx.HTTPStatusError):
            await buscar_texto(texto="teste", dormir=dormir_falso, controle=controle)
    else:
        await buscar_texto(texto="teste", dormir=dormir_falso, controle=controle)
    with Session(banco) as sessao:
        codigos = [
            row.status_code
            for row in sessao.exec(select(ApiCall).order_by(col(ApiCall.id))).all()
        ]
        assert codigos == ([429, 503, 503] if falha else [429, 200])


@pytest.mark.asyncio
@respx.mock
async def test_auditoria_transporte_e_quota_entre_paginas(
    banco: Engine,
    pagina_places: dict[str, Any],
    dormir_falso: Dormir,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "somente-teste")
    route = respx.post(ENDPOINT).mock(
        side_effect=httpx.ConnectError("falha controlada")
    )
    with pytest.raises(httpx.ConnectError):
        await buscar_texto(
            texto="teste",
            dormir=dormir_falso,
            controle=OrcamentoPlaces(banco, 2, 2, dormir_falso),
        )
    route.mock(return_value=httpx.Response(200, json=pagina_places))
    with pytest.raises(QuotaAtingidaError):
        await buscar_texto(
            texto="teste",
            dormir=dormir_falso,
            controle=OrcamentoPlaces(banco, 2, 2, dormir_falso),
        )
    assert route.call_count == 2
    with Session(banco) as sessao:
        assert [
            r.status_code
            for r in sessao.exec(select(ApiCall).order_by(col(ApiCall.id))).all()
        ] == [-1, 200]


@pytest.mark.asyncio
@respx.mock
async def test_retomada_filhas_pendentes_sem_reconsultar_mae(
    banco: Engine,
    pagina_final: dict[str, Any],
    dormir_falso: Dormir,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "somente-teste")
    mae = Celula(-22.91, -47.07, -22.90, -47.06)
    filhas = subdividir(mae)
    assert len(filhas) == 4
    with Session(banco) as sessao:
        for celula, saturada in [(mae, True), (filhas[0], False)]:
            registrar_celula(
                sessao,
                celula_id=celula.id,
                categoria="dentista",
                job_id=None,
                qtd_resultados=60 if saturada else 20,
                saturada=saturada,
                nivel=celula.nivel,
            )
        sessao.commit()
    route = respx.post(ENDPOINT).mock(
        return_value=httpx.Response(200, json=pagina_final)
    )
    resultado = await varrer(
        categoria="dentista",
        cidade="Campinas",
        celulas=[mae],
        engine=banco,
        dormir=dormir_falso,
        rps=100,
    )
    assert resultado.celulas_puladas == 2 and resultado.celulas_visitadas == 3
    assert route.call_count == 3
    with Session(banco) as sessao:
        assert len(listar_celulas(sessao, "dentista")) == 5


@pytest.mark.asyncio
async def test_manual_monitor_exclusao(
    banco: Engine, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mapscout.tasks.scheduler.gerenciador_tarefas", manager)
    manager.status = "running"
    manager._tarefa_async = asyncio.create_task(asyncio.sleep(10))
    assert await rotina_rechecar_sites_caidos(banco) == 0
    assert not manager.monitor_ativo
    manager._tarefa_async.cancel()
    await asyncio.gather(manager._tarefa_async, return_exceptions=True)
    manager.status = "idle"
    assert manager.reservar_monitor()
    assert not await manager.iniciar_enriquecimento(engine=banco)
    assert not await manager.iniciar_varredura(
        categoria="dentista",
        cidade="Campinas",
        lat=0,
        lng=0,
        raio_km=1,
        passo_m=1000,
        engine=banco,
    )
    manager.liberar_monitor(set())
    assert await manager.iniciar_enriquecimento(engine=banco)


def test_enriquecimento_preserva_status_concorrente(banco: Engine) -> None:
    with Session(banco) as sessao:
        place = Place(place_id="status", display_name="Status", status_lead="novo")
        sessao.add(place)
        sessao.commit()
        sessao.refresh(place)
        sessao.expunge(place)
    with Session(banco) as sessao:
        atual = sessao.get(Place, "status")
        assert atual is not None
        atual.status_lead = "contatado"
        sessao.commit()
    place.presence_evidence = "evidencia nova"
    with Session(banco) as sessao:
        salvar_place_enriquecido(sessao, place)
        atual = sessao.get(Place, "status")
        assert atual is not None and atual.status_lead == "contatado"
        assert atual.presence_evidence == "evidencia nova"


def test_quota_atingida_sem_chamada_externa(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAPSCOUT_TETO_CHAMADAS_DIA", "0")
    with respx.mock(assert_all_called=False) as mock:
        route = mock.post(ENDPOINT).mock(
            return_value=httpx.Response(200, json={"places": []})
        )
        assert (
            cliente.post(
                "/api/v1/varreduras",
                json={"categoria": "dentista", "cidade": "Campinas"},
                headers=ORIGIN,
            ).status_code
            == 202
        )
        fim = aguardar(cliente, "paused_quota")
        assert not fim["ativa"] and fim["encerrado_em"]
        assert route.call_count == 0
        assert cliente.get("/api/v1/operacoes").json()["quota"]["restantes"] == 0


@pytest.mark.asyncio
async def test_falha_lote_aguarda_requests_irmas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = asyncio.Event()

    async def diagnosticar(place: Place, **kwargs: object) -> Place:
        if place.place_id == "falha":
            raise RuntimeError("falha controlada")
        await release.wait()
        return place

    monkeypatch.setattr("mapscout.enrichment.service.enriquecer_place", diagnosticar)
    async with httpx.AsyncClient() as client:
        task = asyncio.create_task(
            enriquecer_lote(
                [
                    Place(place_id="falha", display_name="Falha"),
                    Place(place_id="pendente", display_name="Pendente"),
                ],
                client=client,
            )
        )
        await asyncio.sleep(0.01)
        assert not task.done()
        release.set()
        with pytest.raises(RuntimeError, match="falha controlada"):
            await task


@pytest.mark.asyncio
async def test_monitor_libera_em_falha_e_publica_alteracoes(
    banco: Engine, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mapscout.tasks.scheduler.gerenciador_tarefas", manager)
    with Session(banco) as sessao:
        sessao.add(Place(place_id="monitor", display_name="Monitor", presence_level=2))
        sessao.commit()

    async def diagnosticar(place: Place) -> Place:
        assert manager.monitor_ativo
        assert not await manager.iniciar_enriquecimento(engine=banco)
        place.presence_evidence = "Evidencia do monitor"
        return place

    monkeypatch.setattr("mapscout.tasks.scheduler.enriquecer_place", diagnosticar)
    assert await rotina_rechecar_sites_caidos(banco) == 1
    assert not manager.monitor_ativo
    assert manager.revisao_dados == 1 and manager.leads_alterados == {"monitor"}

    def falhar(*args: object, **kwargs: object) -> list[Place]:
        raise RuntimeError("falha de leitura")

    monkeypatch.setattr("mapscout.tasks.scheduler.listar_places_por_nivel", falhar)
    with pytest.raises(RuntimeError):
        await rotina_rechecar_sites_caidos(banco)
    assert not manager.monitor_ativo


def test_falha_inicio_nao_deixa_running_ficticio(
    cliente: TestClient, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(*args: object, **kwargs: object) -> None:
        raise RuntimeError("SEGREDO erro interno")

    monkeypatch.setattr("mapscout.tasks.manager.criar_job", falhar)
    response = cliente.post(
        "/api/v1/varreduras",
        json={"categoria": "dentista", "cidade": "Campinas"},
        headers=ORIGIN,
    )
    assert response.status_code == 503 and "SEGREDO" not in response.text
    assert manager.status == "failed" and not manager.esta_ativa()
    assert manager.encerrado_em is not None


def test_revisoes_por_lead_sem_invalidadar_outros(
    cliente: TestClient, manager: TaskManager
) -> None:
    manager.registrar_alteracoes({"primeiro"}, contatos=True)
    manager.registrar_alteracoes({"segundo"})
    data = cliente.get(
        f"/api/v1/operacoes?processo_id={manager.processo_id}&desde_revisao=1"
    ).json()["operacao"]
    assert data["leads_alterados"] == ["segundo"]
    assert data["contatos_alterados"] == []
    data = cliente.get(
        "/api/v1/operacoes?processo_id=processo-anterior&desde_revisao=2"
    ).json()["operacao"]
    assert data["leads_alterados"] == ["primeiro", "segundo"]


@respx.mock
def test_falha_varredura_preserva_parciais_e_auditoria(
    cliente: TestClient,
    banco: Engine,
    pagina_final: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "somente-teste")
    monkeypatch.setenv("MAPSCOUT_RATE_LIMIT_RPS", "1000")
    route = respx.post(ENDPOINT).mock(
        side_effect=[
            httpx.Response(200, json=pagina_final),
            httpx.ConnectError("SEGREDO erro transporte"),
        ]
    )
    response = cliente.post(
        "/api/v1/varreduras",
        json={"categoria": "dentista", "cidade": "Campinas", "raio_km": 1},
        headers=ORIGIN,
    )
    assert response.status_code == 202
    fim = aguardar(cliente, "failed")
    assert fim["revisao_dados"] == 1
    assert fim["leads_alterados"]
    assert fim["detalhes"]["chamadas"] == 2
    assert "SEGREDO" not in str(fim)
    assert route.call_count == 2
    with Session(banco) as sessao:
        assert len(sessao.exec(select(Place)).all()) == len(pagina_final["places"])
        assert [
            r.status_code
            for r in sessao.exec(select(ApiCall).order_by(col(ApiCall.id))).all()
        ] == [200, -1]
