"""Piloto artificial e projecoes consultivas, sem rede ou dados pessoais."""

from datetime import datetime
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlmodel import Session

from mapscout.db.models import (
    LeadOpportunity,
    OpportunityAssessment,
    Place,
    ProcessEvidenceRevision,
)
from mapscout.db.opportunity_discovery import consultar_descoberta, consultar_qualidade
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    registrar_acompanhamento,
)
from mapscout.db.repo import adicionar_blocklist, esta_bloqueado
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.process_evidence import (
    HUMAN_RULES_VERSION,
    SERVICES,
    HumanProcessSnapshot,
    ProcessContent,
    Service,
)
from mapscout.opportunities.process_rules import avaliar_processo, process_fingerprint
from mapscout.opportunities.qualification import (
    CommercialEventRequest,
    Decision,
    Event,
    HumanReviewRequest,
)
from mapscout.opportunities.quality import NextStep
from mapscout.opportunities.rules import avaliar_conjunto, fingerprint
from mapscout.opportunities.schemas import RULES_VERSION, AssessmentSnapshot

URLS = {
    "revisao_link_http404": "https://artificial.example.com",
    "revisao_viewport_mobile": "https://artificial.example.com",
    "revisao_destino_sem_url": None,
    "revisao_destino_whatsapp": "https://wa.me/5511999998888",
    "revisao_destino_social": "https://instagram.com/artificial",
    "revisao_destino_agregador": "https://linktr.ee/artificial",
    "revisao_destino_marketplace": "https://doctoralia.com.br/artificial",
    "revisao_destino_subdominio": "https://artificial.netlify.app",
}
TYPES = [*URLS, *(s[1] for s in SERVICES.values())]


def opportunity(s: Session, tipo: str, key: str = "pilot") -> LeadOpportunity:
    """Prepara oportunidade do detector sobre dados exclusivamente artificiais."""
    p = Place(
        place_id=key,
        display_name="Artificial",
        website_uri=URLS.get(tipo),
        enriquecido_em=datetime(2026, 1, 1),
        score=0,
        website_status_code=200 if tipo == "revisao_viewport_mobile" else 404,
        presence_level=8 if tipo == "revisao_viewport_mobile" else 2,
        has_mobile_viewport=False,
        national_phone_number="(11) 99999-8888",
    )
    s.add(p)
    s.flush()
    service = next((k for k, v in SERVICES.items() if v[1] == tipo), None)
    revision_id = None
    snapshot: AssessmentSnapshot | HumanProcessSnapshot
    if service:
        content = ProcessContent(
            processo="Processo artificial",
            necessidade_relatada="Necessidade declarada",
            canal_fonte="telefone",
            servico_candidato=cast(Service, service),
            **(
                {"tarefa_repetitiva": True, "intervencao_manual": True}
                if service == "automacao_processo"
                else {
                    "ferramenta_origem": "Origem",
                    "ferramenta_destino": "Destino",
                    "transferencia_ou_retrabalho": "Transferencia manual",
                }
                if service == "integracao_sistemas"
                else {
                    "sistema_existente": "Sistema artificial",
                    "demanda_relatada": "Demanda declarada",
                }
                if service == "manutencao_evolucao"
                else {}
            ),
        )
        r = ProcessEvidenceRevision(
            place_id=key,
            operacao="registrar",
            request_id=str(uuid4()),
            payload_hash="a" * 64,
            conteudo_json=content.model_dump_json(),
            autor="fixture",
        )
        s.add(r)
        s.flush()
        assert r.id
        revision_id = r.id
        snapshot = avaliar_processo(r.id, r.id, content, "fixture", r.registrado_em)
        version, digest = HUMAN_RULES_VERSION, process_fingerprint(r.id, r.id, content)
    else:
        snapshot = avaliar_conjunto(p)
        version, digest = RULES_VERSION, fingerprint(p)
    assert tipo in snapshot.tipos
    a = OpportunityAssessment(
        place_id=key,
        evidence_revision_id=revision_id,
        rules_version=version,
        input_hash=digest,
        snapshot_json=snapshot.model_dump_json(),
        autor="fixture",
    )
    s.add(a)
    s.flush()
    assert a.id
    o = LeadOpportunity(assessment_id=a.id, tipo=tipo)
    s.add(o)
    s.commit()
    return o


def review(s: Session, id: int, decision: Decision) -> int:
    """Declara revisao explicita no contexto autoritativo."""
    q = consultar_qualidade(s, id)
    record = registrar_acompanhamento(
        s,
        id,
        "fixture",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=q.contexto,
            decisao=decision,
            observacao="Revisao artificial, sem comprovar compra.",
        ),
    )
    return record.id


@pytest.mark.parametrize("tipo", TYPES)
@pytest.mark.parametrize(
    "decision,step",
    [
        (None, "verificar"),
        ("confirmada", "considerar_abordagem"),
        ("descartada", "nao_abordar"),
        ("insuficiente", "qualificar"),
    ],
)
def test_pilot_48(
    sessao: Session, tipo: str, decision: Decision | None, step: NextStep
) -> None:
    """48 casos nomeados:12 tipos por quatro decisoes com equivalencia de leitores."""
    o = opportunity(sessao, tipo)
    assert o.id
    if decision:
        review(sessao, o.id, decision)
    detail = consultar_acompanhamento(sessao, o.id, "fixture").qualidade
    catalog = consultar_descoberta(sessao, DiscoveryFilters(proximo_passo=step)).items
    assert len(catalog) == 1 and catalog[0].qualidade == detail
    assert detail.proximo_passo == step
    assert detail.viabilidade == detail.situacao_externa == "desconhecida"
    assert detail.consentimento == "desconhecido"
    p = sessao.get(Place, "pilot")
    assert p and p.score == 0


@pytest.mark.parametrize("match", ["place_id", "telefone", "dominio"])
def test_block_precedes_and_shared_domain(sessao: Session, match: str) -> None:
    """Bloqueio vence revisao; dominio compartilhado nao bloqueia todos os usuarios."""
    o = opportunity(sessao, "revisao_link_http404")
    assert o.id
    review(sessao, o.id, "confirmada")
    adicionar_blocklist(
        sessao,
        motivo="Artificial",
        **{
            match: {
                "place_id": "pilot",
                "telefone": "11999998888",
                "dominio": "example.com",
            }[match]
        },
    )
    sessao.commit()
    q = consultar_qualidade(sessao, o.id)
    assert q.proximo_passo == "nao_abordar" and q.bloqueio_id
    p = sessao.get(Place, "pilot")
    assert p and esta_bloqueado(sessao, p)
    other = opportunity(sessao, "revisao_destino_social", "other")
    assert other.id
    adicionar_blocklist(sessao, motivo="Artificial", dominio="instagram.com")
    sessao.commit()
    # Different phone prevents the phone block from also matching this fixture.
    p = sessao.get(Place, "other")
    assert p
    p.national_phone_number = None
    sessao.add(p)
    sessao.commit()
    assert consultar_qualidade(sessao, other.id).bloqueio_id is None


def test_events_annulment_context_and_sql_paging(sessao: Session) -> None:
    """Eventos independentes, anulacoes e pagina reconciliada nao alteram CRM."""
    ids = []
    for i in range(31):
        o = opportunity(sessao, "revisao_destino_social", f"page-{i}")
        assert o.id
        ids.append(o.id)
        review(sessao, o.id, "confirmada")
    context = consultar_qualidade(sessao, ids[0]).contexto
    records = []
    for tipo in ["negocio_fechado", "oportunidade_perdida"]:
        records.append(
            registrar_acompanhamento(
                sessao,
                ids[0],
                "fixture",
                CommercialEventRequest(
                    request_id=uuid4(),
                    confirmar=True,
                    contexto=context,
                    tipo=cast(Event, tipo),
                    observacao="Declaracao artificial, nao pagamento.",
                ),
            )
        )
    q = consultar_qualidade(sessao, ids[0])
    assert q.proximo_passo == "qualificar" and len(q.eventos) == 2
    assert "resultados_ambiguos" in {m.codigo for m in q.motivos}
    page = consultar_descoberta(
        sessao, DiscoveryFilters(proximo_passo="considerar_abordagem", pagina=2)
    )
    assert page.total == 30 and len(page.items) == 5
    assert (
        consultar_descoberta(
            sessao, DiscoveryFilters(evento_declarado="negocio_fechado")
        ).total
        == 1
    )
    for record in records:
        registrar_acompanhamento(
            sessao,
            ids[0],
            "fixture",
            CommercialEventRequest(
                request_id=uuid4(),
                confirmar=True,
                contexto=context,
                operacao="anular",
                alvo_id=record.id,
                motivo="Anulacao artificial",
            ),
        )
    assert consultar_qualidade(sessao, ids[0]).proximo_passo == "considerar_abordagem"
    assert (
        consultar_descoberta(
            sessao, DiscoveryFilters(evento_declarado="negocio_fechado")
        ).total
        == 0
    )
    p = sessao.get(Place, "page-0")
    assert p
    p.website_uri = "https://facebook.com/artificial"
    sessao.add(p)
    sessao.commit()
    assert consultar_qualidade(sessao, ids[0]).proximo_passo == "verificar"


def test_get_pure_unknown_version_and_no_resurrection(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET projeta sem detector/escrita; ultima anulacao nao reativa confirmacao."""
    o = opportunity(sessao, "revisao_destino_social")
    assert o.id
    review(sessao, o.id, "confirmada")
    last = review(sessao, o.id, "descartada")
    context = consultar_qualidade(sessao, o.id).contexto
    registrar_acompanhamento(
        sessao,
        o.id,
        "fixture",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=context,
            operacao="anular",
            alvo_id=last,
            motivo="Anulacao artificial",
        ),
    )
    assert consultar_qualidade(sessao, o.id).proximo_passo == "verificar"
    a = sessao.get(OpportunityAssessment, o.assessment_id)
    assert a
    a.rules_version = "unknown"
    sessao.add(a)
    sessao.commit()
    statements = []

    def capture(_c: object, _cursor: object, statement: str, *_args: object) -> None:
        statements.append(statement.lstrip().upper())

    def fail(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Detector proibido em GET")

    monkeypatch.setattr("mapscout.opportunities.rules.avaliar_conjunto", fail)
    assert sessao.bind
    event.listen(sessao.bind, "before_cursor_execute", capture)
    try:
        assert consultar_descoberta(sessao, DiscoveryFilters()).total == 0
        q = (
            consultar_descoberta(sessao, DiscoveryFilters(estado="todos"))
            .items[0]
            .qualidade
        )
        assert q.estado_contexto == "incompativel" and q.proximo_passo == "verificar"
    finally:
        event.remove(sessao.bind, "before_cursor_execute", capture)
    assert not any(s.startswith(("INSERT", "UPDATE", "DELETE")) for s in statements)


def test_quality_api_auth_filters_and_equivalence(sessao: Session) -> None:
    """Contratos autenticos de catalogo/detalhe e rejeicao de filtros invalidos."""
    from fastapi.testclient import TestClient

    from mapscout.auth import COOKIE_NAME, gerar_token_sessao
    from mapscout.web.app import app, obter_sessao

    o = opportunity(sessao, "revisao_destino_social")
    assert o.id
    app.dependency_overrides[obter_sessao] = lambda: sessao
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/oportunidades").status_code == 401
            client.cookies.set(COOKIE_NAME, gerar_token_sessao("fixture"))
            catalog = client.get("/api/v1/oportunidades?proximo_passo=verificar")
            detail = client.get(f"/api/v1/oportunidades/{o.id}/acompanhamento")
            assert catalog.status_code == detail.status_code == 200
            assert catalog.json()["items"][0]["qualidade"] == detail.json()["qualidade"]
            for query in [
                "proximo_passo=enviar",
                "evento_declarado=pagamento",
                "disponibilidade_operacional=consentido",
                "proximo_passo=verificar&proximo_passo=qualificar",
            ]:
                assert client.get(f"/api/v1/oportunidades?{query}").status_code == 422
            assert (
                client.get("/api/v1/oportunidades/99999/acompanhamento").status_code
                == 404
            )
    finally:
        app.dependency_overrides.clear()
