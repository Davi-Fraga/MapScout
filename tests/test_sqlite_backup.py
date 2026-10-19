"""Backup e restore sobre arquivos descartaveis, sem importar o servidor."""

import sqlite3
from pathlib import Path

import pytest
from scripts.sqlite_backup import copiar_banco, restaurar_banco


def test_backup_restore_persistencia_e_protecoes(tmp_path: Path) -> None:
    source, backup, restored = (
        tmp_path / name for name in ("source.db", "backup.db", "restored.db")
    )
    with sqlite3.connect(source) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE exemplo (texto TEXT)")
        db.execute("INSERT INTO exemplo VALUES ('persistido')")
        db.commit()
        copiar_banco(source, backup)
    before = source.read_bytes()
    with pytest.raises(FileExistsError):
        copiar_banco(source, backup)
    for stopped, confirmation in ((False, str(restored)), (True, "outro")):
        with pytest.raises(ValueError):
            restaurar_banco(
                backup, restored, aplicacao_parada=stopped, confirmacao=confirmation
            )
    restaurar_banco(backup, restored, aplicacao_parada=True, confirmacao=str(restored))
    with sqlite3.connect(restored) as db:
        assert db.execute("SELECT texto FROM exemplo").fetchone() == ("persistido",)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    with pytest.raises(FileExistsError):
        restaurar_banco(backup, source, aplicacao_parada=True, confirmacao=str(source))
    assert source.read_bytes() == before


def test_backup_corrompido_destino_ausente_e_caminhos(tmp_path: Path) -> None:
    source, target = tmp_path / "broken.db", tmp_path / "target.db"
    source.write_bytes(b"not a SQLite database")
    with pytest.raises(sqlite3.DatabaseError):
        copiar_banco(source, target)
    assert not target.exists()
    with pytest.raises(ValueError):
        copiar_banco(Path("relative.db"), target)
    with pytest.raises(FileNotFoundError):
        copiar_banco(tmp_path / "missing.db", target)


def test_seed_recusa_banco_nao_descartavel(monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts.seed_deployment_validation import main

    monkeypatch.setenv("MAPSCOUT_DEPLOYMENT_VALIDATION", "1")
    with pytest.raises(RuntimeError, match="Seed permitido"):
        main()
    monkeypatch.setenv("DATABASE_URL", "sqlite:////data/validation-mapscout.db")
    monkeypatch.delenv("MAPSCOUT_DEPLOYMENT_VALIDATION")
    with pytest.raises(RuntimeError, match="override"):
        main()
