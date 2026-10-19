"""Equivalencia integral com SQL/UDFs pre-correcao congelados."""

from datetime import UTC, datetime, timedelta, timezone
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy.engine import Engine
from sqlmodel import Session
from tests.catalog_benchmark import comparar, instalar, medir
from tests.catalog_performance_support import preparar_catalogo
from tests.reference_quality_catalog import consultar_qualidade as reference_quality
from tests.reference_quality_sql import fingerprint_sql_v3 as reference_fingerprint
from tests.test_opportunity_quality import TYPES, opportunity, review

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    Place,
    ProcessEvidenceRevision,
)
from mapscout.db.opportunity_discovery import consultar_descoberta, consultar_qualidade
from mapscout.db.opportunity_history import registrar_acompanhamento
from mapscout.db.opportunity_sql import fingerprint_sql_v3
from mapscout.db.repo import adicionar_blocklist
from mapscout.opportunities.discovery import DiscoveryFilters, Qualification
from mapscout.opportunities.process_evidence import ProcessContent
from mapscout.opportunities.process_rules import avaliar_processo, process_fingerprint
from mapscout.opportunities.qualification import (
    CommercialEventRequest,
    Decision,
    Event,
    HumanReviewRequest,
)


def comparar_detalhe(s: Session, id: int) -> None:
    """Confere projecao individual e referencia sob as funcoes originais."""
    try:
        instalar(s, True)
        before = reference_quality(s, id)
    finally:
        instalar(s, False)
    assert before == consultar_qualidade(s, id)


@pytest.mark.parametrize("tipo", TYPES)
@pytest.mark.parametrize("decision", [None, "confirmada", "descartada", "insuficiente"])
def test_reference_all_types_and_decisions(
    sessao: Session, tipo: str, decision: Decision | None
) -> None:
    """48 combinacoes com DTO inteiro, filtros e detalhe identicos."""
    o = opportunity(sessao, tipo)
    assert o.id
    if decision:
        review(sessao, o.id, decision)
    q = consultar_qualidade(sessao, o.id)
    for f in [
        DiscoveryFilters(),
        DiscoveryFilters(estado="todos", pagina=100, ordenacao="nome_asc"),
        DiscoveryFilters(proximo_passo=q.proximo_passo),
        DiscoveryFilters(disponibilidade_operacional=q.disponibilidade_operacional),
        DiscoveryFilters(qualificacao=cast(Qualification, q.revisao_humana)),
    ]:
        comparar(sessao, f)
    comparar_detalhe(sessao, o.id)


@pytest.mark.parametrize("viewport", [None, 0, 1, 2])
@pytest.mark.parametrize(
    "date",
    [
        None,
        "invalid",
        datetime(2026, 1, 1).isoformat(),
        datetime(2026, 1, 1, 3, 4, 5, 123456, UTC).isoformat(),
        datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=-3))).isoformat(),
    ],
)
def test_fingerprint_serialization_exact(
    viewport: int | None, date: str | None
) -> None:
    """Serializacao sem Place mantem exatamente bytes de datas/NULL/false/true."""
    for url, http, presence in [
        (None, None, None),
        ("https://example.com", 0, 0),
        ("invalid://host", 404, 8),
    ]:
        args = (url, http, presence, date, viewport)
        assert fingerprint_sql_v3(*args) == reference_fingerprint(*args)


def test_reference_history_context_block_and_filters(sessao: Session) -> None:
    """Correcoes/anulacoes, terminais simultaneos, blocklist e A-B-A preservados."""
    o = opportunity(sessao, "revisao_link_http404")
    assert o.id
    first = review(sessao, o.id, "confirmada")
    q = consultar_qualidade(sessao, o.id)
    last = registrar_acompanhamento(
        sessao,
        o.id,
        "fixture",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=q.contexto,
            operacao="corrigir",
            alvo_id=first,
            motivo="Correcao artificial",
            decisao="descartada",
            observacao="Dados artificiais",
        ),
    )
    registrar_acompanhamento(
        sessao,
        o.id,
        "fixture",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=q.contexto,
            operacao="anular",
            alvo_id=last.id,
            motivo="Anulacao artificial",
        ),
    )
    records = []
    for tipo in ["negocio_fechado", "oportunidade_perdida", "resposta_recebida"]:
        records.append(
            registrar_acompanhamento(
                sessao,
                o.id,
                "fixture",
                CommercialEventRequest(
                    request_id=uuid4(),
                    confirmar=True,
                    contexto=q.contexto,
                    tipo=cast(Event, tipo),
                    canal="telefone",
                    observacao="Declaracao artificial",
                ),
            )
        )
    registrar_acompanhamento(
        sessao,
        o.id,
        "fixture",
        CommercialEventRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=q.contexto,
            operacao="anular",
            alvo_id=records[-1].id,
            motivo="Anulacao artificial",
        ),
    )
    p = sessao.get(Place, "pilot")
    assert p
    for url in [p.website_uri, "https://other.example.com", p.website_uri]:
        p.website_uri = url
        sessao.add(p)
        sessao.commit()
        for event in [None, "negocio_fechado", "resposta_recebida"]:
            comparar(
                sessao,
                DiscoveryFilters(estado="todos", evento_declarado=cast(Event, event)),
            )
        comparar_detalhe(sessao, o.id)
    for block in [
        {"dominio": "example.com"},
        {"telefone": "11999998888"},
        {"place_id": "pilot"},
    ]:
        adicionar_blocklist(sessao, motivo="Artificial", **block)
        sessao.commit()
        comparar(sessao, DiscoveryFilters(disponibilidade_operacional="bloqueada"))
        comparar_detalhe(sessao, o.id)
    a = sessao.get(OpportunityAssessment, o.assessment_id)
    assert a
    for version in ["opportunities-v1", "opportunities-v2", "unknown"]:
        a.rules_version = version
        sessao.add(a)
        sessao.commit()
        comparar(sessao, DiscoveryFilters(estado="todos"))
        comparar(sessao, DiscoveryFilters())
        comparar_detalhe(sessao, o.id)


def test_measured_reduction_and_pagination(sessao: Session) -> None:
    """Confere contadores separados, pagina profunda e todos os campos do DTO."""
    bind = sessao.get_bind()
    assert isinstance(bind, Engine)
    preparar_catalogo(bind, 100, 4, True)
    data = medir(sessao, DiscoveryFilters(pagina=4))
    assert data["equivalent"]
    assert data["before"]["calls"]["op_fingerprint_v3"] == 100
    assert data["after"]["calls"]["op_fingerprint_v3"] == 50
    assert data["before"]["calls"]["op_process_input"] == 200
    assert data["after"]["calls"]["op_process_input"] == 50
    assert data["before"]["calls"]["op_snapshot_quality"] == 100
    assert data["after"]["calls"]["op_snapshot_quality"] == 100
    for filters in [
        DiscoveryFilters(pagina=4),
        DiscoveryFilters(cidade="B"),
        DiscoveryFilters(busca="Artificial 9", ordenacao="nome_asc"),
        DiscoveryFilters(evento_declarado="proposta_apresentada"),
        DiscoveryFilters(evento_declarado="negocio_fechado"),
    ]:
        comparar(sessao, filters)
    page = consultar_descoberta(sessao, DiscoveryFilters(pagina=4))
    for item in page.items:
        assert item.qualidade == consultar_qualidade(sessao, item.oportunidade.id)


def test_multiple_opportunities_one_company_and_invalid_snapshot(
    sessao: Session,
) -> None:
    """DISTINCT, vinculo do tipo e snapshots danificados iguais ao leitor original."""
    o = opportunity(sessao, "revisao_destino_social")
    assert o.id
    # An inconsistent extra type stays inspectable but does not count as current.
    extra = LeadOpportunity(assessment_id=o.assessment_id, tipo="unknown")
    sessao.add(extra)
    sessao.commit()
    result = consultar_descoberta(sessao, DiscoveryFilters(estado="todos", limite=1))
    assert result.total == 2 and result.leads_distintos == 1
    for f in [
        DiscoveryFilters(),
        DiscoveryFilters(estado="todos", limite=1),
        DiscoveryFilters(estado="todos", limite=1, pagina=2),
    ]:
        comparar(sessao, f)
    assert extra.id
    comparar_detalhe(sessao, extra.id)
    a = sessao.get(OpportunityAssessment, o.assessment_id)
    assert a
    for raw in ["{}", "null", "not JSON"]:
        a.snapshot_json = raw
        sessao.add(a)
        sessao.commit()
        comparar(sessao, DiscoveryFilters(estado="todos"))
        comparar_detalhe(sessao, o.id)


def test_human_heads_and_new_assessment_without_inheritance(sessao: Session) -> None:
    """Referencia e atual iguais para revisoes humanas A-B-A e novo assessment."""
    original = opportunity(sessao, "levantamento_sistema_sob_medida")
    assert original.id
    review(sessao, original.id, "confirmada")
    a = sessao.get(OpportunityAssessment, original.assessment_id)
    assert a and a.evidence_revision_id
    root = sessao.get(ProcessEvidenceRevision, a.evidence_revision_id)
    assert root and root.id and root.conteudo_json
    content_a = ProcessContent.model_validate_json(root.conteudo_json)
    head = root
    for content in [content_a.model_copy(update={"processo": "Processo B"}), content_a]:
        r = ProcessEvidenceRevision(
            place_id=root.place_id,
            raiz_id=root.id,
            alvo_id=head.id,
            operacao="corrigir",
            motivo="Correcao artificial",
            request_id=str(uuid4()),
            payload_hash="a" * 64,
            conteudo_json=content.model_dump_json(),
            autor="fixture",
        )
        sessao.add(r)
        sessao.commit()
        assert r.id
        head = r
        comparar(sessao, DiscoveryFilters(estado="todos"))
        comparar_detalhe(sessao, original.id)
        snapshot = avaliar_processo(root.id, r.id, content, "fixture", r.registrado_em)
        current = OpportunityAssessment(
            place_id=root.place_id,
            evidence_revision_id=r.id,
            rules_version=a.rules_version,
            input_hash=process_fingerprint(root.id, r.id, content),
            snapshot_json=snapshot.model_dump_json(),
            autor="fixture",
        )
        sessao.add(current)
        sessao.flush()
        assert current.id
        o = LeadOpportunity(assessment_id=current.id, tipo=original.tipo)
        sessao.add(o)
        sessao.commit()
        assert o.id
        comparar(sessao, DiscoveryFilters(estado="todos"))
        comparar(sessao, DiscoveryFilters())
        comparar_detalhe(sessao, original.id)
        comparar_detalhe(sessao, o.id)
        assert consultar_qualidade(sessao, o.id).revisao_humana == "nao_avaliada"
