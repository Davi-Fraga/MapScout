"""Contratos tipados de evidencia, avaliacao e oportunidade do primeiro corte."""

from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    model_validator,
)

from mapscout.opportunities.process_evidence import (
    HUMAN_RULES_VERSION,
    HumanProcessSnapshot,
)

RULES_VERSION = "opportunities-v3"
SCHEMAS = {"http404-v1": 1, "opportunities-v2": 2, "opportunities-v3": 3}
TIPO = "revisao_link_http404"
LIMITACOES = [
    "O HTTP 404 e um registro historico; a situacao atual e desconhecida.",
    "Nao ha URL final comprovada nem garantia de que a URL atual foi a analisada.",
    "O timestamp de enriquecimento nao comprova a data da requisicao HTTP.",
    "Causa, impacto, interesse e necessidade de contratacao nao foram confirmados.",
]


class Evidence(BaseModel):
    """Referencia a um campo local sem fabricar proveniencia de coleta."""

    model_config = ConfigDict(extra="forbid")
    campo: str
    valor: StrictBool | StrictStr | StrictInt | None
    origem: Literal["cadastro_local"] = "cadastro_local"
    estado: Literal["registrado", "desconhecido"]
    observado_em: datetime | None = None


class AssessmentSnapshot(BaseModel):
    """Decisao pura e evidencias minimas, sem HTML ou dado comercial sensivel."""

    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1, 2, 3] = 1
    resultado: Literal["avaliado", "insuficiente", "inconclusivo"]
    motivo: str
    evidencias: list[Evidence]
    limitacoes: list[str] = Field(default_factory=lambda: list(LIMITACOES))
    tipos: list[str] = Field(default_factory=list)
    familias: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validar_booleanos(self) -> "AssessmentSnapshot":
        """Preserva contratos antigos e impede flag mobile como inteiro/string."""
        for evidencia in self.evidencias:
            if self.schema_version < 3 and isinstance(evidencia.valor, bool):
                raise ValueError("Booleano requer snapshot schema3.")
            if (
                evidencia.campo == "has_mobile_viewport"
                and evidencia.valor is not None
                and not isinstance(evidencia.valor, bool)
            ):
                raise ValueError("Viewport requer booleano ou null.")
        return self


class OpportunityResponse(BaseModel):
    """Hipotese comercial, distinta do fato e da necessidade comprovada."""

    id: int
    tipo: str = "revisao_link_http404"
    familia: str = "revisao_tecnica"
    servico_id: str = "revisao_link"
    fato: str = "O cadastro deste lead registra HTTP 404 na analise do site."
    inferencia: str = "O destino cadastrado pode justificar uma revisao, a confirmar."
    confianca: Literal["limitada"] = "limitada"
    motivo_confianca: str = "Sem comprovante da URL analisada ou da situacao atual."
    servico: str = "Revisao de link ou pagina do site"


class AssessmentResponse(BaseModel):
    """Estado reconstruido do banco, inclusive apos restart."""

    estado: Literal["nunca_avaliado", "atual", "obsoleta", "incompativel"]
    id: int | None = None
    criado_em: datetime | None = None
    autor: str | None = None
    rules_version: str | None = None
    snapshot: AssessmentSnapshot | HumanProcessSnapshot | None = None
    oportunidades: list[OpportunityResponse] = Field(default_factory=list)


def ler_snapshot(
    versao: str, conteudo: str
) -> AssessmentSnapshot | HumanProcessSnapshot:
    """Exige par versao/schema conhecido, preservando historico sem reinterpretacao."""
    if versao == HUMAN_RULES_VERSION:
        return HumanProcessSnapshot.model_validate_json(conteudo)
    esperado = SCHEMAS.get(versao)
    snapshot = AssessmentSnapshot.model_validate_json(conteudo)
    if esperado is None or snapshot.schema_version != esperado:
        raise ValueError("Versao/schema incompatível.")
    return snapshot
