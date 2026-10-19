"""Offline artificial fixture safety and complete SQLite copy validation."""

import json
import os
import sqlite3
import ssl
from pathlib import Path

import pytest
from scripts.piloto_runtime import Pilot
from scripts.piloto_snapshot import snapshot
from scripts.seed_piloto_artificial import seed
from scripts.sqlite_backup import copiar_banco


def test_runtime_env_finds_browser_without_inheriting_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep OS browser paths but never inherit application secrets or proxies."""
    directory = tmp_path / "piloto-artificial-runtime"
    directory.mkdir()
    project = "mapscout-piloto-0123456789ab"
    state = {
        "artificial": True,
        "project": project,
        "image": project + ":artificial",
        "base_image": project + ":base",
        "mode": "consulta",
        "prefix": "172.29.134",
        "tls": str(directory / "tls"),
        "secret": "fixture-only-secret",
        "user": "fixture-user",
        "password": "fixture-password",
        "port": 9443,
    }
    (directory / "state.json").write_text(json.dumps(state))
    monkeypatch.setattr(
        "scripts.piloto_runtime.ssl.create_default_context",
        lambda **_kwargs: ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
    )
    monkeypatch.setenv("PROGRAMFILES", "fixture-program-files")
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-must-not-inherit")
    monkeypatch.setenv("MAPSCOUT_SECRET_KEY", "fixture-must-not-inherit")
    monkeypatch.setenv("HTTPS_PROXY", "fixture-must-not-inherit")
    pilot = Pilot(directory)
    assert pilot.env["PROGRAMFILES"] == "fixture-program-files"
    assert (
        not {"OPENAI_API_KEY", "MAPSCOUT_SECRET_KEY", "HTTPS_PROXY"} & pilot.env.keys()
    )
    assert pilot.env["PILOTO_SECRET"] == state["secret"]


def test_seed_refuses_unapproved_and_existing_destinations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No implicit consent, normal filename, active mode or overwrite is accepted."""
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "desativado")
    database = tmp_path / "piloto-safety.sqlite"
    with pytest.raises(ValueError):
        seed(database, False)
    with pytest.raises(ValueError):
        seed(tmp_path / "operational.sqlite", True)
    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "consulta")
    with pytest.raises(ValueError):
        seed(database, True)
    assert not database.exists()
    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "desativado")
    database.touch()
    with pytest.raises(ValueError):
        seed(database, True)
    assert database.stat().st_size == 0


def test_seed_current_schema_history_and_full_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Production repositories prepare real snapshots/FKs without app endpoints."""
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("MAPSCOUT_MODO_REVISAO", "desativado")
    database = tmp_path / "piloto-artificial.sqlite"
    manifest = seed(database, True)
    assert len(manifest["technical"]) == 32  # type: ignore[arg-type]
    assert len(manifest["human"]) == 2  # type: ignore[arg-type]
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM places").fetchone() == (34,)
        assert db.execute(
            "SELECT count(*) FROM opportunity_human_reviews"
        ).fetchone() == (32,)
        assert db.execute(
            "SELECT count(*) FROM opportunity_commercial_events"
        ).fetchone() == (0,)
        assert db.execute(
            "SELECT count(*) FROM opportunity_assessments "
            "WHERE evidence_revision_id IS NOT NULL"
        ).fetchone() == (2,)
        assert db.execute(
            "SELECT count(*) FROM process_evidence_revisions WHERE operacao='corrigir'"
        ).fetchone() == (1,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    from mapscout.web.pilot_policy import validar_banco_revisao

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database.as_posix()}")
    monkeypatch.setenv("MAPSCOUT_SECRET_KEY", "artificial-offline-only-key")
    monkeypatch.setenv("MAPSCOUT_USERS", "artificial:offline-only")
    validar_banco_revisao("consulta")
    validar_banco_revisao("qualificacao")
    if os.name == "posix":
        assert database.stat().st_mode & 0o777 == 0o600
        assert tmp_path.stat().st_mode & 0o777 == 0o700
    before = snapshot(database)
    backup = tmp_path / "piloto-backup.sqlite"
    restored = tmp_path / "piloto-restored.sqlite"
    copiar_banco(database, backup)
    copiar_banco(backup, restored)
    assert before == snapshot(backup) == snapshot(restored)
    with pytest.raises(FileExistsError):
        copiar_banco(database, restored)
    with pytest.raises(ValueError):
        seed(database, True)
    assert before == snapshot(database)
