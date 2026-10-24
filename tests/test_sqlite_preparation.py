"""Preparação explícita: SQLite descartável, recusas e recursos liberados."""

from __future__ import annotations

import json
import os
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import SQLModel

from mapscout.cli import main
from mapscout.db import preparation
from mapscout.db.session import criar_engine

ROOT = Path(__file__).resolve().parents[1]
CLI_PROBE = r"""
import importlib.abc
import io
import json
import os
import socket
import sys
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from urllib.request import url2pathname
from urllib.parse import urlsplit

root = Path.cwd().resolve()
allowed = Path(sys.argv[1]).resolve()
violations = []
def deny(label):
    violations.append(label)
    raise RuntimeError(label)

class NoServices(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if any(fullname == p or fullname.startswith(p + ".") for p in (
            "mapscout.web.app", "mapscout.tasks", "uvicorn", "apscheduler",
        )):
            deny("service_import:" + fullname)
sys.meta_path.insert(0, NoServices())

def inside(path):
    if not isinstance(path, int):
        if not Path(os.fsdecode(path)).resolve().is_relative_to(root):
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
            parsed = urlsplit(value)
            value = url2pathname(parsed.path)
        if Path(value).resolve() != allowed:
            deny("sqlite_destination")
    elif event == "socket.bind":
        sock, address = args
        # urllib3 verifica suporte IPv6 com um bind efêmero exclusivamente local.
        # Permite apenas essa sondagem; binds, conexões e envios restantes seguem
        # bloqueados, e os subprocessos também rodam sem rota externa.
        if sock.family == socket.AF_INET6 and address == ("::1", 0):
            return
        deny(event)
    elif event in {
        "socket.connect", "socket.sendto", "socket.getaddrinfo",
        "socket.gethostbyname", "socket.gethostbyaddr", "subprocess.Popen",
        "os.system", "os.fork", "os.posix_spawn", "sqlite3.load_extension",
    }:
        deny(event)
sys.addaudithook(audit)

def profile(frame, event, arg):
    if (event == "call" and frame.f_code.co_name == "__init__"
            and frame.f_globals.get("__name__") == "fastapi.applications"):
        deny("fastapi_instance")
sys.setprofile(profile)

out, err = io.StringIO(), io.StringIO()
with redirect_stdout(out), redirect_stderr(err):
    from mapscout.cli import main
    try:
        code = main(json.loads(sys.argv[2]))
    except SystemExit as error:
        code = error.code
sys.setprofile(None)
print(json.dumps(dict(
    code=code, out=out.getvalue(), err=err.getvalue(), violations=violations,
    app_imported="mapscout.web.app" in sys.modules,
    fastapi_library_imported="fastapi" in sys.modules,
    services_imported=any(k.startswith(("mapscout.tasks", "apscheduler", "uvicorn"))
                          for k in sys.modules),
)))
"""


@pytest.fixture(autouse=True)
def api_key_falsa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Evita a fixture global que importa app; confina cwd e fallback hipotético."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'nao-usar.sqlite'}")

    def negar(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Rede externa proibida nos testes de preparação")

    monkeypatch.setattr(socket, "create_connection", negar)
    monkeypatch.setattr(socket, "getaddrinfo", negar)
    monkeypatch.setattr(socket.socket, "connect", negar)
    monkeypatch.setattr(socket.socket, "bind", negar)
    monkeypatch.setattr(socket.socket, "sendto", negar)


def executar(path: Path, *extra: str) -> int:
    """Invoca somente o subcomando autorizado."""
    return main(["preparar-banco", "--arquivo", str(path), *extra])


def criar_antigo(path: Path) -> None:
    """Grava schema mínimo e uma sentinela artificial a normalizar."""
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(
            "CREATE TABLE places (place_id TEXT PRIMARY KEY, display_name TEXT, "
            "website_uri TEXT, presence_level INTEGER, score REAL, status_lead TEXT);"
            "INSERT INTO places VALUES ('artificial', 'ARTIFICIAL', NULL, NULL, "
            "0, 'contatado');"
        )


def argumentos_atualizacao(path: Path) -> tuple[str, ...]:
    """Confirma inequivocamente o destino canônico do banco artificial."""
    return "--atualizar-existente", "--confirmar-arquivo", str(path.resolve())


def test_criacao_explicita_schema_completo_sem_fallback(tmp_path: Path) -> None:
    directory = tmp_path / "destino"
    directory.mkdir()
    path = directory / "novo.sqlite"
    assert executar(path) == 0
    with closing(sqlite3.connect(path)) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert set(SQLModel.metadata.tables) <= tables
    assert {p.name for p in tmp_path.iterdir()} == {"destino"}
    assert {p.name for p in directory.iterdir()} == {"novo.sqlite"}


@pytest.mark.parametrize(
    "extra",
    [
        (),
        ("--atualizar-existente",),
        ("--atualizar-existente", "--confirmar-arquivo", "outro.sqlite"),
        ("--confirmar-arquivo", "outro.sqlite"),
    ],
)
def test_recusa_existente_preserva_bytes(
    tmp_path: Path, extra: tuple[str, ...]
) -> None:
    path = tmp_path / "existente.sqlite"
    criar_antigo(path)
    before = path.read_bytes()
    assert executar(path, *extra) == 2
    assert path.read_bytes() == before
    assert {p.name for p in tmp_path.iterdir()} == {"existente.sqlite"}


def test_atualizacao_autorizada_migra_e_preserva_crm(tmp_path: Path) -> None:
    path = tmp_path / "artificial.sqlite"
    criar_antigo(path)
    assert executar(path, *argumentos_atualizacao(path)) == 0
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute(
            "SELECT presence_level, score, status_lead FROM places"
        ).fetchone() == (0, 0, "contatado")
        columns = {r[1] for r in connection.execute("PRAGMA table_info(places)")}
        assert "has_mobile_viewport" in columns
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)


@pytest.mark.parametrize("value", ["local.sqlite", "../local.sqlite", "", "sqlite://"])
def test_recusa_relativo_ou_ambiguo(tmp_path: Path, value: str) -> None:
    assert main(["preparar-banco", "--arquivo", value]) == 2
    assert list(tmp_path.iterdir()) == []


def test_argumento_arquivo_obrigatorio(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as error:
        main(["preparar-banco"])
    assert error.value.code == 2
    assert list(tmp_path.iterdir()) == []


def test_recusa_diretorio_ausente(tmp_path: Path) -> None:
    assert executar(tmp_path / "ausente" / "novo.sqlite") == 2
    assert list(tmp_path.iterdir()) == []


def test_recusa_diretorio_como_arquivo(tmp_path: Path) -> None:
    assert executar(tmp_path) == 2
    assert list(tmp_path.iterdir()) == []


def test_recusa_atualizar_destino_ausente(tmp_path: Path) -> None:
    path = tmp_path / "ausente.sqlite"
    assert executar(path, *argumentos_atualizacao(path)) == 2
    assert not path.exists()


def test_recusa_dotdot_mesmo_em_absoluto(tmp_path: Path) -> None:
    path = tmp_path / "nao-existe" / ".." / "novo.sqlite"
    assert executar(path) == 2
    assert list(tmp_path.iterdir()) == []


def criar_link(link: Path, target: Path, *, directory: bool = False) -> None:
    """Cria link real ou explicita falta de suporte/permissão no host de teste."""
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError) as error:
        pytest.skip(f"Host não permite symlink: {type(error).__name__}")


@pytest.mark.parametrize("dangling", [False, True])
def test_recusa_symlink_destino(tmp_path: Path, dangling: bool) -> None:
    target = tmp_path / "target.sqlite"
    if not dangling:
        target.write_bytes(b"sentinela artificial")
    link = tmp_path / "link.sqlite"
    criar_link(link, target)
    before = target.read_bytes() if target.exists() else None
    assert executar(link) == 2
    assert executar(link, *argumentos_atualizacao(link)) == 2
    assert link.is_symlink()
    assert (target.read_bytes() if target.exists() else None) == before


def test_recusa_symlink_no_diretorio(tmp_path: Path) -> None:
    directory = tmp_path / "real"
    directory.mkdir()
    link = tmp_path / "redirect"
    criar_link(link, directory, directory=True)
    assert executar(link / "novo.sqlite") == 2
    assert list(directory.iterdir()) == []


def test_recusa_hardlink(tmp_path: Path) -> None:
    target = tmp_path / "target.sqlite"
    target.write_bytes(b"sentinela artificial")
    link = tmp_path / "hardlink.sqlite"
    try:
        os.link(target, link)
    except OSError as error:
        pytest.skip(f"Host não permite hardlink: {type(error).__name__}")
    assert executar(link, *argumentos_atualizacao(link)) == 2
    assert target.read_bytes() == b"sentinela artificial"


@pytest.mark.parametrize("filename", ["com espaço ç.sqlite", "com%23#nome.sqlite"])
def test_uri_preserva_nome_literal(tmp_path: Path, filename: str) -> None:
    path = tmp_path / filename
    assert executar(path) == 0
    assert {p.name for p in tmp_path.iterdir()} == {filename}
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def observar_recursos(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[int], list[sqlite3.Connection]]:
    """Captura handles reais para verificar fechamento, inclusive após erro."""
    descriptors: list[int] = []
    connections: list[sqlite3.Connection] = []
    real_open = os.open
    real_engine = criar_engine

    def abrir(
        file: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        descriptor = real_open(file, flags, mode, dir_fd=dir_fd)
        descriptors.append(descriptor)
        return descriptor

    def engine(url: str) -> Engine:
        result = real_engine(url)

        def conectar(connection: object, _record: object) -> None:
            assert isinstance(connection, sqlite3.Connection)
            connections.append(connection)

        event.listen(result, "connect", conectar)
        return result

    monkeypatch.setattr(os, "open", abrir)
    monkeypatch.setattr(preparation, "criar_engine", engine)
    return descriptors, connections


@pytest.mark.parametrize("failure", [False, True])
def test_libera_fd_e_conexoes_no_sucesso_e_erro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: bool
) -> None:
    descriptors, connections = observar_recursos(monkeypatch)
    if failure:

        def falhar(engine: Engine) -> list[str]:
            with engine.begin() as connection:
                connection.exec_driver_sql("CREATE TABLE parcial (id INTEGER)")
            raise SQLAlchemyError("falha artificial")

        monkeypatch.setattr(preparation, "preparar_banco", falhar)
    path = tmp_path / "recursos.sqlite"
    assert executar(path) == (2 if failure else 0)
    assert descriptors and connections
    for descriptor in descriptors:
        with pytest.raises(OSError):
            os.fstat(descriptor)
    for connection in connections:
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")
    assert path.exists()  # Falhas preservam o artefato para inspeção explícita.
    moved = path.rename(tmp_path / "liberado.sqlite")
    assert moved.is_file()


def test_libera_fd_se_criar_engine_falha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    descriptors, _connections = observar_recursos(monkeypatch)

    def falhar(_url: str) -> Engine:
        raise OSError("falha artificial")

    monkeypatch.setattr(preparation, "criar_engine", falhar)
    assert executar(tmp_path / "incompleto.sqlite") == 2
    assert descriptors
    for descriptor in descriptors:
        with pytest.raises(OSError):
            os.fstat(descriptor)


def test_corrida_criacao_exclusiva_preserva_vencedor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "disputado.sqlite"
    real_open = os.open

    def concorrente(file: object, flags: int, mode: int = 0o777) -> int:
        assert flags & os.O_EXCL
        path.write_bytes(b"vencedor artificial")
        return real_open(path, flags, mode)

    monkeypatch.setattr(os, "open", concorrente)
    assert executar(path) == 2
    assert path.read_bytes() == b"vencedor artificial"


def test_substituicao_antes_da_conexao_nao_migra_outro_arquivo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "trocado.sqlite"
    real_engine = criar_engine
    blocked = False

    def trocar(url: str) -> Engine:
        nonlocal blocked
        try:
            path.rename(tmp_path / "original.sqlite")
        except PermissionError:
            # Windows pode barrar a troca enquanto o descritor está aberto.
            blocked = True
            raise
        path.write_bytes(b"outro arquivo artificial")
        return real_engine(url)

    monkeypatch.setattr(preparation, "criar_engine", trocar)
    assert executar(path) == 2
    if blocked:
        assert path.read_bytes() == b""
    else:
        assert path.read_bytes() == b"outro arquivo artificial"
        assert (tmp_path / "original.sqlite").read_bytes() == b""


def test_erro_sqlite_preserva_arquivo_invalido(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "invalido.sqlite"
    path.write_bytes(b"sentinela que nao e SQLite")
    before = path.read_bytes()
    assert executar(path, *argumentos_atualizacao(path)) == 2
    assert path.read_bytes() == before
    assert "DatabaseError" in capsys.readouterr().err


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_recusa_auxiliar_preexistente(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / "novo.sqlite"
    sidecar = tmp_path / (path.name + suffix)
    sidecar.write_bytes(b"auxiliar artificial")
    assert executar(path) == 2
    assert not path.exists()
    assert sidecar.read_bytes() == b"auxiliar artificial"


def test_recusa_auxiliar_symlink_sem_alterar_banco(tmp_path: Path) -> None:
    path = tmp_path / "artificial.sqlite"
    criar_antigo(path)
    before = path.read_bytes()
    target = tmp_path / "sentinela"
    target.write_bytes(b"preservar artificial")
    criar_link(tmp_path / (path.name + "-journal"), target)
    assert executar(path, *argumentos_atualizacao(path)) == 2
    assert path.read_bytes() == before
    assert target.read_bytes() == b"preservar artificial"


def ambiente_probe(directory: Path) -> dict[str, str]:
    """Nao herda secrets ou configuracao operacional para o subprocesso."""
    env = {
        k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "WINDIR") if k in os.environ
    }
    env.update(
        PYTHONPATH=str(ROOT / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHON_DOTENV_DISABLED="1",
        DATABASE_URL=f"sqlite:///{directory / 'fallback-proibido.sqlite'}",
        HOME=str(directory),
        USERPROFILE=str(directory),
        XDG_CACHE_HOME=str(directory),
        TLDEXTRACT_CACHE=str(directory / "suffix-cache"),
        TMPDIR=str(directory),
        TMP=str(directory),
        TEMP=str(directory),
    )
    return env


def comando_probe(path: Path) -> list[str]:
    """Executa a CLI real sob barreiras de importacao, I/O e rede."""
    return [
        sys.executable,
        "-B",
        "-c",
        CLI_PROBE,
        str(path),
        json.dumps(["preparar-banco", "--arquivo", str(path)]),
    ]


def resultado_probe(stdout: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(stdout)
    assert result["violations"] == []
    assert result["app_imported"] is False
    assert result["services_imported"] is False
    return result


def test_cli_subprocesso_sem_app_servicos_ou_fallback(tmp_path: Path) -> None:
    directory = tmp_path / "destino"
    directory.mkdir()
    path = directory / "subprocesso.sqlite"
    process = subprocess.run(
        comando_probe(path),
        cwd=tmp_path,
        env=ambiente_probe(tmp_path),
        capture_output=True,
        text=True,
        timeout=45,
        check=True,
    )
    result = resultado_probe(process.stdout)
    assert result["code"] == 0
    assert result["err"] == ""
    assert str(path) in result["out"]
    assert {p.name for p in tmp_path.iterdir()} == {"destino"}
    assert {p.name for p in directory.iterdir()} == {"subprocesso.sqlite"}


def test_dois_processos_criam_um_unico_banco(tmp_path: Path) -> None:
    path = tmp_path / "concorrente.sqlite"
    with (
        subprocess.Popen(
            comando_probe(path),
            cwd=tmp_path,
            env=ambiente_probe(tmp_path),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as first,
        subprocess.Popen(
            comando_probe(path),
            cwd=tmp_path,
            env=ambiente_probe(tmp_path),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as second,
    ):
        results = [p.communicate(timeout=45) for p in (first, second)]
        assert first.returncode == second.returncode == 0
    assert sorted(resultado_probe(out)["code"] for out, _err in results) == [0, 2]
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert {p.name for p in tmp_path.iterdir()} == {"concorrente.sqlite"}
