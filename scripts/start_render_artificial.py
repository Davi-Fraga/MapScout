"""Inicia exclusivamente o perfil ARTIFICIAL/consulta, com guard local estrito.

Nao importa a aplicacao, abre banco, carrega dotenv ou descobre proxies. O
preflight remoto de schema/residuos existente permanece no startup da aplicacao.
"""

from __future__ import annotations

import ipaddress
import os
import re
import ssl
import sys
from pathlib import Path


def _exigir(nome: str, esperado: str | None = None) -> str:
    valor = os.environ.get(nome, "")
    if not valor.strip() or (esperado is not None and valor != esperado):
        raise RuntimeError(f"ARTIFICIAL exige {nome} explicito e valido.")
    return valor


def _validar_proxies() -> str:
    # Atestacao operacional, nao descoberta nem prova automatica do provedor.
    _exigir("MAPSCOUT_RENDER_PROXY_POLICY", "validated-for-existing-service")
    bruto = _exigir("FORWARDED_ALLOW_IPS")
    try:
        for item in bruto.split(","):
            if item != item.strip() or "%" in item:
                raise ValueError
            rede = ipaddress.ip_network(item, strict=True)
            if (
                rede.prefixlen == 0
                or rede.network_address.is_unspecified
                or rede.network_address.is_multicast
            ):
                raise ValueError
    except ValueError:
        raise RuntimeError("FORWARDED_ALLOW_IPS exige IPs/CIDRs restritos.") from None
    return bruto


def _validar_banco() -> None:
    # Modulos sem startup de aplicacao. Reutilizar normalizacao/schema existentes.
    from sqlalchemy.engine import make_url

    from mapscout.db.session import _validar_nome_schema, normalizar_database_url

    bruto = _exigir("DATABASE_URL")
    try:
        url = make_url(normalizar_database_url(bruto))
        if (
            url.drivername != "postgresql+psycopg"
            or not url.username
            or not url.password
            or not url.host
            or not url.database
            or (url.port is not None and not 1 <= url.port <= 65535)
        ):
            raise ValueError
        host = url.host.rstrip(".").lower()
        if host == "localhost" or host.endswith(".localhost") or "/" in host:
            raise ValueError
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            # Hostname sem sockets, listas libpq, espacos ou parametros embutidos.
            # FQDN explicito; nao aceitar formas IPv4 abreviadas/inteiras que
            # getaddrinfo pode interpretar como loopback (127.1/2130706433).
            if not re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
                r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?",
                host,
            ):
                raise ValueError from None
        else:
            if not address.is_global:
                raise ValueError
        if (
            set(url.query) - {"sslmode", "sslrootcert", "connect_timeout"}
            or any(not isinstance(value, str) for value in url.query.values())
            or url.query.get("sslmode") != "verify-full"
        ):
            raise ValueError
        if "connect_timeout" in url.query and not re.fullmatch(
            r"[1-9][0-9]*", str(url.query["connect_timeout"])
        ):
            raise ValueError
    except Exception:
        raise RuntimeError(
            "DATABASE_URL exige PostgreSQL remoto e TLS estrito."
        ) from None

    schema = _exigir("MAPSCOUT_POSTGRES_SCHEMA")
    _validar_nome_schema(schema)
    database = _exigir("MAPSCOUT_POSTGRES_REVIEW_DATABASE")
    if database != url.database:
        raise RuntimeError("MAPSCOUT_POSTGRES_REVIEW_DATABASE difere do destino.")
    ca = url.query.get("sslrootcert")
    try:
        if not isinstance(ca, str):
            raise ValueError
        path = Path(ca)
        if not path.is_absolute() or not path.is_file():
            raise ValueError
        # Verifica leitura e formato do trust bundle; origem oficial e hostname
        # efetivo sao gates operacionais. Nenhuma conexao e aberta aqui.
        ssl.create_default_context(cafile=str(path))
    except Exception:
        raise RuntimeError("CA exige sslrootcert absoluto, legivel e valido.") from None


def validar_ambiente() -> list[str]:
    """Valida o ambiente bruto e devolve os argumentos imutaveis do Uvicorn."""
    _exigir("PYTHON_DOTENV_DISABLED", "1")
    _exigir("MAPSCOUT_MODO_REVISAO", "consulta")
    _exigir("MAPSCOUT_TETO_CHAMADAS_DIA", "0")
    _exigir("MAPSCOUT_SCHEDULER", "desativado")
    _exigir("MAPSCOUT_INTERFACE_PRINCIPAL", "react")
    _exigir("MAPSCOUT_SECRET_KEY")
    _exigir("MAPSCOUT_USERS")
    proibidas = {
        "GOOGLE_MAPS_API_KEY",
        "GOOGLE_PLACES_API_KEY",
        "PLACES_API_KEY",
        "MAPSCOUT_POSTGRES_ALLOW_SCHEMA_INIT",
    }
    if any(
        nome in proibidas or nome.startswith(("PG", "UVICORN_", "OPENAI_"))
        for nome in os.environ
    ):
        raise RuntimeError("ARTIFICIAL recusa chaves externas, bootstrap e overrides.")
    port = _exigir("PORT")
    if not re.fullmatch(r"[1-9][0-9]{0,4}", port) or int(port) > 65535:
        raise RuntimeError("PORT exige inteiro entre 1 e 65535.")
    proxies = _validar_proxies()

    from mapscout.auth import obter_chave_secreta, obter_usuarios_autorizados
    from mapscout.config import (
        interface_principal,
        modo_revisao,
        scheduler_ativado,
        teto_chamadas_dia,
    )

    obter_chave_secreta()
    if not obter_usuarios_autorizados():
        raise RuntimeError("MAPSCOUT_USERS exige autenticacao propria valida.")
    if (
        modo_revisao() != "consulta"
        or scheduler_ativado()
        or interface_principal() != "react"
        or teto_chamadas_dia() != 0
    ):
        raise RuntimeError("Configuracao efetiva diverge do perfil ARTIFICIAL.")
    _validar_banco()
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "mapscout.web.app:app",
        "--host",
        "0.0.0.0",
        "--port",
        port,
        "--workers",
        "1",
        "--lifespan",
        "off",
        "--proxy-headers",
        "--forwarded-allow-ips",
        proxies,
    ]


def main() -> int:
    """Substitui o processo somente apos validacao; erros nunca imprimem valores."""
    try:
        if len(sys.argv) != 1:
            raise RuntimeError("ARTIFICIAL nao aceita argumentos adicionais.")
        arguments = validar_ambiente()
        os.execv(sys.executable, arguments)
    except Exception:
        # Inclusive excecoes de bibliotecas/exec: URLs e credenciais nao podem
        # aparecer em traceback, mensagens do parser ou argumentos do processo.
        print(
            "Preflight ARTIFICIAL recusado; revisar configuracao privada.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
