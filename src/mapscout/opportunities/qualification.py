"""Contratos de declaracoes humanas, independentes da evidencia e do CRM."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from mapscout.opportunities.process_evidence import HumanProcessSnapshot
from mapscout.opportunities.quality import OpportunityQuality
from mapscout.opportunities.schemas import AssessmentSnapshot

Decision = Literal["confirmada", "descartada", "insuficiente"]
Event = Literal[
    "contato_realizado",
    "resposta_recebida",
    "conversa_comercial",
    "proposta_apresentada",
    "negocio_fechado",
    "oportunidade_perdida",
]
Channel = Literal[
    "whatsapp", "email", "telefone", "presencial", "videoconferencia", "outro"
]


class HistoryRequest(BaseModel):
    """Intencao explicita, com payload estrito e chave idempotente."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    confirmar: Literal[True]
    operacao: Literal["registrar", "corrigir", "anular"] = "registrar"
    alvo_id: int | None = Field(default=None, ge=1, strict=True)
    motivo: str | None = Field(default=None, min_length=3, max_length=2000)
    observacao: str | None = Field(default=None, min_length=3, max_length=2000)
    contexto: str = Field(min_length=64, max_length=64, pattern="^[a-f0-9]{64}$")
    confirmar_historico: bool = Field(default=False, strict=True)

    @field_validator("confirmar", mode="before")
    @classmethod
    def validar_confirmacao(cls, value: object) -> bool:
        """Exige booleano literal, sem aceitar numero como consentimento."""
        if value is not True:
            raise ValueError("Confirmacao explicita obrigatoria.")
        return True

    @model_validator(mode="after")
    def validar_operacao(self) -> Self:
        """Exige referencia/motivo para corrigir e impede campos ambiguos."""
        if self.operacao == "registrar":
            if self.alvo_id is not None or self.motivo is not None:
                raise ValueError("Registro nao aceita alvo ou motivo de correcao.")
        elif self.alvo_id is None or self.motivo is None:
            raise ValueError("Correcao/anulacao exige alvo e motivo.")
        if self.operacao == "anular":
            if self.observacao is not None:
                raise ValueError("Anulacao nao cria outra declaracao.")
        elif self.observacao is None:
            raise ValueError("Observacao obrigatoria.")
        return self


class HumanReviewRequest(HistoryRequest):
    """Decisao humana, nunca comprovacao automatica de necessidade."""

    decisao: Decision | None = None

    @model_validator(mode="after")
    def validar_decisao(self) -> Self:
        """Exige decisao apenas em declaracoes nao anuladoras."""
        if (self.operacao == "anular") != (self.decisao is None):
            raise ValueError("Decisao incompatível com a operacao.")
        return self


class CommercialEventRequest(HistoryRequest):
    """Resultado declarado, sem funil obrigatorio nem inferencia financeira."""

    tipo: Event | None = None
    canal: Channel | None = None

    @model_validator(mode="after")
    def validar_evento(self) -> Self:
        """Exige canal nos quatro eventos de interacao e veta evento em anulacao."""
        if self.operacao == "anular":
            if self.tipo is not None or self.canal is not None:
                raise ValueError("Anulacao nao aceita tipo/canal.")
        elif self.tipo is None or (
            self.tipo
            in {
                "contato_realizado",
                "resposta_recebida",
                "conversa_comercial",
                "proposta_apresentada",
            }
            and self.canal is None
        ):
            raise ValueError("Tipo e canal de interacao obrigatorios.")
        return self


class HistoryRecord(BaseModel):
    """Registro auditavel com raiz logica e atribuicao autoritativa."""

    id: int
    opportunity_id: int
    assessment_id: int
    place_id: str
    request_id: UUID
    operacao: Literal["registrar", "corrigir", "anular"]
    raiz_id: int
    alvo_id: int | None
    decisao: Decision | None = None
    tipo: Event | None = None
    canal: Channel | None = None
    observacao: str | None
    motivo: str | None
    autor: str
    registrado_em: datetime
    contexto: str
    vigente: bool
    historico: bool


class HistoryPage(BaseModel):
    """Pagina independente com total de registros incluindo correcoes."""

    items: list[HistoryRecord]
    total: int
    pagina: int
    paginas: int


class TrackingResponse(BaseModel):
    """Estado derivado de todo o historico, nao apenas da pagina carregada."""

    opportunity_id: int
    assessment_id: int
    place_id: str
    contexto: str
    atual: bool
    snapshot: AssessmentSnapshot | HumanProcessSnapshot | None
    incompatibilidade: bool = False
    qualificacao: HistoryRecord | None
    revisoes: HistoryPage
    eventos: HistoryPage
    reconciliado: HistoryRecord | None = None
    qualidade: OpportunityQuality


class HistoricalOpportunity(BaseModel):
    """Referencia paginada para acessar assessments antigos sem heranca."""

    id: int
    assessment_id: int
    criado_em: datetime
    atual: bool
    tipo: str = "revisao_link_http404"


class HistoricalOpportunities(BaseModel):
    """Historico de oportunidades existentes do lead."""

    items: list[HistoricalOpportunity]
    total: int
    pagina: int
    paginas: int
