"""Real-PostgreSQL acceptance ladder (task 3) — the durable stack, for real.

Contract-level tests (test_production_infrastructure.py, test_run1b_store_pg.py)
prove semantics against in-memory fakes. This file proves the SAME semantics
against a REAL PostgreSQL server: the pinned, hash-locked embedded PostgreSQL
18.6.3 (from the `embedded-postgres` package), tmp data dir, loopback-only,
temp port, disposable random credentials, binary-verified, clean shutdown.

Nothing here is an in-memory substitute for Postgres and nothing is skipped
silently: when no real backend can be started, the whole class is skipped with
an honest reason (the acceptance gate reports that as FAIL, never as PASS).
NEXUS_TEST_PG_URL (loopback only) remains supported for an owner/CI-provided
server — the same assertions run against it.

Covered (each against the live server):
  * migrations applied and idempotent re-run (registry honesty)
  * concurrent-migration locking (4 threads; each migration applied once)
  * durable owner session + token hashing at rest (raw token never stored)
  * TOTP-enabled auth + TOTP wrong rejection (durable flag)
  * persistent session validation + restart survival (subprocess)
  * expiry rejection (expired row → no session)
  * durable logout (row gone; idempotent; validated after subprocess restart)
  * logout persistence-failure handling (outage → SessionPersistenceError)
  * readiness during outage and recovery (pg.ping + migrations honesty)
"""
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nexus_ai.auth as _auth
import nexus_ai.migrations as _migrations
from nexus_ai.outbox import Outbox

import real_pg
import concurrent.futures as _thread_futures

EMAIL = "owner@example.com"
TOTP_SECRET = "JBSWY3DPEHPK3PXP"  # public RFC 4226 test secret, not a production credential
TABLES = ("sessions", "processed_outbox_events", "heartbeats", "paper_events", "audit_events")


def _truncate(conn):
    with conn.cursor() as cur:
        cur.execute(f"TRUNCATE {', '.join(TABLES)}")
    conn.commit()


class RealPGAcceptanceTests(unittest.TestCase):
    _ctx = None       # Shared harness for the class (own thread safety: serial tests)
    _url = None

    @classmethod
    def setUpClass(cls):
        try:
            cls._ctx = real_pg.start_real_pg()
            cls._url = cls._ctx.url
        except Exception as exc:
            raise unittest.SkipTest(f"no real PostgreSQL backend available: {exc}")
        _migrations.apply_migrations(cls._url)

    @classmethod
    def tearDownClass(cls):
        if cls._ctx is not None:
            cls._ctx.stop()
            cls._ctx = None
            cls._url = None

    # -- hygiene -------------------------------------------------------------

    def setUp(self):
        import psycopg as _psycopg

        self._old_env = os.environ.get("SUPABASE_DB_URL")
        self._old_owner = (
            _auth.OWNER.email, _auth.OWNER.password_hash,
            _auth.OWNER.totp_secret, _auth.OWNER.totp_required,
        )
        self.url = type(self)._url
        os.environ["SUPABASE_DB_URL"] = self.url
        self._conn = _psycopg.connect(self.url)
        _truncate(self._conn)

    def tearDown(self):
        try:
            if self._conn is not None:
                self._conn.close()
        except Exception:
            pass
        if self._old_env is None:
            os.environ.pop("SUPABASE_DB_URL", None)
        else:
            os.environ["SUPABASE_DB_URL"] = self._old_env
        _auth.OWNER.email, _auth.OWNER.password_hash, _auth.OWNER.totp_secret, _auth.OWNER.totp_required = self._old_owner

    def conn(self, url=None):
        @contextlib.contextmanager
        def _cm():
            import psycopg
            c = psycopg.connect(url or self.url)
            try:
                yield c
            finally:
                c.close()
        return _cm()

    # -- tests --------------------------------------------------------------

    def test_migrations_apply_and_reapply_is_idempotent(self):
        first = _migrations.apply_migrations(self.url)
        self.assertEqual(first["applied"], [], "migrations already applied in setUpClass")
        self.assertEqual(sorted(first["skipped"]), ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])
        with self.conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT name FROM _migrations ORDER BY name")
                rows = [r[0] for r in cur.fetchall()]
        self.assertEqual(rows, ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])

    def test_concurrent_migration_apply_never_applies_twice(self):
        # Fresh instance: the interesting race is on an unmigrated schema.
        ctx = real_pg.start_real_pg()
        url = ctx.url
        applied = []
        errors = []
        lock = threading.Lock()

        def worker():
            try:
                result = _migrations.apply_migrations(url)
                with lock:
                    applied.extend(result["applied"])
            except Exception as exc:
                with lock:
                    errors.append(exc)

        try:
            with _thread_futures.ThreadPoolExecutor(max_workers=4) as pool:
                futures = [pool.submit(worker) for _ in range(4)]
                for f in futures:
                    f.result(timeout=120)
            self.assertEqual(errors, [], f"concurrent migration failure: {errors}")
            self.assertEqual(len(applied), len(set(applied)),
                             f"duplicate application detected: {applied}")
            self.assertLessEqual(len(applied), 3)
            with self.conn(url) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT name FROM _migrations ORDER BY name")
                    rows = [r[0] for r in cur.fetchall()]
            self.assertEqual(rows, ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])
        finally:
            ctx.stop()

    def test_durable_owner_session_roundtrip_and_token_hashing_at_rest(self):
        token = _auth.create_session(EMAIL)
        self.assertTrue(isinstance(token, str) and len(token) >= 32)
        with self.conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT token_hash, email, created_at, expires_at, totp_verified FROM sessions")
                rows = cur.fetchall()

        self.assertEqual(len(rows), 1, "exactly one durable session row")
        token_hash, email, _created, expires_at, totp_verified = rows[0]
        expected = hashlib.sha256(token.encode("utf-8")).hexdigest()
        self.assertEqual(token_hash, expected, "stored value must be the SHA-256 digest")
        self.assertNotEqual(token_hash, token)
        self.assertEqual(email, EMAIL)
        self.assertEqual(int(totp_verified), 0)
        self.assertGreater(expires_at, time.time())

        # The raw token must appear nowhere in the durable data — scan every
        # application table this instance holds, never just the sessions table.
        with self.conn() as conn:
            with conn.cursor() as cur:
                for table in ("sessions", "processed_outbox_events", "heartbeats", "paper_events", "audit_events", "_migrations"):
                    cur.execute(f"SELECT * FROM {table}")
                    for row in cur.fetchall():
                        for value in row:
                            self.assertNotIn(token, str(value) if value is not None else "",
                                             f"raw token leaked into {table}")

        # A fresh in-process validation (fresh durable read each call).
        session = _auth.validate_session(token)
        self.assertIsNotNone(session)
        self.assertEqual(session.email, EMAIL)
        self.assertEqual(session.token, token)

        _auth.delete_session(token)

    def test_totp_enabled_auth_and_wrong_rejection(self):
        _auth.OWNER.email = EMAIL
        _auth.OWNER.totp_secret = TOTP_SECRET
        _auth.OWNER.totp_required = True

        token = _auth.create_session(EMAIL, totp_verified=False)
        code = _auth._totp_digits(TOTP_SECRET)  # same RFC 6238 implementation
        self.assertTrue(_auth.verify_totp_session(token, code))

        session = _auth.validate_session(token)
        self.assertTrue(session.totp_verified, "TOTP-verified session must persist")
        with self.conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT totp_verified FROM sessions")
                self.assertEqual(int(cur.fetchone()[0]), 1)

        # Wrong code must not authenticate and must not persist the flag.
        token2 = _auth.create_session(EMAIL, totp_verified=False)
        self.assertFalse(_auth.verify_totp_session(token2, "000000"))
        session2 = _auth.validate_session(token2)
        self.assertFalse(session2.totp_verified)
        with self.conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT totp_verified FROM sessions WHERE token_hash = %s", (hashlib.sha256(token2.encode("utf-8")).hexdigest(),))
                self.assertEqual(int(cur.fetchone()[0]), 0)

        _auth.delete_session(token)
        _auth.delete_session(token2)

    def test_persistent_session_validation_and_restart_survival_subprocess(self):
        """A session created in one process must survive a process restart."""
        env_base = dict(os.environ)
        env_base["SUPABASE_DB_URL"] = self.url
        env_base["DY_OWNER_EMAIL"] = EMAIL
        env_base["DY_OWNER_TOTP_SECRET"] = TOTP_SECRET

        def spawn(action, **extra):
            env = dict(env_base, **extra)
            return subprocess.run(
                [sys.executable, "tests/pg_session_fixture.py", action],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=30,
            )

        create = spawn("create")
        self.assertEqual(create.returncode, 0, create.stderr + create.stdout)
        token = json.loads(create.stdout.strip().splitlines()[-1])["token"]
        self.assertTrue(token)

        # Process B (a restart): the token must still validate.
        validate = spawn("validate", DY_TEST_TOKEN=token)
        self.assertEqual(validate.returncode, 0, validate.stderr + validate.stdout)
        self.assertEqual(json.loads(validate.stdout.strip().splitlines()[-1])["ok"], True,
                         "session must survive a process restart")

        # Process C (a fresh restart): TOTP verification in a new process.
        code = _auth._totp_digits(TOTP_SECRET)
        verify = spawn("totp-verify", DY_TEST_TOKEN=token, DY_TEST_TOTP_CODE=code)
        self.assertEqual(verify.returncode, 0, verify.stderr + verify.stdout)
        totp_payload = json.loads(verify.stdout.strip().splitlines()[-1])
        self.assertTrue(totp_payload["ok"], "TOTP verification across a restart")
        self.assertTrue(totp_payload["totp_verified"], "TOTP flag must persist durably")

        # Restart with a cleared in-memory client state is covered by the
        # subprocesses themselves: they never shared the parent's cache.
        # Durable logout from another restart, then validation must fail closed.
        delete = spawn("delete", DY_TEST_TOKEN=token)
        self.assertEqual(delete.returncode, 0, delete.stderr + delete.stdout)
        after = spawn("validate", DY_TEST_TOKEN=token)
        self.assertEqual(json.loads(after.stdout.strip().splitlines()[-1])["ok"], False,
                         "durable logout must kill the session across restarts")

    def test_expired_session_row_is_rejected(self):
        token = _auth.create_session(EMAIL)
        hashed = hashlib.sha256(token.encode("utf-8")).hexdigest()
        old_expiry = time.time() - 3600
        with self.conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE sessions SET expires_at = %s WHERE token_hash = %s", (old_expiry, hashed))
            conn.commit()
        self.assertIsNone(_auth.validate_session(token))

    def test_durable_logout_and_logout_failure_fails_closed(self):
        # Happy path on the class instance.
        token = _auth.create_session(EMAIL)
        _auth.delete_session(token)
        self.assertIsNone(_auth.validate_session(token))
        with self.conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM sessions WHERE token_hash = %s", (hashlib.sha256(token.encode("utf-8")).hexdigest(),))
                self.assertEqual(cur.fetchone()[0], 0, "durable row must be deleted")

        # An already-absent session is idempotent success, never an error.
        _auth.delete_session("never-issued-token-123")

        # Outage: fresh ephemeral instance, session created, server stopped,
        # then logout must fail closed — never report a durable logout that
        # never happened (and never silently fall back to in-memory state).
        ctx = real_pg.EmbeddedPostgres()
        url = ctx.start()
        saved_env, saved_owner = dict(os.environ), (
            _auth.OWNER.email, _auth.OWNER.password_hash, _auth.OWNER.totp_secret, _auth.OWNER.totp_required,
        )
        os.environ["SUPABASE_DB_URL"] = url
        try:
            _migrations.apply_migrations(url)
            token = _auth.create_session(EMAIL)
            with self.conn(url) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM sessions")
                    self.assertEqual(cur.fetchone()[0], 1)
            ctx.stop()
            with self.assertRaises(_auth.SessionPersistenceError):
                _auth.delete_session(token)
            # Validation during outage fails closed too (never "ok").
            self.assertIsNone(_auth.validate_session(token))
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
            _auth.OWNER.email, _auth.OWNER.password_hash, _auth.OWNER.totp_secret, _auth.OWNER.totp_required = saved_owner
            ctx.stop()

    def test_outbox_replay_and_duplicate_prevention(self):
        tmp_dir = Path(tempfile.mkdtemp())
        outbox_path = tmp_dir / "outbox.db"
        outbox = Outbox(str(outbox_path))
        try:
            outbox.enqueue("heartbeat", {"ts": "2026-12-28T00:00:00+00:00", "worker": "ladder", "status": "alive"})
            with self.conn() as conn:
                result1 = outbox.replay(conn)
                self.assertEqual(result1.get("replayed", 0), 1, result1)
                result2 = outbox.replay(conn)
                self.assertEqual(result2.get("replayed", 0), 0, "replay must never double-insert")
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM heartbeats")
                    self.assertEqual(cur.fetchone()[0], 1, "ledger insert must never happen twice")
                    cur.execute("SELECT COUNT(*) FROM processed_outbox_events")
                    self.assertEqual(cur.fetchone()[0], 1)
        finally:
            outbox.close()
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_readiness_during_outage_and_recovery(self):
        import nexus_ai.pg as pg_mod

        # Phase 1: up + healthy.
        ctx = real_pg.start_real_pg()
        saved_env = dict(os.environ)
        os.environ["SUPABASE_DB_URL"] = ctx.url
        try:
            _migrations.apply_migrations(ctx.url)
            self.assertTrue(pg_mod.ping(), "healthy when the server is up")
            m = _migrations.migrations_applied()
            self.assertTrue(m["ok"], m)

            # Phase 2: outage — honest failure, never fabricated success.
            ctx.stop()
            self.assertFalse(pg_mod.ping(), "outage must be honest, not swallowed")
            m = _migrations.migrations_applied()
            self.assertFalse(m["ok"], m)
            self.assertTrue(m.get("pending") or m.get("registry_missing"))
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
            ctx.stop()

        # Phase 3: recovery — fresh instance: honest pending, then applied.
        ctx2 = real_pg.start_real_pg()
        saved_env = dict(os.environ)
        os.environ["SUPABASE_DB_URL"] = ctx2.url
        try:
            self.assertTrue(pg_mod.ping(), "ready again after recovery")
            m = _migrations.migrations_applied()
            self.assertFalse(m["ok"], m)
            self.assertEqual(sorted(m["pending"]), ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])
            _migrations.apply_migrations(ctx2.url)
            self.assertTrue(_migrations.migrations_applied()["ok"])
            self.assertTrue(pg_mod.ping(), "healthy again after re-applying migrations")
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
            ctx2.stop()


if __name__ == "__main__":
    unittest.main()
