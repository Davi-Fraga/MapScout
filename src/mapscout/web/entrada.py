"""Compatibilidade de bookmarks sem destinos externos ou regras de selecao novas."""

import re
from typing import Literal
from urllib.parse import parse_qs, urlencode

from fastapi import HTTPException, Request

from mapscout.web.schemas import ExportacaoFiltros
from mapscout.web.security import validar_formulario


class EntradaFiltros(ExportacaoFiltros):
    """Valida apenas os filtros existentes e o seletor visual legado."""

    modo: Literal["tabela", "kanban"] = "tabela"


def filtros_entrada(request: Request) -> EntradaFiltros:
    """Normaliza a query antiga com o contrato autoritativo dos filtros."""
    bruto = request.scope.get("query_string", b"")
    try:
        if len(bruto) > 4096 or re.search(rb"%(?![0-9a-fA-F]{2})", bruto):
            raise ValueError
        valores = parse_qs(
            bruto.decode("utf-8"), keep_blank_values=True, errors="strict"
        )
        if any(
            len(items) != 1 or any(ord(c) < 32 or ord(c) == 127 for c in items[0])
            for items in valores.values()
        ):
            raise ValueError
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Parametros de entrada invalidos.") from None
    dados: dict[str, object] = {key: items[0] for key, items in valores.items()}
    for key in ("nivel", "status_lead"):
        if dados.get(key) == "":
            dados[key] = None
    return validar_formulario(EntradaFiltros, dados)


def destino_react(filtros: EntradaFiltros) -> str:
    """Monta somente caminhos internos e query canonicalizada por Pydantic."""
    params = filtros.model_dump(
        mode="json", exclude={"modo"}, exclude_unset=True, exclude_none=True
    )
    caminho = "/app/kanban" if filtros.modo == "kanban" else "/app/leads"
    if not params and filtros.modo == "tabela":
        return "/app"
    # Pagina unica antiga nao representa a paginacao independente do Kanban.
    if filtros.modo == "kanban":
        params.pop("pagina", None)
    return caminho + ("?" + urlencode(params) if params else "")
