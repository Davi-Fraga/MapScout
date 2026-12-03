"""Contrato local do entrypoint Render; nenhum servidor ou banco real."""

from __future__ import annotations

import os
import runpy
import socket
import ssl
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/start_render_artificial.py"
REAL_SSL_CONTEXT = ssl.create_default_context


@pytest.fixture
def entrypoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[dict[str, Any]]:
    # Isolar inclusive as variaveis artificiais da fixture global do projeto.
    # Uma unica pilha de undo evita restaurar valores do perfil apos o teardown.
    patch = monkeypatch
    for key in tuple(os.environ):
        patch.delenv(key)
    ca = tmp_path / "public-ca.pem"
    ca.write_text("CA publica artificial", encoding="ascii")
    values = {
        "PYTHON_DOTENV_DISABLED": "1",
        "MAPSCOUT_MODO_REVISAO": "consulta",
        "MAPSCOUT_SCHEDULER": "desativado",
        "MAPSCOUT_INTERFACE_PRINCIPAL": "react",
        "MAPSCOUT_TETO_CHAMADAS_DIA": "0",
        "MAPSCOUT_POSTGRES_SCHEMA": "artificial_app",
        "MAPSCOUT_POSTGRES_REVIEW_DATABASE": "artificial",
        "MAPSCOUT_SECRET_KEY": "assinatura-artificial-exclusiva-de-teste",
        "MAPSCOUT_USERS": "artificial:senha-artificial",
        "PORT": "10000",
        "MAPSCOUT_RENDER_PROXY_POLICY": "fixed-origin-no-forwarded-v1",
        "MAPSCOUT_PUBLIC_ORIGIN": "https://mapscout.onrender.com",
    }
    from sqlalchemy import URL

    values["DATABASE_URL"] = URL.create(
        "postgresql+psycopg",
        username="artificial_runtime",
        password="segredo-artificial",
        host="db.example.invalid",
        database="artificial",
        query={"sslmode": "verify-full", "sslrootcert": str(ca)},
    ).render_as_string(hide_password=False)
    for key, value in values.items():
        patch.setenv(key, value)
    patch.setattr(socket.socket, "connect", Mock(side_effect=AssertionError("Rede")))
    patch.setattr(ssl, "create_default_context", Mock())
    patch.setattr(sys, "argv", [str(SCRIPT)])
    # Uma importacao acidental da aplicacao falha inclusive no caminho valido.
    patch.setitem(sys.modules, "mapscout.web.app", None)
    from sqlalchemy.engine import Engine

    patch.setattr(Engine, "connect", Mock(side_effect=AssertionError("Banco")))
    assert SCRIPT.is_file(), "Entrypoint ARTIFICIAL ainda nao implementado"
    yield runpy.run_path(str(SCRIPT))


def test_exec_substitui_processo_com_argumentos_fixos(
    entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    execute = Mock(side_effect=SystemExit(0))
    monkeypatch.setattr(os, "execv", execute)
    with pytest.raises(SystemExit) as stopped:
        entrypoint["main"]()
    assert stopped.value.code == 0
    execute.assert_called_once_with(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "mapscout.web.app:app",
            "--host",
            "0.0.0.0",
            "--port",
            "10000",
            "--workers",
            "1",
            "--lifespan",
            "off",
            "--no-proxy-headers",
        ],
    )


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        " ",
        "invalid",
        "500",
        "1",
        "-1",
        "0.0",
        "00",
        "+0",
        "-0",
        " 0",
        "0 ",
        "\uff10",
    ],
)
def test_quota_bruta_sem_fallback(
    raw: str | None, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    if raw is None:
        monkeypatch.delenv("MAPSCOUT_TETO_CHAMADAS_DIA")
    else:
        monkeypatch.setenv("MAPSCOUT_TETO_CHAMADAS_DIA", raw)
    with pytest.raises(RuntimeError, match="MAPSCOUT_TETO_CHAMADAS_DIA"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "key",
    [
        "PYTHON_DOTENV_DISABLED",
        "MAPSCOUT_MODO_REVISAO",
        "MAPSCOUT_SCHEDULER",
        "MAPSCOUT_INTERFACE_PRINCIPAL",
        "MAPSCOUT_POSTGRES_SCHEMA",
        "MAPSCOUT_POSTGRES_REVIEW_DATABASE",
        "MAPSCOUT_SECRET_KEY",
        "MAPSCOUT_USERS",
        "DATABASE_URL",
        "PORT",
        "MAPSCOUT_PUBLIC_ORIGIN",
        "MAPSCOUT_RENDER_PROXY_POLICY",
    ],
)
@pytest.mark.parametrize("value", [None, "", " "])
def test_ambiente_incompleto_recusado(
    key: str,
    value: str | None,
    entrypoint: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if value is None:
        monkeypatch.delenv(key)
    else:
        monkeypatch.setenv(key, value)
    with pytest.raises((RuntimeError, ValueError)):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("MAPSCOUT_MODO_REVISAO", "qualificacao"),
        ("MAPSCOUT_MODO_REVISAO", "desativado"),
        ("MAPSCOUT_AUTOMACOES_AUTOMATICAS", "habilitadas"),
        ("MAPSCOUT_USERS", "sem-separador"),
        ("MAPSCOUT_USERS", "user:"),
        ("MAPSCOUT_POSTGRES_SCHEMA", "public"),
        ("MAPSCOUT_POSTGRES_REVIEW_DATABASE", "outro"),
        ("MAPSCOUT_RENDER_PROXY_POLICY", "unverified"),
        ("MAPSCOUT_RENDER_PROXY_POLICY", "validated-for-existing-service"),
        ("FORWARDED_ALLOW_IPS", "*"),
        ("FORWARDED_ALLOW_IPS", "0.0.0.0/0"),
        ("FORWARDED_ALLOW_IPS", "::/0"),
        ("FORWARDED_ALLOW_IPS", "localhost"),
        ("FORWARDED_ALLOW_IPS", "192.0.2.10,,192.0.2.11"),
        ("PORT", "0"),
        ("PORT", "65536"),
        ("PORT", "8000; echo bad"),
        ("PORT", " 8000"),
        ("PORT", "+8000"),
    ],
)
def test_valores_inseguros_recusados(
    key: str, value: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises((RuntimeError, ValueError)):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "key",
    [
        "GOOGLE_MAPS_API_KEY",
        "OPENAI_API_KEY",
        "MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT",
        "PGHOST",
        "PGSERVICE",
        "UVICORN_RELOAD",
        "UVICORN_WORKERS",
        "UVICORN_ENV_FILE",
        "FORWARDED_ALLOW_IPS",
    ],
)
@pytest.mark.parametrize("value", ["", " ", "0", "segredo-artificial", "192.0.2.10"])
def test_variaveis_proibidas_inclusive_vazias(
    key: str, value: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "origin",
    [
        "http://mapscout.onrender.com",
        "https://other.onrender.com",
        "https://mapscout.onrender.com/",
        "https://mapscout.onrender.com:443",
        "https://mapscout.onrender.com.evil.invalid",
        "https://user@mapscout.onrender.com",
        " https://mapscout.onrender.com",
        "https://mapscout.onrender.com ",
    ],
)
def test_origem_publica_exige_literal(
    origin: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAPSCOUT_PUBLIC_ORIGIN", origin)
    with pytest.raises((RuntimeError, ValueError)):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "origin", [None, "http://mapscout.onrender.com", "https://other.invalid"]
)
def test_origem_efetiva_revalidada(
    origin: str | None,
    entrypoint: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import mapscout.config as config

    monkeypatch.setattr(config, "origem_publica_fixa", lambda: origin)
    with pytest.raises(RuntimeError, match="Configuracao efetiva"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///:memory:",
        "nao-e-url",
        "postgresql://u:p@localhost/artificial?sslmode=verify-full&sslrootcert=/x",
        "postgresql://u:p@127.0.0.1/artificial?sslmode=verify-full&sslrootcert=/x",
        "postgresql://u:p@[::1]/artificial?sslmode=verify-full&sslrootcert=/x",
        "postgresql://u:p@db.example.invalid/artificial",
        "postgresql://u:p@db.example.invalid/artificial?sslmode=require&sslrootcert=/x",
        "postgresql://u:p@db.example.invalid/artificial?sslmode=verify-full",
    ],
)
def test_banco_ou_tls_inseguro(
    url: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises((RuntimeError, ValueError)):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "localhost.",
        "db.localhost",
        "127.0.0.1",
        "::1",
        "10.0.0.1",
        "127.1",
        "2130706433",
        "0x7f000001",
        "db,localhost",
        "/tmp/postgres",
    ],
)
def test_host_remoto_com_ca_valida_nao_aceita_destino_local(
    host: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.engine import make_url

    url = make_url(os.environ["DATABASE_URL"]).set(host=host)
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize("mode", ["require", "prefer", "disable", "verify-ca", ""])
def test_tls_insuficiente_com_ca_valida(
    mode: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.engine import make_url

    url = make_url(os.environ["DATABASE_URL"]).update_query_dict({"sslmode": mode})
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_normalizacao_existente_e_ca_explicita(
    scheme: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.engine import make_url

    url = make_url(os.environ["DATABASE_URL"]).set(drivername=scheme)
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    entrypoint["validar_ambiente"]()
    assert isinstance(ssl.create_default_context, Mock)
    ssl.create_default_context.assert_called_once_with(cafile=url.query["sslrootcert"])


@pytest.mark.parametrize(
    "suffix",
    [
        "&host=localhost",
        "&hostaddr=127.0.0.1",
        "&service=other",
        "&options=-csearch_path=public",
        "&sslmode=require",
        "&sslrootcert=/other",
    ],
)
def test_parametros_libpq_nao_sobrepoem_destino_ou_tls(
    suffix: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", os.environ["DATABASE_URL"] + suffix)
    with pytest.raises(RuntimeError):
        entrypoint["validar_ambiente"]()


def test_ca_deve_ser_arquivo_valido(
    entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ssl, "create_default_context", Mock(side_effect=ssl.SSLError()))
    with pytest.raises(RuntimeError, match="CA"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize("kind", ["relative", "missing", "directory", "malformed"])
def test_ca_arquivo_local_sem_fallback(
    kind: str,
    entrypoint: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from sqlalchemy.engine import make_url

    candidates = {
        "relative": "public-ca.pem",
        "missing": str(tmp_path / "absent.pem"),
        "directory": str(tmp_path),
        "malformed": str(tmp_path / "public-ca.pem"),
    }
    url = make_url(os.environ["DATABASE_URL"])
    url = url.update_query_dict({"sslrootcert": candidates[kind]})
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    monkeypatch.setattr(ssl, "create_default_context", REAL_SSL_CONTEXT)
    with pytest.raises(RuntimeError, match="CA"):
        entrypoint["validar_ambiente"]()


def test_quota_efetiva_revalidada_sem_fallback(
    entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    import mapscout.config as config

    monkeypatch.setattr(config, "teto_chamadas_dia", lambda: 500)
    with pytest.raises(RuntimeError, match="Configuracao efetiva"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize(
    "raw", [None, "", "false", "0", "DESATIVADO", "desativado ", "ativado"]
)
def test_scheduler_exige_off_canonico_bruto(
    raw: str | None, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", "desabilitadas")
    if raw is None:
        monkeypatch.delenv("MAPSCOUT_SCHEDULER")
    else:
        monkeypatch.setenv("MAPSCOUT_SCHEDULER", raw)
    with pytest.raises(RuntimeError, match="MAPSCOUT_SCHEDULER"):
        entrypoint["validar_ambiente"]()


@pytest.mark.parametrize("legacy", ["habilitadas", "", "false", "desabilitadas "])
def test_render_recusa_alias_conflitante_ou_invalido(
    legacy: str, entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", legacy)
    with pytest.raises(ValueError, match="MAPSCOUT_AUTOMACOES_AUTOMATICAS"):
        entrypoint["validar_ambiente"]()


def test_render_aceita_alias_consistente_com_canonico_off(
    entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAPSCOUT_AUTOMACOES_AUTOMATICAS", "desabilitadas")
    assert entrypoint["validar_ambiente"]()[3] == "mapscout.web.app:app"


def test_exec_falha_sem_imprimir_excecao_privada(
    entrypoint: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(os, "execv", Mock(side_effect=OSError("segredo-artificial")))
    assert entrypoint["main"]() == 1
    assert "segredo" not in capsys.readouterr().err


def test_recusa_sem_importar_app_nem_expor_segredos(
    entrypoint: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("DATABASE_URL", "url-com-segredo-artificial-invalida")
    execute = Mock()
    monkeypatch.setattr(os, "execv", execute)
    assert entrypoint["main"]() == 1
    execute.assert_not_called()
    output = capsys.readouterr()
    assert "segredo" not in output.out + output.err
    assert "Traceback" not in output.err


def test_sem_argumentos_para_contornar_politica(
    entrypoint: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--workers", "2"])
    execute = Mock()
    monkeypatch.setattr(os, "execv", execute)
    assert entrypoint["main"]() == 1
    execute.assert_not_called()
