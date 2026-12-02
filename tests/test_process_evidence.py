"""Corte6: relatos somente em SQLite descartavel e transportes bloqueados."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from sqlite3 import Connection
from time import perf_counter
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, select

from mapscout.auth import COOKIE_NAME, gerar_token_sessao
from mapscout.db.models import (
    OpportunityAssessment,
    Place,
)
from mapscout.db.opportunities import (
    avaliar_lead,
    consultar_avaliacao,
    consultar_texto,
    gerar_texto,
)
from mapscout.db.opportunity_coverage import cobertura
from mapscout.db.opportunity_discovery import consultar_descoberta
from mapscout.db.opportunity_history import (
    consultar_acompanhamento,
    registrar_acompanhamento,
)
from mapscout.db.process_evidence import (
    avaliar_relato,
    consultar_avaliacao_humana,
    consultar_relato,
    consultar_relato_recibo,
    consultar_relatos,
    resolver_relato,
    salvar_relato,
)
from mapscout.db.repo import adicionar_blocklist
from mapscout.db.session import criar_engine, preparar_banco
from mapscout.opportunities.discovery import DiscoveryFilters
from mapscout.opportunities.process_evidence import (
    SERVICES,
    HumanProcessSnapshot,
    ProcessContent,
    ProcessEvaluationRequest,
    ProcessRequest,
)
from mapscout.opportunities.qualification import (
    CommercialEventRequest,
    HumanReviewRequest,
)
from mapscout.opportunities.schemas import ler_snapshot

pytestmark = pytest.mark.usefixtures("rede_externa_bloqueada")


def lead(sessao: Session) -> None:
    """Persiste um lead artificial antes dos vinculos FK."""
    sessao.add(
        Place(
            place_id="human",
            display_name="Empresa artificial",
            score=0,
            website_uri="https://example.com",
            website_status_code=404,
            presence_level=2,
            enriquecido_em=datetime(2026, 1, 1),
        )
    )
    sessao.commit()


def content(
    service: str | None = "sistema_personalizado", **values: object
) -> ProcessContent:
    """Cria somente declaracoes sinteticas, nao contatos reais."""
    data: dict[str, object] = {
        "processo": "Registro de pedidos",
        "necessidade_relatada": "Relato artificial de consolidacao dos registros",
        "canal_fonte": "telefone",
        "servico_candidato": service,
    }
    if service == "automacao_processo":
        data.update(tarefa_repetitiva=True, intervencao_manual=True)
    elif service == "integracao_sistemas":
        data.update(
            ferramenta_origem="Ferramenta A",
            ferramenta_destino="Ferramenta B",
            transferencia_ou_retrabalho="Transporte manual relatado",
        )
    elif service == "manutencao_evolucao":
        data.update(
            sistema_existente="Sistema artificial",
            demanda_relatada="Alteracao especifica relatada",
        )
    return ProcessContent.model_validate({**data, **values})


def create(sessao: Session, c: ProcessContent | None = None) -> int:
    """Registra uma raiz sem avaliar automaticamente."""
    row = salvar_relato(
        sessao,
        "human",
        "admin",
        ProcessRequest(
            request_id=uuid4(), confirmar_declaracao=True, conteudo=c or content()
        ),
    )
    assert row.raiz_id is not None
    return row.raiz_id


def evaluate(sessao: Session, root: int) -> int:
    """Avalia a ponta explicitamente e devolve oportunidade criada."""
    r = consultar_relato(sessao, root)
    result = avaliar_relato(
        sessao,
        root,
        "admin",
        ProcessEvaluationRequest(revisao_id=r.id, contexto=r.contexto, confirmar=True),
    )
    return result.oportunidades[0].id


def correct(sessao: Session, root: int, c: ProcessContent | None) -> None:
    """Acrescenta correcao/anulacao sobre a ponta vigente."""
    r = consultar_relato(sessao, root)
    salvar_relato(
        sessao,
        "human",
        "admin",
        ProcessRequest(
            request_id=uuid4(),
            confirmar_declaracao=True,
            operacao="corrigir" if c else "anular",
            alvo_id=r.id,
            contexto=r.contexto,
            motivo="Correcao artificial",
            conteudo=c,
        ),
        root,
    )


@pytest.mark.parametrize("service", list(SERVICES))
def test_four_services(sessao: Session, service: str) -> None:
    """Quatro tipos somente quando escolhidos e fundamentados no relato."""
    lead(sessao)
    root = create(sessao, content(service))
    assert consultar_avaliacao_humana(sessao, root).estado == "nunca_avaliado"
    id = evaluate(sessao, root)
    result = consultar_acompanhamento(sessao, id, "admin")
    assert isinstance(result.snapshot, HumanProcessSnapshot)
    assert result.snapshot.tipos == [SERVICES[service][1]] and result.atual
    assert consultar_avaliacao(sessao, "human").estado == "nunca_avaliado"
    assert cobertura(sessao, ["human"]).contagens["nunca_avaliado"] == 1
    assert sessao.get(Place, "human").status_lead == "novo"  # type: ignore[union-attr]
    assert consultar_texto(sessao, id)[0] == "ausente"
    text_result = gerar_texto(sessao, id)[1]
    assert text_result is not None
    assert "declaracao da empresa" in text_result.justificativa
    assert "viabilidade tecnica" in text_result.justificativa.lower()
    assert consultar_texto(sessao, id)[0] == "cache_valido"


@pytest.mark.parametrize(
    "flag,result,types",
    [(True, "avaliado", 1), (False, "avaliado", 0), (None, "insuficiente", 0)],
)
def test_bool_unknown_false(
    sessao: Session, flag: bool | None, result: str, types: int
) -> None:
    """False nao vira desconhecido ou recorrencia implicita."""
    lead(sessao)
    root = create(sessao, content("automacao_processo", tarefa_repetitiva=flag))
    r = consultar_relato(sessao, root)
    a = avaliar_relato(
        sessao,
        root,
        "admin",
        ProcessEvaluationRequest(revisao_id=r.id, contexto=r.contexto, confirmar=True),
    )
    assert (
        a.snapshot and a.snapshot.resultado == result and len(a.oportunidades) == types
    )


@pytest.mark.parametrize(
    "values",
    [
        {"servico_candidato": None},
        {"processo": None},
        {"necessidade_relatada": None},
        {"contradicao_identificada": "Relatos contraditorios"},
    ],
)
def test_insufficient_contradiction(sessao: Session, values: dict[str, object]) -> None:
    """Relatos incompletos persistem sem inventar necessidades/servicos."""
    lead(sessao)
    root = create(sessao, content("sistema_personalizado", **values))
    r = consultar_relato(sessao, root)
    a = avaliar_relato(
        sessao,
        root,
        "admin",
        ProcessEvaluationRequest(revisao_id=r.id, contexto=r.contexto, confirmar=True),
    )
    assert (
        not a.oportunidades
        and a.snapshot
        and a.snapshot.resultado in {"insuficiente", "inconclusivo"}
    )


def test_isolation_history_and_a_b_a(sessao: Session) -> None:
    """Alterar A nao toca B/tecnico; nova revisao nao herda confirmacao."""
    lead(sessao)
    technical = avaliar_lead(sessao, "human", "admin").oportunidades[0].id
    root_a, root_b = create(sessao), create(sessao)
    a, b = evaluate(sessao, root_a), evaluate(sessao, root_b)
    tokens = {
        id: consultar_acompanhamento(sessao, id, "admin").contexto
        for id in [technical, a, b]
    }
    review = registrar_acompanhamento(
        sessao,
        a,
        "admin",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            decisao="confirmada",
            observacao="Declaracao artificial",
            contexto=tokens[a],
        ),
    )
    correct(sessao, root_a, content(necessidade_relatada="Outro relato artificial"))
    assert not consultar_acompanhamento(sessao, a, "admin").atual
    assert consultar_acompanhamento(sessao, b, "admin").contexto == tokens[b]
    assert (
        consultar_acompanhamento(sessao, technical, "admin").contexto
        == tokens[technical]
    )
    assert consultar_acompanhamento(sessao, technical, "admin").atual
    correct(sessao, root_a, content())
    new_id = evaluate(sessao, root_a)
    assert (
        new_id != a
        and consultar_acompanhamento(sessao, new_id, "admin").qualificacao is None
    )
    original = consultar_acompanhamento(sessao, a, "admin")
    assert original.revisoes.items[0].id == review.id and original.qualificacao is None
    assert len(consultar_relatos(sessao, "human", 1, 25, root_a).items) == 3
    correct(sessao, root_a, None)
    assert not consultar_relato(sessao, root_a).vigente
    assert not consultar_acompanhamento(sessao, new_id, "admin").atual
    with pytest.raises(HTTPException):
        correct(sessao, root_a, content())


def test_events_isolated_in_current_and_historical_catalog(sessao: Session) -> None:
    """Evento em A nao contamina B/tecnica nem reaparece como atual no historico."""
    lead(sessao)
    place = sessao.get(Place, "human")
    assert place is not None
    place.score = 37
    place.status_lead = "em_conversa"
    sessao.add(place)
    sessao.commit()
    sessao.refresh(place)
    original_place = place.model_dump()
    technical = avaliar_lead(sessao, "human", "admin").oportunidades[0].id
    root_a, root_b = create(sessao), create(sessao)
    a, b = evaluate(sessao, root_a), evaluate(sessao, root_b)
    ids = {technical, a, b}
    assert len(ids) == 3
    for id in ids:
        context = consultar_acompanhamento(sessao, id, "admin").contexto
        registrar_acompanhamento(
            sessao,
            id,
            "admin",
            HumanReviewRequest(
                request_id=uuid4(),
                confirmar=True,
                contexto=context,
                decisao="confirmada",
                observacao="Confirmacao artificial, sem necessidade ou compra provada.",
            ),
        )
    baseline = {id: consultar_acompanhamento(sessao, id, "admin") for id in ids}
    assert all(
        item.qualidade.proximo_passo == "considerar_abordagem"
        and item.eventos.total == 0
        for item in baseline.values()
    )
    original_review = baseline[a].qualificacao
    assert original_review is not None

    def check_catalog(current: set[int], closed: set[int]) -> None:
        connection = sessao.connection()
        database = connection.connection.driver_connection
        writes = database.total_changes if isinstance(database, Connection) else None
        statements: list[str] = []

        def capture(_conn: object, _cursor: object, sql: str, *_args: object) -> None:
            statements.append(sql.lstrip().upper())

        event.listen(connection, "before_cursor_execute", capture)
        details = {id: consultar_acompanhamento(sessao, id, "admin") for id in ids}
        for filters, expected in (
            (DiscoveryFilters(estado="atual", limite=1), current),
            (DiscoveryFilters(estado="todos", limite=1), ids),
        ):
            whole = consultar_descoberta(
                sessao, filters.model_copy(update={"limite": 25})
            )
            assert whole.total == len(expected) and whole.leads_distintos == 1
            assert {item.oportunidade.id for item in whole.items} == expected
            paged = []
            for page in range(1, len(expected) + 1):
                result = consultar_descoberta(
                    sessao, filters.model_copy(update={"pagina": page})
                )
                assert result.total == len(expected) and result.leads_distintos == 1
                assert result.paginas == len(expected) and result.pagina == page
                assert len(result.items) == 1
                item = result.items[0]
                id = item.oportunidade.id
                assert item.place_id == "human"
                assert item.estado == ("atual" if id in current else "obsoleta")
                assert item.qualidade == details[id].qualidade
                paged.append(id)
            assert paged == [item.oportunidade.id for item in whole.items]
            assert len(set(paged)) == len(expected)
            filtered = consultar_descoberta(
                sessao,
                filters.model_copy(update={"evento_declarado": "negocio_fechado"}),
            )
            assert filtered.total == len(closed)
            assert filtered.leads_distintos == int(bool(closed))
            assert {item.oportunidade.id for item in filtered.items} == closed
            for item in filtered.items:
                assert item.qualidade == details[item.oportunidade.id].qualidade
        event.remove(connection, "before_cursor_execute", capture)
        assert not any(
            s.startswith(("INSERT", "UPDATE", "DELETE", "CREATE", "ALTER"))
            for s in statements
        )
        if isinstance(database, Connection):
            assert database.total_changes == writes

    check_catalog(ids, set())
    declared = registrar_acompanhamento(
        sessao,
        a,
        "admin",
        CommercialEventRequest(
            request_id=uuid4(),
            confirmar=True,
            contexto=baseline[a].contexto,
            tipo="negocio_fechado",
            observacao="Evento simulado, sem negocio real ou contato realizado.",
        ),
    )
    with_event = consultar_acompanhamento(sessao, a, "admin")
    assert with_event.qualidade.proximo_passo == "qualificar"
    assert [item.id for item in with_event.qualidade.eventos] == [declared.id]
    assert not with_event.qualidade.possui_eventos_historicos
    assert with_event.eventos.total == 1
    for id in (technical, b):
        assert consultar_acompanhamento(sessao, id, "admin") == baseline[id]
    check_catalog(ids, {a})

    correct(sessao, root_a, content(necessidade_relatada="Outro relato artificial"))
    historical = consultar_acompanhamento(sessao, a, "admin")
    assert not historical.atual and historical.qualificacao is None
    assert historical.assessment_id == baseline[a].assessment_id
    assert historical.snapshot == baseline[a].snapshot
    assert historical.contexto != baseline[a].contexto
    assert historical.qualidade.estado_contexto == "obsoleto"
    assert historical.qualidade.proximo_passo == "verificar"
    assert historical.qualidade.eventos == []
    assert historical.qualidade.possui_eventos_historicos
    assert {m.codigo for m in historical.qualidade.motivos} >= {
        "contexto_obsoleto",
        "eventos_historicos",
    }
    assert historical.eventos.total == 1
    record = historical.eventos.items[0]
    assert record.historico
    assert record.model_dump(exclude={"historico"}) == declared.model_dump(
        exclude={"historico"}
    )
    assert historical.revisoes.items[0].id == original_review.id
    for id in (technical, b):
        assert consultar_acompanhamento(sessao, id, "admin") == baseline[id]
    check_catalog({technical, b}, set())
    preserved_place = sessao.get(Place, "human", populate_existing=True)
    assert (
        preserved_place is not None and preserved_place.model_dump() == original_place
    )


def test_idempotent_replay_and_barrier(sessao: Session) -> None:
    """Resposta perdida/barreira impede POST tardio sem cancelar relato salvo."""
    lead(sessao)
    req = ProcessRequest(
        request_id=uuid4(), confirmar_declaracao=True, conteudo=content()
    )
    row = salvar_relato(sessao, "human", "admin", req)
    assert salvar_relato(sessao, "human", "admin", req).id == row.id
    assert resolver_relato(sessao, "human", req.request_id, "admin").id == row.id
    assert (
        consultar_relato_recibo(sessao, "human", req.request_id, "admin").id == row.id
    )
    with pytest.raises(HTTPException):
        salvar_relato(
            sessao,
            "human",
            "admin",
            req.model_copy(update={"conteudo": content(processo="Outra atividade")}),
        )
    late = req.model_copy(update={"request_id": uuid4()})
    with pytest.raises(HTTPException) as missing:
        consultar_relato_recibo(sessao, "human", late.request_id, "admin")
    assert missing.value.status_code == 404
    barrier = resolver_relato(sessao, "human", late.request_id, "admin")
    assert barrier.operacao == "nao_admitido" and barrier.raiz_id is None
    with pytest.raises(HTTPException) as conflict:
        salvar_relato(sessao, "human", "admin", late)
    assert conflict.value.status_code == 409
    assert consultar_relatos(sessao, "human", 1, 25).total == 1
    assert row.raiz_id is not None
    id = evaluate(sessao, row.raiz_id)
    assert evaluate(sessao, row.raiz_id) == id


def test_blocklist_and_unknown_version(sessao: Session) -> None:
    """Blocklist mantem auditoria mas impede nova avaliacao e abordagem."""
    lead(sessao)
    root = create(sessao)
    id = evaluate(sessao, root)
    adicionar_blocklist(sessao, motivo="Artificial", place_id="human")
    sessao.commit()
    assert consultar_texto(sessao, id)[0] == "bloqueada"
    with pytest.raises(HTTPException):
        gerar_texto(sessao, id)
    another = create(sessao)
    r = consultar_relato(sessao, another)
    with pytest.raises(HTTPException):
        avaliar_relato(
            sessao,
            another,
            "admin",
            ProcessEvaluationRequest(
                revisao_id=r.id, contexto=r.contexto, confirmar=True
            ),
        )
    a = sessao.exec(
        select(OpportunityAssessment).where(
            OpportunityAssessment.evidence_revision_id == root
        )
    ).first()
    assert a is not None
    a.rules_version = "human-process-unknown"
    sessao.add(a)
    sessao.commit()
    assert consultar_avaliacao_humana(sessao, root).estado == "incompativel"
    with pytest.raises(ValueError):
        ler_snapshot("opportunities-v3", a.snapshot_json)


def test_get_human_approach_never_generates(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET ausente/cache nao chama gerador/detector e rejeita cache desancorado."""
    import mapscout.ai.process_approach as ai
    from mapscout.db.models import LeadOpportunity

    lead(sessao)
    id = evaluate(sessao, create(sessao))

    def deny(*_args: object) -> None:
        pytest.fail("GET gerou/avaliou relato")

    with monkeypatch.context() as absent_guard:
        absent_guard.setattr(ai, "texto_humano", deny)
        absent_guard.setattr(ai, "avaliar_processo", deny)
        assert consultar_texto(sessao, id)[0] == "ausente"
    cached = gerar_texto(sessao, id)[1]
    monkeypatch.setattr(ai, "texto_humano", deny)
    monkeypatch.setattr(ai, "avaliar_processo", deny)
    assert consultar_texto(sessao, id)[1] == cached
    row = sessao.get(LeadOpportunity, id)
    assert row is not None and cached is not None
    row.abordagem_json = cached.model_copy(
        update={"mensagem_whatsapp": "Economia garantida e orcamento confirmado"}
    ).model_dump_json()
    sessao.add(row)
    sessao.commit()
    assert consultar_texto(sessao, id)[0] == "cache_invalido"


@pytest.mark.parametrize(
    "extra",
    [
        {"autor": "intruso"},
        {"confirmar_declaracao": 1},
        {"conteudo": {}},
        {
            "conteudo": {
                "processo": "abc",
                "canal_fonte": "telefone",
                "tarefa_repetitiva": False,
            }
        },
    ],
)
def test_strict_inputs(extra: dict[str, object]) -> None:
    """Autoria/booleanos/campos nao sao aceitos por coercao."""
    with pytest.raises(ValidationError):
        ProcessRequest.model_validate(
            {
                "request_id": str(uuid4()),
                "confirmar_declaracao": True,
                "conteudo": content().model_dump(mode="json"),
                **extra,
            }
        )


def test_catalog_pagination_sql_and_context(sessao: Session) -> None:
    """COUNT e paginas SQL incluem 31 relatos sem confundir empresas distintas."""
    lead(sessao)
    for _ in range(31):
        evaluate(sessao, create(sessao))
    technical = avaliar_lead(sessao, "human", "admin")
    assert technical.estado == "atual"
    first = consultar_descoberta(
        sessao, DiscoveryFilters(origem_evidencia="relato_humano")
    )
    second = consultar_descoberta(
        sessao, DiscoveryFilters(origem_evidencia="relato_humano", pagina=2)
    )
    assert first.total == 31 and first.leads_distintos == 1 and len(second.items) == 6
    assert all(
        item.estado == "atual" and item.origem == "relato_humano"
        for item in first.items
    )
    id = first.items[0].oportunidade.id
    tracking = consultar_acompanhamento(sessao, id, "admin")
    registrar_acompanhamento(
        sessao,
        id,
        "admin",
        HumanReviewRequest(
            request_id=uuid4(),
            confirmar=True,
            decisao="confirmada",
            observacao="Relato verificado manualmente",
            contexto=tracking.contexto,
        ),
    )
    projected = consultar_descoberta(
        sessao, DiscoveryFilters(qualificacao="confirmada")
    )
    assert projected.total == 1 and projected.items[0].oportunidade.id == id


def test_get_privacy_auth_origin(
    sessao: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REST real nao ecoa entrada invalida e GET nao avalia/escreve."""
    import mapscout.db.process_evidence as repo
    from mapscout.web.app import app, obter_sessao

    lead(sessao)
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app) as client:
        assert client.get("/api/v1/leads/human/relatos").status_code == 401
        client.cookies.set(COOKIE_NAME, gerar_token_sessao("admin"))
        req = ProcessRequest(
            request_id=uuid4(),
            confirmar_declaracao=True,
            conteudo=content(processo="<img onerror=alert(1)>"),
        )
        path = "/api/v1/leads/human/relatos"
        assert client.post(path, json=req.model_dump(mode="json")).status_code == 403
        response = client.post(
            path,
            headers={"Origin": "http://testserver"},
            json=req.model_dump(mode="json"),
        )
        assert response.status_code == 201
        assert response.json()["autor"] == "admin"
        secret = "NAO-ECOAR-ARTIFICIAL"
        invalid = client.post(
            path, headers={"Origin": "http://testserver"}, json={"conteudo": secret}
        )
        assert invalid.status_code == 422 and secret not in invalid.text
        monkeypatch.setattr(
            repo, "avaliar_processo", lambda *_a: pytest.fail("Detector em GET")
        )
        statements: list[str] = []
        engine = sessao.get_bind()

        def observe(
            _c: object,
            _cu: object,
            statement: str,
            _p: object,
            _ctx: object,
            _m: object,
        ) -> None:
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", observe)
        root = response.json()["raiz_id"]
        for route in [
            path,
            f"/api/v1/relatos/{root}",
            f"/api/v1/relatos/{root}/historico",
            f"/api/v1/relatos/{root}/avaliacao",
        ]:
            assert client.get(route).status_code == 200
        event.remove(engine, "before_cursor_execute", observe)
        assert not any(
            s.upper().startswith(("INSERT", "UPDATE", "DELETE", "BEGIN IMMEDIATE"))
            for s in statements
        )
    app.dependency_overrides.clear()


@pytest.mark.parametrize("annul", [False, True])
def test_concurrent_correction_and_restart(tmp_path: Path, annul: bool) -> None:
    """Duas conexoes disputam a ponta e a reserva libera apos conflito."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'human.db'}")
    preparar_banco(engine)
    with Session(engine) as s:
        lead(s)
        raiz = create(s)
        row = consultar_relato(s, raiz)

    def run(_n: int) -> int:
        with Session(engine) as s:
            try:
                salvar_relato(
                    s,
                    "human",
                    "admin",
                    ProcessRequest(
                        request_id=uuid4(),
                        confirmar_declaracao=True,
                        operacao="anular" if annul and _n == 2 else "corrigir",
                        alvo_id=row.id,
                        contexto=row.contexto,
                        motivo="Correcao concorrente",
                        conteudo=None if annul and _n == 2 else content(),
                    ),
                    raiz,
                )
                return 201
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run, [1, 2])) == [201, 409]
    engine.dispose()
    engine = criar_engine(f"sqlite:///{tmp_path / 'human.db'}")
    with Session(engine) as s:
        assert consultar_relatos(s, "human", 1, 25, raiz).total == 2
        assert s.execute(text("PRAGMA foreign_keys")).scalar() == 1
        with pytest.raises(IntegrityError):
            s.add(
                OpportunityAssessment(
                    place_id="human",
                    evidence_revision_id=9999,
                    rules_version="human-process-v1",
                    input_hash="invalid",
                    snapshot_json="{}",
                    autor="admin",
                )
            )
            s.commit()
        s.rollback()
    engine.dispose()


def test_old_schema_backup_migration(tmp_path: Path) -> None:
    """Backup anterior e FK nova sao ensaiados somente em arquivos artificiais."""
    from scripts.sqlite_backup import copiar_banco, restaurar_banco

    path, backup, restored = (
        tmp_path / "old.db",
        tmp_path / "backup.db",
        tmp_path / "restore.db",
    )
    engine = criar_engine(f"sqlite:///{path}")
    with engine.begin() as c:
        c.execute(
            text(
                "CREATE TABLE opportunity_assessments (id INTEGER PRIMARY KEY, "
                "place_id VARCHAR NOT NULL REFERENCES places(place_id), "
                "rules_version VARCHAR NOT NULL, input_hash VARCHAR NOT NULL, "
                "snapshot_json VARCHAR NOT NULL, autor VARCHAR NOT NULL, "
                "criado_em DATETIME NOT NULL)"
            )
        )
    Place.__table__.create(engine)  # type: ignore[attr-defined]
    with Session(engine) as s:
        lead(s)
        s.execute(
            text(
                "INSERT INTO opportunity_assessments VALUES(42,'human',"
                "'http404-v1','original','{}','original','2026-01-01')"
            )
        )
        s.commit()
    engine.dispose()
    copiar_banco(path, backup)
    engine = criar_engine(f"sqlite:///{path}")
    added = preparar_banco(engine)
    assert "opportunity_assessments.evidence_revision_id" in added
    with Session(engine) as s:
        assert s.execute(
            text(
                "SELECT id,autor,snapshot_json,evidence_revision_id "
                "FROM opportunity_assessments"
            )
        ).first() == (42, "original", "{}", None)
        fk = s.execute(text("PRAGMA foreign_key_list(opportunity_assessments)")).all()
        assert any(
            r[2] == "process_evidence_revisions" and r[3] == "evidence_revision_id"
            for r in fk
        )
        assert any(
            "ix_opportunity_assessments_evidence_revision_id" in str(r)
            for r in s.execute(
                text(
                    "EXPLAIN QUERY PLAN SELECT id FROM "
                    "opportunity_assessments WHERE evidence_revision_id=1"
                )
            )
        )
        assert s.execute(text("PRAGMA integrity_check")).scalar() == "ok"
        assert not s.execute(text("PRAGMA foreign_key_check")).all()
    engine.dispose()
    restaurar_banco(backup, restored, aplicacao_parada=True, confirmacao=str(restored))
    restored_engine = criar_engine(f"sqlite:///{restored}")
    with Session(restored_engine) as s:
        assert (
            s.execute(
                text("SELECT autor FROM opportunity_assessments WHERE id=42")
            ).scalar()
            == "original"
        )
        assert "evidence_revision_id" not in [
            r[1] for r in s.execute(text("PRAGMA table_info(opportunity_assessments)"))
        ]
    restored_engine.dispose()


def test_admission_barrier_race_and_restart(tmp_path: Path) -> None:
    """POST tardio e barreira concorrente terminam com um unico recibo duravel."""
    path = f"sqlite:///{tmp_path / 'race.db'}"
    engine = criar_engine(path)
    preparar_banco(engine)
    with Session(engine) as s:
        lead(s)
    req = ProcessRequest(
        request_id=uuid4(), confirmar_declaracao=True, conteudo=content()
    )

    def race(resolve: bool) -> int:
        with Session(engine) as s:
            try:
                row = (
                    resolver_relato(s, "human", req.request_id, "admin")
                    if resolve
                    else salvar_relato(s, "human", "admin", req)
                )
                return row.id
            except HTTPException as exc:
                assert exc.status_code == 409
                return -1

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(race, [True, False]))
    engine.dispose()

    engine = criar_engine(path)
    with Session(engine) as s:
        receipt = consultar_relato_recibo(s, "human", req.request_id, "admin")
        assert receipt.id in results
        assert consultar_relatos(s, "human", 1, 25).total == (
            0 if receipt.operacao == "nao_admitido" else 1
        )
        with pytest.raises(HTTPException) as wrong_user:
            consultar_relato_recibo(s, "human", req.request_id, "outro")
        assert wrong_user.value.status_code == 404
        if receipt.raiz_id:
            id = evaluate(s, receipt.raiz_id)
            engine.dispose()
            assert evaluate(s, receipt.raiz_id) == id
    engine.dispose()


def test_paginated_revision_heads(sessao: Session) -> None:
    """A ponta nao depende dos25 historicos carregados e anulacao e terminal."""
    lead(sessao)
    raiz = create(sessao)
    for i in range(30):
        correct(sessao, raiz, content(processo=f"Processo revisado {i}"))
    first = consultar_relatos(sessao, "human", 1, 25, raiz)
    second = consultar_relatos(sessao, "human", 2, 25, raiz)
    assert first.total == 31 and len(first.items) == 25 and len(second.items) == 6
    assert sum(r.vigente for r in first.items + second.items) == 1
    assert first.items[0].id == consultar_relato(sessao, raiz).id
    correct(sessao, raiz, None)
    assert not any(
        r.vigente for r in consultar_relatos(sessao, "human", 1, 25, raiz).items
    )


@pytest.mark.parametrize("value", [True, False, None])
def test_pure_sql_human_hashes(sessao: Session, value: bool | None) -> None:
    """SQL/Python concordam em JSON, Unicode, false/null, []/null e revisao."""
    from mapscout.db.opportunity_sql import human_snapshot_sql, process_input_sql
    from mapscout.opportunities.process_rules import (
        avaliar_processo,
        process_fingerprint,
    )

    c = content(
        "automacao_processo",
        tarefa_repetitiva=value,
        ferramentas=[] if value is False else None,
        processo="Conferência de informação declarada",
    )
    snapshot = avaliar_processo(3, 4, c, "admin", datetime(2026, 1, 1))
    assert process_fingerprint(3, 4, c) == process_input_sql(
        3, 4, c.model_dump_json(), "corrigir"
    )
    assert (
        human_snapshot_sql(snapshot.model_dump_json(), c.model_dump_json(), 3, 4) == 1
    )
    assert (
        human_snapshot_sql(snapshot.model_dump_json(), c.model_dump_json(), 3, 5) == 0
    )
    lead(sessao)
    root = create(sessao, c)
    row = consultar_relato(sessao, root)
    assert row.conteudo and row.conteudo.tarefa_repetitiva is value


@pytest.mark.parametrize(
    "fields",
    [
        {"schema_version": True},
        {"schema_version": 99},
        {"tarefa_repetitiva": 0},
        {"ferramentas": ["abc\x00def"]},
        {"processo": "abc\x00def"},
        {
            "processo": "界" * 600,
            "necessidade_relatada": "界" * 1000,
            "proxima_verificacao": "界" * 600,
            "contradicao_identificada": "界" * 600,
        },
    ],
)
def test_private_content_validation(fields: dict[str, object]) -> None:
    """Versoes/coercoes/controles e limite UTF8 nao entram em relatos."""
    with pytest.raises(ValidationError):
        content("automacao_processo", **fields)


@pytest.mark.parametrize("count", [25, 100])
def test_benchmark_human_file(tmp_path: Path, count: int) -> None:
    """Mede operacoes humanas reais no SQLite em arquivo, sem afirmar SLA."""
    engine = criar_engine(f"sqlite:///{tmp_path / 'benchmark.db'}")
    SQLModel.metadata.create_all(engine)
    start = perf_counter()
    with Session(engine) as s:
        lead(s)
        for _ in range(count):
            evaluate(s, create(s, content("integracao_sistemas")))
        write_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        catalog = consultar_descoberta(
            s, DiscoveryFilters(origem_evidencia="relato_humano", pagina=2)
        )
        read_ms = (perf_counter() - start) * 1000
        assert catalog.total == count
        print(
            f"human file {count}: write+evaluate={write_ms:.2f}ms "
            f"catalog={read_ms:.2f}ms"
        )
    engine.dispose()
