"""Schema migrations for DY-TRADES paper database.

Migration files live in migrations/ (NNN_description.sql), applied in lexical
order. Idempotent: statements use CREATE IF NOT EXISTS and each file is
recorded in the _migrations table. Later runs must reuse this runner, not
ad-hoc scripts.

Usage (manual):
    NEXUS_DB=/data/nexus_paper.db python -m nexus_ai.migrations

The server applies pending migrations automatically at startup.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = ROOT / "migrations"


def _db_path() -> str:
    return os.environ.get("NEXUS_DB", ":memory:")


def apply_migrations(db_path: str | None = None, *, log=None) -> dict:
    """Apply pending migrations in order. Returns {"applied": [...], "skipped": [...]}.

    Never fails silently on a migration error — raises so the startup path
    stops rather than serving against a half-migrated schema (fail closed).
    """
    path = db_path or _db_path()
    applied: list[str] = []
    skipped: list[str] = []

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if path != ":memory:":
        # Ensure the parent directory exists on first deploy (Railway volume).
        from pathlib import Path as _Path
        _Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript("CREATE TABLE IF NOT EXISTS _migrations(name TEXT PRIMARY KEY, applied_at TEXT NOT NULL);")
        done = {row[0] for row in conn.execute("SELECT name FROM _migrations")}
        for f in files:
            name = f.name
            if name in done:
                skipped.append(name)
                continue
            conn.executescript(f.read_text(encoding="utf-8"))
            conn.execute(
                "INSERT INTO _migrations(name, applied_at) VALUES(?, ?)",
                (name, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
            applied.append(name)
            if log:
                log(f"applied migration {name}")
    finally:
        conn.close()

    return {"applied": applied, "skipped": skipped}


if __name__ == "__main__":  # pragma: no cover - manual CLI
    result = apply_migrations(log=print)
    print(f"applied: {result['applied']}")
    print(f"skipped: {result['skipped']}")
