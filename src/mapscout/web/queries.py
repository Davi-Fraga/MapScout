"""Consultas compartilhadas pelos adaptadores HTML e JSON."""

from __future__ import annotations

from typing import Any, Literal

from sqlmodel import Session, col, func, select

from mapscout.db.models import Place
from mapscout.export import formatar_link_whatsapp
from mapscout.scoring import calcular_score_lead


def score_efetivo(place: Place) -> float:
    """Resolve o score existente sem persistir o calculo nem substituir zero."""
    return place.score if place.score is not None else calcular_score_lead(place)


def preparar_item_lead(sessao: Session, place: Place) -> dict[str, Any]:
    """Calcula score e gera link de contato direto para a listagem."""
    score = score_efetivo(place)
    link_whats = ""
    if place.national_phone_number:
        msg = (
            f"Olá! Vi a ficha de {place.display_name} no Google "
            "e gostaria de falar com o responsável."
        )
        link_whats = formatar_link_whatsapp(place.national_phone_number, msg)

    return {
        "place": place,
        "score": score,
        "link_whatsapp": link_whats,
    }


def resolver_nivel_presenca(place: Place) -> int | None:
    """Resolve o nível de presença considerando ausência de site cadastrado."""
    if place.presence_level is not None:
        return place.presence_level
    if not place.website_uri or not place.website_uri.strip():
        return 0
    return None


def filtrar_leads(
    sessao: Session,
    *,
    busca: str | None = None,
    cidade: str | None = None,
    nivel: int | None = None,
    status_lead: str | None = None,
    min_score: float = 0.0,
    pagina: int = 1,
    limite: int | None = 50,
    ordenacao: Literal["score_desc", "nome_asc", "recentes"] = "score_desc",
) -> tuple[list[dict[str, Any]], int]:
    """Filtra e pagina usando o mesmo score efetivo exibido na interface."""
    consulta = select(Place)

    if cidade and cidade.strip():
        consulta = consulta.where(col(Place.cidade) == cidade.strip())

    if status_lead and status_lead.strip():
        consulta = consulta.where(col(Place.status_lead) == status_lead.strip())

    if nivel is not None:
        if nivel == 0:
            cond_n0 = (
                (col(Place.presence_level) == 0)
                | (col(Place.website_uri) == None)  # noqa: E711
                | (col(Place.website_uri) == "")
            )
            consulta = consulta.where(cond_n0)
        else:
            consulta = consulta.where(col(Place.presence_level) == nivel)

    if busca and busca.strip():
        termo = f"%{busca.strip()}%"
        cond_busca = col(Place.display_name).ilike(termo) | col(
            Place.formatted_address
        ).ilike(termo)
        consulta = consulta.where(cond_busca)

    consulta = consulta.order_by(col(Place.coletado_em).desc(), col(Place.place_id))
    itens = [preparar_item_lead(sessao, p) for p in sessao.exec(consulta).all()]
    if min_score > 0:
        itens = [item for item in itens if item["score"] >= min_score]
    if ordenacao == "score_desc":
        itens.sort(key=lambda item: item["score"], reverse=True)
    elif ordenacao == "nome_asc":
        itens.sort(key=lambda item: item["place"].display_name.casefold())
    if limite is None:
        return itens, len(itens)
    offset = max(0, (pagina - 1) * limite)
    return itens[offset : offset + limite], len(itens)


def consultar_dashboard(sessao: Session) -> dict[str, int]:
    """Retorna as mesmas contagens utilizadas pelo painel legado."""
    total_leads = sessao.exec(select(func.count()).select_from(Place)).one()
    sem_site = sessao.exec(
        select(func.count())
        .select_from(Place)
        .where(
            (col(Place.presence_level) == 0)
            | (col(Place.website_uri) == None)  # noqa: E711
            | (col(Place.website_uri) == "")
        )
    ).one()
    site_fraco_ou_fora = sessao.exec(
        select(func.count())
        .select_from(Place)
        .where(col(Place.presence_level).in_([1, 2, 3, 4, 5, 6, 8]))
    ).one()
    em_prospeccao = sessao.exec(
        select(func.count())
        .select_from(Place)
        .where(col(Place.status_lead).in_(["contatado", "em_conversa", "proposta"]))
    ).one()

    return {
        "total_leads": total_leads,
        "sem_site": sem_site,
        "site_fraco_ou_fora": site_fraco_ou_fora,
        "em_prospeccao": em_prospeccao,
    }


def listar_cidades(sessao: Session) -> list[str]:
    """Lista as cidades existentes na base de leads."""
    cidades = list(
        sessao.exec(
            select(Place.cidade)
            .where(col(Place.cidade) != None, col(Place.cidade) != "")  # noqa: E711
            .distinct()
            .order_by(col(Place.cidade))
        ).all()
    )

    return [c for c in cidades if c]
