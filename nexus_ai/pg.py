"""Supabase Postgres connection handling (psycopg, pinned).

SUPABASE_DB_URL is a Railway variable holding a postgres:// connection string.
psycopg is imported lazily so that dev/test environments work without it.

Connection mode (per official Supabase documentation):
  * Shared pooler, SESSION mode on port 5432 — the default for this
    application. Session mode is required because the migration strategy uses
    session-level advisory locks (pg_advisory_lock), which are NOT supported
    by transaction mode (port 6543), where backend session state is not
    preserved between transactions.
  * SSL is explicitly required for non-loopback connections
    (sslmode=require) so the driver refuses to connect without encryption.
  * Loopback connections (localhost/127.0.0.1/::1) are the documented
    local-development exception and run without SSL.

Fail closed: when SUPABASE_DB_URL is set and the connection fails, or psycopg
is not installed, callers get an honest error — never a silent fallback.
When SUPABASE_DB_URL is unset, callers get PgUnconfigured — the app then runs
in outbox-local mode and reports it honestly.
"""
from __future__ import annotations

import os

PG_URL_VAR = "SUPABASE_DB_URL"

_IMPORT_ERROR = None
try:  # noqa: SIM105 - best-effort import, surfaced later if it fails
    import psycopg  # noqa: F401
    _IMPORT_ERROR = None
except ImportError as exc:  # pragma: no cover - lazy by design
    _IMPORT_ERROR = exc


class PgUnconfigured(RuntimeError):
    """SUPABASE_DB_URL is not set — expected in dev/test."""


class PgUnavailable(RuntimeError):
    """psycopg missing or the connection failed — never silent."""


def pg_url(url: str | None = None) -> str:
    url = (url or os.environ.get(PG_URL_VAR, "")).strip()
    if not url:
        raise PgUnconfigured(
            f"{PG_URL_VAR} is not set; ledger runs in outbox-local mode "
            "(pending writes are not durable until Supabase is configured)"
        )
    return url


def configured(url: str | None = None) -> bool:
    try:
        return bool(pg_url(url))
    except PgUnconfigured:
        return False


def _is_loopback(url: str) -> bool:
    """True when the URL targets a loopback host (local dev/test).

    Parsed conservatively; never extracts or echoes credentials.
    """
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url)
    except Exception:
        return False
    host = parts.hostname or ""
    if host in ("localhost", "127.0.0.1", "::1", "[::1]"):
        return True
    return False


def connect(url: str | None = None):
    """Open the Supabase Postgres connection.

    SSL is explicitly required for every non-loopback connection
    (sslmode=require). Loopback connections (local dev/test) run without
    SSL. The connection string is never echoed in errors or logs.

    Raises:
      PgUnconfigured — no SUPABASE_DB_URL in the environment.
      PgUnavailable — psycopg not installed or connection failed.
    """
    url = pg_url(url)
    if _IMPORT_ERROR is not None:
        raise PgUnavailable(
            "psycopg is not installed; install psycopg[binary]==3.2.12 "
            f"({_IMPORT_ERROR})"
        )
    try:
        import psycopg  # imported here so `pg` always loads without it

        kwargs = {"connect_timeout": 10}
        if not _is_loopback(url):
            # Non-loopback (remote / Supabase): require SSL — the driver
            # refuses to connect without encryption.
            kwargs["sslmode"] = "require"
        return psycopg.connect(url, **kwargs)
    except Exception as exc:  # psycopg.OperationalError, InvalidIdentifierError, ...
        # Never echo the connection string (it may embed credentials).
        raise PgUnavailable(f"Supabase Postgres connection failed: {type(exc).__name__}") from None


def ping(url: str | None = None) -> bool:
    """Lightweight connectivity check for readiness probes.

    Returns True only when a fresh connection can run ``SELECT 1``.  Never
    raises and never echoes the connection string.
    """
    try:
        conn = connect(url)
    except Exception:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            return True
    except Exception:
        return False
    finally:
        try:
            conn.close()
        except Exception:
            pass
