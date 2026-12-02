"""Run the existing restricted browser journey against the approved artificial DB."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import URL, text

from mapscout.db.session import criar_engine

PROJECT = "udofnqkcfllkyipsibrz"
REPO = Path(__file__).resolve().parents[1]
HOST, PORT = "127.0.0.2", 18881


def _load(directory: Path, name: str) -> dict[str, Any]:
    path = directory / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("Use only the prepared private artificial files.")
    result: dict[str, Any] = json.loads(path.read_text(encoding="utf8"))
    return result


def main() -> None:
    """Start one private worker without lifecycle, run assertions, then stop it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-directory", type=Path, required=True)
    parser.add_argument("--confirm-artificial-project", required=True)
    parser.add_argument("--mode", choices=["consulta", "qualificacao"], required=True)
    parser.add_argument("--run-label", default="")
    args = parser.parse_args()
    if args.run_label and not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", args.run_label):
        parser.error("Use a short alphanumeric run label.")
    run = args.mode + ("-" + args.run_label if args.run_label else "")
    directory = args.private_directory
    if not directory.is_absolute() or directory.is_symlink():
        parser.error("Use the dedicated absolute private directory.")
    directory = directory.resolve(strict=True)
    cfg = _load(directory, "credentials.json")
    auth = _load(directory, "app-test.json")
    manifest = _load(directory, "artificial-manifest.json")
    if (
        args.confirm_artificial_project != PROJECT
        or cfg["project_ref"] != PROJECT
        or cfg["schema"] != "mapscout_app"
        or cfg["database"] != "postgres"
        or cfg["pooler_host"] != "aws-2-us-east-1.pooler.supabase.com"
        or manifest.get("artificial") is not True
        or auth["url"] != f"https://{HOST}:{PORT}"
    ):
        parser.error("Only the explicitly approved artificial project is allowed.")
    expected = [
        row["place_id"] for group in ("technical", "human") for row in manifest[group]
    ]
    url = URL.create(
        "postgresql+psycopg",
        username="mapscout_runtime." + PROJECT,
        password=cfg["mapscout_runtime"]["password"],
        host=cfg["pooler_host"],
        port=5432,
        database="postgres",
        query={
            "sslmode": "verify-full",
            "sslrootcert": str(directory / "ca-bundle.pem"),
            "connect_timeout": "8",
        },
    ).render_as_string(hide_password=False)
    os.environ["MAPSCOUT_POSTGRES_SCHEMA"] = "mapscout_app"
    engine = criar_engine(url)
    try:
        with engine.connect() as connection:
            count, artificial = connection.execute(
                text(
                    "SELECT count(*),bool_and(place_id=ANY(:ids) "
                    "AND display_name LIKE 'ARTIFICIAL%' "
                    "AND cidade='PilotoArtificial') FROM places"
                ),
                {"ids": expected},
            ).one()
            if count != 34 or len(set(expected)) != 34 or artificial is not True:
                raise RuntimeError(
                    "Refuse a database outside the exact artificial fixture."
                )
    finally:
        engine.dispose()
    with socket.socket() as probe:
        probe.bind((HOST, PORT))  # Never replace an existing listener/process.
    env = {
        k: os.environ[k]
        for k in (
            "PATH",
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "PATHEXT",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "APPDATA",
            "LOCALAPPDATA",
            "PROGRAMFILES",
        )
        if k in os.environ
    }
    env.update(
        {
            "PYTHONPATH": str(REPO / "src"),
            "PYTHON_DOTENV_DISABLED": "1",
            "DATABASE_URL": url,
            "MAPSCOUT_POSTGRES_SCHEMA": "mapscout_app",
            "MAPSCOUT_POSTGRES_REVIEW_DATABASE": "postgres",
            "MAPSCOUT_MODO_REVISAO": args.mode,
            "MAPSCOUT_AUTOMACOES_AUTOMATICAS": "desabilitadas",
            "MAPSCOUT_TETO_CHAMADAS_DIA": "0",
            "MAPSCOUT_SECRET_KEY": auth["session_secret"],
            "MAPSCOUT_USERS": auth["user"] + ":" + auth["password"],
            "MAPSCOUT_PILOTO_URL": auth["url"],
            "MAPSCOUT_PILOTO_MODE": args.mode,
            "MAPSCOUT_PILOTO_USER": auth["user"],
            "MAPSCOUT_PILOTO_PASSWORD": auth["password"],
            "MAPSCOUT_PILOTO_SPKI": auth["spki"],
            "MAPSCOUT_BROWSER_CHANNEL": "chrome",
            "MAPSCOUT_CLOUD_ARTIFICIAL": "1",
            "NODE_EXTRA_CA_CERTS": str(directory / "app-tls" / "cert.pem"),
            "MAPSCOUT_PILOTO_RESULTS_DIR": str(directory / ("browser-" + run)),
        }
    )
    cert = directory / "app-tls" / "cert.pem"
    node = shutil.which("node")
    if not node:
        raise RuntimeError(
            "Installed Node and locked frontend dependencies are required."
        )
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    if (directory / ("browser-" + run)).exists():
        raise RuntimeError("Preserve previous evidence; use a new run label.")
    browser_env = {
        k: v
        for k, v in env.items()
        if k
        not in {
            "DATABASE_URL",
            "MAPSCOUT_SECRET_KEY",
            "MAPSCOUT_USERS",
            "MAPSCOUT_POSTGRES_SCHEMA",
            "MAPSCOUT_POSTGRES_REVIEW_DATABASE",
        }
    }
    with (directory / ("server-" + run + ".log")).open("x", encoding="utf8") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "mapscout.web.app:app",
                "--host",
                HOST,
                "--port",
                str(PORT),
                "--workers",
                "1",
                "--lifespan",
                "off",
                "--no-proxy-headers",
                "--ssl-certfile",
                str(cert),
                "--ssl-keyfile",
                str(directory / "app-tls" / "key.pem"),
            ],
            cwd=REPO,
            env=env,
            stdout=log,
            stderr=log,
            creationflags=flags,
        )
        try:
            deadline = time.monotonic() + 120
            with httpx.Client(
                verify=ssl.create_default_context(cafile=cert),
                trust_env=False,
                timeout=2,
            ) as client:
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError(
                            "Private worker stopped; inspect its private log."
                        )
                    try:
                        if client.get(auth["url"] + "/health").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(1)
                else:
                    raise RuntimeError("Private worker readiness timed out.")
            with (directory / ("browser-" + run + ".log")).open(
                "x", encoding="utf8"
            ) as browser_log:
                subprocess.run(
                    [
                        node,
                        str(REPO / "frontend/node_modules/@playwright/test/cli.js"),
                        "test",
                        "--config=playwright.piloto.config.ts",
                        "--timeout=180000",
                    ],
                    cwd=REPO / "frontend",
                    env=browser_env,
                    check=True,
                    stdout=browser_log,
                    stderr=subprocess.STDOUT,
                    creationflags=flags,
                )
            report = _load(directory / ("browser-" + run), "results.json")
            print(json.dumps({"run": run, "stats": report["stats"]}))
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
