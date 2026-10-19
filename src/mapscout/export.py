"""Exportação de leads qualificados respeitando a blocklist de opt-out."""

from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from io import StringIO
from pathlib import Path
from typing import Any
from urllib.parse import quote

from sqlmodel import Session, col, select

from mapscout.ai.cache import obter_abordagem_cache
from mapscout.ai.client import gerar_rascunho_abordagem
from mapscout.db.models import Place
from mapscout.db.repo import esta_bloqueado
from mapscout.normalize.phone import normalizar_telefone
from mapscout.scoring import calcular_score_lead


def formatar_link_whatsapp(telefone: str | None, mensagem: str) -> str:
    """Monta link do WhatsApp no formato wa.me com mensagem pré-carregada."""
    if not telefone:
        return ""
    e164, _ = normalizar_telefone(telefone)
    if not e164:
        return ""
    numero_limpo = e164.removeprefix("+")
    texto_codificado = quote(mensagem)
    return f"https://wa.me/{numero_limpo}?text={texto_codificado}"


def exportar_leads_qualificados(
    sessao: Session,
    caminho_saida: str | Path,
    *,
    min_score: float = 0.0,
    categoria: str | None = None,
    cidade: str | None = None,
    formato: str = "csv",
) -> int:
    """Exporta leads qualificados respeitando estritamente a blocklist de opt-out."""
    conteudo, total = gerar_conteudo_qualificado(
        sessao,
        min_score=min_score,
        categoria=categoria,
        cidade=cidade,
        formato=formato,
    )
    destino = Path(caminho_saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(conteudo)
    return total


def gerar_conteudo_qualificado(
    sessao: Session,
    *,
    min_score: float = 0.0,
    categoria: str | None = None,
    cidade: str | None = None,
    formato: str = "csv",
    gerar_abordagens: bool = True,
) -> tuple[bytes, int]:
    """Gera o arquivo legado diretamente, sem compartilhar caminhos no servidor."""
    consulta = select(Place).order_by(col(Place.coletado_em).desc())
    if cidade:
        consulta = consulta.where(col(Place.cidade) == cidade)
    todos = list(sessao.exec(consulta).all())
    registros = construir_registros_exportacao(
        sessao,
        todos,
        min_score=min_score,
        categoria=categoria,
        gerar_abordagens=gerar_abordagens,
    )
    return serializar_exportacao(registros, formato=formato), len(registros)


class ConsentimentoError(ValueError):
    """Arquivo completo exige geracao faltante ainda nao autorizada."""


def construir_registros_exportacao(
    sessao: Session,
    places: Sequence[Place],
    *,
    min_score: float = 0.0,
    categoria: str | None = None,
    gerar_abordagens: bool = True,
    max_geracoes: int | None = None,
) -> list[dict[str, Any]]:
    """Monta as colunas atuais com bloqueio antes de qualquer abordagem/cache."""
    exportaveis: list[dict[str, Any]] = []
    geracoes = 0

    for place in places:
        # 1. Conformidade LGPD: checa a blocklist
        if esta_bloqueado(sessao, place) is not None:
            continue

        # 2. Score de oportunidade
        score = (
            place.score
            if place.score is not None
            else calcular_score_lead(place, categoria=categoria)
        )
        if score < min_score:
            continue

        # 3. Rascunho da abordagem
        abordagem = obter_abordagem_cache(sessao, place)
        if abordagem is None:
            if not gerar_abordagens or (
                max_geracoes is not None and geracoes >= max_geracoes
            ):
                raise ConsentimentoError("Existem abordagens sem cache valido.")
            abordagem = gerar_rascunho_abordagem(place, sessao=sessao)
            geracoes += 1
        link_whats = formatar_link_whatsapp(
            place.national_phone_number, abordagem.mensagem_whatsapp
        )

        registro = {
            "Nome": place.display_name,
            "Cidade": place.cidade or "",
            "Telefone": place.national_phone_number or "",
            "Nivel_Presenca": place.presence_level
            if place.presence_level is not None
            else "",
            "Diagnostico": place.presence_evidence or "",
            "Score": score,
            "Site": place.website_uri or "",
            "Avaliacao": place.rating or "",
            "Qtd_Avaliacoes": place.user_rating_count or 0,
            "Emails": place.emails or "",
            "Instagram": place.instagram_url or "",
            "Gancho_Comercial": abordagem.gancho_comercial,
            "Abordagem_WhatsApp": abordagem.mensagem_whatsapp,
            "Link_WhatsApp_Direto": link_whats,
        }
        exportaveis.append(registro)

    # Ordena pelo maior score (maior oportunidade primeiro)
    exportaveis.sort(key=lambda r: float(r["Score"]), reverse=True)

    return exportaveis


def serializar_exportacao(
    registros: list[dict[str, Any]], *, formato: str = "csv"
) -> bytes:
    """Serializa CSV/JSON com as colunas atuais, sem caminho ou arquivo global."""
    if formato.lower() == "json":
        return json.dumps(registros, ensure_ascii=False, indent=2).encode("utf-8")
    else:
        if not registros:
            campos = [
                "Nome",
                "Cidade",
                "Telefone",
                "Nivel_Presenca",
                "Diagnostico",
                "Score",
                "Site",
                "Avaliacao",
                "Qtd_Avaliacoes",
                "Emails",
                "Instagram",
                "Gancho_Comercial",
                "Abordagem_WhatsApp",
                "Link_WhatsApp_Direto",
            ]
        else:
            campos = list(registros[0].keys())

        buffer = StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=campos, delimiter=";")
        writer.writeheader()
        for linha in registros:
            # Spreadsheet programs interpret formula prefixes even in quoted CSV.
            writer.writerow(
                {
                    key: "'" + value
                    if isinstance(value, str)
                    and value.lstrip().startswith(("=", "+", "-", "@"))
                    else value
                    for key, value in linha.items()
                }
            )
        return buffer.getvalue().encode("utf-8-sig")
