"""Texto deterministico por oportunidade, sem usar gerador ou AiCache legados."""

import hashlib
import json

from mapscout.ai.schemas import AbordagemLead
from mapscout.db.models import Place
from mapscout.opportunities.destinations import LIMITES_DESTINO, TIPOS, detectar_destino
from mapscout.opportunities.mobile import (
    FATO_MOBILE,
    LIMITES_MOBILE,
    TIPO_MOBILE,
    elegivel_mobile,
)
from mapscout.opportunities.rules import elegivel, fingerprint

GENERATOR_VERSION = "opportunity-v3"


def hash_abordagem(
    place: Place, oportunidade_id: int, tipo: str = "revisao_link_http404"
) -> str:
    """Versiona todos os inputs usados no texto, validacao e contato."""
    dados = [
        GENERATOR_VERSION,
        tipo,
        oportunidade_id,
        fingerprint(place),
        place.display_name,
        place.emails,
        place.national_phone_number,
    ]
    return hashlib.sha256(json.dumps(dados, ensure_ascii=False).encode()).hexdigest()


def gerar_abordagem_oportunidade(
    place: Place, tipo: str = "revisao_link_http404"
) -> AbordagemLead:
    """Produz pergunta fundamentada em registro historico, sem promessas ou envio."""
    valido = (
        elegivel(place)
        if tipo == "revisao_link_http404"
        else (
            elegivel_mobile(place)
            if tipo == TIPO_MOBILE
            else detectar_destino(place.website_uri) == tipo
        )
    )
    if not valido:
        raise ValueError("Evidencias insuficientes ou contraditorias.")
    return _texto(place, tipo)


def _texto(place: Place, tipo: str) -> AbordagemLead:
    if tipo == TIPO_MOBILE:
        limites = " ".join(LIMITES_MOBILE)
        mensagem = (
            f"Ola, equipe da {place.display_name}. {FATO_MOBILE} {limites} "
            f"O endereco {place.website_uri} ainda e o correto? Se fizer sentido, "
            "posso ajudar a verificar a configuracao e a navegacao mobile."
        )
        return AbordagemLead(
            gancho_comercial="Possivel verificacao do sinal mobile registrado",
            justificativa=f"{FATO_MOBILE} {limites}",
            mensagem_whatsapp=mensagem,
            mensagem_email=(
                "Assunto: Verificacao do sinal mobile registrado\n\n" + mensagem
            )
            if place.emails
            else None,
        )
    if tipo != "revisao_link_http404":
        if tipo not in TIPOS:
            raise ValueError("Evidencias insuficientes ou contraditorias.")
        fato = TIPOS[tipo]
        limites = " ".join(LIMITES_DESTINO)
        mensagem = (
            f"Ola, equipe da {place.display_name}. {fato} {limites} "
            "Qual endereco voces preferem divulgar? Se fizer sentido, posso ajudar "
            "a verificar o destino cadastrado, sem compromisso de contratacao."
        )
        return AbordagemLead(
            gancho_comercial="Possivel revisao do destino cadastrado, a confirmar",
            justificativa=f"{fato} {limites}",
            mensagem_whatsapp=mensagem,
            mensagem_email=f"Assunto: Confirmacao do endereco cadastrado\n\n{mensagem}"
            if place.emails
            else None,
        )
    fato = "O cadastro deste lead registra uma resposta HTTP 404 na analise do site."
    limites = (
        "Esse registro e historico; a URL analisada e a situacao atual "
        "nao estao comprovadas."
    )
    mensagem = (
        f"Ola, equipe da {place.display_name}. {fato} {limites} "
        f"O endereco {place.website_uri} ainda e o correto? "
        "Se fizer sentido, posso ajudar a verificar o link ou a pagina, "
        "sem compromisso de contratacao."
    )
    return AbordagemLead(
        gancho_comercial="Possivel revisao de link ou pagina, a confirmar",
        justificativa=f"{fato} {limites}",
        mensagem_whatsapp=mensagem,
        mensagem_email=f"Assunto: Confirmacao do endereco do site\n\n{mensagem}"
        if place.emails
        else None,
    )


def validar_abordagem_oportunidade(
    abordagem: AbordagemLead,
    place: Place,
    tipo: str = "revisao_link_http404",
    *,
    tipos_avaliados: list[str] | None = None,
) -> bool:
    """Valida todos os textos contra a saida canonica permitida para os fatos."""
    try:
        if tipos_avaliados is not None:
            return tipo in tipos_avaliados and abordagem == _texto(place, tipo)
        return abordagem == gerar_abordagem_oportunidade(place, tipo)
    except ValueError:
        return False
