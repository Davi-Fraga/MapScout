"""Contratos de admissao, liberacao e schema aditivo em banco artificial."""

import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, select

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import OpportunityAssessment, Place
from mapscout.db.models import OpportunityEvaluationBatchItem as Item
from mapscout.db.opportunities import avaliar_lead
from mapscout.db.opportunity_batches import (
    admitir,
    consultar_lote,
    falhar_item,
    finalizar,
    processar_item,
)
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.session import criar_engine, criar_tabelas
from mapscout.opportunities.batch import BatchRequest
from mapscout.tasks.manager import TaskManager
from mapscout.web.app import app, obter_sessao

pytestmark = pytest.mark.usefixtures("rede_externa_bloqueada")


def dados(s: Session) -> BatchRequest:
    """Retorna selecao autoritativa de um ID artificial existente."""
    if s.get(Place, "a") is None:
        s.add(Place(place_id="a", display_name="Teste"))
        s.commit()
    previa = cobertura(s, ["a"])
    s.rollback()
    assert previa.hash_previa
    return BatchRequest(
        request_id=uuid4(),
        place_ids=["a"],
        confirmar=True,
        hash_previa=previa.hash_previa,
        rules_version=previa.rules_version,
    )


@pytest.mark.parametrize("falha", [False, True])
def test_api_admissao_replay_e_falha_inicio(
    sessao: Session, monkeypatch: pytest.MonkeyPatch, falha: bool
) -> None:
    """UUID admitida reconcilia durante conflito e falha de inicio libera reserva."""
    import mapscout.web.oportunidades as router

    manager = TaskManager()
    monkeypatch.setattr(router, "gerenciador_tarefas", manager)

    def iniciar(*args: object) -> None:
        if falha:
            raise RuntimeError("Falha controlada no agendamento")
        manager.monitor_ativo = True

    monkeypatch.setattr(manager, "iniciar_avaliacao_local", iniciar)
    body = dados(sessao).model_dump(mode="json")
    app.dependency_overrides[obter_sessao] = lambda: sessao
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
            path = "/api/v1/oportunidades/avaliacoes/lotes"
            headers = {"Origin": "http://testserver"}
            r = client.post(path, json=body, headers=headers)
            assert not manager.reserva_admissao
            if falha:
                assert r.status_code == 500
                assert (
                    client.get(f"{path}/{body['request_id']}").json()["estado"]
                    == "interrompido"
                )
                assert not manager.ocupado()
            else:
                assert r.status_code == 202
                assert client.post(path, json=body, headers=headers).status_code == 200
                assert (
                    client.post(
                        path, json={**body, "request_id": str(uuid4())}, headers=headers
                    ).status_code
                    == 409
                )
                assert (
                    client.post(
                        path, json={**body, "hash_previa": "b" * 64}, headers=headers
                    ).status_code
                    == 409
                )
            assert (
                client.post(
                    path, json={**body, "autor": "outro"}, headers=headers
                ).status_code
                == 422
            )
            assert (
                client.post(
                    path, json={**body, "confirmar": 1}, headers=headers
                ).status_code
                == 422
            )
            assert not list(sessao.exec(select(OpportunityAssessment)))
    finally:
        app.dependency_overrides.clear()


def test_inexistente_depois_admissao(sessao: Session) -> None:
    """ID solicitado pode permanecer no recibo mesmo depois de lead removido."""
    req = dados(sessao)
    id, _ = admitir(sessao, req, "admin", "p")
    item = sessao.exec(select(Item).where(Item.batch_id == id)).one()
    p = sessao.get(Place, "a")
    assert p
    sessao.delete(p)
    sessao.commit()
    processar_item(sessao, item.id or 0, "admin")
    finalizar(sessao, id)
    assert consultar_lote(sessao, req.request_id, "admin").contagens == {
        "ignorado_inexistente": 1
    }


def test_incompativel_nao_reparado(sessao: Session) -> None:
    """Colisao com snapshot invalido falha explicitamente sem sobrescrever historico."""
    dados(sessao)
    antigo = avaliar_lead(sessao, "a", "original")
    a = sessao.get(OpportunityAssessment, antigo.id)
    assert a
    a.snapshot_json = "{}"
    sessao.add(a)
    sessao.commit()
    req = dados(sessao)
    id, _ = admitir(sessao, req, "admin", "p")
    item = sessao.exec(select(Item).where(Item.batch_id == id)).one()
    sessao.rollback()
    with pytest.raises(HTTPException):
        processar_item(sessao, item.id or 0, "admin")
    falhar_item(sessao, item.id or 0)
    finalizar(sessao, id)
    assert consultar_lote(sessao, req.request_id, "admin").estado == "falhou"
    assert sessao.get(OpportunityAssessment, antigo.id).snapshot_json == "{}"  # type: ignore[union-attr]


def test_schema_anterior_backup_integridade(tmp_path: Path) -> None:
    """Ensaia tabelas aditivas e backup SQLite somente em copia descartavel."""
    path = tmp_path / "anterior.db"
    engine = criar_engine(f"sqlite:///{path}")
    criar_tabelas(engine)
    with Session(engine) as s:
        dados(s)
        antigo = avaliar_lead(s, "a", "original")
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE opportunity_evaluation_batch_items"))
        conn.execute(text("DROP TABLE opportunity_evaluation_batches"))
    engine.dispose()
    backup = tmp_path / "backup.db"
    with sqlite3.connect(path) as origem, sqlite3.connect(backup) as destino:
        origem.backup(destino)
        assert destino.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    copia = criar_engine(f"sqlite:///{backup}")
    criar_tabelas(copia)
    with Session(copia) as s:
        a = s.get(OpportunityAssessment, antigo.id)
        assert a
        assert a.autor == "original"
        req = dados(s)
        id, _ = admitir(s, req, "admin", "p")
        item = s.exec(select(Item).where(Item.batch_id == id)).one()
        s.rollback()
        processar_item(s, item.id or 0, "admin")
        finalizar(s, id)
        assert consultar_lote(s, req.request_id, "admin").contagens == {
            "reutilizada": 1
        }
        assert s.execute(text("PRAGMA integrity_check")).scalar() == "ok"
    copia.dispose()


def test_restart_processo_lifespan_real(tmp_path: Path) -> None:
    """Startup de outro processo preserva commit e encerra itens remanescentes."""
    import os
    import subprocess
    import sys

    path = tmp_path / "restart.db"
    url = f"sqlite:///{path.as_posix()}"
    engine = criar_engine(url)
    criar_tabelas(engine)
    with Session(engine) as s:
        req = dados(s)
        id, _ = admitir(s, req, "admin", "processo-antigo")
        item = s.exec(select(Item).where(Item.batch_id == id)).one()
        s.rollback()
        processar_item(s, item.id or 0, "admin")
        s.add(Item(batch_id=id, ordem=1, place_id="remanescentes", input_hash="a" * 64))
        s.commit()
    engine.dispose()
    env = {
        "PYTHON_DOTENV_DISABLED": "1",
        "DATABASE_URL": url,
        "MAPSCOUT_SECRET_KEY": "teste-restart",
        "MAPSCOUT_USERS": "admin:artificial",
        "GOOGLE_MAPS_API_KEY": "artificial",
        "PYTHONPATH": str(Path(__file__).parents[1] / "src"),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
    }
    codigo = """
import asyncio, socket
def negar(*args, **kwargs):
    raise AssertionError('Rede externa proibida')
socket.create_connection = negar
from mapscout.web.app import app, lifespan
async def executar():
    async with lifespan(app):
        pass
asyncio.run(executar())
"""
    processo = subprocess.run(
        [sys.executable, "-c", codigo],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        cwd=Path(__file__).parents[1],
    )
    assert processo.returncode == 0, processo.stderr
    engine = criar_engine(url)
    with Session(engine) as s:
        recibo = consultar_lote(s, req.request_id, "admin")
        assert recibo.estado == "interrompido"
        assert recibo.contagens == {"criada": 1, "nao_processado_interrupcao": 1}
        assert s.execute(text("PRAGMA integrity_check")).scalar() == "ok"
    engine.dispose()
