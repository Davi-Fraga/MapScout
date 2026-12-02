"""Catalogo SQL de snapshots persistidos, com projecao auditavel das cadeias."""

import json
import math
from datetime import datetime

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlmodel import Session

from mapscout.opportunities.destinations import TIPOS, descrever_oportunidade
from mapscout.opportunities.discovery import (
    DiscoveryFilters,
    DiscoveryItem,
    DiscoveryResponse,
)
from mapscout.opportunities.process_evidence import HUMAN_RULES_VERSION, SERVICES
from mapscout.opportunities.quality import OpportunityQuality, QualityReason
from mapscout.opportunities.schemas import (
    RULES_VERSION,
    SCHEMAS,
    OpportunityResponse,
    ler_snapshot,
)

BASE = """
WITH RECURSIVE human_heads AS MATERIALIZED (
 SELECT id,operacao,conteudo_json,COALESCE(raiz_id,id) chain_root,
 ROW_NUMBER() OVER(PARTITION BY COALESCE(raiz_id,id) ORDER BY id DESC) pos
 FROM process_evidence_revisions WHERE operacao<>'nao_admitido'
), selected AS MATERIALIZED (
 SELECT o.id, o.tipo, a.id assessment_id, a.place_id, a.rules_version,
 a.criado_em, p.display_name nome, p.cidade,
 a.input_hash, r.id relato_revisao, COALESCE(r.raiz_id,r.id) relato_raiz,
 r.place_id relato_place,r.conteudo_json,r.operacao relato_operacao,
 a.evidence_revision_id,h.id head_id,h.operacao head_operacao,
 h.conteudo_json head_conteudo,
 p.website_uri,p.website_status_code,p.presence_level,p.enriquecido_em,
 p.has_mobile_viewport,
 CASE WHEN a.evidence_revision_id IS NOT NULL THEN
 (SELECT MAX(a2.id) FROM opportunity_assessments a2
 JOIN process_evidence_revisions r2 ON r2.id=a2.evidence_revision_id
 WHERE a2.place_id=a.place_id AND COALESCE(r2.raiz_id,r2.id)=COALESCE(r.raiz_id,r.id))
 ELSE
 (SELECT MAX(a2.id) FROM opportunity_assessments a2
 WHERE a2.place_id=a.place_id AND a2.evidence_revision_id IS NULL) END ultimo,
 CASE WHEN a.evidence_revision_id IS NULL THEN 'tecnica'
 ELSE 'relato_humano' END origem,
 op_snapshot_quality(a.rules_version,a.snapshot_json,o.tipo) meta,
 CASE WHEN EXISTS(SELECT 1 FROM blocklist) THEN
 (SELECT b.id FROM blocklist b WHERE b.place_id=p.place_id
 OR (b.dominio IS NOT NULL AND b.dominio=op_block_domain(p.website_uri))
 OR (b.telefone_e164 IS NOT NULL
 AND b.telefone_e164=op_block_phone(p.national_phone_number))
 ORDER BY b.id LIMIT 1) ELSE NULL END bloqueio_id
 FROM lead_opportunities o JOIN opportunity_assessments a ON a.id=o.assessment_id
 JOIN places p ON p.place_id=a.place_id
 LEFT JOIN process_evidence_revisions r ON r.id=a.evidence_revision_id
 LEFT JOIN human_heads h ON h.pos=1
 AND h.chain_root=COALESCE(r.raiz_id,r.id)
 WHERE (:tipo IS NULL OR o.tipo=:tipo)
 AND (:origem_evidencia IS NULL OR
 (:origem_evidencia='tecnica' AND a.evidence_revision_id IS NULL)
 OR (:origem_evidencia='relato_humano'
 AND a.evidence_revision_id IS NOT NULL))
 AND (:familia IS NULL OR CASE
 WHEN o.tipo='revisao_link_http404' THEN 'revisao_tecnica'
 WHEN o.tipo='revisao_viewport_mobile' THEN 'manutencao_tecnica_web'
 WHEN o.tipo='levantamento_sistema_sob_medida' THEN 'sistemas_personalizados'
 WHEN o.tipo='levantamento_automacao_tarefa' THEN 'automacao_processos'
 WHEN o.tipo='levantamento_integracao_fluxo' THEN 'integracao_sistemas'
 WHEN o.tipo='levantamento_manutencao_evolucao' THEN 'evolucao_sistema_existente'
 WHEN o.tipo IN ('revisao_destino_sem_url','revisao_destino_whatsapp',
 'revisao_destino_social','revisao_destino_agregador','revisao_destino_marketplace',
 'revisao_destino_subdominio') THEN 'destino_digital' END=:familia)
 AND (:servico IS NULL OR CASE
 WHEN o.tipo='revisao_link_http404' THEN 'revisao_link'
 WHEN o.tipo='revisao_viewport_mobile' THEN 'revisao_mobile'
 WHEN o.tipo='levantamento_sistema_sob_medida' THEN 'sistema_personalizado'
 WHEN o.tipo='levantamento_automacao_tarefa' THEN 'automacao_processo'
 WHEN o.tipo='levantamento_integracao_fluxo' THEN 'integracao_sistemas'
 WHEN o.tipo='levantamento_manutencao_evolucao' THEN 'manutencao_evolucao'
 WHEN o.tipo IN ('revisao_destino_sem_url','revisao_destino_whatsapp',
 'revisao_destino_social','revisao_destino_agregador','revisao_destino_marketplace',
 'revisao_destino_subdominio') THEN 'revisao_destino' END=:servico)
 AND (:cidade IS NULL OR p.cidade=:cidade)
 AND (:busca IS NULL OR lower(p.display_name) LIKE lower(:busca)
 OR lower(p.formatted_address) LIKE lower(:busca))
), inputs AS MATERIALIZED (
 SELECT selected.*,
 CASE WHEN evidence_revision_id IS NULL THEN
 op_fingerprint_v3(website_uri,website_status_code,presence_level,
 enriquecido_em,has_mobile_viewport) ELSE
 op_process_input(relato_raiz,relato_revisao,conteudo_json,relato_operacao)
 END entrada
 FROM selected
), records AS MATERIALIZED (
 SELECT inputs.*,CASE WHEN evidence_revision_id IS NOT NULL THEN entrada
 ELSE NULL END relato_input,
 CASE WHEN evidence_revision_id IS NOT NULL AND rules_version=:human_version
 AND relato_place=place_id AND head_id=relato_revisao AND head_operacao<>'anular'
 AND input_hash=entrada THEN 1
 WHEN evidence_revision_id IS NULL AND rules_version=:version AND input_hash=entrada
 THEN 1 ELSE 0 END atual,
 op_context(assessment_id,rules_version,
 CASE WHEN evidence_revision_id IS NULL OR head_id=relato_revisao THEN entrada
 ELSE op_process_input(relato_raiz,head_id,head_conteudo,head_operacao) END,
 ultimo) contexto
 FROM inputs
), candidates AS MATERIALIZED (
 SELECT records.*,CASE WHEN json_extract(meta,'$.valido')=0
 OR (origem='tecnica' AND rules_version=:human_version)
 OR (origem='relato_humano' AND rules_version<>:human_version)
 OR (origem='relato_humano' AND
 (relato_revisao IS NULL OR relato_place<>place_id
 OR json_extract(meta,'$.raiz')<>relato_raiz
 OR json_extract(meta,'$.revisao')<>relato_revisao
 OR json_extract(meta,'$.input')<>input_hash OR relato_input<>input_hash))
 THEN 0 ELSE 1 END compativel,
 json_extract(meta,'$.resultado') resultado,
 json_extract(meta,'$.contradicao') contradicao
 FROM records
), latest_roots AS MATERIALIZED (
 SELECT r.opportunity_id,MAX(r.id) root FROM opportunity_human_reviews r
 JOIN candidates c ON c.id=r.opportunity_id WHERE r.alvo_id IS NULL
 GROUP BY r.opportunity_id
), chains(id,opportunity_id,root) AS (
 SELECT r.id,r.opportunity_id,r.id FROM opportunity_human_reviews r
 JOIN latest_roots lr ON lr.root=r.id
 UNION ALL
 SELECT r.id,r.opportunity_id,ch.root FROM opportunity_human_reviews r
 JOIN chains ch ON r.alvo_id=ch.id AND r.opportunity_id=ch.opportunity_id
), leaves AS (
 SELECT ch.*,r.operacao,r.decisao,r.contexto FROM chains ch
 JOIN opportunity_human_reviews r ON r.id=ch.id
 JOIN latest_roots lr ON lr.opportunity_id=ch.opportunity_id AND lr.root=ch.root
 WHERE NOT EXISTS(SELECT 1 FROM opportunity_human_reviews nxt WHERE nxt.alvo_id=ch.id)
), projected AS (
 SELECT c.*,l.id revisao_id,CASE WHEN l.id IS NULL THEN 'nao_avaliada'
 WHEN c.atual=0 OR c.compativel=0 OR l.operacao='anular' OR l.contexto<>c.contexto
 THEN 'sem_decisao_atual'
 ELSE l.decisao END qualificacao
 FROM candidates c LEFT JOIN leaves l ON l.opportunity_id=c.id
), event_leaves AS MATERIALIZED (
 SELECT e.id,e.opportunity_id,e.tipo,e.registrado_em,e.contexto
 FROM opportunity_commercial_events e JOIN candidates c ON c.id=e.opportunity_id
 WHERE e.operacao<>'anular' AND NOT EXISTS
 (SELECT 1 FROM opportunity_commercial_events nxt WHERE nxt.alvo_id=e.id)
), facts AS MATERIALIZED (
 SELECT p.*,
 CASE WHEN compativel=0 THEN 'incompativel' WHEN atual=1 THEN 'atual'
 ELSE 'obsoleta' END estado_qualidade,
 CASE WHEN bloqueio_id IS NOT NULL THEN 'bloqueada'
 WHEN compativel=0 OR atual=0 THEN 'suspensa_contexto'
 ELSE 'permitida_pelas_verificacoes_locais' END disponibilidade,
 EXISTS(SELECT 1 FROM event_leaves e
 WHERE e.opportunity_id=p.id AND p.atual=1 AND p.compativel=1
 AND e.contexto=p.contexto
 AND e.tipo IN ('negocio_fechado','oportunidade_perdida')) resultado_terminal,
 (:evento_declarado IS NULL OR EXISTS(SELECT 1 FROM event_leaves e
 WHERE e.opportunity_id=p.id AND p.atual=1 AND p.compativel=1
 AND e.contexto=p.contexto AND e.tipo=:evento_declarado)) evento_filtrado,
 EXISTS(SELECT 1 FROM event_leaves e WHERE e.opportunity_id=p.id
 AND (p.atual=0 OR p.compativel=0 OR e.contexto<>p.contexto)) eventos_historicos
 FROM projected p
), quality AS MATERIALIZED (
 SELECT facts.*,CASE
 WHEN bloqueio_id IS NOT NULL OR qualificacao='descartada' THEN 'nao_abordar'
 WHEN atual=0 OR compativel=0 OR contradicao=1 OR resultado='inconclusivo'
 THEN 'verificar'
 WHEN resultado='insuficiente' OR qualificacao='insuficiente'
 OR resultado_terminal=1 THEN 'qualificar'
 WHEN qualificacao<>'confirmada' THEN 'verificar'
 ELSE 'considerar_abordagem' END proximo_passo FROM facts
), filtered AS (
 SELECT * FROM quality WHERE (:estado='todos'
 OR (:estado='atual' AND atual=1 AND compativel=1)
 OR (:estado='obsoleta' AND atual=0))
 AND (:qualificacao IS NULL OR qualificacao=:qualificacao)
 AND (:proximo_passo IS NULL OR proximo_passo=:proximo_passo)
 AND (:disponibilidade_operacional IS NULL
 OR disponibilidade=:disponibilidade_operacional)
 AND evento_filtrado=1
)
"""

# Full references are presentation data; every filtering fact is computed above.
EVENTS = """
 COALESCE((SELECT json_group_array(json_object('id',e.id,'tipo',e.tipo,
 'registrado_em',e.registrado_em)) FROM
 (SELECT * FROM event_leaves e WHERE e.opportunity_id=q.id
 AND q.atual=1 AND q.compativel=1 AND e.contexto=q.contexto ORDER BY e.id) e),'[]')
"""


def qualidade_da_linha(row: RowMapping) -> OpportunityQuality:
    """Hidrata explicacoes da projecao SQL, sem decidir prioridade no Python."""
    reasons: list[QualityReason] = []

    def motivo(code: str, description: str, refs: list[int] | None = None) -> None:
        reasons.append(
            QualityReason(codigo=code, descricao=description, referencias=refs or [])
        )

    bloqueio = row["bloqueio_id"]
    review = [row["revisao_id"]] if row["revisao_id"] else []
    if bloqueio:
        motivo("blocklist", "Bloqueio operacional autoritativo vigente.", [bloqueio])
    if row["qualificacao"] == "descartada":
        motivo(
            "descartada", "Descarte humano vigente; recomendacao, nao opt-out.", review
        )
    if not row["compativel"]:
        motivo(
            "incompativel",
            "Versao, snapshot ou vinculo do tipo incompatível.",
            [row["assessment_id"]],
        )
    elif not row["atual"]:
        motivo(
            "contexto_obsoleto",
            "Contexto local mudou; reavaliacao explicita necessaria.",
            [row["assessment_id"]],
        )
    if row["contradicao"]:
        motivo(
            "contradicao", "Contradicao explicitamente declarada; verifique o relato."
        )
    if row["resultado"] in {"insuficiente", "inconclusivo"}:
        motivo(
            row["resultado"],
            "Snapshot registra evidencia incompleta ou inconclusiva.",
            [row["assessment_id"]],
        )
    if row["qualificacao"] == "insuficiente":
        motivo("revisao_insuficiente", "Revisao humana vigente insuficiente.", review)
    elif row["qualificacao"] in {"nao_avaliada", "sem_decisao_atual"}:
        motivo(
            "sem_confirmacao",
            "Nao ha confirmacao humana vigente neste contexto.",
            review,
        )
    elif row["qualificacao"] == "confirmada":
        motivo(
            "confirmacao_declarada",
            "Confirmacao do operador nao comprova necessidade, "
            "interesse ou viabilidade.",
            review,
        )
    events = json.loads(row["eventos"])
    terminals = [
        e["id"]
        for e in events
        if e["tipo"] in {"negocio_fechado", "oportunidade_perdida"}
    ]
    if terminals:
        motivo(
            "reexaminar_resultado",
            "Fechamento/perda declarados: reexamine pertinencia antes de novo contato.",
            terminals,
        )
    if {e["tipo"] for e in events} >= {"negocio_fechado", "oportunidade_perdida"}:
        motivo(
            "resultados_ambiguos",
            "Fechado e perdido vigentes: revise as declaracoes.",
            terminals,
        )
    if row["eventos_historicos"]:
        motivo(
            "eventos_historicos",
            "Existem eventos de contexto historico; nao validam o contexto atual.",
        )
    limits = ["Situacao externa, viabilidade e consentimento permanecem desconhecidos."]
    unknowns: list[str] = []
    try:
        snapshot = ler_snapshot(row["rules_version"], row["snapshot_json"])
        limits.extend(snapshot.limitacoes)
        if hasattr(snapshot, "conteudo"):
            unknowns = list(snapshot.conteudo.desconhecidos)
    except (ValueError, TypeError):
        limits.append("Snapshot incompatível; historico preservado.")
    return OpportunityQuality.model_validate(
        dict(
            opportunity_id=row["id"],
            assessment_id=row["assessment_id"],
            contexto=row["contexto"],
            proximo_passo=row["proximo_passo"],
            disponibilidade_operacional=row["disponibilidade"],
            fonte="cadastro_local" if row["origem"] == "tecnica" else "relato_empresa",
            estado_contexto="obsoleto"
            if row["estado_qualidade"] == "obsoleta"
            else row["estado_qualidade"],
            completude="desconhecida"
            if not row["compativel"]
            else {
                "avaliado": "suficiente_para_hipotese",
                "insuficiente": "insuficiente",
                "inconclusivo": "inconclusiva",
            }.get(row["resultado"], "desconhecida"),
            contradicao="desconhecida"
            if not row["compativel"]
            else "declarada"
            if row["contradicao"]
            else "nao_registrada",
            revisao_humana=row["qualificacao"],
            revisao_id=row["revisao_id"],
            bloqueio_id=bloqueio,
            relevancia_servico="desconhecida"
            if not row["compativel"]
            else "hipotese_tecnica"
            if row["origem"] == "tecnica"
            else "correspondencia_declarada",
            eventos=events,
            possui_eventos_historicos=bool(row["eventos_historicos"]),
            motivos=reasons,
            limitacoes=limits,
            desconhecidos=unknowns,
        )
    )


def consultar_qualidade(sessao: Session, id: int) -> OpportunityQuality:
    """Reutiliza a mesma projecao SQL restrita a oportunidade solicitada."""
    params = DiscoveryFilters(estado="todos").model_dump()
    params.update(
        version=RULES_VERSION, human_version=HUMAN_RULES_VERSION, quality_id=id
    )
    sql = BASE.replace("WHERE (:tipo", "WHERE o.id=:quality_id AND (:tipo", 1)
    events = EVENTS
    if sessao.get_bind().dialect.name == "postgresql":
        from mapscout.db.postgres_discovery import EVENTS as PG_EVENTS
        from mapscout.db.postgres_discovery import prepare_projection

        sql = prepare_projection(sessao, sql, params)
        events = PG_EVENTS
    row = (
        sessao.execute(
            text(
                sql + f"SELECT q.*,{events} eventos,a.snapshot_json FROM quality q "
                "JOIN opportunity_assessments a ON a.id=q.assessment_id"
            ),
            params,
        )
        .mappings()
        .one()
    )
    return qualidade_da_linha(row)


def consultar_descoberta(
    sessao: Session, filtros: DiscoveryFilters
) -> DiscoveryResponse:
    """Conta e pagina em SQL, hidratando apenas snapshots da pagina solicitada."""
    params = filtros.model_dump()
    params.update(
        version=RULES_VERSION,
        human_version=HUMAN_RULES_VERSION,
        busca=f"%{filtros.busca}%" if filtros.busca else None,
    )
    order = (
        "lower(nome),id DESC"
        if filtros.ordenacao == "nome_asc"
        else "criado_em DESC,id DESC"
    )
    base, events = BASE, EVENTS
    page_number = "MIN(:pagina,MAX(1,(total+:limite-1)/:limite))"
    if sessao.get_bind().dialect.name == "postgresql":
        from mapscout.db.postgres_discovery import EVENTS as PG_EVENTS
        from mapscout.db.postgres_discovery import ascii_lower, prepare_projection

        base = prepare_projection(sessao, base, params)
        events = PG_EVENTS
        page_number = "LEAST(:pagina,GREATEST(1,(total+:limite-1)/:limite))"
        order = ascii_lower(order)
    # One SQLite statement keeps counts/page consistent under concurrent writes.
    rows = list(
        sessao.execute(
            text(
                base
                + f"""
    , totals AS (SELECT COUNT(*) total,COUNT(DISTINCT place_id) distintos
                 FROM filtered),
    page AS MATERIALIZED (SELECT * FROM filtered ORDER BY {order} LIMIT :limite OFFSET
      (SELECT ({page_number}-1)*:limite FROM totals))
    SELECT q.*,{events} eventos,original.snapshot_json,totals.total,totals.distintos
    FROM totals LEFT JOIN page q ON 1=1
    LEFT JOIN opportunity_assessments original ON original.id=q.assessment_id
    ORDER BY {order}
    """
            ),
            params,
        ).mappings()
    )
    total, distintos = rows[0]["total"], rows[0]["distintos"]
    paginas = max(1, math.ceil(total / filtros.limite))
    pagina = min(filtros.pagina, paginas)
    items = []
    for row in rows:
        if row["id"] is None:
            continue
        estado = row["estado_qualidade"]
        try:
            snapshot = ler_snapshot(row["rules_version"], row["snapshot_json"])
            opportunity = descrever_oportunidade(row["id"], row["tipo"])
            if row["rules_version"] not in {*SCHEMAS, HUMAN_RULES_VERSION}:
                raise ValueError("Versao desconhecida")
            motivo, limitacoes = snapshot.motivo, snapshot.limitacoes
        except (ValidationError, ValueError):
            estado = "incompativel"
            try:
                opportunity = descrever_oportunidade(row["id"], row["tipo"])
            except ValueError:
                opportunity = OpportunityResponse(
                    id=row["id"],
                    tipo=row["tipo"],
                    familia="incompativel",
                    servico_id="incompativel",
                    servico="Tipo nao reconhecido",
                )
            opportunity = opportunity.model_copy(
                update={
                    "fato": "Snapshot incompatível; consulte o historico.",
                    "inferencia": "Nenhuma hipotese atual verificada.",
                }
            )
            motivo, limitacoes = (
                "Versao ou snapshot incompatível.",
                ["Reavaliacao explicita necessaria."],
            )
        items.append(
            DiscoveryItem.model_validate(
                {
                    "oportunidade": opportunity,
                    "place_id": row["place_id"],
                    "nome": row["nome"],
                    "cidade": row["cidade"],
                    "assessment_id": row["assessment_id"],
                    "criado_em": row["criado_em"].strftime("%Y-%m-%d %H:%M:%S.%f")
                    if isinstance(row["criado_em"], datetime)
                    else row["criado_em"],
                    "rules_version": row["rules_version"],
                    "origem": row["origem"],
                    "estado": estado,
                    "qualificacao": row["qualificacao"],
                    "motivo": motivo,
                    "limitacoes": limitacoes,
                    "qualidade": qualidade_da_linha(row),
                }
            )
        )
    return DiscoveryResponse(
        filtros=filtros.model_copy(update={"pagina": pagina}),
        items=items,
        opcoes=[
            descrever_oportunidade(0, t)
            for t in [
                "revisao_link_http404",
                *TIPOS,
                "revisao_viewport_mobile",
                *(s[1] for s in SERVICES.values()),
            ]
        ],
        total=total,
        leads_distintos=distintos,
        pagina=pagina,
        paginas=paginas,
        limite=filtros.limite,
    )
