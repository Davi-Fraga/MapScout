"""Contratos JSON do primeiro corte do painel React."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mapscout.ai.schemas import AbordagemLead
from mapscout.db.models import StatusLead

LIMITE_TEXTO_NOTA = 5000


class LoginRequest(BaseModel):
    """Credenciais enviadas ao login, nunca retornadas ao cliente."""

    model_config = ConfigDict(extra="forbid")
    usuario: str = Field(min_length=1, max_length=100)
    senha: str = Field(min_length=1, max_length=1000)


class ErroResponse(BaseModel):
    """Erro de autenticacao, origem ou disponibilidade retornado pela API."""

    detail: str


class StatusLeadRequest(BaseModel):
    """Alteracao explicita de apenas um status ja suportado pelo dominio."""

    model_config = ConfigDict(extra="forbid")
    status_lead: StatusLead


class NotaRequest(BaseModel):
    """Texto comum de nota, sem autoria ou timestamp escolhidos pelo cliente."""

    model_config = ConfigDict(extra="forbid")
    texto: str = Field(min_length=1, max_length=LIMITE_TEXTO_NOTA, strict=True)

    @field_validator("texto", mode="before")
    @classmethod
    def normalizar_texto(cls, valor: object) -> object:
        """Valida tamanho bruto e controles, preservando texto e quebras de linha."""
        if isinstance(valor, str):
            if len(valor) > LIMITE_TEXTO_NOTA or any(
                (ord(c) < 32 and c not in "\t\n\r") or ord(c) == 127 for c in valor
            ):
                raise ValueError(
                    f"Texto invalido ou acima de {LIMITE_TEXTO_NOTA} caracteres."
                )
            return valor.strip()
        return valor


class BloqueioRequest(BaseModel):
    """Confirmacao explicita sem identificadores ou motivo arbitrarios."""

    model_config = ConfigDict(extra="forbid")
    confirmar: Literal[True]

    @field_validator("confirmar", mode="before")
    @classmethod
    def confirmar_explicitamente(cls, valor: object) -> object:
        """Aceita somente o booleano JSON true."""
        if valor is not True:
            raise ValueError("Confirmacao explicita obrigatoria.")
        return valor


class AbordagemRequest(BloqueioRequest):
    """Confirmacao explicita sem prompts, evidencias ou textos do cliente."""


class AbordagemResponse(BaseModel):
    """Estado do rascunho atual e link calculado somente para telefone valido."""

    estado: Literal["cache_valido", "gerada", "ausente", "cache_invalido"]
    abordagem: AbordagemLead | None
    whatsapp_url: str | None


class FalhaComercialResponse(ErroResponse):
    """Falha tipada sem dados de excecao ou caminhos internos."""

    codigo: Literal["consentimento_necessario", "falha_geracao", "falha_ancoragem"]


class ExportacaoFiltros(BaseModel):
    """Mesmos filtros da lista; pagina/limite/ordenacao nao limitam o arquivo."""

    model_config = ConfigDict(extra="forbid")
    busca: str | None = Field(default=None, max_length=200)
    cidade: str | None = Field(default=None, max_length=200)
    nivel: int | None = Field(default=None, ge=0, le=9)
    status_lead: StatusLead | None = None
    min_score: float = Field(default=0, ge=0, allow_inf_nan=False)
    pagina: int = Field(default=1, ge=1)
    limite: int = Field(default=50, ge=1, le=100)
    ordenacao: Literal["score_desc", "nome_asc", "recentes"] = "score_desc"

    @field_validator("busca", "cidade")
    @classmethod
    def normalizar_texto_filtro(cls, valor: str | None) -> str | None:
        """Retorna o texto efetivamente aplicado pela consulta compartilhada."""
        return valor.strip() or None if valor is not None else None


class ExportacaoRequest(BaseModel):
    """Arquivo completo com consentimento separado para geracao faltante."""

    model_config = ConfigDict(extra="forbid")
    filtros: ExportacaoFiltros
    formato: Literal["csv", "json"]
    gerar_abordagens: bool = Field(default=False, strict=True)
    max_geracoes: int = Field(default=0, ge=0, strict=True)


class ExportacaoPreviaResponse(BaseModel):
    """Contagens atuais, sem gerar cache e sem limitar a pagina da lista."""

    filtros: ExportacaoFiltros
    elegiveis: int
    bloqueados: int
    com_abordagem: int
    sem_abordagem: int
    escopo: Literal["todos_resultados_filtrados"] = "todos_resultados_filtrados"
    ordenacao_arquivo: Literal["score_desc"] = "score_desc"


class RegistroBloqueioResponse(BaseModel):
    """Registro existente, sem inventar autoria ausente no modelo."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    place_id: str | None
    telefone_e164: str | None
    dominio: str | None
    motivo: str
    data: datetime


class IdentificadoresBloqueioResponse(BaseModel):
    """Identificadores do lead e aplicabilidade do dominio segundo o backend."""

    place_id: str
    telefone_e164: str | None
    dominio: str | None
    dominio_aplicavel: bool


class BloqueioResponse(BaseModel):
    """Estado efetivo consultado pela mesma regra utilizada na exportacao."""

    bloqueado: bool
    registro: RegistroBloqueioResponse | None
    identificadores: IdentificadoresBloqueioResponse


class NotaResponse(BaseModel):
    """Nota persistida com identidade, autoria e instante UTC do backend."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    place_id: str
    autor: str
    texto: str
    criado_em: datetime


class NotasResponse(BaseModel):
    """Historico existente em ordem cronologica reversa."""

    items: list[NotaResponse]


class SessaoResponse(BaseModel):
    """Identidade autenticada sem expor o cookie de sessao."""

    usuario: str


class DashboardResponse(BaseModel):
    """Metricas atuais e cidades disponiveis para os filtros."""

    total_leads: int
    sem_site: int
    site_fraco_ou_fora: int
    em_prospeccao: int
    cidades: list[str]
    refresh_google: Literal["nao_implementado"] = "nao_implementado"


class LeadResponse(BaseModel):
    """Projecao somente leitura de um lead com score resolvido no backend."""

    place_id: str
    bloqueado: bool
    display_name: str
    cidade: str | None
    formatted_address: str | None
    website_uri: str | None
    national_phone_number: str | None
    rating: float | None
    user_rating_count: int | None
    presence_level: int | None
    presence_evidence: str | None
    status_lead: str
    score: float
    coletado_em: datetime
    checado_em: datetime


class LeadDetalheResponse(LeadResponse):
    """Auditoria persistida, distinguindo valores registrados dos resolvidos."""

    presence_level_registrado: int | None
    score_registrado: float | None
    website_status_code: int | None
    has_ssl: bool | None
    has_mobile_viewport: bool | None
    copyright_year: int | None
    emails: str | None
    instagram_url: str | None
    facebook_url: str | None
    whatsapp_url: str | None
    tech_detected: str | None
    enriquecido_em: datetime | None
    business_status: str | None
    google_maps_uri: str | None
    primary_type_display_name: str | None


class LeadsResponse(BaseModel):
    """Pagina de leads, contagem filtrada e ordenacao efetiva."""

    items: list[LeadResponse]
    total: int
    pagina: int
    limite: int
    total_paginas: int
    ordenacao: Literal["score_desc", "nome_asc", "recentes"]


class KanbanFiltros(BaseModel):
    """Selecao existente com paginas independentes, sem alterar o dominio."""

    model_config = ConfigDict(extra="forbid")
    busca: str | None = Field(default=None, max_length=200)
    cidade: str | None = Field(default=None, max_length=200)
    nivel: int | None = Field(default=None, ge=0, le=9)
    status_lead: StatusLead | None = None
    min_score: float = Field(default=0, ge=0, allow_inf_nan=False)
    ordenacao: Literal["score_desc", "nome_asc", "recentes"] = "score_desc"
    limite: int = Field(default=25, ge=1, le=100)
    pagina_novo: int = Field(default=1, ge=1)
    pagina_contatado: int = Field(default=1, ge=1)
    pagina_em_conversa: int = Field(default=1, ge=1)
    pagina_proposta: int = Field(default=1, ge=1)
    pagina_fechado: int = Field(default=1, ge=1)
    pagina_perdido: int = Field(default=1, ge=1)
    pagina_inconsistentes: int = Field(default=1, ge=1)

    @field_validator("busca", "cidade")
    @classmethod
    def normalizar_texto_filtro(cls, valor: str | None) -> str | None:
        """Normaliza o mesmo texto utilizado pela selecao compartilhada."""
        return ExportacaoFiltros.normalizar_texto_filtro(valor)


class KanbanPaginaResponse(BaseModel):
    """Pagina reconciliada com o total real do conjunto selecionado."""

    items: list[LeadResponse]
    total: int
    pagina: int
    total_paginas: int


class KanbanColunaResponse(KanbanPaginaResponse):
    """Uma das seis etapas comerciais existentes."""

    status: StatusLead


class KanbanResponse(BaseModel):
    """Quadro completo em contagens, limitado por pagina apenas nos registros."""

    colunas: list[KanbanColunaResponse]
    inconsistencias: KanbanPaginaResponse
    total: int
    limite: int
    ordenacao: Literal["score_desc", "nome_asc", "recentes"]
