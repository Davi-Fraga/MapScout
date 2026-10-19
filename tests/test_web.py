from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from selectolax.parser import HTMLParser
from sqlmodel import Session

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import Place
from mapscout.db.repo import upsert_place
from mapscout.web.app import app, obter_sessao

client = TestClient(app)


@pytest.fixture(autouse=True)
def configurar_sessao_teste(sessao: Session) -> Iterator[None]:
    """Sobrescreve a dependência de sessão do FastAPI para usar a fixture em memória."""
    app.dependency_overrides[obter_sessao] = lambda: sessao
    client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
    client.headers["Origin"] = "http://testserver"
    yield
    client.cookies.clear()
    app.dependency_overrides.clear()


def test_index_page(sessao: Session) -> None:
    p = Place(
        place_id="web1",
        display_name="Consultório Dr. Marcelo",
        cidade="Campinas",
        presence_level=0,
        score=95.0,
    )
    upsert_place(sessao, p)
    sessao.commit()

    response = client.get("/")
    assert response.status_code == 200
    assert "MapScout" in response.text
    assert "Radar de Oportunidades" in response.text


def test_filtrar_leads_endpoint(sessao: Session) -> None:
    p = Place(
        place_id="web2",
        display_name="Auto Mecânica Silva",
        cidade="Campinas",
        presence_level=2,
        score=90.0,
    )
    upsert_place(sessao, p)
    sessao.commit()

    response = client.get("/partials/leads?busca=Mecânica")
    assert response.status_code == 200
    assert "Auto Mecânica Silva" in response.text


def test_modal_detalhes_lead(sessao: Session) -> None:
    p = Place(
        place_id="web3",
        display_name="Pizzaria Napoli",
        cidade="Campinas",
        presence_level=0,
        presence_evidence="Não possui site cadastrado.",
        score=95.0,
    )
    upsert_place(sessao, p)
    sessao.commit()

    response = client.get("/partials/lead/web3")
    assert response.status_code == 200
    assert "Pizzaria Napoli" in response.text
    assert "Rascunho de Abordagem" in response.text


def test_atualizar_status_lead(sessao: Session) -> None:
    p = Place(
        place_id="web4",
        display_name="Clínica Odonto",
        cidade="Campinas",
        presence_level=0,
        score=95.0,
        status_lead="novo",
    )
    upsert_place(sessao, p)
    sessao.commit()

    response = client.post(
        "/api/lead/web4/status",
        data={"novo_status": "contatado"},
    )
    assert response.status_code == 200
    assert "contatado" in response.text


def test_status_tabela_retorna_linha(sessao: Session) -> None:
    sessao.add(Place(place_id="linha", display_name="Empresa", presence_level=0))
    sessao.commit()
    response = client.post(
        "/api/lead/linha/status",
        data={"novo_status": "contatado"},
        headers={"HX-Request": "true", "HX-Target": "lead-row-linha"},
    )
    assert response.text.strip().startswith('<tr class="lead-row"')
    assert 'id="lead-row-linha"' in response.text
    assert 'value="contatado" selected' in response.text
    assert "kanban-board" not in response.text


def test_score_nulo_filtro_ordem_paginacao(sessao: Session) -> None:
    sessao.add(Place(place_id="calculado", display_name="Calculado", presence_level=0))
    sessao.add(Place(place_id="persistido", display_name="Persistido", score=60))
    sessao.add(Place(place_id="zero", display_name="Zero", score=0, presence_level=0))
    sessao.commit()
    response = client.get("/partials/leads?min_score=50&limite=1")
    assert "Calculado" in response.text
    assert "de <strong" in response.text
    assert ">2</strong> leads" in response.text
    response = client.get("/partials/leads?min_score=50&limite=1&pagina=2")
    assert "Persistido" in response.text
    assert "Calculado" not in response.text
    assert "Zero" not in response.text


def test_documento_sem_texto_apos_html() -> None:
    response = client.get("/")
    assert response.text.count("</html>") == 1
    assert response.text.rstrip().endswith("</html>")


def test_modal_sem_codigo_solto_e_reabertura(sessao: Session) -> None:
    sessao.add(
        Place(place_id="modal", display_name='Empresa "Teste"', presence_level=0)
    )
    sessao.commit()
    response = client.get("/partials/lead/modal")
    assert response.text.rstrip().endswith("</script>")
    assert "const PITCH_IA" not in response.text
    assert "Empresa &#34;Teste&#34;" not in response.text.split("<script>")[1]


def test_nota_escapa_html(sessao: Session) -> None:
    sessao.add(Place(place_id="nota", display_name="Empresa"))
    sessao.commit()
    response = client.post(
        "/api/leads/nota/notas", data={"texto": '<img src=x onerror="alert(1)">'}
    )
    assert HTMLParser(response.text).css_first("img") is None
    assert "&lt;img" in response.text


def test_filtro_nivel_vazio() -> None:
    response = client.get("/partials/leads?nivel=&cidade=&busca=&min_score=0")
    assert response.status_code == 200


def test_bloqueio_modal_rota_plural(sessao: Session) -> None:
    sessao.add(Place(place_id="bloquear", display_name="Empresa"))
    sessao.commit()
    response = client.post("/api/leads/bloquear/block")
    assert response.status_code == 200


def test_tabela_mantem_alvo_apos_alternar_visualizacao() -> None:
    response = client.get("/partials/leads")
    assert HTMLParser(response.text).css_first("#leads-tabela-container") is not None


def test_status_modal_preserva_modo_e_filtros(sessao: Session) -> None:
    sessao.add(Place(place_id="modal-status", display_name="Alvo", cidade="Campinas"))
    sessao.add(Place(place_id="outra", display_name="Outra", cidade="Santos"))
    sessao.commit()
    response = client.post(
        "/api/leads/modal-status/status",
        data={"status": "contatado", "modo": "tabela", "cidade": "Campinas"},
        headers={"HX-Request": "true", "HX-Target": "view-container"},
    )
    assert "kanban-board" not in response.text
    assert "Alvo" in response.text
    assert "Outra" not in response.text
