"""Contratos estritos de cobertura e recibos locais."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mapscout.web.schemas import BloqueioRequest, ExportacaoFiltros


class CoverageQuery(ExportacaoFiltros):
    """Reutiliza filtros da lista e valida IDs explicitos em modo separado."""

    place_ids: list[str] | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def validar_ids(self) -> Self:
        """Recusa duplicacao e controles sem normalizar IDs silenciosamente."""
        ids = self.place_ids
        if ids is not None and (
            len(set(ids)) != len(ids)
            or any(
                not p.strip()
                or p != p.strip()
                or len(p) > 200
                or any(ord(c) < 32 for c in p)
                for p in ids
            )
        ):
            raise ValueError("IDs invalidos ou duplicados.")
        return self


class BatchRequest(BloqueioRequest):
    """Intencao congelada e confirmada, nunca filtros dinamicos de execucao."""

    request_id: UUID
    place_ids: list[str] = Field(min_length=1, max_length=100)
    hash_previa: str = Field(pattern="^[a-f0-9]{64}$")
    rules_version: str = Field(max_length=100)

    @model_validator(mode="after")
    def validar_ids(self) -> Self:
        """Recusa duplicacao, controles e IDs vazios sem alterar a intencao."""
        if len(set(self.place_ids)) != len(self.place_ids) or any(
            not p.strip()
            or len(p) > 200
            or p != p.strip()
            or any(ord(c) < 32 for c in p)
            for p in self.place_ids
        ):
            raise ValueError("IDs invalidos ou duplicados.")
        return self


class CoverageItem(BaseModel):
    """Estado observado sem executar detectores."""

    place_id: str
    nome: str
    estado: Literal["atual", "nunca_avaliado", "obsoleta", "incompativel"]
    bloqueado: bool


class CoverageResponse(BaseModel):
    """Particoes por lead e limite explicito, sem promessa comercial."""

    rules_version: str
    total: int
    ausentes: list[str]
    contagens: dict[str, int]
    elegiveis: dict[str, int]
    executavel: bool
    limite: int = 100
    hash_previa: str | None
    items: list[CoverageItem]


class BatchItemResponse(BaseModel):
    """Recibo individual persistido, nunca sucesso presumido."""

    model_config = ConfigDict(from_attributes=True)
    place_id: str
    ordem: int
    estado: str
    assessment_id: int | None
    oportunidades: int
    encerrado_em: datetime | None


class BatchResponse(BaseModel):
    """Execucao persistida do autor autenticado com resultados paginados."""

    request_id: UUID
    estado: str
    processo_id: str
    rules_version: str
    iniciado_em: datetime
    encerrado_em: datetime | None
    total: int
    resolvidos: int
    contagens: dict[str, int]
    pagina: int
    paginas: int
    items: list[BatchItemResponse]
    leads_alterados: list[str] = Field(default_factory=list)
    oportunidades_afetadas: list[int] = Field(default_factory=list)
