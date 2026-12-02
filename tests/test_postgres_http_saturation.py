"""HTTP responsivo com pool PostgreSQL artificial realmente ocupado."""

import asyncio
import socket
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Thread
from time import monotonic, sleep

import httpx
import pytest
import uvicorn
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import ConnectionPoolEntry

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.tasks.manager import TaskManager
from mapscout.web.app import app
from mapscout.web.operacoes import obter_gerenciador


@pytest.fixture
def saturated_client(
    postgres_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[httpx.Client, TaskManager]]:
    """Usa somente o schema UUID da fixture com autenticação fictícia."""
    manager = TaskManager()
    monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", "desabilitadas")
    monkeypatch.setattr("mapscout.web.app._engine", postgres_engine)
    app.dependency_overrides[obter_gerenciador] = lambda: manager

    async def execute(**kwargs: object) -> None:
        manager.status = "completed"

    monkeypatch.setattr(manager, "_executar_varredura", execute)
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    address = f"http://127.0.0.1:{listener.getsockname()[1]}"
    server = uvicorn.Server(
        uvicorn.Config(app, lifespan="off", access_log=False, log_level="error")
    )
    thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = monotonic() + 10
        while not server.started and thread.is_alive() and monotonic() < deadline:
            sleep(0.01)
        assert server.started
        with httpx.Client(base_url=address, trust_env=False, timeout=10) as client:
            client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
            yield client, manager
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()
        app.dependency_overrides.pop(obter_gerenciador, None)
        assert not thread.is_alive()


@pytest.mark.parametrize("release", [True, False])
def test_http_health_and_recovery_while_pool_is_saturated(
    postgres_engine: Engine,
    saturated_client: tuple[httpx.Client, TaskManager],
    monkeypatch: pytest.MonkeyPatch,
    release: bool,
) -> None:
    client, manager = saturated_client
    pool = postgres_engine.pool
    monkeypatch.setattr(pool, "_timeout", 2.5)
    held = [postgres_engine.connect() for _ in range(5)]
    waiting = Event()
    acquire = pool._do_get

    def observed() -> ConnectionPoolEntry:
        waiting.set()
        return acquire()

    monkeypatch.setattr(pool, "_do_get", observed)
    payload = {"categoria": "ARTIFICIAL", "cidade": "Campinas"}
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            pending = executor.submit(
                client.post,
                "/api/v1/varreduras",
                json=payload,
                headers={"Origin": str(client.base_url).rstrip("/")},
            )
            try:
                assert waiting.wait(5), "POST não chegou à aquisição do pool"
                start = monotonic()
                assert client.get("/health").status_code == 200
                assert monotonic() - start < 2, "SQL bloqueou o event loop"
                if release:
                    held.pop().close()
                response = pending.result(timeout=8)
                assert response.status_code == (202 if release else 503)
                assert not manager.reserva_admissao
            finally:
                for connection in held:
                    connection.close()
                held.clear()
                pending.result(timeout=8)
        # A failed acquisition must not poison the next explicit operation.
        response = client.post(
            "/api/v1/varreduras",
            json=payload,
            headers={"Origin": str(client.base_url).rstrip("/")},
        )
        assert response.status_code == 202
    finally:
        for connection in held:
            connection.close()


async def test_cancelled_admission_keeps_reservation_until_commit(
    postgres_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = TaskManager()
    acquired = Event()
    release_task = asyncio.Event()
    started = asyncio.Event()
    held = [postgres_engine.connect() for _ in range(5)]
    acquire = postgres_engine.pool._do_get

    def observed() -> ConnectionPoolEntry:
        acquired.set()
        return acquire()

    async def execute(**kwargs: object) -> None:
        started.set()
        await release_task.wait()
        manager.status = "completed"

    monkeypatch.setattr(postgres_engine.pool, "_do_get", observed)
    monkeypatch.setattr(manager, "_executar_varredura", execute)
    params = dict(
        categoria="ARTIFICIAL",
        cidade="Campinas",
        lat=0.0,
        lng=0.0,
        raio_km=1.0,
        passo_m=1000.0,
        engine=postgres_engine,
    )
    admission = asyncio.create_task(manager.iniciar_varredura(**params))  # type: ignore[arg-type]
    try:
        assert await asyncio.to_thread(acquired.wait, 5)
        admission.cancel()
        await asyncio.sleep(0)
        admission.cancel()
        await asyncio.sleep(0)
        assert not admission.done()
        assert bool(manager.reserva_admissao) and manager.ocupado()
        assert not await manager.iniciar_varredura(**params)  # type: ignore[arg-type]
        held.pop().close()
        with pytest.raises(asyncio.CancelledError):
            await admission
        await asyncio.wait_for(started.wait(), 5)
        assert manager.job_id is not None and manager.esta_ativa()
        assert not manager.reserva_admissao
        release_task.set()
        assert manager._tarefa_async is not None
        await manager._tarefa_async
    finally:
        release_task.set()
        for connection in held:
            connection.close()
        await asyncio.gather(admission, return_exceptions=True)
    with postgres_engine.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM search_jobs")).scalar_one()
            == 1
        )
