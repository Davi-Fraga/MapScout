"""Contratos consultivos: qualidade nao e consentimento nem regra de envio."""

from typing import Literal

from pydantic import BaseModel, Field

NextStep = Literal["nao_abordar", "verificar", "qualificar", "considerar_abordagem"]
Availability = Literal[
    "bloqueada", "suspensa_contexto", "permitida_pelas_verificacoes_locais"
]


class QualityReason(BaseModel):
    """Motivo escalar com referencias, sem copiar observacoes privadas."""

    codigo: str
    descricao: str
    referencias: list[int] = Field(default_factory=list)


class QualityEvent(BaseModel):
    """Declaracao vigente, sem inferir ocorrencia, funil ou receita."""

    id: int
    tipo: str
    registrado_em: str


class OpportunityQuality(BaseModel):
    """Projecao efemera e explicavel de uma oportunidade especifica."""

    projection_version: Literal["quality-v1"] = "quality-v1"
    opportunity_id: int
    assessment_id: int
    contexto: str
    proximo_passo: NextStep
    disponibilidade_operacional: Availability
    fonte: Literal["cadastro_local", "relato_empresa"]
    estado_contexto: Literal["atual", "obsoleto", "incompativel"]
    completude: Literal[
        "suficiente_para_hipotese", "insuficiente", "inconclusiva", "desconhecida"
    ]
    contradicao: Literal["declarada", "nao_registrada", "desconhecida"]
    revisao_humana: str
    revisao_id: int | None = None
    bloqueio_id: int | None = None
    relevancia_servico: Literal[
        "hipotese_tecnica", "correspondencia_declarada", "desconhecida"
    ]
    viabilidade: Literal["desconhecida"] = "desconhecida"
    consentimento: Literal["desconhecido"] = "desconhecido"
    situacao_externa: Literal["desconhecida"] = "desconhecida"
    eventos: list[QualityEvent] = Field(default_factory=list)
    possui_eventos_historicos: bool = False
    motivos: list[QualityReason]
    limitacoes: list[str]
    desconhecidos: list[str] = Field(default_factory=list)
