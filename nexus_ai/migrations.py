"""Schema migration runner for DY-TRADES core schema — target: Supabase Postgres.

Migration files live in migrations/ (NNN_description.sql), applied in lexical
order. Idempotent: statements use CREATE IF NOT EXISTS and each file is
recorded in Postgres _migrations. Fail closed: any migration error raises so
startup stops rather than serving against a half-migrated schema.

Usage (manual):
    SUPABASE_DB_URL=postgres://... python -m nexus_ai.migrations

The server applies pending migrations automatically at startup when
SUPABASE_DB_URL is set. In outbox-local mode (no SUPABASE_DB_URL) no
migrations are applied and that is reported honestly, never faked.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from . import pg as pgmod

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = ROOT / "migrations"


def _statement_split(sql: str) -> list[str]:
    """Split a plain-DDL SQL file into statements.

    Only supports the simple DDL this project's migration files use
    (CREATE TABLE/INDEX IF NOT EXISTS with no function bodies): comment lines
    are dropped and the body is split on semicolons. Using a naive split on
    PL/pgSQL bodies would corrupt triggers/functions — those must stay out of
    migration files.
    """
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    body = "\n".join(lines)
    return [chunk.strip() for chunk in body.split(";") if chunk.strip()]


def apply_migrations(url: str | None = None, *, connect=None, log=None) -> dict:
    """Apply pending migrations in lexical order against Supabase Postgres.

    Returns {"applied": [...], "skipped": [...]}.
    Raises PgUnconfigured when SUPABASE_DB_URL is missing (fail closed).

    `connect` is injectable for tests (a contract-level Postgres stand-in).
    """
    if not pgmod.configured(url):
        raise pgmod.PgUnconfigured(
            f"{pgmod.PG_URL_VAR} is not set; migrations are not applied in outbox-local mode"
        )
    connect = connect or pgmod.connect
    conn = connect(url)
    try:
        applied: list[str] = []
        skipped: list[str] = []
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS _migrations(name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
            cur.execute("SELECT name FROM _migrations")
            done = {row[0] for row in cur.fetchall()}
            for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
                name = f.name
                if name in done:
                    skipped.append(name)
                    continue
                for stmt in _statement_split(f.read_text(encoding="utf-8")):
                    cur.execute(stmt)
                cur.execute(
                    "INSERT INTO _migrations(name, applied_at) VALUES (%s, %s)",
                    (name, datetime.now(timezone.utc).isoformat()),
                )
                conn.commit()
                applied.append(name)
                if log:
                    log(f"applied migration {name}")
    finally:
        conn.close()
    return {"applied": applied, "skipped": skipped}


def migrations_applied(url: str | None = None, *, connect=None) -> dict:
    """Report migration state without mutating anything.

    Honest by construction: in outbox-local mode (no SUPABASE_DB_URL) there is
    no durable schema, so `applied` is empty and `skipped` explains why.
    """
    if not pgmod.configured(url):
        return {
            "applied": [],
            "pending": sorted(f.name for f in MIGRATIONS_DIR.glob("*.sql")),
            "ok": False,
            "detail": "outbox-local mode: no SUPABASE_DB_URL, migrations not applied",
        }
    connect = connect or pgmod.connect
    conn = connect(url)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS _migrations(name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
            cur.execute("SELECT name FROM _migrations")
            done = {row[0] for row in cur.fetchall()}
        all_files = sorted(f.name for f in MIGRATIONS_DIR.glob("*.sql"))
        pending = [n for n in all_files if n not in done]
        return {
            "applied": sorted(done & set(all_files)),
            "pending": pending,
            "ok": not pending,
            "detail": "all migrations applied" if not pending else f"{len(pending)} migration(s) pending",
        }
    finally:
        conn.close()


if __name__ == "__main__":  # pragma: no cover - manual CLI
    import sys

    try:
        result = apply_migrations(log=print)
    except Exception as exc:
        print(f"migration failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
    print(f"applied: {result['applied']}")
    print(f"skipped: {result['skipped']}")
