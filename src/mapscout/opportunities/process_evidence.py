"""Contratos de relatos declarados, sem inferencia ou dados financeiros."""

import hashlib
import json
from datetime import UTC, date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

HUMAN_RULES_VERSION = "human-process-v1"
Service = Literal[
    "sistema_personalizado",
    "automacao_processo",
    "integracao_sistemas",
    "manutencao_evolucao",
]
SERVICES: dict[str, tuple[str, str, str]] = {
    "sistema_personalizado": (
        "sistemas_personalizados",
        "levantamento_sistema_sob_medida",
        "Levantamento de sistema personalizado",
    ),
    "automacao_processo": (
        "automacao_processos",
        "levantamento_automacao_tarefa",
        "Levantamento de automacao de processo",
    ),
    "integracao_sistemas": (
        "integracao_sistemas",
        "levantamento_integracao_fluxo",
        "Levantamento de integracao entre sistemas",
    ),
    "manutencao_evolucao": (
        "evolucao_sistema_existente",
        "levantamento_manutencao_evolucao",
        "Levantamento de manutencao/evolucao de sistema",
    ),
}
LIMITS = [
    "Informacao declarada pelo operador como relato da empresa, "
    "nao verificada automaticamente.",
    "O relato pode ser historico; a situacao atual precisa de verificacao humana.",
    "Viabilidade tecnica, interesse, orcamento e contratacao nao foram comprovados.",
    "Nao ha garantia de economia, melhoria, integracao disponivel "
    "ou demanda recorrente.",
]


class ProcessContent(BaseModel):
    """Sintese minima de uma necessidade, com desconhecidos explicitos."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    schema_version: Literal[1] = 1
    origem: Literal["relato_empresa"] = "relato_empresa"
    processo: str | None = Field(default=None, min_length=3, max_length=600)
    necessidade_relatada: str | None = Field(
        default=None, min_length=3, max_length=1000
    )
    servico_candidato: Service | None = None
    canal_fonte: Literal[
        "telefone", "email", "whatsapp", "presencial", "videoconferencia", "outro"
    ]
    relatado_em: date | None = None
    ferramentas: list[str] | None = Field(default=None, max_length=5)
    desconhecidos: list[
        Literal["escopo", "frequencia", "ferramentas", "viabilidade", "interesse"]
    ] = Field(default_factory=list, max_length=5)
    proxima_verificacao: str | None = Field(default=None, min_length=3, max_length=600)
    tarefa_repetitiva: StrictBool | None = None
    intervencao_manual: StrictBool | None = None
    ferramenta_origem: str | None = Field(default=None, min_length=3, max_length=120)
    ferramenta_destino: str | None = Field(default=None, min_length=3, max_length=120)
    transferencia_ou_retrabalho: str | None = Field(
        default=None, min_length=3, max_length=600
    )
    sistema_existente: str | None = Field(default=None, min_length=3, max_length=200)
    demanda_relatada: str | None = Field(default=None, min_length=3, max_length=600)
    demanda_recorrente: StrictBool | None = None
    contradicao_identificada: str | None = Field(
        default=None, min_length=3, max_length=600
    )

    @field_validator("schema_version", mode="before")
    @classmethod
    def validar_schema(cls, value: object) -> object:
        """Exige versao numerica conhecida sem tratar bool como inteiro."""
        if type(value) is not int or value != 1:
            raise ValueError("Schema incompatível.")
        return value

    @field_validator("ferramentas")
    @classmethod
    def validar_ferramentas(cls, value: list[str] | None) -> list[str] | None:
        """Mantem lista vazia diferente de ferramentas desconhecidas."""
        if value is None:
            return None
        result = [s.strip() for s in value]
        if any(not s or len(s) > 120 or any(ord(c) < 32 for c in s) for s in result):
            raise ValueError("Ferramentas invalidas.")
        return result

    @model_validator(mode="after")
    def validar_conteudo(self) -> Self:
        """Rejeita campos de outro servico e conteudo excessivo/invalido."""
        if not self.processo and not self.necessidade_relatada:
            raise ValueError("Processo ou necessidade obrigatorio.")
        grupos = {
            "automacao_processo": (self.tarefa_repetitiva, self.intervencao_manual),
            "integracao_sistemas": (
                self.ferramenta_origem,
                self.ferramenta_destino,
                self.transferencia_ou_retrabalho,
            ),
            "manutencao_evolucao": (
                self.sistema_existente,
                self.demanda_relatada,
                self.demanda_recorrente,
            ),
        }
        if any(
            k != self.servico_candidato and any(v is not None for v in values)
            for k, values in grupos.items()
        ):
            raise ValueError("Campos de outro servico.")
        encoded = self.model_dump_json()
        if len(encoded.encode()) > 8192 or any(
            ord(c) < 32 and c not in "\n\r\t" for c in encoded.replace("\\u", "")
        ):
            raise ValueError("Conteudo invalido.")
        for value in self.model_dump().values():
            if isinstance(value, str) and any(
                ord(c) < 32 and c not in "\n\r\t" for c in value
            ):
                raise ValueError("Controles invalidos.")
        return self


class ProcessRequest(BaseModel):
    """Intencao idempotente de criacao/correcao/anulacao, com autor no servidor."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    confirmar_declaracao: Literal[True]
    operacao: Literal["registrar", "corrigir", "anular"] = "registrar"
    alvo_id: int | None = Field(default=None, ge=1, strict=True)
    contexto: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    motivo: str | None = Field(default=None, min_length=3, max_length=2000)
    conteudo: ProcessContent | None = None

    @field_validator("confirmar_declaracao", mode="before")
    @classmethod
    def confirmar(cls, value: object) -> bool:
        """Exige consentimento booleano literal."""
        if value is not True:
            raise ValueError("Confirmacao obrigatoria.")
        return True

    @model_validator(mode="after")
    def validar_operacao(self) -> Self:
        """Exige ponta/contexto para revisar e conteudo somente quando adequado."""
        if (
            self.conteudo
            and self.conteudo.relatado_em
            and self.conteudo.relatado_em > datetime.now(UTC).date()
        ):
            raise ValueError("Data futura.")
        if self.operacao == "registrar":
            if (
                self.alvo_id is not None
                or self.contexto is not None
                or self.motivo is not None
            ):
                raise ValueError("Criacao nao aceita alvo/contexto/motivo.")
        elif self.alvo_id is None or self.contexto is None or self.motivo is None:
            raise ValueError("Revisao exige alvo/contexto/motivo.")
        if (self.operacao == "anular") != (self.conteudo is None):
            raise ValueError("Conteudo incompativel.")
        return self


class ProcessEvaluationRequest(BaseModel):
    """Avaliacao explicita de uma revisao imutavel."""

    model_config = ConfigDict(extra="forbid")
    revisao_id: int = Field(ge=1, strict=True)
    contexto: str = Field(pattern="^[a-f0-9]{64}$")
    confirmar: Literal[True]

    @field_validator("confirmar", mode="before")
    @classmethod
    def confirmar_bool(cls, value: object) -> bool:
        """Nao interpreta numeros como consentimento."""
        return ProcessRequest.confirmar(value)


class ProcessRecord(BaseModel):
    """Revisao ou barreira confirmada pelo servidor."""

    id: int
    place_id: str
    raiz_id: int | None
    alvo_id: int | None
    operacao: Literal["registrar", "corrigir", "anular", "nao_admitido"]
    request_id: UUID
    conteudo: ProcessContent | None
    motivo: str | None
    autor: str
    registrado_em: datetime
    contexto: str
    vigente: bool


class ProcessPage(BaseModel):
    """Pagina SQL de raizes ou revisoes, sem avaliar automaticamente."""

    items: list[ProcessRecord]
    total: int
    pagina: int
    paginas: int


class HumanEvidence(BaseModel):
    """Valor declarado, nunca apresentado como campo observado do cadastro."""

    model_config = ConfigDict(extra="forbid")
    campo: str
    valor: str | StrictBool | None
    origem: Literal["relato_empresa"] = "relato_empresa"
    estado: Literal["registrado", "desconhecido"]
    observado_em: datetime | None = None


class HumanProcessSnapshot(BaseModel):
    """Snapshot humano separado dos schemas tecnicos historicos."""

    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    origem: Literal["relato_empresa"] = "relato_empresa"
    raiz_id: int
    revisao_id: int
    conteudo: ProcessContent
    autor_relato: str
    registrado_em: datetime
    resultado: Literal["avaliado", "insuficiente", "inconclusivo"]
    motivo: str
    evidencias: list[HumanEvidence]
    limitacoes: list[str] = Field(default_factory=lambda: list(LIMITS))
    tipos: list[str] = Field(default_factory=list)
    familias: dict[str, str] = Field(default_factory=dict)

    @field_validator("schema_version", mode="before")
    @classmethod
    def validar_schema(cls, value: object) -> object:
        """Nao interpreta versao desconhecida ou booleana silenciosamente."""
        return ProcessContent.validar_schema(value)


def canonical_hash(value: object) -> str:
    """Hash de dados JSON canonicos, sem interpretacao do texto."""
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
