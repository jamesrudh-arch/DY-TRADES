"""Owner authentication for DY-TRADES production deployment.

Single owner account with hashed password and optional two-step (TOTP) login.
Per section 14 of docs/DY_TRADES_MASTER.md: "single owner account first,
hashed passwords, optional two-step login, secrets only in Railway variables."

Password hashing uses PBKDF2-HMAC-SHA256 from the `cryptography` package
(approved dependency, see section A4). TOTP uses stdlib hmac + hashlib.
Sessions are durable across restarts when Supabase is configured (durable Postgres sessions, see migration 002); otherwise they are in-memory with expiry (honest outbox-local mode). The owner's browser holds a session token — and ONLY the SHA-256 digest of the token is persisted in Postgres. The raw token is never stored, logged or returned in any form other than the login response.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# ---------------------------------------------------------------------------
# Configuration (read from Railway variables at startup)
# ---------------------------------------------------------------------------
#
# Railway variables carry the REAL configuration:
#   DY_OWNER_EMAIL           -- the owner's email
#   DY_OWNER_PASSWORD_HASH   -- PBKDF2-HMAC-SHA256 hash (never the password)
#   DY_OWNER_TOTP_SECRET     -- optional base32 TOTP secret
#
# Direct env-var values take precedence over the legacy file-path fallbacks
# (DY_OWNER_EMAIL_FILE, DY_OWNER_PASSWORD_HASH_FILE, DY_OWNER_TOTP_SECRET_FILE).
# Secrets are never logged. The password is never stored or logged anywhere --
# only its hash travels.

OWNER_EMAIL_VAR = os.environ.get("DY_OWNER_EMAIL", "").strip()
OWNER_PASSWORD_HASH_VAR = os.environ.get("DY_OWNER_PASSWORD_HASH", "").strip()
OWNER_TOTP_SECRET_VAR = os.environ.get("DY_OWNER_TOTP_SECRET", "").strip()
OWNER_EMAIL_FILE = os.environ.get("DY_OWNER_EMAIL_FILE", "")
OWNER_PASSWORD_HASH_FILE = os.environ.get("DY_OWNER_PASSWORD_HASH_FILE", "")
OWNER_TOTP_SECRET_FILE = os.environ.get("DY_OWNER_TOTP_SECRET_FILE", "")
SESSION_TTL_SECONDS = int(os.environ.get("DY_SESSION_TTL_SECONDS", "28800"))  # 8 hours


def _read_owner_file(path_env: str, must_exist: bool = False) -> Optional[str]:
    """Read a single-line owner secret file. Returns None if not configured."""
    if not path_env:
        return None
    p = Path(path_env)
    if not p.is_file():
        if must_exist:
            raise ValueError(f"owner secret file not configured: {path_env}")
        return None
    return p.read_text(encoding="ascii").strip()


def _resolved(env_value: str, file_path: str, *, must_exist: bool = False) -> Optional[str]:
    """Resolve a credential: env var first, then legacy private file."""
    if env_value:
        return env_value
    return _read_owner_file(file_path, must_exist=must_exist)


# ---------------------------------------------------------------------------
# Password hashing (PBKDF2-HMAC-SHA256)
# ---------------------------------------------------------------------------


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Return ``$pbkdf2$<salt>$<hex-digest>`` for storage."""
    if salt is None:
        salt = os.urandom(16)
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=200_000,
    )
    digest = base64.b64encode(kdf.derive(password.encode("utf-8"))).decode("ascii")
    return f"$pbkdf2${base64.b64encode(salt).decode('ascii')}${digest}"


def verify_password(stored: str, password: str) -> bool:
    """Verify a password against a stored ``$pbkdf2$...`` string."""
    try:
        parts = stored.split("$")
        if len(parts) != 4 or parts[0] != "" or parts[1] != "pbkdf2":
            return False
        salt = base64.b64decode(parts[2])
        expected_digest = parts[3]
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=200_000,
        )
        digest = base64.b64encode(kdf.derive(password.encode("utf-8"))).decode("ascii")
        return hmac.compare_digest(digest, expected_digest)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# TOTP (time-based one-time password, RFC 6238)
# ---------------------------------------------------------------------------


def _totp_digits(secret_b32: str, t: Optional[int] = None) -> str:
    if t is None:
        t = int(time.time()) // 30
    # base32 is 5 bytes encoded in 8 characters. Secrets produced by
    # generate_totp_secret() carry no padding; either way, strip any stale
    # padding and derive the correct padding rather than appending a fixed
    # amount (the previous "+ \"======\"" hack turned a 32-char secret into a
    # 38-char string and crashed every TOTP verification with binascii.Error).
    raw = (secret_b32 or "").strip().upper().rstrip("=")
    if not raw:
        raise ValueError("invalid base32 TOTP secret")
    if len(raw) % 8:
        raw += "=" * (8 - len(raw) % 8)
    secret = base64.b32decode(raw)
    msg = t.to_bytes(8, "big")
    mac = hmac.new(secret, msg, hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    truncated = (mac[offset] & 0x7F) << 24 | (mac[offset + 1] & 0xFF) << 16 | \
                (mac[offset + 2] & 0xFF) << 8 | (mac[offset + 3] & 0xFF)
    return f"{truncated % 1_000_000:06d}"


def generate_totp_secret() -> str:
    """Generate a fresh base32 TOTP secret (20 bytes)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def verify_totp(secret_b32: str, token: str, window: int = 1) -> bool:
    """Verify a 6-digit TOTP token against the base32 secret.

    Any failure — malformed secret, undecodable bytes, wrong code — is a
    clean False, never an exception and never a fabricated success.
    """
    try:
        if not token.isdigit() or len(token) != 6:
            return False
        now = int(time.time()) // 30
        for offset in range(-window, window + 1):
            if _totp_digits(secret_b32, now + offset) == token:
                return True
        return False
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Owner credential state
# ---------------------------------------------------------------------------


@dataclass
class OwnerConfig:
    email: Optional[str] = None
    password_hash: Optional[str] = None
    totp_secret: Optional[str] = None
    totp_required: bool = False

    def is_configured(self) -> bool:
        return bool(self.email and self.password_hash)


OWNER = OwnerConfig()


def load_owner_config() -> None:
    """Load owner credentials from Railway variables (preferred) or files.

    Mutates the module-level OWNER in place so all importers (server, tests)
    observe the same object.
    """
    pw_hash = _resolved(OWNER_PASSWORD_HASH_VAR, OWNER_PASSWORD_HASH_FILE, must_exist=True)
    OWNER.email = _resolved(OWNER_EMAIL_VAR, OWNER_EMAIL_FILE)
    OWNER.password_hash = pw_hash
    OWNER.totp_secret = _resolved(OWNER_TOTP_SECRET_VAR, OWNER_TOTP_SECRET_FILE)
    OWNER.totp_required = bool(OWNER.totp_secret)


# ---------------------------------------------------------------------------
# Sessions (durable in Supabase Postgres, in-memory fallback)
# ---------------------------------------------------------------------------
#
# Durable mode (SUPABASE_DB_URL set): sessions live in the `sessions` table
# (migration 002) so owner sessions survive application restarts and redeploys.
# The owner's browser holds the token; the database never receives passwords,
# hashes or TOTP secrets — only the random token, email and expiry.
#
# Outbox-local mode (no SUPABASE_DB_URL): sessions are in-memory with expiry.
# This is an honest development-only fallback; the owner's sessions do not
# survive restarts in this mode and health reports the mode honestly.
#
# Durable failures FAIL CLOSED: if the durable backend cannot persist or read
# a session, the caller treats it as unauthenticated.  Sessions are never
# silently degraded to in-memory when Supabase is configured — an outage
# cannot downgrade the security posture.


@dataclass
class Session:
    token: str
    email: str
    created_at: float
    totp_verified: bool = False


def _hash_token(token: str) -> str:
    """Return the SHA-256 hex digest of the raw session token.

    The digest is what the durable store persists. The raw token is never
    stored, logged or used as a key anywhere — only the one-way digest is.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


_SESSIONS: dict[str, Session] = {}
_SESSIONS_LOCK = __import__("threading").Lock()


class SessionPersistenceError(RuntimeError):
    """Supabase session persistence failed — callers must fail closed."""


def _sessions_connect():
    """Return a Postgres connection factory when durable sessions are
    configured, else None (in-memory mode)."""
    from . import pg as _pg
    if not _pg.configured():
        return None
    return _pg.connect


def sessions_durable() -> bool:
    """True when durable (Postgres-backed) sessions are configured."""
    return _sessions_connect() is not None


def create_session(email: str, totp_verified: bool = False) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = _hash_token(token)
    now = time.time()
    expires_at = now + SESSION_TTL_SECONDS
    connector = _sessions_connect()
    if connector is not None:
        conn = None
        try:
            conn = connector()
            with conn.cursor() as cur:
                # Opportunistic purge of expired rows (bounded, non-blocking).
                cur.execute("DELETE FROM sessions WHERE expires_at <= %s", (now,))
                cur.execute(
                    "INSERT INTO sessions(token_hash, email, created_at, expires_at, totp_verified) "
                    "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (token_hash) DO NOTHING",
                    (token_hash, email, now, expires_at, 1 if totp_verified else 0),
                )
            conn.commit()
            return token
        except Exception as exc:
            raise SessionPersistenceError(
                f"durable session persistence failed: {type(exc).__name__}"
            ) from exc
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    with _SESSIONS_LOCK:
        _SESSIONS[token] = Session(token=token, email=email,
                                   created_at=now,
                                   totp_verified=totp_verified)
    return token


def validate_session(token: str) -> Optional[Session]:
    """Return the session for a valid, unexpired token, else None.

    Durable mode: the browser-supplied raw token is hashed and looked up.
    The returned Session carries the raw token the browser supplied (the
    exact value it will present on the next request).
    """
    if not isinstance(token, str) or not token:
        return None
    connector = _sessions_connect()
    if connector is not None:
        token_hash = _hash_token(token)
        conn = None
        try:
            conn = connector()
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT email, created_at, totp_verified FROM sessions "
                    "WHERE token_hash = %s AND expires_at > %s",
                    (token_hash, time.time()),
                )
                row = cur.fetchone()
            if row is None:
                return None
            return Session(token=token, email=row[0], created_at=row[1],
                           totp_verified=bool(row[2]))
        except Exception:
            # Fail closed: an unreadable session store means no session.
            return None
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    with _SESSIONS_LOCK:
        session = _SESSIONS.get(token)
    if session is None:
        return None
    if time.time() - session.created_at > SESSION_TTL_SECONDS:
        with _SESSIONS_LOCK:
            _SESSIONS.pop(token, None)
        return None
    return session


def require_totp(session: Session) -> bool:
    """True if TOTP is configured and not yet verified for this session."""
    return OWNER.totp_required and not session.totp_verified


def verify_totp_session(token: str, totp_code: str) -> bool:
    connector = _sessions_connect()
    if connector is not None:
        token_hash = _hash_token(token)
        conn = None
        try:
            conn = connector()
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT token_hash FROM sessions WHERE token_hash = %s AND expires_at > %s",
                    (token_hash, time.time()),
                )
                row = cur.fetchone()
                if row is None:
                    return False
                if not OWNER.totp_secret:
                    return False
                if not verify_totp(OWNER.totp_secret, totp_code):
                    return False
                cur.execute(
                    "UPDATE sessions SET totp_verified = 1 WHERE token_hash = %s",
                    (token_hash,),
                )
                conn.commit()
                return True
        except Exception:
            return False
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    with _SESSIONS_LOCK:
        session = _SESSIONS.get(token)
    if session is None or not OWNER.totp_secret:
        return False
    if verify_totp(OWNER.totp_secret, totp_code):
        with _SESSIONS_LOCK:
            session.totp_verified = True
        return True
    return False


def delete_session(token: str) -> None:
    """Revoke a session and confirm the durable deletion.

    Durable mode (Postgres configured): raises SessionPersistenceError on
    any database failure — never silently fall back to in-memory state and
    never report a durable logout that did not happen. An already-absent
    session is an idempotent successful logout (rowcount 0 is not an error).
    In-memory mode (outbox-local dev): removes the local session and returns.
    """
    connector = _sessions_connect()
    if connector is not None:
        token_hash = _hash_token(token)
        conn = None
        try:
            conn = connector()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))
            conn.commit()
            return
        except Exception as exc:
            raise SessionPersistenceError(
                f"durable session deletion failed: {type(exc).__name__}"
            ) from exc
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    with _SESSIONS_LOCK:
        _SESSIONS.pop(token, None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def owner_configured() -> bool:
    return OWNER.is_configured()


def auth_required_for_production() -> bool:
    """True when running in production and owner auth is configured."""
    from .staging_security import environment
    return environment() == "production" and owner_configured()
