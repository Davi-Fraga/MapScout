"""Politica de cookie compartilhada pelo login HTML e JSON."""

from fastapi import Response

from mapscout.auth import COOKIE_NAME


def definir_cookie_sessao(resposta: Response, token: str, seguro: bool) -> None:
    """Define a sessao HttpOnly com a mesma politica nos dois frontends."""
    resposta.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=30 * 86400,
        httponly=True,
        samesite="lax",
        secure=seguro,
    )
