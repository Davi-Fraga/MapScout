"""Contratos e concorrencia das rotinas existentes em ambiente isolado."""

import asyncio
from collections.abc import Iterator
from datetime import timedelta
from typing import cast

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

import mapscout.tasks.scheduler as scheduler
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.config import scheduler_ativado
from mapscout.db.models import Place, agora_utc
from mapscout.tasks.manager import TaskManager
from mapscout.web.app import app, obter_sessao
from mapscout.web.operacoes import obter_gerenciador

ORIGIN = {"Origin": "http://testserver"}


@pytest.fixture
def manager(monkeypatch: pytest.MonkeyPatch) -> TaskManager:
    """Isola a coordenacao e resultados do processo de teste."""
    manager = TaskManager()
    monkeypatch.setattr(scheduler, "gerenciador_tarefas", manager)
    monkeypatch.setattr(scheduler, "_historico_rotinas", {})
    monkeypatch.setattr(scheduler, "_execucoes_ativas", {})
    return manager


@pytest.fixture
def cliente(
    engine_memoria: Engine, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    """Executa REST e scheduler reais sem banco pessoal."""

    def sessao() -> Iterator[Session]:
        with Session(engine_memoria) as aberta:
            yield aberta

    monkeypatch.setattr("mapscout.web.app._engine", engine_memoria)
    # Opt-in apenas para testar o contrato ativo, com SQLite artificial e mocks.
    monkeypatch.setenv("MAPSCOUT_SCHEDULER", "ativado")
    monkeypatch.setattr("mapscout.web.app.SCHEDULER_ATIVADO", scheduler_ativado())
    monkeypatch.setattr(scheduler, "_agendador", None)
    app.dependency_overrides[obter_sessao] = sessao
    app.dependency_overrides[obter_gerenciador] = lambda: manager
    with TestClient(app) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


def executar(cliente: TestClient, id: str = "conformidade_google") -> Response:
    """Envia uma confirmacao explicita ligada ao processo observado."""
    processo = cliente.get("/api/v1/automacoes").json()["processo_id"]
    return cast(
        Response,
        cliente.post(
            f"/api/v1/automacoes/{id}/executar",
            json={"confirmar": True, "processo_id": processo},
            headers=ORIGIN,
        ),
    )


def test_get_sem_inicializacao_ou_escrita(
    cliente: TestClient, engine_memoria: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET nao constroi scheduler nem emite escrita SQL."""
    escritas: list[str] = []

    def observar(
        _conn: object,
        _cursor: object,
        sql: str,
        _params: object,
        _ctx: object,
        _many: object,
    ) -> None:
        if sql.strip().upper().startswith(("INSERT", "UPDATE", "DELETE", "CREATE")):
            escritas.append(sql)

    def proibido() -> None:
        raise AssertionError("GET criou scheduler")

    event.listen(engine_memoria, "before_cursor_execute", observar)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(scheduler, "_agendador", None)
            patch.setattr(scheduler, "obter_agendador", proibido)
            dados = cliente.get("/api/v1/automacoes").json()
            assert dados["scheduler_estado"] == "parado"
            assert len(dados["rotinas"]) == 2
            assert not any(r["registrada"] for r in dados["rotinas"])
            assert all(r["ultimo_resultado"] is None for r in dados["rotinas"])
            assert cliente.get("/api/v1/configuracoes").status_code == 200
            assert cliente.get("/partials/automacoes").status_code == 200
            assert scheduler._agendador is None
    finally:
        event.remove(engine_memoria, "before_cursor_execute", observar)
    assert escritas == []


def test_configuracoes_origens_sem_secrets(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Expoe somente a allowlist, respeitando getters atuais e fallback."""
    monkeypatch.setenv("MAPSCOUT_TETO_CHAMADAS_DIA", "123")
    monkeypatch.setenv("MAPSCOUT_RATE_LIMIT_RPS", "3.5")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "SEGREDO_NAO_EXPOR")
    dados = cliente.get("/api/v1/configuracoes")
    assert "SEGREDO_NAO_EXPOR" not in dados.text
    assert dados.json()["editavel"] is False
    assert dados.json()["items"][0]["valor"] == 123
    assert dados.json()["items"][0]["origem"] == "ambiente"
    monkeypatch.setenv("MAPSCOUT_TETO_CHAMADAS_DIA", "invalido")
    assert cliente.get("/api/v1/configuracoes").json()["items"][0]["origem"] == "padrao"
    monkeypatch.setenv("MAPSCOUT_RATE_LIMIT_RPS", "nan")
    assert cliente.get("/api/v1/configuracoes").status_code == 503


def test_registro_intervalo_e_execucao_sem_refresh_google(
    cliente: TestClient, sessao: Session, manager: TaskManager
) -> None:
    """Consulta intervalos reais e verifica pendencias sem renovar timestamps."""
    place = Place(
        place_id="antigo",
        display_name="Antigo",
        checado_em=agora_utc() - timedelta(days=65),
    )
    antes = place.checado_em
    sessao.add(place)
    sessao.commit()
    dados = cliente.get("/api/v1/automacoes").json()
    assert dados["scheduler_estado"] == "executando"
    assert [r["intervalo_segundos"] for r in dados["rotinas"]] == [86400, 43200]
    assert all(r["proxima_execucao"] for r in dados["rotinas"])
    resposta = executar(cliente)
    assert resposta.status_code == 200
    resultado = resposta.json()
    assert resultado["estado"] == "concluido"
    assert resultado["pendencias"] == 1
    assert resultado["itens_processados"] == 0
    assert resultado["observacao"] == "refresh_pendente"
    assert resultado["encerrado_em"] >= resultado["iniciado_em"]
    assert (
        cliente.get("/api/v1/automacoes").json()["rotinas"][0]["ultimo_resultado"][
            "execucao_id"
        ]
        == resultado["execucao_id"]
    )
    sessao.refresh(place)
    assert place.checado_em == antes
    assert manager.revisao_dados == 0 and not manager.ocupado()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"confirmar": False},
        {"confirmar": 1},
        {"confirmar": True, "processo_id": "x", "limite": 1000},
    ],
)
def test_confirmacao_invalida(cliente: TestClient, body: dict[str, object]) -> None:
    """Nao permite parametros de execucao ou consentimento implicito."""
    assert (
        cliente.post(
            "/api/v1/automacoes/conformidade_google/executar", json=body, headers=ORIGIN
        ).status_code
        == 422
    )


def test_auth_origem_processo_e_id(cliente: TestClient) -> None:
    """Autentica, valida origem e rejeita confirmacao de outro processo."""
    body = {
        "confirmar": True,
        "processo_id": cliente.get("/api/v1/automacoes").json()["processo_id"],
    }
    assert (
        cliente.post(
            "/api/v1/automacoes/conformidade_google/executar",
            json=body,
            headers={"Origin": "https://evil.example"},
        ).status_code
        == 403
    )
    assert (
        cliente.post(
            "/api/v1/automacoes/conformidade_google/executar",
            json={**body, "processo_id": "antigo"},
            headers=ORIGIN,
        ).status_code
        == 409
    )
    assert (
        cliente.post(
            "/api/v1/automacoes/inexistente/executar", json=body, headers=ORIGIN
        ).status_code
        == 404
    )
    cliente.cookies.clear()
    assert cliente.get("/api/v1/configuracoes").status_code == 401
    assert cliente.get("/api/v1/automacoes").status_code == 401
    assert (
        cliente.post(
            "/api/v1/automacoes/conformidade_google/executar", json=body, headers=ORIGIN
        ).status_code
        == 401
    )


@pytest.mark.parametrize("todos_falham", [False, True])
def test_parcial_falhas_persistencia_e_revisoes(
    cliente: TestClient,
    sessao: Session,
    manager: TaskManager,
    monkeypatch: pytest.MonkeyPatch,
    todos_falham: bool,
) -> None:
    """Falhas individuais nao ocultam resultados salvos nem simulam recuperacao."""
    sessao.add_all(
        [
            Place(place_id=id, display_name=id, presence_level=2)
            for id in ("ok", "falha")
        ]
    )
    sessao.commit()

    async def diagnosticar(place: Place) -> Place:
        if place.place_id == "falha" or todos_falham:
            raise RuntimeError("SEGREDO interno")
        place.presence_evidence = "Reanalisado, sem comprovar recuperacao"
        return place

    monkeypatch.setattr(scheduler, "enriquecer_place", diagnosticar)
    resposta = executar(cliente, "rechecar_sites_caidos")
    assert resposta.status_code == (503 if todos_falham else 200)
    resultado = resposta.json()["resultado"] if todos_falham else resposta.json()
    assert resultado["estado"] == (
        "falhou" if todos_falham else "parcialmente_concluido"
    )
    assert resultado["falhas"] == (2 if todos_falham else 1)
    assert resultado["itens_avaliados"] == 2
    assert "SEGREDO" not in resposta.text
    assert not manager.ocupado()
    assert manager.leads_alterados == (set() if todos_falham else {"ok"})
    sessao.expire_all()
    assert (
        sessao.exec(select(Place).where(Place.place_id == "ok")).one().presence_level
        == 2
    )


def test_conflito_e_falha_geral_libera_reserva(
    cliente: TestClient, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Retorna conflito/falha reais e permite uma execucao posterior segura."""
    assert manager.reservar_monitor()
    resposta = executar(cliente)
    assert resposta.status_code == 409
    assert resposta.json()["resultado"]["estado"] == "ignorado_conflito"
    assert manager.monitor_ativo
    manager.liberar_monitor(set())

    def falhar(*args: object, **kwargs: object) -> list[Place]:
        raise RuntimeError("SEGREDO falha geral")

    with monkeypatch.context() as patch:
        patch.setattr(scheduler, "listar_places_para_rechecar", falhar)
        assert executar(cliente).status_code == 503
    assert not manager.ocupado()
    assert executar(cliente).status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("origem", ["manual", "agendada"])
async def test_concorrencia_nos_dois_sentidos_e_cancelamento(
    engine_memoria: Engine,
    sessao: Session,
    manager: TaskManager,
    monkeypatch: pytest.MonkeyPatch,
    origem: str,
) -> None:
    """Manual/scheduler usam a mesma reserva de operacoes e liberam ao cancelar."""
    sessao.add(Place(place_id="lento", display_name="Lento", presence_level=2))
    sessao.commit()
    started, release = asyncio.Event(), asyncio.Event()

    async def lento(place: Place) -> Place:
        started.set()
        await release.wait()
        return place

    monkeypatch.setattr(scheduler, "enriquecer_place", lento)
    coroutine = (
        scheduler.executar_rotina_manual("rechecar_sites_caidos", engine_memoria)
        if origem == "manual"
        else scheduler.rotina_rechecar_sites_caidos(engine_memoria)
    )
    task = asyncio.create_task(coroutine)
    await started.wait()
    assert not await manager.iniciar_enriquecimento(engine=engine_memoria)
    assert not await manager.iniciar_varredura(
        categoria="Teste",
        cidade="Campinas",
        lat=-22.9,
        lng=-47,
        raio_km=1,
        passo_m=1000,
        engine=engine_memoria,
    )
    bloqueada = await scheduler.executar_rotina_manual(
        "conformidade_google", engine_memoria
    )
    assert bloqueada and bloqueada.estado == "ignorado_conflito"
    assert await scheduler.rotina_rechecar_sites_caidos(engine_memoria) == 0
    assert scheduler.consultar_automacoes()["rotinas"][1]["execucao"] is not None
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not manager.ocupado()
    assert (
        scheduler.consultar_automacoes()["rotinas"][1]["ultimo_resultado"]["observacao"]
        == "interrompida"
    )
    assert manager.reservar_monitor()
    assert await scheduler.rotina_rechecar_sites_caidos(engine_memoria) == 0
    manager.liberar_monitor(set())
    release.set()
    assert await scheduler.rotina_rechecar_sites_caidos(engine_memoria) == 1


def test_restart_nao_inventa_historico(
    cliente: TestClient, manager: TaskManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Outro processo nao recupera memoria nem presume ausencia historica."""
    assert executar(cliente).status_code == 200
    novo = TaskManager()
    with monkeypatch.context() as patch:
        patch.setattr(scheduler, "gerenciador_tarefas", novo)
        dados = cliente.get("/api/v1/automacoes").json()
        assert dados["processo_id"] != manager.processo_id
        assert dados["historico_persistido"] is False
        assert all(
            r["ultimo_resultado"] is None and r["execucao"] is None
            for r in dados["rotinas"]
        )


def test_agendamento_pausado_e_ausente_sao_estados_reais(
    cliente: TestClient,
) -> None:
    """Consulta pausas reais sem criar controles novos ou restaurar jobs no GET."""
    agendador = scheduler._agendador
    assert agendador is not None and cliente.portal is not None
    cliente.portal.call(agendador.pause_job, "conformidade_google")
    dados = cliente.get("/api/v1/automacoes").json()
    assert dados["rotinas"][0]["pausada"] is True
    assert dados["rotinas"][0]["proxima_execucao"] is None
    cliente.portal.call(agendador.pause)
    assert cliente.get("/api/v1/automacoes").json()["scheduler_estado"] == "pausado"
    cliente.portal.call(agendador.remove_job, "conformidade_google")
    assert executar(cliente).status_code == 503
    assert agendador.get_job("conformidade_google") is None
    dados = cliente.get("/api/v1/automacoes").json()
    assert dados["rotinas"][0]["registrada"] is False
    assert dados["rotinas"][0]["ultimo_resultado"] is None


@pytest.mark.asyncio
async def test_operacao_ativa_bloqueia_rotinas_e_falha_libera(
    engine_memoria: Engine,
    sessao: Session,
    manager: TaskManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Operacao real impede manual/agendada e sua falha libera a coordenacao."""
    sessao.add(Place(place_id="pendente", display_name="Pendente"))
    sessao.commit()
    started, release = asyncio.Event(), asyncio.Event()

    async def falhar(*args: object, **kwargs: object) -> list[Place]:
        started.set()
        await release.wait()
        raise RuntimeError("Falha controlada sem rede")

    monkeypatch.setattr("mapscout.tasks.manager.enriquecer_lote", falhar)
    assert await manager.iniciar_enriquecimento(engine=engine_memoria)
    await started.wait()
    for id in ("conformidade_google", "rechecar_sites_caidos"):
        resultado = await scheduler.executar_rotina_manual(id, engine_memoria)
        assert resultado and resultado.estado == "ignorado_conflito"
    assert await scheduler.rotina_conformidade_google(engine_memoria) == 0
    assert await scheduler.rotina_rechecar_sites_caidos(engine_memoria) == 0
    assert not manager.monitor_ativo
    release.set()
    assert manager._tarefa_async is not None
    await manager._tarefa_async
    assert manager.status == "failed" and not manager.ocupado()
    resultado = await scheduler.executar_rotina_manual(
        "conformidade_google", engine_memoria
    )
    assert resultado and resultado.estado == "concluido"
