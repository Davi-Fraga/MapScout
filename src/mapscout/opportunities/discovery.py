"""Contratos estritos do catalogo persistido, sem novos filtros comerciais."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from mapscout.opportunities.qualification import Event
from mapscout.opportunities.quality import Availability, NextStep, OpportunityQuality
from mapscout.opportunities.schemas import OpportunityResponse

Family = Literal[
    "revisao_tecnica",
    "destino_digital",
    "manutencao_tecnica_web",
    "sistemas_personalizados",
    "automacao_processos",
    "integracao_sistemas",
    "evolucao_sistema_existente",
]
Service = Literal[
    "revisao_link",
    "revisao_destino",
    "revisao_mobile",
    "sistema_personalizado",
    "automacao_processo",
    "integracao_sistemas",
    "manutencao_evolucao",
]
OpportunityType = Literal[
    "revisao_link_http404",
    "revisao_destino_sem_url",
    "revisao_destino_whatsapp",
    "revisao_destino_social",
    "revisao_destino_agregador",
    "revisao_destino_marketplace",
    "revisao_destino_subdominio",
    "revisao_viewport_mobile",
    "levantamento_sistema_sob_medida",
    "levantamento_automacao_tarefa",
    "levantamento_integracao_fluxo",
    "levantamento_manutencao_evolucao",
]
Qualification = Literal[
    "nao_avaliada", "sem_decisao_atual", "confirmada", "descartada", "insuficiente"
]


class DiscoveryFilters(BaseModel):
    """Filtros autoritativos para COUNT e pagina SQL da mesma selecao."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    origem_evidencia: Literal["tecnica", "relato_humano"] | None = None
    familia: Family | None = None
    tipo: OpportunityType | None = None
    servico: Service | None = None
    qualificacao: Qualification | None = None
    proximo_passo: NextStep | None = None
    disponibilidade_operacional: Availability | None = None
    evento_declarado: Event | None = None
    estado: Literal["atual", "obsoleta", "todos"] = "atual"
    busca: str | None = Field(default=None, max_length=200)
    cidade: str | None = Field(default=None, max_length=200)
    pagina: int = Field(default=1, ge=1, le=9007199254740991)
    limite: int = Field(default=25, ge=1, le=100)
    ordenacao: Literal["recentes", "nome_asc"] = "recentes"


class DiscoveryItem(BaseModel):
    """Referencia contextual de uma hipotese, nao autorizacao para contato."""

    oportunidade: OpportunityResponse
    place_id: str
    nome: str
    cidade: str | None
    assessment_id: int
    criado_em: str
    rules_version: str
    origem: Literal["tecnica", "relato_humano"] = "tecnica"
    estado: Literal["atual", "obsoleta", "incompativel"]
    qualificacao: Qualification
    motivo: str
    limitacoes: list[str]
    qualidade: OpportunityQuality


class DiscoveryResponse(BaseModel):
    """Totais reais do recorte de oportunidades ja persistidas."""

    filtros: DiscoveryFilters
    opcoes: list[OpportunityResponse]
    items: list[DiscoveryItem]
    total: int
    leads_distintos: int
    pagina: int
    paginas: int
    limite: int
