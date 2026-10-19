"""Familia mobile sobre dados artificiais, sem parser novo ou rede externa."""

import hashlib
import json
from datetime import datetime
from typing import Literal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event, text
from sqlmodel import Session, select

from mapscout.ai.opportunities import (
    gerar_abordagem_oportunidade,
    validar_abordagem_oportunidade,
)
from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    Blocklist,
    LeadOpportunity,
    OpportunityAssessment,
    OpportunityCommercialEvent,
    OpportunityEvaluationBatch,
    OpportunityEvaluationBatchItem,
    OpportunityHumanReview,
    Place,
)
from mapscout.db.opportunities import (
    avaliar_lead,
    consultar_avaliacao,
    consultar_texto,
    gerar_texto,
)
from mapscout.db.opportunity_batches import (
    admitir,
    consultar_lote,
    finalizar,
    processar_item,
)
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.opportunity_discovery import consultar_descoberta
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    registrar_acompanhamento,
)
from mapscout.db.opportunity_sql import fingerprint_sql, fingerprint_sql_v3
from mapscout.opportunities.batch import BatchRequest
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.mobile import FATO_MOBILE, TIPO_MOBILE, elegivel_mobile
from mapscout.opportunities.qualification import HumanReviewRequest
from mapscout.opportunities.rules import avaliar_conjunto, fingerprint, fingerprint_v2
from mapscout.opportunities.schemas import (
    RULES_VERSION,
    AssessmentSnapshot,
    Evidence,
    ler_snapshot,
)
from mapscout.web.app import app, obter_sessao

pytestmark = pytest.mark.usefixtures("rede_externa_bloqueada")


def mobile(id: str = "a") -> Place:
    """Cria registro sintetico coerente, sem afirmar a pagina efetivamente analisada."""
    return Place(
        place_id=id,
        display_name=f"Artificial {id}",
        cidade="MobileTeste",
        website_uri=f"https://{id}.example",
        website_status_code=200,
        presence_level=8,
        has_mobile_viewport=False,
        enriquecido_em=datetime(2026, 10, 8, 12),
        score=0,
        national_phone_number="(11) 99999-8888",
        emails="contato@example.test",
    )


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("has_mobile_viewport", True),
        ("has_mobile_viewport", None),
        ("has_mobile_viewport", 0),
        ("has_mobile_viewport", "false"),
        ("enriquecido_em", None),
        ("website_status_code", None),
        *[("website_status_code", n) for n in (201, 204, 301, 403, 404, 500)],
        *[("presence_level", n) for n in (None, 0, 2, 4, 5, 6, 7, 9)],
        *[
            ("website_uri", url)
            for url in (
                None,
                "",
                "javascript:alert(1)",
                "https://user:pass@a.example",
                "https://a.example:bad",
                "https://a.example\\evil",
                "https:// a.example",
                "https://a..example",
                "https://-a.example",
                "https://a.example:8080",
                "https://[::1]/",
                "https://instagram.com/a",
                "https://wa.me/5511999998888",
                "https://linktr.ee/a",
                "https://a.wixsite.com",
                "https://booking.com/a",
                "https://instagram.com.evil.example",
            )
        ],
    ],
)
def test_mobile_exclusoes(campo: str, valor: object) -> None:
    """Falso/null, HTTPs e destinos incoerentes nunca viram oportunidade mobile."""
    p = mobile()
    setattr(p, campo, valor)
    assert not elegivel_mobile(p)
    if campo == "has_mobile_viewport" and valor is not None and type(valor) is not bool:
        with pytest.raises(ValidationError):
            avaliar_conjunto(p)
        return
    assert TIPO_MOBILE not in avaliar_conjunto(p).tipos


def test_fato_limitado_e_parser_nao_alterado() -> None:
    """Um WAF200 ou artefato do parser continua hipotese limitada, nunca diagnostico."""
    p = mobile()
    before = p.model_dump()
    s = avaliar_conjunto(p)
    assert s.schema_version == 3 and s.tipos == [TIPO_MOBILE]
    assert s.familias["manutencao_tecnica_web"] == "avaliado"
    assert p.model_dump() == before
    assert (
        next(e for e in s.evidencias if e.campo == "has_mobile_viewport").valor is False
    )
    assert json.loads(s.model_dump_json())["evidencias"][-1]["valor"] is False
    assert any("challenge/WAF" in x for x in s.limitacoes)
    assert all(e.observado_em is None for e in s.evidencias)
    a = gerar_abordagem_oportunidade(p, TIPO_MOBILE)
    assert FATO_MOBILE in a.justificativa
    assert "nao estao comprovados" in a.mensagem_whatsapp
    assert "challenge/WAF" in a.mensagem_whatsapp
    for proibido in (
        "site nao responsivo",
        "perda de clientes",
        "vulneravel",
        "abandonado",
        "reconstruir",
        "economia garantida",
        "manutencao necessaria",
    ):
        assert proibido not in a.model_dump_json().lower()
    assert validar_abordagem_oportunidade(a, p, TIPO_MOBILE)
    a.mensagem_whatsapp = "Seu site nao e responsivo."
    assert not validar_abordagem_oportunidade(a, p, TIPO_MOBILE)


def test_query_nao_muda_hostname_real() -> None:
    """Referencia a plataforma na query nao e um host especial observado."""
    p = mobile()
    p.website_uri = "https://a.example/?instagram.com/"
    assert elegivel_mobile(p)


@pytest.mark.parametrize("flag", [True, False, None])
@pytest.mark.parametrize(
    "data", [None, "2026-10-08 12:00:00", "2026-10-08T12:00:00.123456"]
)
def test_booleano_python_sql_json(
    sessao: Session, flag: bool | None, data: str | None
) -> None:
    """SQLite 0/1/NULL e JSON mantem exatamente tres fingerprints distintos."""
    p = mobile()
    p.has_mobile_viewport = flag
    p.enriquecido_em = datetime.fromisoformat(data) if data else None
    sqlite_flag = None if flag is None else int(flag)
    assert fingerprint_sql_v3(p.website_uri, 200, 8, data, sqlite_flag) == fingerprint(
        p
    )
    result = sessao.execute(
        text("SELECT op_fingerprint_v3(:u,200,8,:d,:v)"),
        {"u": p.website_uri, "d": data, "v": sqlite_flag},
    ).scalar_one()
    assert result == fingerprint(p)
    assert fingerprint_sql(p.website_uri, 200, 8, data) == fingerprint_v2(p)
    s = avaliar_conjunto(p)
    assert ler_snapshot(RULES_VERSION, s.model_dump_json()).evidencias[-1].valor is flag
    hashes = []
    for v in (False, True, None):
        p.has_mobile_viewport = v
        hashes.append(fingerprint(p))
    assert len(set(hashes)) == 3


@pytest.mark.parametrize("valor", [0, 1, "false", "true", "0"])
def test_snapshot_mobile_rejeita_coercao(valor: object) -> None:
    """Viewport em snapshot nunca e inteiro ou texto disfarçado de booleano."""
    raw = json.loads(avaliar_conjunto(mobile()).model_dump_json())
    raw["evidencias"][-1]["valor"] = valor
    with pytest.raises(ValidationError):
        AssessmentSnapshot.model_validate(raw)


@pytest.mark.parametrize(
    "versao,schema", [("http404-v1", 1), ("opportunities-v2", 2), (RULES_VERSION, 3)]
)
def test_leitores_explicitos(versao: str, schema: Literal[1, 2, 3]) -> None:
    """Tres pares conhecidos permanecem legiveis; combinacoes erradas nao passam."""
    raw = AssessmentSnapshot(
        schema_version=schema, resultado="avaliado", motivo="Artificial", evidencias=[]
    ).model_dump_json()
    assert ler_snapshot(versao, raw).schema_version == schema
    for wrong in (
        "desconhecida",
        *(v for v in ("http404-v1", "opportunities-v2", RULES_VERSION) if v != versao),
    ):
        with pytest.raises(ValueError):
            ler_snapshot(wrong, raw)
    if schema < 3:
        with pytest.raises(ValidationError):
            AssessmentSnapshot(
                schema_version=schema,
                resultado="avaliado",
                motivo="Artificial",
                evidencias=[
                    Evidence(
                        campo="has_mobile_viewport", valor=False, estado="registrado"
                    )
                ],
            )


def test_contexto_mobile_a_b_a_cache_e_humano(sessao: Session) -> None:
    """Mudar apenas viewport invalida contexto/cache e nao herda confirmacao."""
    p = mobile()
    sessao.add(p)
    sessao.commit()
    original = avaliar_lead(sessao, "a", "original")
    oid = original.oportunidades[0].id
    estado, _, _ = gerar_texto(sessao, oid)
    assert estado == "gerada"
    token = consultar_acompanhamento(sessao, oid, "admin").contexto
    registrar_acompanhamento(
        sessao,
        oid,
        "admin",
        HumanReviewRequest(
            confirmar=True,
            request_id=uuid4(),
            contexto=token,
            decisao="confirmada",
            observacao="Verificacao humana artificial, nao validacao de mercado",
        ),
    )
    p.has_mobile_viewport = True
    sessao.add(p)
    sessao.commit()
    assert consultar_avaliacao(sessao, "a").estado == "obsoleta"
    assert consultar_texto(sessao, oid)[0] == "obsoleta"
    second = avaliar_lead(sessao, "a", "outro")
    assert second.id != original.id and not second.oportunidades
    assert consultar_acompanhamento(sessao, oid, "admin").qualificacao is None
    p.has_mobile_viewport = False
    sessao.add(p)
    sessao.commit()
    returned = avaliar_lead(sessao, "a", "outro")
    assert returned.id == original.id and returned.autor == "original"
    history = consultar_acompanhamento(sessao, oid, "admin")
    assert history.qualificacao is None and history.revisoes.total == 1
    assert returned.criado_em == original.criado_em
    sessao.add(Blocklist(place_id="a", motivo="Optout artificial"))
    sessao.commit()
    assert consultar_texto(sessao, oid)[0] == "bloqueada"
    with pytest.raises(HTTPException) as exc:
        gerar_texto(sessao, oid)
    assert exc.value.status_code == 409


def test_historicos_v2_preservados_e_reavaliacao_v3(sessao: Session) -> None:
    """Upgrade nao altera IDs/autores/datas/textos humanos ou recibos v2."""
    p = mobile()
    sessao.add(p)
    sessao.flush()
    snap = AssessmentSnapshot(
        schema_version=2,
        resultado="avaliado",
        motivo="Historico artificial",
        evidencias=[],
    )
    old = OpportunityAssessment(
        place_id="a",
        rules_version="opportunities-v2",
        input_hash=fingerprint_v2(p),
        snapshot_json=snap.model_dump_json(),
        autor="original",
        criado_em=datetime(2026, 1, 1),
    )
    sessao.add(old)
    sessao.flush()
    opp = LeadOpportunity(assessment_id=old.id or 0, tipo="revisao_link_http404")
    sessao.add(opp)
    sessao.flush()
    review = OpportunityHumanReview(
        opportunity_id=opp.id or 0,
        autor="original",
        request_id=str(uuid4()),
        payload_hash="original",
        operacao="registrar",
        decisao="confirmada",
        observacao="Declaracao historica",
        contexto="original",
    )
    outcome = OpportunityCommercialEvent(
        opportunity_id=opp.id or 0,
        autor="original",
        request_id=str(uuid4()),
        payload_hash="original",
        operacao="registrar",
        tipo="negocio_fechado",
        observacao="Declaracao historica",
        contexto="original",
    )
    sessao.add(review)
    sessao.add(outcome)
    sessao.commit()
    for row in (old, review, outcome):
        sessao.refresh(row)
    original = (old.model_dump(), review.model_dump(), outcome.model_dump())
    assert consultar_avaliacao(sessao, "a").estado == "obsoleta"
    assert cobertura(sessao, ["a"]).contagens["obsoleta"] == 1
    new = avaliar_lead(sessao, "a", "admin")
    assert new.id != old.id and new.rules_version == RULES_VERSION
    assert (
        consultar_acompanhamento(sessao, new.oportunidades[0].id, "admin").qualificacao
        is None
    )
    for row in (old, review, outcome):
        sessao.refresh(row)
    assert (old.model_dump(), review.model_dump(), outcome.model_dump()) == original
    before = consultar_acompanhamento(sessao, opp.id or 0, "admin")
    assert not before.atual and before.revisoes.total == before.eventos.total == 1
    request = BatchRequest(
        request_id=uuid4(),
        place_ids=["a"],
        confirmar=True,
        hash_previa="a" * 64,
        rules_version="opportunities-v2",
    )
    payload = request.model_dump(mode="json")
    batch = OpportunityEvaluationBatch(
        request_id=str(request.request_id),
        autor="admin",
        processo_id="old",
        rules_version="opportunities-v2",
        estado="concluido",
        payload_hash=hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest(),
    )
    sessao.add(batch)
    sessao.commit()
    assert admitir(sessao, request, "admin", "new")[0] == batch.id
    assert (
        consultar_lote(sessao, request.request_id, "admin").rules_version
        == "opportunities-v2"
    )


def test_lote_revalida_viewport_e_blocklist(sessao: Session) -> None:
    """Flags alteradas sem timestamp e bloqueio tardio sao revalidados por item."""
    sessao.add_all([mobile("a"), mobile("b"), mobile("c")])
    sessao.commit()
    preview = cobertura(sessao, ["a", "b", "c"])
    request = BatchRequest(
        request_id=uuid4(),
        place_ids=["a", "b", "c"],
        confirmar=True,
        hash_previa=preview.hash_previa or "",
        rules_version=RULES_VERSION,
    )
    bid, _ = admitir(sessao, request, "admin", "p")
    p = sessao.get(Place, "a")
    assert p
    p.has_mobile_viewport = True
    sessao.add(p)
    sessao.add(Blocklist(place_id="b", motivo="Artificial"))
    sessao.commit()
    items = list(
        sessao.exec(
            select(OpportunityEvaluationBatchItem).where(
                OpportunityEvaluationBatchItem.batch_id == bid
            )
        )
    )
    sessao.rollback()
    for i in items:
        processar_item(sessao, i.id or 0, "admin")
    finalizar(sessao, bid)
    receipt = consultar_lote(sessao, request.request_id, "admin")
    assert receipt.contagens == {
        "ignorado_contexto_alterado": 1,
        "ignorado_bloqueado": 1,
        "criada": 1,
    }
    assert consultar_avaliacao(sessao, "c").oportunidades[0].tipo == TIPO_MOBILE


def test_catalogo_mobile_contagens_e_get_readonly(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SQL filtra/pagina mobile e nao atribui tipo desconhecido a outra familia."""
    for n in range(31):
        sessao.add(mobile(str(n)))
        sessao.commit()
        avaliar_lead(sessao, str(n), "admin")
    first = consultar_descoberta(
        sessao,
        DiscoveryFilters(
            familia="manutencao_tecnica_web", servico="revisao_mobile", tipo=TIPO_MOBILE
        ),
    )
    assert first.total == first.leads_distintos == 31 and len(first.items) == 25
    second = consultar_descoberta(
        sessao, DiscoveryFilters(servico="revisao_mobile", pagina=2)
    )
    assert len(second.items) == 6 and len(first.opcoes) == 12
    a = sessao.exec(select(OpportunityAssessment)).first()
    assert a
    sessao.add(LeadOpportunity(assessment_id=a.id or 0, tipo="desconhecido"))
    sessao.commit()
    assert (
        consultar_descoberta(sessao, DiscoveryFilters(familia="destino_digital")).total
        == 0
    )
    # quality-v1 checks compatibility before filtering/counting, not after LIMIT.
    all_ = consultar_descoberta(sessao, DiscoveryFilters(estado="todos", limite=100))
    assert (
        next(
            i for i in all_.items if i.oportunidade.tipo == "desconhecido"
        ).oportunidade.familia
        == "incompativel"
    )
    writes = []

    def capture(conn: object, cursor: object, statement: str, *args: object) -> None:
        if statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
            writes.append(statement)

    import mapscout.opportunities.rules as rules

    monkeypatch.setattr(
        rules, "avaliar_conjunto", lambda *_: pytest.fail("Detector em GET")
    )
    import mapscout.db.opportunities as repo

    monkeypatch.setattr(repo, "avaliar_conjunto", rules.avaliar_conjunto)
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app) as client:
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        event.listen(sessao.get_bind(), "before_cursor_execute", capture)
        try:
            assert (
                client.get("/api/v1/oportunidades?servico=revisao_mobile").status_code
                == 200
            )
            assert (
                client.get("/api/v1/oportunidades/cobertura?cidade=MobileTeste").json()[
                    "contagens"
                ]["atual"]
                == 31
            )
            assert (
                client.get("/api/v1/leads/1/oportunidades").json()["snapshot"][
                    "evidencias"
                ][-1]["valor"]
                is False
            )
        finally:
            event.remove(sessao.get_bind(), "before_cursor_execute", capture)
            app.dependency_overrides.clear()
    assert not writes
