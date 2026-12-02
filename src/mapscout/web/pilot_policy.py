"""Isolamento tecnico por metodo e rota, sem alterar regras de oportunidades."""

import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

from fastapi.routing import _EffectiveRouteContext, _IncludedRouter
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlmodel import SQLModel
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import BaseRoute, Match
from starlette.types import ASGIApp, Receive, Scope, Send

from mapscout.config import ModoRevisao

READ_ROUTES = frozenset(
    {
        "/health",
        "/api/v1/sessao",
        "/api/v1/oportunidades",
        "/api/v1/leads/{place_id}",
        "/api/v1/leads/{place_id}/oportunidades",
        "/api/v1/leads/{place_id}/oportunidades/historico",
        "/api/v1/oportunidades/{id}/acompanhamento",
        "/api/v1/leads/{place_id}/relatos",
        "/api/v1/relatos/{id}",
        "/api/v1/relatos/{id}/historico",
        "/api/v1/relatos/{id}/avaliacao",
    }
)
AUTH_ROUTES = frozenset({"/api/v1/login", "/api/v1/logout"})
REVIEW_ROUTE = "/api/v1/oportunidades/{id}/revisoes"
OVERRIDE_HEADERS = frozenset(
    {
        b"x-original-url",
        b"x-original-uri",
        b"x-rewrite-url",
        b"x-http-method-override",
        b"x-method-override",
        b"x-forwarded-prefix",
    }
)
SEGMENT = r"[A-Za-z0-9_-]+"
SPA_PATH = re.compile(rf"/app/(?:login|oportunidades|leads/{SEGMENT})\Z")
ASSET_PATH = re.compile(
    r"/app/assets/[A-Za-z0-9_.-]+\.(?:js|css|png|jpg|jpeg|webp|svg|ico|woff2)\Z"
)

RESIDUAL_CHECKS = (
    "SELECT 1 FROM search_jobs WHERE estado NOT IN "
    "('completed','failed','cancelled') LIMIT 1",
    "SELECT 1 FROM opportunity_evaluation_batches WHERE estado NOT IN "
    "('concluido','parcialmente_concluido','falhou','interrompido',"
    "'nao_admitido') LIMIT 1",
    "SELECT 1 FROM opportunity_evaluation_batch_items "
    "WHERE estado = 'pendente' LIMIT 1",
)


def validar_banco_revisao(modo: ModoRevisao) -> None:
    """Recusa banco ambiguo ou residual antes de preparar schema ou dados."""
    if modo == "desativado":
        return
    if os.environ.get("PYTHON_DOTENV_DISABLED") != "1":
        raise RuntimeError("Revisao exige .env desabilitado antes da importacao.")
    if not os.environ.get("MAPSCOUT_SECRET_KEY") or not os.environ.get(
        "MAPSCOUT_USERS"
    ):
        raise RuntimeError("Revisao exige autenticacao propria definida no ambiente.")
    bruto = os.environ.get("DATABASE_URL", "")
    from mapscout.db.session import normalizar_database_url

    url = make_url(normalizar_database_url(bruto))
    if url.get_backend_name() == "postgresql":
        from mapscout.db.session import criar_engine, validar_schema_postgres

        engine = criar_engine(bruto)
        try:
            with engine.connect() as conn, conn.begin():
                conn.execute(text("SET TRANSACTION READ ONLY"))
                validar_schema_postgres(conn)
                if any(conn.execute(text(sql)).first() for sql in RESIDUAL_CHECKS):
                    raise RuntimeError(
                        "Revisao recusada: trabalhos residuais no banco."
                    )
        finally:
            engine.dispose()
        return
    database = url.database or ""
    path = Path(database)
    if (
        url.drivername != "sqlite"
        or url.query
        or not path.is_absolute()
        or not path.name.startswith("piloto-")
        or path.is_symlink()
        or not path.is_file()
        or path.stat().st_nlink != 1
    ):
        raise RuntimeError("Revisao exige SQLite absoluto exclusivo preparado offline.")
    if os.name != "nt" and any(p.stat().st_mode & 0o077 for p in (path, path.parent)):
        raise RuntimeError("Diretorio/banco de revisao devem ter permissoes restritas.")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("Banco de revisao sem integridade.")
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise RuntimeError("Banco de revisao possui referencias invalidas.")
        for table in SQLModel.metadata.sorted_tables:
            columns = {r[1] for r in db.execute(f'PRAGMA table_info("{table.name}")')}
            if not set(table.columns.keys()).issubset(columns):
                raise RuntimeError("Schema de revisao requer preparacao offline.")
            expected_keys = {
                (fk.column.table.name, column.name, fk.column.name)
                for column in table.columns
                for fk in column.foreign_keys
            }
            actual_keys = {
                (r[2], r[3], r[4])
                for r in db.execute(f'PRAGMA foreign_key_list("{table.name}")')
            }
            if not expected_keys.issubset(actual_keys):
                raise RuntimeError("Schema de revisao possui FKs ausentes.")
        if any(db.execute(sql).fetchone() for sql in RESIDUAL_CHECKS):
            raise RuntimeError("Revisao recusada: trabalhos residuais no banco.")


def caminho_canonico(scope: Scope) -> bool:
    """Aceita somente caminho ASCII canonico, sem codificacao ou reescrita."""
    path = scope.get("path", "")
    raw = scope.get("raw_path", path.encode())
    try:
        decoded = raw.decode("ascii")
    except UnicodeError:
        return False
    return (
        decoded == path
        and "%" not in decoded
        and "\\" not in decoded
        and "//" not in decoded
        and not any(ord(c) <= 32 or ord(c) == 127 for c in decoded)
        and not any(p in {".", ".."} for p in decoded.split("/"))
        and not any(k.lower() in OVERRIDE_HEADERS for k, _v in scope.get("headers", []))
    )


def rotas_efetivas(
    routes: list[BaseRoute],
) -> Iterator[BaseRoute | _EffectiveRouteContext]:
    """Expande os routers lazy da versao fixada sem executar dependencias."""
    for route in routes:
        if isinstance(route, _IncludedRouter):
            yield from route.effective_route_contexts()
        else:
            yield route


class ReviewPolicyMiddleware:
    """Nega antes de dependencias e handlers usando a primeira rota efetiva."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        modo: ModoRevisao,
        routes: list[BaseRoute],
        frontend: Path,
    ) -> None:
        """Recebe o inventario real, sem criar rotas paralelas de dominio."""
        self.app = app
        self.modo = modo
        self.routes = routes
        self.frontend = frontend.resolve()

    def permitido(self, scope: Scope) -> bool:
        """Confronta metodo/template da rota realmente resolvida com allowlist."""
        method = scope["method"]
        for route in rotas_efetivas(self.routes):
            match, child = route.matches(scope)
            if match != Match.FULL:
                continue
            template = getattr(route, "path", "")
            identifier = child.get("path_params", {}).get("id")
            if "{id}" in template and not re.fullmatch(r"[1-9][0-9]*", str(identifier)):
                return False
            if method == "GET" and template in READ_ROUTES:
                return True
            if method == "POST" and template in AUTH_ROUTES:
                return True
            if method == "POST" and template == REVIEW_ROUTE:
                return self.modo == "qualificacao"
            if method == "GET" and template == "/app/{caminho:path}":
                path = scope["path"]
                if SPA_PATH.fullmatch(path):
                    return True
                asset = (self.frontend / path.removeprefix("/app/")).resolve()
                return bool(
                    ASSET_PATH.fullmatch(path)
                    and asset.is_relative_to(self.frontend)
                    and asset.is_file()
                )
            return False
        return False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Mantem modo normal intacto e recusa qualquer superficie nao listada."""
        if self.modo == "desativado":
            await self.app(scope, receive, send)
            return
        if scope["type"] == "lifespan":
            raise RuntimeError("Modo de revisao exige lifespan=off.")
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            return
        if (
            caminho_canonico(scope)
            and scope["method"] == "GET"
            and scope["path"] in {"/", "/app", "/login"}
        ):
            destination = (
                "/app/login" if scope["path"] == "/login" else "/app/oportunidades"
            )
            await RedirectResponse(destination, status_code=303)(scope, receive, send)
            return
        if not caminho_canonico(scope) or not self.permitido(scope):
            await JSONResponse(
                {
                    "detail": "Rota ou metodo fora do escopo desta instancia.",
                    "codigo": "revisao_rota_negada",
                },
                status_code=403,
            )(scope, receive, send)
            return
        await self.app(scope, receive, send)
