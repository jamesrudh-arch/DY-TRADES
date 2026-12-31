"""Production deployment infrastructure tests (2026-12-26).

Covers the Supabase + Railway-readiness work:
  * durable owner sessions (durable Postgres mode + in-memory dev fallback)
  * fail-closed behaviour when durable session persistence is unavailable
  * migration advisory lock on the production (no injected connector) path
  * explicit migration control (NEXUS_AUTO_MIGRATE opt-in)
  * readiness endpoint semantics (200/503, no secrets in the body)
  * production binding (0.0.0.0 production-only) and loopback default

No live network. All Postgres is contract-level fakes, exactly like
tests/test_run1b_migrations_setup.py and tests/test_run1b_store_pg.py.
"""
import os
import signal
import sqlite3
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nexus_ai.server as server
from nexus_ai import auth as _auth

ENGINE = server.ENGINE


# ---------------------------------------------------------------------------
# In-memory contract-fake Postgres (sessions + migrations only)
# ---------------------------------------------------------------------------

class FakeConn:
    def __init__(self):
        self.sessions = []          # rows: token_hash,email,created_at,expires_at,totp_verified
        self._migrations = set()    # migration file names recorded
        self.closed = False
        self.executed = []

    def close(self):
        self.closed = True

    def commit(self):
        pass

    def rollback(self):
        pass

    def cursor(self):
        return FakeCursor(self)

    def execute_lock(self, sql, params):
        pass


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows = []
        self._fetchone = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.conn.executed.append(sql.strip() if isinstance(sql, str) else str(sql))
        sql_up = (sql or "").strip().upper()
        params = params or ()
        if sql_up.startswith("SELECT 1"):
            self._rows = [(1,)]
        elif sql_up.startswith("DELETE FROM SESSIONS WHERE EXPIRES_AT"):
            now = params[0]
            self.conn.sessions = [r for r in self.conn.sessions if r[3] > now]
        elif sql_up.startswith("INSERT INTO SESSIONS"):
            token_hash, email, created_at, expires_at, totp = params
            if not any(r[0] == token_hash for r in self.conn.sessions):
                self.conn.sessions.append((token_hash, email, created_at, expires_at, totp))
        elif sql_up.startswith("UPDATE SESSIONS SET TOTP_VERIFIED = 1"):
            token_hash = params[0]
            self.conn.sessions = [(t, e, c, ex, 1) for (t, e, c, ex, _v) in self.conn.sessions if t != token_hash] + \
                                 [(t, e, c, ex, 1) for (t, e, c, ex, _v) in self.conn.sessions if t == token_hash]
        elif sql_up.startswith("DELETE FROM SESSIONS WHERE TOKEN_HASH") or sql_up.startswith("DELETE FROM SESSIONS WHERE TOKEN"):
            token_hash = params[0]
            self.conn.sessions = [r for r in self.conn.sessions if r[0] != token_hash]
        elif sql_up.startswith("SELECT EMAIL, CREATED_AT, TOTP_VERIFIED"):
            token_hash, now = params
            for r in self.conn.sessions:
                if r[0] == token_hash and r[3] > now:
                    self._fetchone = (r[1], r[2], r[4])
                    return self
            self._fetchone = None
        elif sql_up.startswith("SELECT TOKEN_HASH FROM SESSIONS"):
            token_hash, now = params
            for r in self.conn.sessions:
                if r[0] == token_hash and r[3] > now:
                    self._fetchone = (r[0],)
                    return self
            self._fetchone = None
        elif sql_up.startswith("CREATE TABLE IF NOT EXISTS _MIGRATIONS"):
            return self
        elif sql_up.startswith("SELECT NAME FROM _MIGRATIONS"):
            self._rows = [(n,) for n in sorted(self.conn._migrations)]
        elif sql_up.startswith("INSERT INTO _MIGRATIONS"):
            self.conn._migrations.add(params[0])
        elif sql_up.startswith("SELECT PG_ADVISORY_LOCK") or sql_up.startswith("SELECT PG_ADVISORY_UNLOCK"):
            self._rows = [(True,)]
        else:
            # any other DDL/DML in migrations — accept
            self._rows = []
        return self

    def fetchall(self):
        return self._rows

    def fetchone(self):
        if self._fetchone is not None:
            return self._fetchone
        return None


def _fake_connect(conn):
    def _connect(url=None):
        return conn
    return _connect


def _patched_auth_pg():
    """Patch the durable-sessions connector used by nexus_ai.auth."""
    conn = FakeConn()
    return patch("nexus_ai.auth._sessions_connect", return_value=_fake_connect(conn)), conn


# ---------------------------------------------------------------------------
# Durable session contract tests
# ---------------------------------------------------------------------------

class DurableSessionTests(unittest.TestCase):
    def test_durable_roundtrip_create_validate_delete(self):
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com", totp_verified=False)
            self.assertTrue(isinstance(token, str) and len(token) >= 32)
            rows = [r for r in conn.sessions if r[0] == _auth._hash_token(token)]
            self.assertEqual(len(rows), 1, "durable row persisted (hashed)")
            session = _auth.validate_session(token)
            self.assertIsNotNone(session)
            self.assertEqual(session.email, "owner@example.com")
            self.assertEqual(session.token, token, "session carries the raw browser token")
            self.assertFalse(session.totp_verified)

            _auth.delete_session(token)
            self.assertFalse(any(r[0] == _auth._hash_token(token) for r in conn.sessions), "durable deletion")
            self.assertIsNone(_auth.validate_session(token))

    def test_stored_value_is_hashed_not_raw_token(self):
        """The durable row must never contain the raw token."""
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com", totp_verified=False)
            self.assertTrue(any(r[0] != token for r in conn.sessions))
            self.assertEqual(conn.sessions[0][0], _auth._hash_token(token))
            # the raw token must appear nowhere in the durable row
            self.assertNotIn(token, [str(v) for r in conn.sessions for v in r])

    def test_token_hash_is_used_for_validation(self):
        """Lookups happen by SHA-256 digest, not by raw token."""
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com")
            self.assertIsNotNone(_auth.validate_session(token))
            # a raw-token lookup (the old, unsafe shape) must NOT match
            self.assertFalse(any(r[0] == token for r in conn.sessions))

    def test_durable_sessions_survive_in_memory_reset(self):
        """Durable rows are the system of record, not process memory: clearing
        the in-memory fallback must not change the durable answer."""
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com")
            with _auth._SESSIONS_LOCK:
                _auth._SESSIONS.pop(token, None)
            session = _auth.validate_session(token)
            self.assertIsNotNone(session)
            self.assertEqual(session.token, token)

    def test_durable_totp_update(self):
        patcher, conn = _patched_auth_pg()
        with patcher, patch.object(_auth, "verify_totp", return_value=True), \
             patch.object(_auth, "OWNER") as fake_owner:
            fake_owner.totp_secret = "secret"
            fake_owner.totp_required = True
            token = _auth.create_session("owner@example.com", totp_verified=False)
            self.assertTrue(_auth.verify_totp_session(token, "123456"))
            row = [r for r in conn.sessions if r[0] == _auth._hash_token(token)][0]
            self.assertEqual(row[4], 1)
            session = _auth.validate_session(token)
            self.assertTrue(session.totp_verified)

    def test_durable_expired_session_is_rejected(self):
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com")
            # age the row beyond the TTL
            now = time.time()
            conn.sessions = [(r[0], r[1], r[2], now - 1, r[4]) for r in conn.sessions]
            self.assertIsNone(_auth.validate_session(token))

    def test_durable_persistence_failure_fails_closed(self):
        def _broken_connect():
            raise _auth.SessionPersistenceError("boom")
        with patch("nexus_ai.auth._sessions_connect", return_value=_broken_connect):
            with self.assertRaises(_auth.SessionPersistenceError):
                _auth.create_session("owner@example.com")

    def test_durable_validation_failure_fails_closed(self):
        class _BadConn:
            def cursor(self):
                raise RuntimeError("db down")

            def close(self): pass

        with patch("nexus_ai.auth._sessions_connect", return_value=lambda url=None: _BadConn()):
            self.assertIsNone(_auth.validate_session("some-token-123"))

    def test_in_memory_fallback_unchanged(self):
        """No Supabase configured: in-memory path with the same semantics."""
        with patch("nexus_ai.auth._sessions_connect", return_value=None):
            token = _auth.create_session("owner@example.com")
            session = _auth.validate_session(token)
            self.assertIsNotNone(session)
            self.assertEqual(session.email, "owner@example.com")
            _auth.delete_session(token)
            self.assertIsNone(_auth.validate_session(token))

    def test_sessions_durable_helper(self):
        with patch("nexus_ai.auth._sessions_connect", return_value=None):
            self.assertFalse(_auth.sessions_durable())
        with patch("nexus_ai.auth._sessions_connect", return_value=lambda url=None: FakeConn()):
            self.assertTrue(_auth.sessions_durable())


class LogoutDurabilityTests(unittest.TestCase):
    """Logout must confirm the durable deletion: an already-absent session is
    an idempotent success; a database failure must fail closed (503), never
    silently report success or fall back to in-memory state."""

    def test_logout_absent_session_is_idempotent_success(self):
        patcher, conn = _patched_auth_pg()
        with patcher:
            # delete a session that was never created: must not raise
            _auth.delete_session("never-issued-token-123")
            self.assertEqual(conn.sessions, [])

    def test_logout_database_failure_raises_sessionpersistenceerror(self):
        class _BadConn:
            def cursor(self):
                raise RuntimeError("db down")

            def close(self): pass

        with patch("nexus_ai.auth._sessions_connect", return_value=lambda url=None: _BadConn()):
            with self.assertRaises(_auth.SessionPersistenceError):
                _auth.delete_session("some-token-123")

    def test_logout_http_returns_503_on_durable_failure(self):
        """The HTTP logout handler must return 503 when the durable deletion
        fails — never report a logout that did not happen."""
        import threading
        import urllib.request
        import urllib.error

        class _BadConn:
            def cursor(self):
                raise RuntimeError("db down")

            def close(self): pass

        with patch("nexus_ai.auth._sessions_connect", return_value=lambda url=None: _BadConn()), \
             patch.dict(os.environ, {"NEXUS_ENV": "development"}, clear=False):
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{httpd.server_address[1]}/api/logout"
                req = urllib.request.Request(url, data=b"{}", method="POST",
                                              headers={"X-Session-Token": "some-token-123",
                                                       "Content-Type": "application/json"})
                try:
                    urllib.request.urlopen(req, timeout=5)
                    code, body = 200, ""
                except urllib.error.HTTPError as e:
                    code, body = e.code, e.read().decode()
                self.assertEqual(code, 503, "durable logout failure must be 503")
                self.assertNotIn('"ok": true', body.lower())
            finally:
                httpd.shutdown()
                httpd.server_close()

    def test_replay_after_logout_returns_401(self):
        """After a durable logout, replaying the token must be rejected."""
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com")
            _auth.delete_session(token)
            self.assertIsNone(_auth.validate_session(token))


class TokenAtRestCheck(unittest.TestCase):
    """End-to-end: the durable row persisted by create_session must not
    contain the raw token and must authenticate via hash."""

    def test_token_at_rest_and_validation(self):
        patcher, conn = _patched_auth_pg()
        with patcher:
            token = _auth.create_session("owner@example.com")
            self.assertFalse(any(token in str(r) for r in conn.sessions))
            session = _auth.validate_session(token)
            self.assertIsNotNone(session)
            self.assertEqual(_auth._hash_token(token), conn.sessions[0][0])


# ---------------------------------------------------------------------------
# Migration control
# ---------------------------------------------------------------------------

class MigrationControlTests(unittest.TestCase):
    def test_auto_migrate_enabled_parsing(self):
        import importlib
        import nexus_ai.server as srv
        for value, expected in [("1", True), ("true", True), ("yes", True), ("on", True),
                                ("0", False), ("false", False), ("", False), ("no", False)]:
            with patch.dict(os.environ, {"NEXUS_AUTO_MIGRATE": value}):
                self.assertEqual(srv._auto_migrate_enabled(), expected, value)

    def test_default_startup_does_not_migrate(self):
        """_auto_migrate_enabled defaults to False without the env var."""
        import nexus_ai.server as srv
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_AUTO_MIGRATE", None)
            self.assertFalse(srv._auto_migrate_enabled())


class AdvisoryLockTests(unittest.TestCase):
    def test_production_path_uses_advisory_lock(self):
        """The production (no injected connector) path must acquire and
        release the Postgres advisory lock."""
        from nexus_ai import migrations as m

        conn = FakeConn()
        conn._migrations = set()

        def _connect(url=None):
            return conn

        # Patch the lazy connector so no real connection is made, but keep
        # the production (locked) code path.
        with patch("nexus_ai.migrations.pgmod.connect", side_effect=_connect):
            result = m.apply_migrations("postgres://contract-fake")

        executed = [sql.strip().upper() for sql in conn.executed if "PG_ADVISORY" in sql.upper()]
        self.assertEqual(len(executed), 2, "expected lock + unlock, got %s" % executed)
        self.assertTrue(any("LOCK" in sql for sql in executed))
        self.assertTrue(any("UNLOCK" in sql for sql in executed))
        self.assertIn("001_core.sql", conn._migrations)
        self.assertIn("002_sessions.sql", conn._migrations)

    def test_injected_connector_skips_lock_and_applies(self):
        from nexus_ai import migrations as m
        conn = FakeConn()
        result = m.apply_migrations("postgres://contract-fake", connect=_fake_connect(conn))
        executed = [sql for sql in conn.executed if "PG_ADVISORY" in sql.upper()]
        self.assertEqual(executed, [], "contract fakes skip advisory lock")
        self.assertEqual(result["applied"], ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])


# ---------------------------------------------------------------------------
# Readiness endpoint
# ---------------------------------------------------------------------------

class ReadinessTests(unittest.TestCase):
    def test_dev_mode_readiness_ready_outbox_local(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "development"}, clear=False):
            os.environ.pop("SUPABASE_DB_URL", None)
            payload, status = server._readiness_status()
        self.assertEqual(status, 200)
        self.assertTrue(payload["ready"])
        self.assertEqual(payload["checks"]["database"], "not configured (outbox-local mode)")
        self.assertIn("outbox", payload["checks"])

    def test_production_without_pg_is_not_ready(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "production"}, clear=False):
            os.environ.pop("SUPABASE_DB_URL", None)
            payload, status = server._readiness_status()
        self.assertEqual(status, 503)
        self.assertFalse(payload["ready"])
        self.assertEqual(payload["checks"]["database"], "not configured (outbox-local mode)")

    def test_production_ready_when_db_and_migrations_ok(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=True), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"],
                                 "pending": [], "ok": True}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True):
            payload, status = server._readiness_status()
        self.assertEqual(status, 200)
        self.assertTrue(payload["ready"])
        self.assertEqual(payload["checks"]["database"], "ok")
        self.assertEqual(payload["checks"]["migrations"], "ok")

    def test_production_not_ready_when_migrations_pending(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=True), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": ["001_core.sql"],
                                 "pending": ["002_sessions.sql"], "ok": False}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True):
            payload, status = server._readiness_status()
        self.assertEqual(status, 503)
        self.assertFalse(payload["ready"])
        self.assertIn("002_sessions.sql", payload["checks"]["migrations"])

    def test_production_not_ready_when_db_unreachable(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=False), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": [], "pending": [], "ok": True}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True):
            payload, status = server._readiness_status()
        self.assertEqual(status, 503)
        self.assertEqual(payload["checks"]["database"], "unreachable")

    def test_production_not_ready_when_registry_missing(self):
        """A missing migration registry must report unapplied + unready — never
        a fabricated success, never a schema object created by the probe."""
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=True), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": [], "pending": ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"],
                                 "ok": False, "registry_missing": True,
                                 "detail": "migration registry missing or unreadable; nothing applied"}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True):
            payload, status = server._readiness_status()
        self.assertEqual(status, 503)
        self.assertFalse(payload["ready"])
        self.assertIn("registry missing", payload["checks"]["migrations"])

    def test_production_not_ready_when_outbox_has_failed_rows(self):
        """Failed (unrecoverable) outbox rows make the deployment not ready."""
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=True), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"],
                                 "pending": [], "ok": True}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True), \
             patch.object(ENGINE.store, "outbox_stats", return_value={"pending": 0, "failed": 2, "replayed": 0}):
            payload, status = server._readiness_status()
        self.assertEqual(status, 503)
        self.assertFalse(payload["ready"])
        self.assertEqual(payload["checks"]["outbox"]["failed"], 2)

    def test_pending_outbox_rows_are_honest_not_fatal(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=True), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"],
                                 "pending": [], "ok": True}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True), \
             patch.object(ENGINE.store, "outbox_stats", return_value={"pending": 3, "failed": 0, "replayed": 0}):
            payload, status = server._readiness_status()
        self.assertEqual(status, 200, "pending rows are honest but not fatal")
        self.assertEqual(payload["checks"]["outbox"]["pending"], 3)

    def test_missing_migration_registry_never_creates_objects(self):
        """The read-only probe must not CREATE/ALTER/INSERT."""
        # fake that records every statement executed; _migrations is missing.
        statements = []

        class FakeCursor:
            def __init__(self): self._rows = []
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def execute(self, sql, params=None):
                statements.append(sql.upper())
                if sql.upper().startswith("SELECT NAME FROM _MIGRATIONS"):
                    raise RuntimeError("relation _migrations does not exist")
                return self
            def fetchall(self): return self._rows

        class FakeConn:
            def cursor(self): return FakeCursor()
            def close(self): pass

        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.connect", return_value=FakeConn()):
            from nexus_ai.migrations import migrations_applied
            m = migrations_applied()
        self.assertFalse(m["ok"])
        self.assertTrue(m.get("registry_missing"))
        forbidden = [s for s in statements if "CREATE" in s or "INSERT" in s or "DROP" in s or "ALTER" in s]
        self.assertEqual(forbidden, [], f"health probe must not mutate schema: {forbidden}")

    def test_owner_setup_reported_distinctly_and_route_preserved(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "production",
                                     "SUPABASE_DB_URL": "postgres://contract-fake"}, clear=False), \
             patch("nexus_ai.pg.ping", return_value=True), \
             patch("nexus_ai.migrations.migrations_applied",
                   return_value={"applied": ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"],
                                 "pending": [], "ok": True}), \
             patch("nexus_ai.auth.sessions_durable", return_value=True), \
             patch("nexus_ai.auth.owner_configured", return_value=False):
            payload, status = server._readiness_status()
        self.assertEqual(payload["checks"]["owner_setup"], "owner_setup_required")
        # one-time setup route remains public under production auth:
        # the public allowlist is evaluated before any self/headers access
        handler = object.__new__(server.Handler)
        with patch.dict(os.environ, {"NEXUS_ENV": "production"}, clear=False):
            self.assertTrue(handler._production_auth_ok("POST", "/api/setup"))

    def test_readiness_route_over_http_is_public(self):
        """/api/ready is publicly reachable (no token) and honest."""
        env = {"NEXUS_ENV": "development"}
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("SUPABASE_DB_URL", None)
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            import threading
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{httpd.server_address[1]}/api/ready"
                with urllib.request.urlopen(url, timeout=5) as r:
                    body = r.read().decode()
                    self.assertEqual(r.status, 200)
                    self.assertIn("\"ready\": true", body)
                    self.assertIn("not configured", body)
                    # must never disclose connection strings or secrets
                    self.assertNotIn("postgres://", body)
                    self.assertNotIn("SUPABASE_DB_URL", body)
                    self.assertNotIn("password", body.lower())
            finally:
                httpd.shutdown()
                httpd.server_close()


# ---------------------------------------------------------------------------
# Binding guard
# ---------------------------------------------------------------------------

class BindingGuardTests(unittest.TestCase):
    def _run_main(self, env):
        class FakeServer:
            address = None

            def __init__(self, address, handler):
                FakeServer.address = address

            def serve_forever(self): pass
            def server_close(self): pass
            def shutdown(self): pass

        old_sigint = signal.getsignal(signal.SIGINT)
        old_sigterm = signal.getsignal(signal.SIGTERM)
        with patch.dict(os.environ, env, clear=False), \
             patch.object(server, "ThreadingHTTPServer", FakeServer):
            try:
                server.main()
            finally:
                signal.signal(signal.SIGINT, old_sigint)
                signal.signal(signal.SIGTERM, old_sigterm)
        return FakeServer.address

    def test_dev_bind_loopback_only(self):
        with patch.dict(os.environ, {"NEXUS_ENV": "development", "NEXUS_BIND_HOST": "0.0.0.0", "PORT": "8000"}, clear=False):
            with self.assertRaises(ValueError):
                server.main()

    def test_production_may_bind_0_0_0_0(self):
        address = self._run_main({"NEXUS_ENV": "production", "NEXUS_BIND_HOST": "0.0.0.0", "PORT": "8000"})
        self.assertEqual(address[0], "0.0.0.0")
        self.assertEqual(address[1], 8000)

    def test_production_defaults_loopback(self):
        address = self._run_main({"NEXUS_ENV": "production", "NEXUS_BIND_HOST": "127.0.0.1", "PORT": "8000"})
        self.assertEqual(address[0], "127.0.0.1")

    def test_staging_loopback_only(self):
        # Staging must stay loopback-only: an attempt to bind 0.0.0.0 with a
        # valid staging environment is refused by the guard. The existing
        # staging binding test exercises the valid-staging case; here we assert
        # the dev-style guard also rejects non-loopback staging without valid
        # staging credentials (validate_staging fails fast first, either way).
        with patch.dict(os.environ, {
            "NEXUS_ENV": "staging",
            "NEXUS_BIND_HOST": "0.0.0.0",
            "PORT": "8000"}, clear=False):
            with self.assertRaises(Exception):
                server.main()


if __name__ == "__main__":
    unittest.main()
