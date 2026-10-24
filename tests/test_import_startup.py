"""Regressoes de importacao, sem lifespan e com I/O descartavel controlado.

Executar isoladamente com --noconftest e -p no:cacheprovider. A fixture local
tambem impede a fixture homonima compartilhada de importar app no processo pai.
Os tres antigos xfails agora sao regressoes normais, sem preparacao implicita.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]

# O hook precede as importacoes de terceiros. Nao executa lifespan/TestClient.
PROBE = r"""
import importlib
import json
import os
import socket
import sqlite3
import sys
import traceback
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

# urllib3 testa IPv6 fazendo bind ao importar requests/tldextract. Desabilitar
# essa sondagem no probe evita ate esse bind local, sem liberar rede externa.
socket.has_ipv6 = False

root = Path.cwd().resolve()
database = (root / sys.argv[2]).resolve()
action = sys.argv[1]
connections = []
statements = []
violations = []

def deny(label):
    violations.append(label)
    raise RuntimeError("Operacao proibida no probe: " + label)

def inside(value):
    if isinstance(value, int):
        return
    if not Path(os.fsdecode(value)).resolve().is_relative_to(root):
        deny("filesystem")

def audit(event, args):
    if event == "open":
        path, mode, flags = args
        if not isinstance(path, int):
            name = Path(os.fsdecode(path)).name
            if name == ".env" or name.startswith(".env."):
                deny("dotenv")
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            inside(path)
    elif event in {"os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.truncate"}:
        inside(args[0])
    elif event in {"os.rename", "os.link", "os.symlink"}:
        inside(args[0])
        inside(args[1])
    elif event == "sqlite3.connect":
        value = os.fsdecode(args[0])
        if value.startswith("file:"):
            value = url2pathname(urlsplit(value).path)
        candidate = Path(value).resolve()
        preview = (action == "preview" and candidate.is_relative_to(root)
                   and candidate.parent.name.startswith("mapscout-preview-")
                   and candidate.name == "preview.db")
        if candidate != database and not preview:
            deny("sqlite_destination")
        connections.append(str(database))
    elif event in {
        "socket.connect", "socket.bind", "socket.sendto", "socket.getaddrinfo",
        "socket.gethostbyname", "socket.gethostbyaddr",
        "subprocess.Popen", "os.system", "os.fork", "os.posix_spawn",
        "sqlite3.load_extension",
    }:
        deny(event)

sys.addaudithook(audit)

# O evento connect/handle ocorre antes de Connection.__init__ terminar no 3.12.
# Instalar o observador depois de connect retornar, mantendo a conexao real.
original_connect = sqlite3.connect
def connect(*args, **kwargs):
    connection = original_connect(*args, **kwargs)
    connection.set_trace_callback(statements.append)
    def authorize(action, arg1, arg2, database_name, trigger):
        if action == sqlite3.SQLITE_ATTACH:
            deny("sqlite_attach")
        return sqlite3.SQLITE_OK
    connection.set_authorizer(authorize)
    return connection
sqlite3.connect = connect
sqlite3.dbapi2.connect = connect

# Sentinelas anteriores a web.app: barram servicos mesmo sem acesso a rede.
import asyncio
import threading
from contextlib import ExitStack
from unittest.mock import patch

def service(*args, **kwargs):
    deny("service")

targets = [
    "apscheduler.schedulers.asyncio.AsyncIOScheduler.__init__",
    "mapscout.tasks.scheduler.iniciar_agendador",
    "mapscout.tasks.scheduler.obter_agendador",
    "mapscout.tasks.manager.TaskManager.iniciar_avaliacao_local",
    "mapscout.tasks.manager.TaskManager.iniciar_varredura",
    "mapscout.tasks.manager.TaskManager.iniciar_enriquecimento",
    "mapscout.collect.runner.varrer",
    "mapscout.enrichment.service.enriquecer_place",
    "mapscout.enrichment.service.enriquecer_lote",
    "mapscout.sources.places_api.buscar_texto",
    "uvicorn.run",
    "uvicorn.Server.run",
]
error_type = None
error_message = None
error_trace = None
openapi = False
scheduler_absent = False
manager_idle = False
preview_count = None
preview_context_changed = False
with ExitStack() as stack:
    stack.enter_context(patch.object(threading.Thread, "start", service))
    stack.enter_context(patch.object(asyncio, "create_task", service))
    for target in targets:
        stack.enter_context(patch(target, service))
    try:
        if action == "guard-network":
            # Exercita o hook sem criar socket, inclusive em sandbox sem sockets.
            sys.audit("socket.connect", None, ("127.0.0.1", 9))
        elif action == "guard-write":
            with (root.parent / "forbidden-probe-output").open("w") as output:
                output.write("must not happen")
        elif action == "guard-sqlite":
            sqlite3.connect(root / "forbidden.sqlite")
        elif action == "guard-service":
            import mapscout.tasks.scheduler as scheduler
            scheduler.iniciar_agendador()
        elif action in {"prepare", "prepare-module"}:
            import io
            from contextlib import redirect_stdout
            with redirect_stdout(io.StringIO()):
                if action == "prepare-module":
                    import runpy
                    sys.argv = [
                        "mapscout", "preparar-banco", "--arquivo", str(database)
                    ]
                    try:
                        runpy.run_module("mapscout.cli", run_name="__main__")
                    except SystemExit as error:
                        if error.code != 0:
                            raise RuntimeError("CLI por modulo falhou")
                else:
                    from mapscout.cli import main
                    if main(["preparar-banco", "--arquivo", str(database)]) != 0:
                        raise RuntimeError("Preparacao explicita falhou")
        elif action == "preview":
            import io
            from contextlib import redirect_stdout
            def inspect_preview(app, **kwargs):
                global openapi, scheduler_absent, manager_idle, preview_count
                global preview_context_changed
                import mapscout.web.app as web
                import mapscout.tasks.scheduler as scheduler
                from sqlalchemy import text
                from mapscout.db.readiness import validar_banco_preparado
                validar_banco_preparado(web._engine)
                if web.SCHEDULER_ATIVADO:
                    raise RuntimeError("Preview herdou ativacao do scheduler")
                with web._engine.connect() as connection:
                    preview_count = connection.execute(
                        text("SELECT COUNT(*) FROM places")
                    ).scalar_one()
                from sqlmodel import Session
                from mapscout.db.models import Place
                route = next(
                    r for r in app.routes
                    if getattr(r, "path", "") == "/__preview__/contexto/{place_id}"
                )
                with Session(web._engine) as session:
                    place = session.get(Place, "preview-42")
                    before = place.enriquecido_em
                    if route.endpoint("fora-da-fixture", session).status_code != 404:
                        raise RuntimeError("Preview aceitou identificador desconhecido")
                    if route.endpoint("preview-42", session).status_code != 204:
                        raise RuntimeError("Mudanca de contexto artificial falhou")
                    session.refresh(place)
                    preview_context_changed = place.enriquecido_em != before
                openapi = bool(app.openapi()["paths"])
                scheduler_absent = scheduler._agendador is None
                manager_idle = web.gerenciador_tarefas.status == "idle"
            stack.enter_context(patch("uvicorn.run", inspect_preview))
            import preview_frontend
            sys.argv = ["preview_frontend.py"]
            with redirect_stdout(io.StringIO()):
                preview_frontend.main()
        else:
            stack.enter_context(patch("mapscout.db.session.preparar_banco", service))
            stack.enter_context(patch("mapscout.db.session.criar_tabelas", service))
            module = importlib.import_module("mapscout.web.app")
            openapi = module.app.openapi()["info"]["title"].startswith("MapScout")
            import mapscout.tasks.scheduler as scheduler
            scheduler_absent = scheduler._agendador is None
            manager_idle = module.gerenciador_tarefas.status == "idle"
            module._engine.dispose()
    except Exception as error:
        error_type = type(error).__name__
        error_message = str(error)
        error_trace = traceback.format_exc()

print(json.dumps(dict(
    connections=connections, statements=statements, violations=violations,
    error_type=error_type, error_message=error_message, error_trace=error_trace,
    openapi=openapi,
    scheduler_absent=scheduler_absent, manager_idle=manager_idle,
    preview_count=preview_count,
    preview_context_changed=preview_context_changed,
)))
"""


@pytest.fixture(autouse=True)
def api_key_falsa() -> None:
    """Substitui a fixture global que importaria FastAPI fora das sentinelas."""


def probe(
    directory: Path,
    *,
    action: str = "import",
    invalid_interface: bool = False,
    review_mode: str = "desativado",
    scheduler_value: str | None = None,
) -> dict[str, Any]:
    """Importa em processo novo com ambiente sem secrets herdados e cwd isolado."""
    env = {
        key: os.environ[key]
        for key in ("SYSTEMROOT", "WINDIR", "PATH")
        if key in os.environ
    }
    filename = (
        "artificial.sqlite"
        if review_mode == "desativado"
        else "piloto-artificial.sqlite"
    )
    env.update(
        PYTHONPATH=os.pathsep.join((str(ROOT / "src"), str(ROOT / "scripts"))),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHON_DOTENV_DISABLED="1",
        DATABASE_URL=f"sqlite:///{(directory / filename).as_posix()}",
        MAPSCOUT_MODO_REVISAO=review_mode,
        MAPSCOUT_INTERFACE_PRINCIPAL="invalida" if invalid_interface else "legado",
        MAPSCOUT_SECRET_KEY="artificial-import-probe-only",
        MAPSCOUT_USERS="artificial:import-probe-only",
        HOME=str(directory),
        USERPROFILE=str(directory),
        XDG_CACHE_HOME=str(directory),
        TLDEXTRACT_CACHE=str(directory / "suffix-cache"),
        TMPDIR=str(directory),
        TMP=str(directory),
        TEMP=str(directory),
    )
    if scheduler_value is not None:
        env["MAPSCOUT_SCHEDULER"] = scheduler_value
    completed = subprocess.run(
        [sys.executable, "-B", "-c", PROBE, action, filename],
        cwd=directory,
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    if completed.returncode != 0:
        pytest.fail(f"Probe falhou fora do contrato: {completed.stderr}")
    try:
        result: dict[str, Any] = json.loads(completed.stdout)
    except (ValueError, TypeError):
        pytest.fail(f"Probe nao retornou JSON: {completed.stderr}")
    if not action.startswith("guard-") and result["violations"]:
        pytest.fail(f"Violacao de isolamento: {result['error_trace']}")
    invalid_scheduler = scheduler_value not in {None, "ativado", "desativado"}
    if (
        not action.startswith("guard-")
        and not invalid_interface
        and not invalid_scheduler
    ):
        if result["error_type"] is not None:
            pytest.fail(f"Falha inesperada: {result['error_message']}")
        if action not in {"prepare", "prepare-module"} and not all(
            result[k] for k in ("openapi", "scheduler_absent", "manager_idle")
        ):
            pytest.fail(
                "Importacao nao preservou OpenAPI/scheduler ausente/manager idle"
            )
    return result


def legacy_database(directory: Path) -> Path:
    """Cria schema antigo minimo e controles artificiais, sem importar o projeto."""
    database = directory / "artificial.sqlite"
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript(
            "CREATE TABLE places (place_id TEXT PRIMARY KEY, display_name TEXT, "
            "website_uri TEXT, presence_level INTEGER, score REAL, status_lead TEXT);"
            "CREATE TABLE sentinel (value TEXT);"
            "INSERT INTO sentinel VALUES ('preservar-artificial');"
        )
        connection.executemany(
            "INSERT INTO places VALUES (?, 'ARTIFICIAL', ?, ?, 0, 'contatado')",
            [
                ("sem-url", None, None),
                ("url-vazia", "", None),
                ("com-url", "https://example.invalid", None),
                ("nivel-existente", None, 4),
            ],
        )
        connection.commit()
    return database


def test_import_disponibiliza_openapi_sem_sqlite(tmp_path: Path) -> None:
    result = probe(tmp_path)
    assert result["openapi"] is True
    assert result["connections"] == []
    assert result["statements"] == []
    assert list(tmp_path.iterdir()) == []


def test_import_nao_migra_schema_nem_normaliza_dados(tmp_path: Path) -> None:
    database = legacy_database(tmp_path)
    before = database.read_bytes()
    result = probe(tmp_path)
    assert database.read_bytes() == before
    assert result["connections"] == result["statements"] == []
    with closing(sqlite3.connect(database)) as connection:
        columns = {r[1] for r in connection.execute("PRAGMA table_info(places)")}
        rows = dict(connection.execute("SELECT place_id, presence_level FROM places"))
        assert connection.execute("SELECT value FROM sentinel").fetchone() == (
            "preservar-artificial",
        )
        assert connection.execute(
            "SELECT COUNT(*) FROM places WHERE score = 0 AND status_lead = 'contatado'"
        ).fetchone() == (4,)
    assert "has_mobile_viewport" not in columns
    assert rows == {
        "sem-url": None,
        "url-vazia": None,
        "com-url": None,
        "nivel-existente": 4,
    }
    assert {p.name for p in tmp_path.iterdir()} == {"artificial.sqlite"}


def test_import_nao_reemite_update_em_banco_ja_preparado(tmp_path: Path) -> None:
    probe(tmp_path, action="prepare")
    database = tmp_path / "artificial.sqlite"
    before = database.read_bytes()
    result = probe(tmp_path)
    assert result["connections"] == result["statements"] == []
    assert database.read_bytes() == before


def test_dotenv_desabilitado_nao_e_lido(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        "MAPSCOUT_INTERFACE_PRINCIPAL=invalida\nDATABASE_URL=sqlite:///forbidden.sqlite\n",
        encoding="utf-8",
    )
    result = probe(tmp_path)
    assert result["violations"] == []
    assert {p.name for p in tmp_path.iterdir()} == {".env"}


def test_interface_invalida_recusa_antes_de_abrir_sqlite(tmp_path: Path) -> None:
    result = probe(tmp_path, invalid_interface=True)
    assert result["error_type"] == "ValueError"
    assert "MAPSCOUT_INTERFACE_PRINCIPAL" in result["error_message"]
    assert result["connections"] == []
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("action", "violation"),
    [
        ("guard-network", "socket.connect"),
        ("guard-write", "filesystem"),
        ("guard-sqlite", "sqlite_destination"),
        ("guard-service", "service"),
    ],
)
def test_sentinelas_barram_efeitos_antes_da_execucao(
    tmp_path: Path, action: str, violation: str
) -> None:
    result = probe(tmp_path, action=action)
    assert result["error_type"] == "RuntimeError"
    assert result["violations"] == [violation]
    assert result["connections"] == []
    assert list(tmp_path.iterdir()) == []


def test_contrato_import_nao_cria_banco(tmp_path: Path) -> None:
    probe(tmp_path)
    assert not (tmp_path / "artificial.sqlite").exists()


def test_contrato_import_preserva_banco_antigo(tmp_path: Path) -> None:
    database = legacy_database(tmp_path)
    before = database.read_bytes()
    probe(tmp_path)
    assert database.read_bytes() == before


def test_contrato_import_nao_conecta_banco_preparado(tmp_path: Path) -> None:
    probe(tmp_path, action="prepare")
    result = probe(tmp_path)
    assert result["connections"] == []


def test_preview_prepara_e_semeia_sem_iniciar_servidor(tmp_path: Path) -> None:
    result = probe(tmp_path, action="preview", scheduler_value="ativado")
    assert result["preview_count"] == 61
    assert result["preview_context_changed"] is True
    assert list(tmp_path.iterdir()) == []


def test_cli_por_modulo_prepara_explicitamente(tmp_path: Path) -> None:
    result = probe(tmp_path, action="prepare-module")
    assert result["connections"]
    assert {p.name for p in tmp_path.iterdir()} == {"artificial.sqlite"}


@pytest.mark.parametrize("mode", ["consulta", "qualificacao"])
@pytest.mark.parametrize("scheduler_value", ["ativado", "desativado"])
def test_import_restrito_preserva_preflight_somente_leitura(
    tmp_path: Path, mode: str, scheduler_value: str
) -> None:
    probe(tmp_path, action="prepare", review_mode=mode)
    database = tmp_path / "piloto-artificial.sqlite"
    before = database.read_bytes()
    result = probe(tmp_path, review_mode=mode, scheduler_value=scheduler_value)
    assert result["connections"]  # Preflight do piloto é intencional e preservado.
    assert database.read_bytes() == before
    assert not any(
        sql.lstrip()
        .upper()
        .startswith(("CREATE", "ALTER", "UPDATE", "INSERT", "DELETE"))
        for sql in result["statements"]
    )


@pytest.mark.parametrize("value", ["", "ATIVADO", "ativado ", "true"])
def test_scheduler_invalido_recusa_import_antes_de_conectar(
    tmp_path: Path, value: str
) -> None:
    result = probe(tmp_path, scheduler_value=value)
    assert result["error_type"] == "ValueError"
    assert "MAPSCOUT_SCHEDULER" in result["error_message"]
    assert result["connections"] == []
    assert list(tmp_path.iterdir()) == []


def test_import_opt_in_nao_inicia_scheduler(tmp_path: Path) -> None:
    result = probe(tmp_path, scheduler_value="ativado")
    assert result["scheduler_absent"] is True
    assert result["connections"] == []
    assert list(tmp_path.iterdir()) == []
