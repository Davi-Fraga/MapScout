"""Concorrencia, historico e consentimento do lote em bancos artificiais."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from mapscout.db.models import (
    Blocklist,
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityEvaluationBatch,
    Place,
)
from mapscout.db.models import (
    OpportunityEvaluationBatchItem as Item,
)
from mapscout.db.opportunities import avaliar_lead
from mapscout.db.opportunity_batches import (
    admitir,
    consultar_lote,
    finalizar,
    processar_item,
    resolver_pendencia,
)
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    registrar_acompanhamento,
)
from mapscout.db.repo import esta_bloqueado, indexar_bloqueios
from mapscout.db.session import criar_engine, criar_tabelas
from mapscout.opportunities.batch import BatchRequest
from mapscout.opportunities.qualification import HumanReviewRequest

pytestmark = pytest.mark.usefixtures("rede_externa_bloqueada")


def intencao(s: Session) -> BatchRequest:
    """Congela uma previa efetiva de um unico ID artificial."""
    c = cobertura(s, ["a"])
    s.rollback()
    assert c.hash_previa
    return BatchRequest(
        request_id=uuid4(),
        place_ids=["a"],
        confirmar=True,
        hash_previa=c.hash_previa,
        rules_version=c.rules_version,
    )


@pytest.mark.parametrize("resolucao", [True, False])
def test_admissao_concorrente_com_barreira(tmp_path: Path, resolucao: bool) -> None:
    """A barreira e outra admissao competem pela mesma reserva SQLite."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'race.db'}")
    criar_tabelas(engine)
    with Session(engine) as s:
        s.add(Place(place_id="a", display_name="Teste"))
        s.commit()
        dados = intencao(s)

    def action(which: int) -> int:
        with Session(engine) as s:
            try:
                if which == 1 and resolucao:
                    resolver_pendencia(s, dados.request_id, "admin", "p")
                else:
                    d = (
                        dados
                        if which == 0
                        else dados.model_copy(update={"request_id": uuid4()})
                    )
                    admitir(s, d, "admin", "p")
                return 200
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(action, [0, 1]))
    with Session(engine) as s:
        registro = s.exec(select(OpportunityEvaluationBatch)).one()
        r = consultar_lote(s, UUID(registro.request_id), "admin")
        if r.estado == "nao_admitido":
            assert r.total == 0 and results[0] == 409
        else:
            assert r.total == 1
        assert not list(s.exec(select(OpportunityAssessment)))
    if not resolucao:
        assert sorted(results) == [200, 409]
    engine.dispose()


def test_novo_contexto_sem_heranca_e_a_b_a(sessao: Session) -> None:
    """O lote nao transfere decisao ou autoria; retorno A reutiliza o mesmo ID."""
    sessao.add(Place(place_id="a", display_name="Teste", score=0))
    sessao.commit()
    original = avaliar_lead(sessao, "a", "original")
    oportunidade = original.oportunidades[0].id
    context = consultar_acompanhamento(sessao, oportunidade, "admin").contexto
    registrar_acompanhamento(
        sessao,
        oportunidade,
        "admin",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=context,
            decisao="confirmada",
            observacao="Observacao manual validada",
        ),
    )
    p = sessao.get(Place, "a")
    assert p
    p.website_uri = "https://instagram.com/teste"
    sessao.add(p)
    sessao.commit()
    dados = intencao(sessao)
    id, _ = admitir(sessao, dados, "admin", "p")
    item = sessao.exec(select(Item).where(Item.batch_id == id)).one()
    sessao.rollback()
    processar_item(sessao, item.id or 0, "admin")
    finalizar(sessao, id)
    novo = sessao.exec(
        select(LeadOpportunity).where(
            LeadOpportunity.assessment_id == item.assessment_id
        )
    ).one()
    assert consultar_acompanhamento(sessao, novo.id or 0, "admin").qualificacao is None
    historico = consultar_acompanhamento(sessao, oportunidade, "admin")
    assert historico.qualificacao is None
    assert historico.revisoes.items[0].decisao == "confirmada"
    p = sessao.get(Place, "a")
    assert p
    p.website_uri = None
    sessao.add(p)
    sessao.commit()
    dados = intencao(sessao)
    id, _ = admitir(sessao, dados, "admin", "p")
    item = sessao.exec(select(Item).where(Item.batch_id == id)).one()
    sessao.rollback()
    processar_item(sessao, item.id or 0, "admin")
    finalizar(sessao, id)
    assert item.assessment_id == original.id and item.estado == "reutilizada"
    assert cobertura(sessao, ["a"]).contagens["atual"] == 1
    assert sessao.get(OpportunityAssessment, original.id).autor == "original"  # type: ignore[union-attr]


def test_previa_alterada_exige_confirmacao(sessao: Session) -> None:
    """Alteracoes entre GET e POST nao passam com hash antigo."""
    sessao.add(Place(place_id="a", display_name="Teste"))
    sessao.commit()
    dados = intencao(sessao)
    p = sessao.get(Place, "a")
    assert p
    p.website_uri = "https://wa.me/5511999998888"
    sessao.add(p)
    sessao.commit()
    with pytest.raises(HTTPException) as erro:
        admitir(sessao, dados, "admin", "p")
    assert erro.value.status_code == 409
    assert not list(sessao.exec(select(Item)))


@pytest.mark.parametrize(
    "campo,valor,url,telefone",
    [
        ("place_id", "a", None, None),
        ("dominio", "empresa.com.br", "https://empresa.com.br", None),
        ("telefone_e164", "+5511999998888", None, "(11) 99999-8888"),
        ("dominio", "instagram.com", "https://instagram.com/teste", None),
    ],
)
def test_indice_bloqueios_equivale_politica(
    sessao: Session, campo: str, valor: str, url: str | None, telefone: str | None
) -> None:
    """Otimizacao de consulta nao altera prioridade nem dominios compartilhados."""
    sessao.add(Blocklist.model_validate({campo: valor, "motivo": "teste"}))
    sessao.commit()
    p = Place(
        place_id="a",
        display_name="Teste",
        website_uri=url,
        national_phone_number=telefone,
    )
    normal = esta_bloqueado(sessao, p)
    indexado = esta_bloqueado(sessao, p, indices=indexar_bloqueios(sessao))
    assert (normal.id if normal else None) == (indexado.id if indexado else None)
    if campo == "dominio" and valor == "instagram.com":
        assert normal is None
