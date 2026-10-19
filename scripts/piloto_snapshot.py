"""Read every artificial SQLite row without importing application/bootstrap."""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path


def snapshot(path: Path) -> dict[str, object]:
    """Validate integrity and hash all rows, including provenance and timestamps."""
    if (
        not path.is_absolute()
        or not path.name.startswith("piloto-")
        or path.is_symlink()
    ):
        raise ValueError("Only explicit absolute artificial piloto- databases")
    with sqlite3.connect(
        path.resolve(strict=True).as_uri() + "?mode=ro", uri=True
    ) as db:
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchall()
        ):
            raise ValueError("Integrity/FK check failed")
        schema = db.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
        ).fetchall()
        tables = {}
        for (name,) in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ):
            quoted = '"' + name.replace('"', '""') + '"'
            rows = db.execute(f"SELECT * FROM {quoted}").fetchall()
            encoded = sorted(
                json.dumps(
                    row, default=lambda value: {"blob": value.hex()}, ensure_ascii=True
                )
                for row in rows
            )
            tables[name] = {
                "count": len(rows),
                "sha256": hashlib.sha256(json.dumps(encoded).encode()).hexdigest(),
            }
    return {"schema": schema, "tables": tables}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    print(json.dumps(snapshot(parser.parse_args().database), sort_keys=True))
