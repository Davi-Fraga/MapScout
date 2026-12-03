"""Ingresso de origem fixa, independente dos headers de encaminhamento."""

from urllib.parse import urlsplit

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class PublicIngressMiddleware:
    """Restringe Host e marca somente no scope a origem publica configurada."""

    def __init__(self, app: ASGIApp, origin: str | None) -> None:
        """Recebe configuracao previamente validada, nunca um header do cliente."""
        self.app = app
        self.origin = origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Nega Host alternativo inclusive no healthcheck antes dos handlers."""
        if self.origin is not None and scope["type"] in {"http", "websocket"}:
            hosts = [
                value for name, value in scope["headers"] if name.lower() == b"host"
            ]
            if hosts != [urlsplit(self.origin).netloc.encode("ascii")]:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await JSONResponse(
                        {"detail": "Host nao autorizado."},
                        status_code=400,
                        headers={"Cache-Control": "no-store"},
                    )(scope, receive, send)
                return
            scope["mapscout.public_origin"] = self.origin
        await self.app(scope, receive, send)
