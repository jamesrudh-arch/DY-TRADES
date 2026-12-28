"""Schema migration runner for DY-TRADES core schema — target: Supabase Postgres.

Migration files live in migrations/ (NNN_description.sql), applied in lexical
order. Idempotent: statements use CREATE IF NOT EXISTS and each file is
recorded in Postgres _migrations. Fail closed: any migration error raises so
startup stops rather than serving against a half-migrated schema.

Usage (manual):
    SUPABASE_DB_URL=postgres://... python -m nexus_ai.migrations

Migrations are applied EXPLICITLY: by the Railway pre-deploy step
(`python -m nexus_ai.migrations`, see docs/35_production_deployment.md) or,
optionally, at startup when NEXUS_AUTO_MIGRATE=1 is set. Ordinary startup
never mutates the durable schema. In outbox-local mode (no SUPABASE_DB_URL)
no migrations are applied and that is reported honestly, never faked.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from . import pg as pgmod

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = ROOT / "migrations"

# Process-wide Postgres advisory lock id. Every worker that applies migrations
# takes this lock first, so multiple workers cannot race to apply the same file.
# A worker that blocks on the lock then re-reads _migrations and finds nothing
# pending — the second worker never duplicate-applies.
MIGRATION_LOCK_ID = 20261226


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
    # An injected connector (tests / contract fakes) skips the advisory lock —
    # those fakes have no real advisory semantics. The production path (no
    # injected connector) serialises across workers via pg advisory lock.
    locked = connect is None
    connect = connect or pgmod.connect
    conn = connect(url)
    try:
        if locked:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_lock(%s)", (MIGRATION_LOCK_ID,))
        applied: list[str] = []
        skipped: list[str] = []
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS _migrations(name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
            cur.execute("SELECT name FROM _migrations")
            # Text columns come back as bytes on SQL_ASCII databases; the
            # file names are str — normalize before comparing.
            done = {(row[0].decode("utf-8", "surrogateescape") if isinstance(row[0], bytes) else row[0]) for row in cur.fetchall()}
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
        return {"applied": applied, "skipped": skipped}
    finally:
        try:
            if locked:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_advisory_unlock(%s)", (MIGRATION_LOCK_ID,))
        finally:
            conn.close()


def migrations_applied(url: str | None = None, *, connect=None) -> dict:
    """Report migration state — strictly READ-ONLY.

    An HTTP/health probe must never create or mutate schema objects. This
    function reads the migration registry and nothing more: if the registry is
    missing or unreadable the answer is "nothing applied / pending" — never a
    fabricated success. Honest by construction: in outbox-local mode (no
    SUPABASE_DB_URL) there is no durable schema, so `applied` is empty and
    `detail` explains why.
    """
    if not pgmod.configured(url):
        return {
            "applied": [],
            "pending": sorted(f.name for f in MIGRATIONS_DIR.glob("*.sql")),
            "ok": False,
            "detail": "outbox-local mode: no SUPABASE_DB_URL, migrations not applied",
        }
    connect = connect or pgmod.connect
    all_files = sorted(f.name for f in MIGRATIONS_DIR.glob("*.sql"))
    try:
        conn = connect(url)
    except Exception:
        # Registry unreachable — report honestly, never fabricate success.
        return {
            "applied": [],
            "pending": all_files,
            "ok": False,
            "detail": "migration registry unavailable (connection failed)",
        }
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT name FROM _migrations")
            # Text columns come back as bytes on SQL_ASCII databases; the
            # file names are str — normalize before comparing.
            done = {(row[0].decode("utf-8", "surrogateescape") if isinstance(row[0], bytes) else row[0]) for row in cur.fetchall()}
        pending = [n for n in all_files if n not in done]
        return {
            "applied": sorted(done & set(all_files)),
            "pending": pending,
            "ok": not pending,
            "detail": "all migrations applied" if not pending else f"{len(pending)} migration(s) pending",
        }
    except Exception:
        # Registry missing or unreadable — report honestly, never create it.
        return {
            "applied": [],
            "pending": all_files,
            "ok": False,
            "registry_missing": True,
            "detail": "migration registry missing or unreadable; nothing applied",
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
