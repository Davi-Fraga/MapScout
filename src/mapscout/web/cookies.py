"""Politica de cookie compartilhada pelo login HTML e JSON."""

from fastapi import Request, Response

from mapscout.auth import COOKIE_NAME


def cookie_seguro(request: Request) -> bool:
    """Mantem Secure no ingresso HTTPS fixo mesmo com transporte interno HTTP."""
    return bool(request.scope.get("mapscout.public_origin")) or (
        request.url.scheme == "https"
    )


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
