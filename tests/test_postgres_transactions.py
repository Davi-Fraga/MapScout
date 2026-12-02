"""Concorrencia real em PostgreSQL local descartavel, sem transportes pagos."""

import os
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import event, text
from sqlalchemy.engine import Engine, make_url
from sqlmodel import Session, SQLModel, select

from mapscout.db.models import ApiCall, Place, ProcessEvidenceRevision, agora_utc
from mapscout.db.opportunities import _escrita
from mapscout.db.process_evidence import consultar_relato, salvar_relato
from mapscout.db.repo import concluir_api_call, reservar_api_call
from mapscout.db.session import normalizar_database_url
from mapscout.db.transactions import reservar_escrita
from mapscout.opportunities.process_evidence import ProcessContent, ProcessRequest
from mapscout.sources.places_api import ENDPOINT, QuotaAtingidaError, RegistroChamada


@pytest.fixture
def postgres_transactions_engine() -> Iterator[Engine]:
    url = os.environ.get("MAPSCOUT_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("MAPSCOUT_TEST_POSTGRES_URL nao configurada")
    parsed = make_url(normalizar_database_url(url))
    if (
        parsed.get_backend_name() != "postgresql"
        or parsed.host != "127.0.0.1"
        or parsed.port != 15437
        or bool(parsed.query)
        or any(name.upper().startswith("PG") for name in os.environ)
        or not (parsed.database or "").startswith("mapscout_")
    ):
        pytest.fail("Os testes exigem PostgreSQL descartavel em localhost")
    from sqlmodel import create_engine

    schema = f"transactions_{uuid4().hex}"
    admin = create_engine(parsed)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        parsed,
        isolation_level="REPEATABLE READ",
        connect_args={"options": f"-csearch_path={schema} -cstatement_timeout=10000"},
    )
    try:
        SQLModel.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(Place(place_id="artificial", display_name="Antes"))
            session.commit()
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def _race(actions: list[Callable[[], int]]) -> list[int]:
    barrier = Barrier(len(actions))

    def run(action: Callable[[], int]) -> int:
        barrier.wait(timeout=10)
        return action()

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(run, actions))


def _request() -> ProcessRequest:
    return ProcessRequest(
        request_id=uuid4(),
        confirmar_declaracao=True,
        conteudo=ProcessContent(
            processo="Registro artificial de pedidos", canal_fonte="telefone"
        ),
    )


@pytest.mark.parametrize("mode", ["orm_flush", "core_dml"])
def test_reservation_refuses_already_flushed_writes(
    postgres_transactions_engine: Engine, mode: str
) -> None:
    with Session(postgres_transactions_engine) as session:
        if mode == "orm_flush":
            place = session.get(Place, "artificial")
            assert place is not None
            place.display_name = "Escrita enviada"
            session.add(place)
            session.flush()
        else:
            session.execute(
                text(
                    "UPDATE places SET display_name='Escrita enviada' "
                    "WHERE place_id='artificial'"
                )
            )
        assert not (session.new or session.dirty or session.deleted)
        with pytest.raises(RuntimeError, match="escritas"):
            reservar_escrita(session)
        assert (
            session.execute(
                text("SELECT display_name FROM places WHERE place_id='artificial'")
            ).scalar_one()
            == "Escrita enviada"
        )
        session.rollback()


def _save(engine: Engine, request: ProcessRequest, root: int | None = None) -> int:
    with Session(engine) as session:
        try:
            return salvar_relato(session, "artificial", "admin", request, root).id
        except HTTPException as exc:
            assert exc.status_code == 409
            return -409


@pytest.mark.parametrize("different_payload", [False, True])
def test_concurrent_uuid_replay(
    postgres_transactions_engine: Engine, different_payload: bool
) -> None:
    engine = postgres_transactions_engine
    first = _request()
    second = (
        first.model_copy(
            update={
                "conteudo": ProcessContent(
                    processo="Outra intencao", canal_fonte="email"
                )
            }
        )
        if different_payload
        else first
    )
    results = _race([lambda: _save(engine, first), lambda: _save(engine, second)])
    with Session(engine) as session:
        rows = list(session.exec(select(ProcessEvidenceRevision)))
    assert len(rows) == 1
    assert rows[0].id is not None
    assert sorted(results) == (
        [-409, rows[0].id] if different_payload else [rows[0].id, rows[0].id]
    )


def test_concurrent_corrections_have_one_leaf(
    postgres_transactions_engine: Engine,
) -> None:
    engine = postgres_transactions_engine
    root = _save(engine, _request())
    with Session(engine) as session:
        head = consultar_relato(session, root)
    request = ProcessRequest(
        request_id=uuid4(),
        confirmar_declaracao=True,
        operacao="corrigir",
        alvo_id=head.id,
        contexto=head.contexto,
        motivo="Correcao artificial",
        conteudo=_request().conteudo,
    )
    second = request.model_copy(update={"request_id": uuid4()})
    results = _race(
        [lambda: _save(engine, request, root), lambda: _save(engine, second, root)]
    )
    assert results.count(-409) == 1
    with Session(engine) as session:
        rows = list(session.exec(select(ProcessEvidenceRevision)))
        assert len(rows) == 2
        assert consultar_relato(session, root).id == max(results)


def test_quota_contention_and_paid_attempt_audit(
    postgres_transactions_engine: Engine,
) -> None:
    engine = postgres_transactions_engine

    def reserve() -> int:
        try:
            return reservar_api_call(engine, 1, "places.id")
        except QuotaAtingidaError:
            return -1

    results = _race([reserve, reserve])
    assert results.count(-1) == 1
    identifier = max(results)
    with Session(engine) as session:
        reserved = session.exec(select(ApiCall)).one()
        assert reserved.id == identifier and reserved.status_code == 0
    concluir_api_call(
        engine, identifier, RegistroChamada(ENDPOINT, agora_utc(), 0, "places.id", 500)
    )
    with pytest.raises(QuotaAtingidaError):
        reservar_api_call(engine, 1, "places.id")
    with Session(engine) as session:
        assert session.exec(select(ApiCall)).one().status_code == 500


@pytest.mark.parametrize("rollback", [False, True])
def test_waiting_writer_snapshot_and_lock_release(
    postgres_transactions_engine: Engine, rollback: bool
) -> None:
    engine = postgres_transactions_engine
    attempting = Event()
    waiter_pid: list[int] = []

    def before_execute(
        conn: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        if statement.startswith("LOCK TABLE") and not attempting.is_set():
            # Psycopg exposes the PID without issuing a SELECT/snapshot.
            from psycopg import Cursor

            assert isinstance(cursor, Cursor)
            waiter_pid.append(cursor.connection.info.backend_pid)
            attempting.set()

    def waiter() -> str:
        with Session(engine) as session:
            assert session.get(Place, "artificial") is not None
            with _escrita(session):
                place = session.get(Place, "artificial")
                assert place is not None
                return place.display_name

    with ThreadPoolExecutor(max_workers=1) as pool, Session(engine) as holder:
        try:
            with _escrita(holder):
                place = holder.get(Place, "artificial")
                assert place is not None
                place.display_name = "Depois"
                holder.add(place)
                holder.flush()
                event.listen(engine, "before_cursor_execute", before_execute)
                future = pool.submit(waiter)
                assert attempting.wait(timeout=5)
                deadline = monotonic() + 5
                with engine.connect().execution_options(
                    isolation_level="AUTOCOMMIT"
                ) as monitor:
                    while monotonic() < deadline:
                        waiting = monitor.execute(
                            text(
                                "SELECT wait_event_type FROM pg_stat_activity "
                                "WHERE pid=:pid"
                            ),
                            {"pid": waiter_pid[0]},
                        ).scalar_one()
                        if waiting == "Lock":
                            break
                        sleep(0.01)
                    else:
                        pytest.fail("Segundo escritor nao aguardou o lock")
                if rollback:
                    raise ValueError("rollback artificial")
        except ValueError:
            assert rollback
        finally:
            event.remove(engine, "before_cursor_execute", before_execute)
        assert future.result(timeout=10) == ("Antes" if rollback else "Depois")
    with Session(engine) as session, _escrita(session):
        assert session.get(Place, "artificial") is not None
