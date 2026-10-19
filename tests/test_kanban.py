"""Kanban REST: selecao compartilhada, paginas reconciliadas e leitura pura."""

from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import Blocklist, Place, StatusLead
from mapscout.scoring import calcular_score_lead
from mapscout.web.app import app, obter_sessao


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    """Usa apenas a sessao SQLite isolada dos testes."""
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app, follow_redirects=False) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        yield client
    app.dependency_overrides.clear()


def popular(sessao: Session) -> None:
    """Prepara duas colunas grandes e as demais etapas existentes."""
    for status in StatusLead:
        quantidade = 51 if status in (StatusLead.NOVO, StatusLead.CONTATADO) else 1
        for index in range(quantidade):
            sessao.add(
                Place(
                    place_id=f"{status}-{index:02d}",
                    display_name=f"Empresa {status} {index:02d}",
                    status_lead=status,
                    cidade="Campinas",
                    presence_level=8,
                    score=float(index),
                    coletado_em=datetime(2026, 1, 1) + timedelta(days=index),
                )
            )
    sessao.commit()


def test_totais_distribuicao_e_paginas_independentes(
    cliente: TestClient, sessao: Session
) -> None:
    """Percorre todos os registros, sem confundir tamanho da pagina com total."""
    popular(sessao)
    result = cliente.get("/api/v1/kanban?pagina_contatado=2").json()
    assert [column["status"] for column in result["colunas"]] == list(StatusLead)
    assert result["total"] == 106
    assert result["limite"] == 25
    assert result["inconsistencias"]["total"] == 0
    assert result["colunas"][0]["total"] == 51
    assert len(result["colunas"][0]["items"]) == 25
    assert result["colunas"][0]["pagina"] == 1
    assert result["colunas"][1]["pagina"] == 2
    ids: list[str] = []
    for pagina in (1, 2, 3):
        coluna = cliente.get(f"/api/v1/kanban?pagina_novo={pagina}").json()["colunas"][
            0
        ]
        ids.extend(item["place_id"] for item in coluna["items"])
    assert len(ids) == len(set(ids)) == 51
    assert (
        cliente.get("/api/v1/kanban?limite=100").json()["colunas"][0]["total_paginas"]
        == 1
    )


def test_filtros_e_ordenacao_compartilhados(
    cliente: TestClient, sessao: Session
) -> None:
    """Compara o conjunto filtrado e a ordem com o contrato da lista."""
    popular(sessao)
    filtro = (
        "busca=Empresa&cidade=Campinas&nivel=8&min_score=20"
        "&status_lead=contatado&ordenacao=nome_asc"
    )
    quadro = cliente.get(f"/api/v1/kanban?{filtro}&limite=100").json()
    lista = cliente.get(f"/api/v1/leads?{filtro}&limite=100").json()
    assert quadro["total"] == lista["total"] == 31
    assert quadro["colunas"][1]["items"] == lista["items"]
    assert sum(coluna["total"] for coluna in quadro["colunas"]) == 31
    assert all(
        coluna["total"] == 0
        for coluna in quadro["colunas"]
        if coluna["status"] != "contatado"
    )
    for ordem in ("score_desc", "recentes"):
        query = f"status_lead=novo&ordenacao={ordem}"
        assert (
            cliente.get(f"/api/v1/kanban?{query}").json()["colunas"][0]["items"]
            == cliente.get(f"/api/v1/leads?{query}&limite=25").json()["items"]
        )
    assert cliente.get("/api/v1/kanban?busca=inexistente").json()["total"] == 0


def test_score_presenca_historicos_e_bloqueio(
    cliente: TestClient, sessao: Session
) -> None:
    """Preserva zero, calcula NULL e nao classifica um site ainda nao analisado."""
    nulo = Place(place_id="nulo", display_name="Nulo", score=None)
    sessao.add_all(
        [
            nulo,
            Place(
                place_id="zero",
                display_name="Zero",
                score=0,
                website_uri="https://example.com",
            ),
            *[
                Place(
                    place_id=f"antigo-{i}",
                    display_name=f"Antigo {i}",
                    status_lead="historico",
                )
                for i in range(26)
            ],
            Blocklist(place_id="zero", motivo="Teste"),
        ]
    )
    sessao.commit()
    data = cliente.get("/api/v1/kanban").json()
    assert data["total"] == 28
    assert data["inconsistencias"]["total"] == 26
    assert len(data["inconsistencias"]["items"]) == 25
    assert (
        len(
            cliente.get("/api/v1/kanban?pagina_inconsistentes=2").json()[
                "inconsistencias"
            ]["items"]
        )
        == 1
    )
    items = {item["place_id"]: item for item in data["colunas"][0]["items"]}
    assert items["zero"]["score"] == 0
    assert items["zero"]["presence_level"] is None
    assert items["zero"]["bloqueado"] is True
    assert items["zero"]["rating"] is None
    assert items["nulo"]["score"] == calcular_score_lead(nulo)
    assert items["nulo"]["presence_level"] == 0


def test_mutacao_reconcilia_pagina_esvaziada(
    cliente: TestClient, sessao: Session
) -> None:
    """A ultima pagina volta a pagina valida apos persistir uma mudanca."""
    popular(sessao)
    query = "pagina_novo=3&pagina_contatado=2"
    item = cliente.get(f"/api/v1/kanban?{query}").json()["colunas"][0]["items"][0]
    resposta = cliente.patch(
        f"/api/v1/leads/{item['place_id']}/status",
        json={"status_lead": "contatado"},
        headers={"Origin": "http://testserver"},
    )
    assert resposta.status_code == 200
    data = cliente.get(f"/api/v1/kanban?{query}").json()
    assert data["colunas"][0]["pagina"] == 2
    assert data["colunas"][0]["total"] == 50
    assert data["colunas"][1]["total"] == 52
    assert data["colunas"][1]["pagina"] == 2
    assert data["total"] == 106
    assert all(
        lead["status_lead"] == column["status"]
        for column in data["colunas"]
        for lead in column["items"]
    )


@pytest.mark.parametrize(
    "filtro",
    [
        "limite=0",
        "limite=101",
        "pagina_novo=0",
        "pagina_perdido=x",
        "status_lead=antigo",
        "nivel=10",
        "min_score=nan",
        "ordenacao=x",
        "campo_extra=1",
    ],
)
def test_parametros_invalidos(cliente: TestClient, filtro: str) -> None:
    """Recusa parametros que nao pertencem ao contrato."""
    assert cliente.get(f"/api/v1/kanban?{filtro}").status_code == 422


def test_autenticacao_e_erros_mutacao(cliente: TestClient, sessao: Session) -> None:
    """Mantem autenticacao, origem e validacao do PATCH ja existente."""
    sessao.add(Place(place_id="lead", display_name="Lead"))
    sessao.commit()
    assert (
        cliente.patch(
            "/api/v1/leads/lead/status",
            json={"status_lead": "contatado"},
            headers={"Origin": "https://evil.example"},
        ).status_code
        == 403
    )
    assert (
        cliente.patch(
            "/api/v1/leads/lead/status",
            json={"status_lead": "invalido"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 422
    )
    assert (
        cliente.patch(
            "/api/v1/leads/ausente/status",
            json={"status_lead": "contatado"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 404
    )
    cliente.cookies.clear()
    assert cliente.get("/api/v1/kanban").status_code == 401
    assert (
        cliente.patch(
            "/api/v1/leads/lead/status",
            json={"status_lead": "contatado"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 401
    )


def test_get_sem_escrita(cliente: TestClient, sessao: Session) -> None:
    """Intercepta qualquer escrita SQL durante a consulta do quadro."""
    popular(sessao)
    escritas: list[str] = []

    def observar(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _many: object,
    ) -> None:
        if (
            statement.lstrip()
            .upper()
            .startswith(("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE"))
        ):
            escritas.append(statement)

    engine = sessao.get_bind()
    event.listen(engine, "before_cursor_execute", observar)
    try:
        assert cliente.get("/api/v1/kanban").status_code == 200
        assert (
            cliente.get("/api/v1/kanban?pagina_novo=999").json()["colunas"][0]["pagina"]
            == 3
        )
    finally:
        event.remove(engine, "before_cursor_execute", observar)
    assert escritas == []
