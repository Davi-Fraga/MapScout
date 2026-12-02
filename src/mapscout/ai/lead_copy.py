"""Texto permitido para abordagem geral, sem extrapolar o cadastro local."""

from mapscout.db.models import Place
from mapscout.web.security import url_externa_segura


def texto_ancorado(place: Place) -> tuple[str, str, str, str | None]:
    """Produz textos canonicos verificaveis sem executar diagnostico ou rede."""
    url = url_externa_segura(place.website_uri)
    if not place.website_uri or not place.website_uri.strip():
        fato = "Não há URL preenchida no campo de site do cadastro local."
        limite = "Isso não comprova ausência de site próprio."
    elif url:
        fato = f"O campo de site do cadastro local contém a URL: {url}."
        limite = (
            "O destino, a titularidade e o funcionamento atual não foram verificados. "
            "Esse endereço não comprova ausência de site próprio em outro endereço."
        )
    else:
        fato = "O campo de site local não permite apresentar um endereço seguro."
        limite = "É necessário conferir o cadastro; nenhum diagnóstico foi confirmado."
    limites = (
        f"{limite} Necessidade, interesse e impacto comercial permanecem desconhecidos."
    )
    cidade = f" em {place.cidade}" if place.cidade else ""
    mensagem = (
        f"Olá, equipe da {place.display_name}{cidade}. {fato} {limites} "
        "Qual endereço vocês preferem divulgar? Se fizer sentido, posso ajudar "
        "a verificar o cadastro, sem compromisso de contratação."
    )
    return (
        "Possível verificação do endereço cadastrado, a confirmar",
        f"{fato} {limites}",
        mensagem,
        f"Assunto: Confirmação do endereço cadastrado\n\n{mensagem}"
        if place.emails
        else None,
    )
