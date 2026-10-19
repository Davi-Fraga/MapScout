"""Tabelas SQLModel do MapScout."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel


def agora_utc() -> datetime:
    """Devolve o instante atual em UTC, sem tzinfo — o SQLite não a armazena."""
    return datetime.now(UTC).replace(tzinfo=None)


def para_utc_naive(momento: datetime) -> datetime:
    """Normaliza um datetime para UTC sem tzinfo, a convenção de armazenamento."""
    if momento.tzinfo is None:
        return momento
    return momento.astimezone(UTC).replace(tzinfo=None)


class StatusLead(StrEnum):
    """Estagios existentes do lead, sem introduzir transicoes comerciais."""

    NOVO = "novo"
    CONTATADO = "contatado"
    EM_CONVERSA = "em_conversa"
    PROPOSTA = "proposta"
    FECHADO = "fechado"
    PERDIDO = "perdido"


class Place(SQLModel, table=True):
    """Empresa descoberta na Places API, identificada pelo place_id."""

    __tablename__ = "places"

    place_id: str = Field(primary_key=True)
    display_name: str
    formatted_address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    national_phone_number: str | None = None
    website_uri: str | None = None
    rating: float | None = None
    user_rating_count: int | None = None
    business_status: str | None = None
    google_maps_uri: str | None = None
    types: str | None = None
    primary_type_display_name: str | None = None
    cidade: str | None = None
    presence_level: int | None = Field(default=None, index=True)
    presence_evidence: str | None = None
    website_status_code: int | None = None
    has_ssl: bool | None = None
    has_mobile_viewport: bool | None = None
    copyright_year: int | None = None
    emails: str | None = None
    instagram_url: str | None = None
    facebook_url: str | None = None
    whatsapp_url: str | None = None
    tech_detected: str | None = None
    enriquecido_em: datetime | None = None
    score: float | None = Field(default=None, index=True)
    status_lead: str = Field(default="novo", index=True)
    coletado_em: datetime = Field(default_factory=agora_utc)
    checado_em: datetime = Field(default_factory=agora_utc)


class Blocklist(SQLModel, table=True):
    """Opt-out de LGPD: quem nunca deve ser abordado nem sair numa exportação."""

    __tablename__ = "blocklist"

    id: int | None = Field(default=None, primary_key=True)
    telefone_e164: str | None = Field(default=None, index=True)
    dominio: str | None = Field(default=None, index=True)
    place_id: str | None = Field(default=None, index=True)
    motivo: str
    data: datetime = Field(default_factory=agora_utc)


class ApiCall(SQLModel, table=True):
    """Uma tentativa de chamada à Places API, para auditoria de custo."""

    __tablename__ = "api_calls"

    id: int | None = Field(default=None, primary_key=True)
    endpoint: str
    timestamp: datetime
    qtd_resultados: int
    field_mask: str
    status_code: int


class AiCache(SQLModel, table=True):
    """Cache de respostas da IA para evitar reprocessamento e gasto com tokens."""

    __tablename__ = "ai_cache"

    id: int | None = Field(default=None, primary_key=True)
    place_id: str = Field(index=True)
    hash_entrada: str = Field(index=True)
    resposta_json: str
    criado_em: datetime = Field(default_factory=agora_utc)


class ScanZone(SQLModel, table=True):
    """Zona geográfica que já foi varrida para evitar chamadas redundantes."""

    __tablename__ = "scan_zones"

    id: int | None = Field(default=None, primary_key=True)
    cidade: str = Field(index=True)
    categoria: str = Field(index=True)
    lat: float
    lng: float
    raio_km: float = 5.0
    passo_m: float = 1000.0
    total_encontrados: int = 0
    criado_em: datetime = Field(default_factory=agora_utc)


class LeadNote(SQLModel, table=True):
    """Anotação comercial e histórico de contato com um lead."""

    __tablename__ = "lead_notes"

    id: int | None = Field(default=None, primary_key=True)
    place_id: str = Field(foreign_key="places.place_id", index=True)
    autor: str = "davi"
    texto: str
    criado_em: datetime = Field(default_factory=agora_utc)


class OpportunityAssessment(SQLModel, table=True):
    """Snapshot local versionado, imutavel e deduplicado por entradas relevantes."""

    __tablename__ = "opportunity_assessments"
    __table_args__ = (
        UniqueConstraint("place_id", "rules_version", "input_hash"),
        CheckConstraint("length(snapshot_json) <= 16384"),
    )
    id: int | None = Field(default=None, primary_key=True)
    place_id: str = Field(foreign_key="places.place_id", index=True)
    evidence_revision_id: int | None = Field(
        default=None, foreign_key="process_evidence_revisions.id", index=True
    )
    rules_version: str
    input_hash: str
    snapshot_json: str
    autor: str
    criado_em: datetime = Field(default_factory=agora_utc)


class ProcessEvidenceRevision(SQLModel, table=True):
    """Relatos append-only e barreiras de admissao, nunca notas ou tarefas CRM."""

    __tablename__ = "process_evidence_revisions"
    __table_args__ = (
        UniqueConstraint("autor", "request_id"),
        UniqueConstraint("alvo_id"),
        CheckConstraint("operacao IN ('registrar','corrigir','anular','nao_admitido')"),
        CheckConstraint("conteudo_json IS NULL OR length(conteudo_json) <= 8192"),
        CheckConstraint(
            "(operacao IN ('registrar','nao_admitido') AND alvo_id IS NULL "
            "AND raiz_id IS NULL AND motivo IS NULL) OR "
            "(operacao IN ('corrigir','anular') AND alvo_id IS NOT NULL "
            "AND raiz_id IS NOT NULL AND motivo IS NOT NULL "
            "AND length(motivo) BETWEEN 3 AND 2000)"
        ),
        CheckConstraint(
            "(operacao IN ('registrar','corrigir') AND conteudo_json IS NOT NULL) OR "
            "(operacao IN ('anular','nao_admitido') AND conteudo_json IS NULL)"
        ),
    )
    id: int | None = Field(default=None, primary_key=True)
    place_id: str = Field(foreign_key="places.place_id", index=True)
    raiz_id: int | None = Field(
        default=None, foreign_key="process_evidence_revisions.id", index=True
    )
    alvo_id: int | None = Field(
        default=None, foreign_key="process_evidence_revisions.id"
    )
    operacao: str
    request_id: str
    payload_hash: str
    conteudo_json: str | None = None
    motivo: str | None = None
    autor: str
    registrado_em: datetime = Field(default_factory=agora_utc)


class LeadOpportunity(SQLModel, table=True):
    """Hipotese de servico ligada a um snapshot, com cache comercial isolado."""

    __tablename__ = "lead_opportunities"
    __table_args__ = (UniqueConstraint("assessment_id", "tipo"),)
    id: int | None = Field(default=None, primary_key=True)
    assessment_id: int = Field(foreign_key="opportunity_assessments.id", index=True)
    tipo: str = Field(index=True)
    abordagem_json: str | None = None
    abordagem_hash: str | None = None
    abordagem_em: datetime | None = None


class OpportunityEvaluationBatch(SQLModel, table=True):
    """Recibo duravel de uma intencao local, sem fila ou retomada automatica."""

    __tablename__ = "opportunity_evaluation_batches"
    __table_args__ = (UniqueConstraint("autor", "request_id"),)
    id: int | None = Field(default=None, primary_key=True)
    request_id: str
    autor: str
    payload_hash: str
    rules_version: str
    processo_id: str
    estado: str = "em_execucao"
    iniciado_em: datetime = Field(default_factory=agora_utc)
    encerrado_em: datetime | None = None


class OpportunityEvaluationBatchItem(SQLModel, table=True):
    """Resultado por ID solicitado, atomico com o assessment correspondente."""

    __tablename__ = "opportunity_evaluation_batch_items"
    __table_args__ = (
        UniqueConstraint("batch_id", "place_id"),
        UniqueConstraint("batch_id", "ordem"),
    )
    id: int | None = Field(default=None, primary_key=True)
    batch_id: int = Field(foreign_key="opportunity_evaluation_batches.id", index=True)
    ordem: int
    place_id: str
    input_hash: str
    estado: str = "pendente"
    assessment_id: int | None = Field(
        default=None, foreign_key="opportunity_assessments.id"
    )
    oportunidades: int = 0
    encerrado_em: datetime | None = None


class OpportunityHumanReview(SQLModel, table=True):
    """Decisoes append-only; uma ponta so pode ter um sucessor."""

    __tablename__ = "opportunity_human_reviews"
    __table_args__ = (
        UniqueConstraint("autor", "request_id"),
        UniqueConstraint("alvo_id"),
        CheckConstraint("operacao IN ('registrar','corrigir','anular')"),
        CheckConstraint(
            "decisao IS NULL OR decisao IN ('confirmada','descartada','insuficiente')"
        ),
        CheckConstraint(
            "(operacao = 'registrar' AND alvo_id IS NULL AND motivo IS NULL) OR "
            "(operacao != 'registrar' AND alvo_id IS NOT NULL "
            "AND motivo IS NOT NULL AND length(motivo) BETWEEN 3 AND 2000)"
        ),
        CheckConstraint(
            "(operacao = 'anular' AND decisao IS NULL AND observacao IS NULL) OR "
            "(operacao != 'anular' AND decisao IS NOT NULL "
            "AND observacao IS NOT NULL AND length(observacao) BETWEEN 3 AND 2000)"
        ),
    )
    id: int | None = Field(default=None, primary_key=True)
    opportunity_id: int = Field(foreign_key="lead_opportunities.id", index=True)
    request_id: str
    payload_hash: str
    operacao: str
    alvo_id: int | None = Field(
        default=None, foreign_key="opportunity_human_reviews.id"
    )
    decisao: str | None = None
    observacao: str | None = None
    motivo: str | None = None
    contexto: str
    autor: str
    registrado_em: datetime = Field(default_factory=agora_utc)


class OpportunityCommercialEvent(SQLModel, table=True):
    """Declaracoes comerciais append-only, sem efeitos no status CRM."""

    __tablename__ = "opportunity_commercial_events"
    __table_args__ = (
        UniqueConstraint("autor", "request_id"),
        UniqueConstraint("alvo_id"),
        CheckConstraint("operacao IN ('registrar','corrigir','anular')"),
        CheckConstraint(
            "tipo IS NULL OR tipo IN ('contato_realizado','resposta_recebida',"
            "'conversa_comercial','proposta_apresentada','negocio_fechado',"
            "'oportunidade_perdida')"
        ),
        CheckConstraint(
            "canal IS NULL OR canal IN ('whatsapp','email','telefone',"
            "'presencial','videoconferencia','outro')"
        ),
        CheckConstraint(
            "(operacao = 'registrar' AND alvo_id IS NULL AND motivo IS NULL) OR "
            "(operacao != 'registrar' AND alvo_id IS NOT NULL "
            "AND motivo IS NOT NULL AND length(motivo) BETWEEN 3 AND 2000)"
        ),
        CheckConstraint(
            "(operacao = 'anular' AND tipo IS NULL AND canal IS NULL "
            "AND observacao IS NULL) OR (operacao != 'anular' AND tipo IS NOT NULL "
            "AND observacao IS NOT NULL AND length(observacao) BETWEEN 3 AND 2000)"
        ),
        CheckConstraint(
            "tipo IS NULL OR tipo IN ('negocio_fechado','oportunidade_perdida') "
            "OR canal IS NOT NULL"
        ),
    )
    id: int | None = Field(default=None, primary_key=True)
    opportunity_id: int = Field(foreign_key="lead_opportunities.id", index=True)
    request_id: str
    payload_hash: str
    operacao: str
    alvo_id: int | None = Field(
        default=None, foreign_key="opportunity_commercial_events.id"
    )
    tipo: str | None = None
    canal: str | None = None
    observacao: str | None = None
    motivo: str | None = None
    contexto: str
    autor: str
    registrado_em: datetime = Field(default_factory=agora_utc)
