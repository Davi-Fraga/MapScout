"""Lotes locais, atomicidade e recibos exclusivamente em SQLite descartavel."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    Place,
)
from mapscout.db.models import (
    OpportunityEvaluationBatchItem as Item,
)
from mapscout.db.opportunities import avaliar_lead
from mapscout.db.opportunity_batches import (
    admitir,
    consultar_lote,
    falhar_item,
    finalizar,
    processar_item,
    reconciliar_restart,
    resolver_pendencia,
)
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.repo import adicionar_blocklist
from mapscout.db.session import criar_engine, criar_tabelas
from mapscout.opportunities.batch import BatchRequest
from mapscout.opportunities.schemas import RULES_VERSION
from mapscout.tasks.manager import TaskManager
from mapscout.web.app import app, obter_sessao


@pytest.fixture(autouse=True)
def sem_rede(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bloqueia HTTP externo sem interferir no transporte ASGI de testes."""

    def negar(*args: object, **kwargs: object) -> None:
        raise AssertionError("Rede proibida")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", negar)
    monkeypatch.setattr(httpx.AsyncClient, "request", negar)


def preparar(sessao: Session, n: int = 3) -> BatchRequest:
    """Cria intencao artificial com previa efetivamente consultada."""
    ids = [f"lote-{i:03}" for i in range(n)]
    for id in ids:
        if sessao.get(Place, id) is None:
            sessao.add(Place(place_id=id, display_name=id, cidade="Teste", score=0))
    sessao.commit()
    previa = cobertura(sessao, ids)
    sessao.rollback()
    assert previa.hash_previa
    return BatchRequest(
        request_id=uuid4(),
        place_ids=ids,
        confirmar=True,
        hash_previa=previa.hash_previa,
        rules_version=RULES_VERSION,
    )


def test_atomicidade_falha_e_parcial(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Falha depois de flush nao deixa assessment sem recibo confirmado."""
    dados = preparar(sessao)
    id, _ = admitir(sessao, dados, "admin", "p")
    items = list(sessao.exec(select(Item).where(Item.batch_id == id)))
    sessao.rollback()
    import mapscout.db.opportunity_batches as repo
    from mapscout.db.opportunities import _avaliar_na_transacao

    original = _avaliar_na_transacao

    def falhar(*args: object, **kwargs: object) -> None:
        original(*args, **kwargs)  # type: ignore[arg-type]
        raise RuntimeError("falha apos flush")

    with monkeypatch.context() as patch:
        patch.setattr(repo, "_avaliar_na_transacao", falhar)
        with pytest.raises(RuntimeError):
            processar_item(sessao, items[0].id or 0, "admin")
    assert not list(sessao.exec(select(OpportunityAssessment)))
    sessao.rollback()
    falhar_item(sessao, items[0].id or 0)
    for item in items[1:]:
        processar_item(sessao, item.id or 0, "admin")
    finalizar(sessao, id)
    recibo = consultar_lote(sessao, dados.request_id, "admin")
    assert recibo.estado == "parcialmente_concluido"
    assert recibo.contagens == {"falhou": 1, "criada": 2}


def test_uuid_recibo_resposta_perdida_e_barreira(sessao: Session) -> None:
    """Replay retorna a mesma admissao e UUID resolvida barra pedido tardio."""
    dados = preparar(sessao)
    id, novo = admitir(sessao, dados, "admin", "p")
    assert novo
    assert admitir(sessao, dados, "admin", "p") == (id, False)
    with pytest.raises(HTTPException, match="intencao"):
        admitir(
            sessao,
            dados.model_copy(update={"place_ids": dados.place_ids[:1]}),
            "admin",
            "p",
        )
    assert consultar_lote(sessao, dados.request_id, "admin").total == 3
    sessao.rollback()
    resolver_pendencia(sessao, dados.request_id, "admin", "p")
    assert consultar_lote(sessao, dados.request_id, "admin").estado == "em_execucao"
    sessao.rollback()
    tardio = preparar(sessao)
    resolver_pendencia(sessao, tardio.request_id, "admin", "p")
    with pytest.raises(HTTPException):
        admitir(sessao, tardio, "admin", "p")
    with pytest.raises(HTTPException) as erro:
        consultar_lote(sessao, dados.request_id, "outro")
    assert erro.value.status_code == 404


def test_restart_bloqueio_contexto_e_reuso(sessao: Session) -> None:
    """Commits sobrevivem; bloqueio e sinais sao revalidados antes de cada item."""
    dados = preparar(sessao, 4)
    a = avaliar_lead(sessao, dados.place_ids[0], "original")
    sessao.rollback()
    dados = preparar(sessao, 4)
    id, _ = admitir(sessao, dados, "admin", "p")
    items = list(sessao.exec(select(Item).where(Item.batch_id == id)))
    sessao.rollback()
    adicionar_blocklist(sessao, place_id=items[1].place_id, motivo="teste")
    p = sessao.get(Place, items[2].place_id)
    assert p
    p.website_uri = "https://instagram.com/teste"
    sessao.add(p)
    sessao.commit()
    for item in items[:3]:
        processar_item(sessao, item.id or 0, "admin")
    reconciliar_restart(sessao, "outro-processo")
    r = consultar_lote(sessao, dados.request_id, "admin")
    assert r.estado == "interrompido"
    assert r.contagens == {
        "reutilizada": 1,
        "ignorado_bloqueado": 1,
        "ignorado_contexto_alterado": 1,
        "nao_processado_interrupcao": 1,
    }
    registro = sessao.get(OpportunityAssessment, a.id)
    assert registro and registro.autor == "original"


def test_cobertura_particoes_sem_detectores(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Atualidade inclui snapshots vazios e nao depende de gerar oportunidades."""
    dados = preparar(sessao, 5)
    avaliar_lead(sessao, dados.place_ids[0], "admin")
    p = sessao.get(Place, dados.place_ids[1])
    assert p
    p.website_uri = "https://empresa.example"
    p.website_status_code = 200
    from mapscout.db.models import agora_utc

    p.enriquecido_em = agora_utc()
    sessao.add(p)
    sessao.commit()
    avaliar_lead(sessao, p.place_id, "admin")
    avaliar_lead(sessao, dados.place_ids[2], "admin")
    p = sessao.get(Place, dados.place_ids[2])
    assert p
    p.website_uri = "https://empresa.example"
    sessao.add(p)
    sessao.commit()
    avaliar_lead(sessao, dados.place_ids[3], "admin")
    a = sessao.exec(
        select(OpportunityAssessment).where(
            OpportunityAssessment.place_id == dados.place_ids[3]
        )
    ).one()
    a.snapshot_json = "{}"
    sessao.add(a)
    sessao.commit()
    import mapscout.db.opportunities as repo

    monkeypatch.setattr(
        repo, "avaliar_conjunto", lambda *_: pytest.fail("GET detector")
    )
    writes = []

    def capturar(conn: object, cursor: object, statement: str, *args: object) -> None:
        if statement.lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)

    event.listen(sessao.get_bind(), "before_cursor_execute", capturar)
    try:
        r = cobertura(sessao, dados.place_ids)
    finally:
        event.remove(sessao.get_bind(), "before_cursor_execute", capturar)
    assert not writes
    assert [
        r.contagens[k] for k in ("atual", "nunca_avaliado", "obsoleta", "incompativel")
    ] == [2, 1, 1, 1]
    assert r.contagens["com_oportunidades"] == 1
    assert r.contagens["sem_tipo_detectado"] == 1


@pytest.mark.parametrize("n", [0, 101])
def test_limite(n: int) -> None:
    """Nao aceita lista vazia ou truncamento acima de100."""
    with pytest.raises(ValueError):
        BatchRequest(
            request_id=uuid4(),
            confirmar=True,
            place_ids=[str(i) for i in range(n)],
            hash_previa="a" * 64,
            rules_version=RULES_VERSION,
        )


def test_concorrencia_uuid_em_arquivo(tmp_path: Path) -> None:
    """Duas conexoes SQLite concorrentes admitem uma unica intencao."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'concorrencia.db'}")
    criar_tabelas(engine)
    with Session(engine) as s:
        dados = preparar(s)

    def executar() -> tuple[int, bool]:
        with Session(engine) as s:
            return admitir(s, dados, "admin", "p")

    with ThreadPoolExecutor(2) as pool:
        resultados = list(pool.map(lambda _: executar(), range(2)))
    assert resultados[0][0] == resultados[1][0]
    assert sum(novo for _, novo in resultados) == 1
    engine.dispose()


@pytest.mark.asyncio
async def test_manager_conflitos_e_liberacao(engine_memoria: Engine) -> None:
    """Lote bloqueia monitor/operacoes e libera reserva ao terminar."""
    with Session(engine_memoria) as s:
        dados = preparar(s)
        id, _ = admitir(s, dados, "admin", "p")
    manager = TaskManager()
    manager.iniciar_avaliacao_local(id, "admin", engine_memoria)
    assert manager.ocupado() and not manager.reservar_monitor()
    assert manager._tarefa_async
    await manager._tarefa_async
    assert not manager.ocupado() and manager.reservar_monitor()
    manager.liberar_monitor(set())
    with Session(engine_memoria) as s:
        assert consultar_lote(s, dados.request_id, "admin").contagens == {"criada": 3}


def test_api_auth_origem_previa_e_replay(sessao: Session) -> None:
    """Middleware real protege previa e POST; filtros nao truncam pagina."""
    dados = preparar(sessao, 30)
    app.dependency_overrides[obter_sessao] = lambda: sessao
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/oportunidades/cobertura").status_code == 401
            client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
            previa = client.get(
                "/api/v1/oportunidades/cobertura?cidade=Teste&pagina=2&limite=25"
            )
            assert previa.status_code == 200, previa.text
            assert (
                client.get(
                    "/api/v1/oportunidades/cobertura?cidade=Teste&pagina=2&limite=25"
                ).json()["total"]
                == 30
            )
            path = "/api/v1/oportunidades/avaliacoes/lotes"
            assert (
                client.post(path, json=dados.model_dump(mode="json")).status_code == 403
            )
            assert (
                client.get(
                    "/api/v1/oportunidades/cobertura?place_ids=x&cidade=Teste"
                ).status_code
                == 422
            )
            id = uuid4()
            response = client.post(
                f"{path}/{id}/resolver-pendencia",
                json={"confirmar": True},
                headers={"Origin": "http://testserver"},
            )
            assert (
                response.status_code == 200
                and response.json()["estado"] == "nao_admitido"
            )
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("n", [1, 25, 100])
def test_benchmark_arquivo(tmp_path: Path, n: int) -> None:
    """Mede admissao, commits sequenciais e crescimento real do arquivo."""
    path = tmp_path / f"benchmark-{n}.db"
    engine = criar_engine(f"sqlite:///{path}")
    criar_tabelas(engine)
    with Session(engine) as s:
        s.add_all(
            [
                Place(
                    place_id=f"lote-{i:03}",
                    display_name=f"Mobile {i}",
                    cidade="Teste",
                    score=0,
                    website_uri=f"https://empresa-{i}.example",
                    website_status_code=200,
                    presence_level=8,
                    has_mobile_viewport=False,
                    enriquecido_em=datetime(2026, 10, 8),
                )
                for i in range(n)
            ]
        )
        s.commit()
        dados = preparar(s, n)
        tamanho = path.stat().st_size
        start = perf_counter()
        id, _ = admitir(s, dados, "admin", "p")
        admissao = perf_counter() - start
        items = list(s.exec(select(Item).where(Item.batch_id == id)))
        s.rollback()
        start = perf_counter()
        for item in items:
            processar_item(s, item.id or 0, "admin")
        finalizar(s, id)
        duracao = perf_counter() - start
        start = perf_counter()
        r = consultar_lote(s, dados.request_id, "admin")
        leitura = perf_counter() - start
        assert r.resolvidos == n and r.estado == "concluido"
        assert s.execute(text("PRAGMA integrity_check")).scalar() == "ok"
        assert len(list(s.exec(select(LeadOpportunity)))) == n
        print(
            f"BENCH n={n} admissao_ms={admissao * 1000:.2f} "
            f"lote_ms={duracao * 1000:.2f} get_ms={leitura * 1000:.2f} "
            f"crescimento_bytes={path.stat().st_size - tamanho}"
        )
    engine.dispose()
