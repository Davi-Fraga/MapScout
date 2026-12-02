"""Servidor de teste isolado, sem carregar .env ou escrever no banco real."""

import argparse
import asyncio
import copy
import json
import os
import tempfile
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
import respx
import uvicorn


@contextmanager
def banco_preview(directory: Path) -> Iterator[str]:
    """Isola SQLite temporario ou schema PostgreSQL artificial de loopback."""
    url = os.environ.get("MAPSCOUT_PREVIEW_POSTGRES_URL")
    if not url:
        from mapscout.cli import main as cli_main

        database = (directory / "preview.db").resolve()
        if cli_main(["preparar-banco", "--arquivo", str(database)]) != 0:
            raise RuntimeError("Preparação explícita do preview falhou.")
        yield f"sqlite:///{database.as_posix()}"
        return
    from sqlalchemy import text
    from sqlalchemy.engine import make_url

    from mapscout.db.session import criar_engine, preparar_postgres_novo

    parsed = make_url(url)
    if (
        parsed.get_backend_name() != "postgresql"
        or parsed.host != "127.0.0.1"
        or parsed.port != 15437
        or bool(parsed.query)
        or any(name.upper().startswith("PG") for name in os.environ)
        or not (parsed.database or "").startswith("mapscout_")
    ):
        raise RuntimeError("Preview PostgreSQL exige fixture exclusiva em loopback.")
    schema = "preview_" + uuid4().hex
    os.environ["MAPSCOUT_POSTGRES_SCHEMA"] = schema
    os.environ["MAPSCOUT_POSTGRES_REVIEW_DATABASE"] = parsed.database or ""
    os.environ["MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT"] = "1"
    engine = criar_engine(url)
    preparar_postgres_novo(engine)
    del os.environ["MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT"]
    try:
        yield url
    finally:
        with engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


def main() -> None:
    """Inicia API e build React sobre um banco temporario com dados de teste."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ["MAPSCOUT_SCHEDULER"] = "desativado"
    with (
        tempfile.TemporaryDirectory(prefix="mapscout-preview-") as directory,
        banco_preview(Path(directory)) as database_url,
        ExitStack() as resources,
    ):
        os.environ["DATABASE_URL"] = database_url
        os.environ["MAPSCOUT_SECRET_KEY"] = "chave-exclusiva-do-preview-isolado"
        os.environ["MAPSCOUT_USERS"] = "preview:preview-local"
        from fastapi import Depends, Request
        from fastapi.responses import Response
        from sqlmodel import Session
        from starlette.middleware.base import (
            BaseHTTPMiddleware,
            RequestResponseEndpoint,
        )

        import mapscout.web.app as modulo_web
        from mapscout.db.models import Place, agora_utc
        from mapscout.db.repo import upsert_place
        from mapscout.export import gerar_conteudo_qualificado
        from mapscout.web.app import _engine, app, obter_sessao
        from mapscout.web.security import LoginLimiter

        resources.callback(_engine.dispose)

        class IsolarLoginTeste(BaseHTTPMiddleware):
            """Permite isolamento por teste somente neste servidor de loopback."""

            async def dispatch(
                self, request: Request, call_next: RequestResponseEndpoint
            ) -> Response:
                """Reseta janela no preview, sem rota equivalente em producao."""
                if (
                    request.url.path == "/__preview__/reset-login"
                    and request.method == "GET"
                ):
                    modulo_web.login_limiter = LoginLimiter()
                    return Response(status_code=204)
                return await call_next(request)

        app.add_middleware(IsolarLoginTeste)

        dependencia = Depends(obter_sessao)

        @app.post("/__preview__/contexto/{place_id}", include_in_schema=False)
        def alterar_contexto_preview(
            place_id: str, sessao: Session = dependencia
        ) -> Response:
            """Muda só fixtures conhecidas, sem depender de scheduler ou diagnóstico."""
            if place_id not in {"preview-32", "preview-42"}:
                return Response(status_code=404)
            place = sessao.get(Place, place_id)
            if place is None:
                return Response(status_code=404)
            place.enriquecido_em = agora_utc()
            sessao.add(place)
            sessao.commit()
            from mapscout.tasks.manager import gerenciador_tarefas

            gerenciador_tarefas.registrar_alteracoes({place_id})
            return Response(status_code=204)

        from preview_catalog import registrar_catalogo_preview

        registrar_catalogo_preview(app, obter_sessao)
        from preview_batches import registrar_lotes_preview

        registrar_lotes_preview(app, obter_sessao)
        from preview_processes import registrar_processos_preview

        registrar_processos_preview(app, obter_sessao)

        @app.get("/__preview__/export", include_in_schema=False)
        def exportar_preview(sessao: Session = dependencia) -> Response:
            """Testa o exportador real sem escrever o CSV global do painel legado."""
            conteudo, _ = gerar_conteudo_qualificado(sessao, gerar_abordagens=False)
            return Response(conteudo, media_type="text/csv")

        with Session(_engine) as sessao:
            for index in range(61):
                upsert_place(
                    sessao,
                    Place(
                        place_id=f"preview-{index}",
                        display_name=f"Empresa de teste {index:02d}",
                        cidade="Campinas" if index < 55 else "Santos",
                        presence_level=index % 10,
                        score=None if index % 3 == 0 else float(150 - index),
                        website_uri=(
                            f"https://www.doctoralia.com.br/empresa-{index}"
                            if index in (43, 44, 51, 52)
                            else None
                            if index % 10 == 0
                            else "https://example.com"
                        ),
                        rating=4.8,
                        national_phone_number=(
                            f"(11) 99999-00{index}" if index in (32, 41, 42) else None
                        ),
                        user_rating_count=80,
                        formatted_address=f"Rua de teste, {index + 1}",
                        primary_type_display_name="Empresa de teste",
                        presence_evidence=(
                            "Viewport ausente no HTML coletado (dado de teste)."
                            if index % 10 == 8
                            else None
                        ),
                        has_ssl=True if index % 10 == 8 else None,
                        has_mobile_viewport=False if index % 10 == 8 else None,
                        website_status_code=(
                            404
                            if index in (32, 42)
                            else 200
                            if index % 10 == 8
                            else None
                        ),
                        enriquecido_em=agora_utc() if index in (32, 42) else None,
                        copyright_year=2020 if index % 10 == 8 else None,
                        tech_detected="WordPress" if index % 10 == 8 else None,
                        emails="contato@example.com" if index % 10 == 8 else None,
                    ),
                )
            sessao.commit()
        import mapscout.tasks.manager as modulo_manager
        from mapscout.sources.places_api import ENDPOINT

        os.environ["GOOGLE_MAPS_API_KEY"] = "somente-preview-sem-rede"
        fixture = json.loads(
            (
                Path(__file__).parent.parent / "tests/fixtures/places_searchtext.json"
            ).read_text(encoding="utf-8")
        )

        async def responder(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.8)
            consulta = json.loads(request.content)["textQuery"]
            place = copy.deepcopy(fixture["places"][0])
            place["id"] = f"operacao-{consulta.split(' em ')[0]}"
            place["displayName"]["text"] = (
                f"Empresa operacional {consulta.split(' em ')[0]}"
            )
            place["websiteUri"] = None
            return httpx.Response(200, json={"places": [place]})

        async def enriquecer_controlado(
            places: list[Place],
            *,
            concorrencia: int,
            ao_progredir: Callable[[int, int], None],
        ) -> list[Place]:
            for index, place in enumerate(places):
                await asyncio.sleep(0.3)
                place.presence_evidence = (
                    "Evidencia controlada do preview, sem consulta externa."
                )
                place.enriquecido_em = agora_utc()
                ao_progredir(index + 1, len(places))
            return places

        import mapscout.tasks.scheduler as modulo_scheduler

        async def monitor_controlado(place: Place) -> Place:
            await asyncio.sleep(0.3)
            if place.place_id == "preview-12":
                raise RuntimeError("Falha individual simulada, sem rede externa")
            place.presence_evidence = "Reanalise controlada do monitor isolado."
            place.enriquecido_em = agora_utc()
            return place

        with (
            patch.object(modulo_manager, "enriquecer_lote", enriquecer_controlado),
            patch.object(modulo_scheduler, "enriquecer_place", monitor_controlado),
            respx.mock(assert_all_called=False) as mock,
        ):
            mock.post(ENDPOINT).mock(side_effect=responder)
            uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
