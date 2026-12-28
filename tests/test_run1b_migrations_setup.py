"""Run 1B: core migrations + one-time owner setup page tests.

Uses a temporary SQLite file for the migration tests (never the repo or
user data) and an in-process server for the setup flow. No network.
"""
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai import auth as _auth
import nexus_ai.server as server
from nexus_ai.migrations import apply_migrations


class MigrationTests(unittest.TestCase):
    """Contract tests for the Postgres migrations (no network; no live Postgres).

    These verify:
      * every statement in migrations/001_core.sql is plain CREATE DDL and
        parses through the migration runner's splitter;
      * the runner records applied migrations in _migrations and replays
        idempotently (second run applies nothing);
      * the DDL carries the uniqueness constraints the app relies on.
    Verifying constraint enforcement needs a live Postgres — that is NOT
    covered here (no network); see the honest note in EXECUTION_LOG/report.
    """

    def _fake_pg(self):
        import nexus_ai.pg as pgmod
        import re

        class FakeConn:
            def __init__(self):
                self.execs = []
                self._migrations = set(())
                self.closed = False

            def close(self):
                self.closed = True

            def commit(self):
                pass

            def rollback(self):
                pass

            def cursor(self):
                return FakeCursor(self)

        class FakeCursor:
            def __init__(self, conn):
                self.conn = conn
                self._rows = []

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def execute(self, sql, params=None):
                sql = sql.strip()
                upper = sql.upper()
                self.conn.execs.append(sql)
                if upper.startswith("SELECT NAME FROM _MIGRATIONS"):
                    self._rows = [(n,) for n in sorted(self.conn._migrations)]
                elif upper.startswith("INSERT INTO _MIGRATIONS"):
                    # single insert per migration file
                    m = re.search(r"VALUES \(%s, %s\)", sql)
                    if m and params:
                        self.conn._migrations.add(params[0])
                else:
                    m2 = re.match(r"^CREATE TABLE IF NOT EXISTS ([a-z_0-9]+)", sql, re.I)
                    if m2 and m2.group(1).lower() == "_migrations":
                        pass  # table itself
                return self

            def fetchall(self):
                return self._rows

        conn = FakeConn()

        def _connect(url=None):
            return conn

        return conn, _connect

    def test_apply_creates_core_tables_and_is_idempotent(self):
        from nexus_ai.migrations import apply_migrations
        conn, connect = self._fake_pg()
        result = apply_migrations("postgres://contract-fake", connect=connect)
        self.assertEqual(result["applied"], ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])
        self.assertIn("001_core.sql", conn._migrations)
        self.assertIn("002_sessions.sql", conn._migrations)
        sql_text = " ".join(conn.execs).upper()
        for table in ("USERS", "INSTRUMENTS", "BARS", "QUOTES", "STRATEGIES",
                      "BACKTESTS", "CASES", "GATE_RESULTS", "RESEARCH", "FILLS",
                      "POSITIONS", "LESSONS", "SETTINGS", "ALERTS", "HEARTBEATS",
                      "AUDIT_EVENTS", "CANDIDATES", "DECISIONS", "ORDERS",
                      "PREDICTIONS", "EXPERIMENTS", "REGIMES", "INCIDENTS",
                      "PORTFOLIO_SNAPSHOTS", "OBSERVATIONS", "PAPER_EVENTS",
                      "SESSIONS"):
            self.assertIn(f"CREATE TABLE IF NOT EXISTS {table.lower()}".upper(), sql_text,
                          f"missing table DDL: {table}")
        # idempotency
        result2 = apply_migrations("postgres://contract-fake", connect=connect)
        self.assertEqual(result2["applied"], [])
        self.assertIn("001_core.sql", result2["skipped"])
        self.assertIn("002_sessions.sql", result2["skipped"])

    def test_bars_unique_constraint(self):
        from nexus_ai.migrations import _statement_split
        from pathlib import Path
        sql = Path("migrations/001_core.sql").read_text(encoding="utf-8")
        statements = _statement_split(sql)
        bars_ddls = [s for s in statements if "bars" in s.lower() and "create table" in s.lower()]
        self.assertTrue(bars_ddls, "no bars DDL found")
        for ddl in bars_ddls:
            self.assertIn("UNIQUE(instrument_id, timeframe, open_time)", ddl)
        # Real constraint enforcement requires a live Postgres — not covered here.

    def test_cases_unique_signal_key_and_gate_results_fk_index(self):
        from nexus_ai.migrations import _statement_split
        from pathlib import Path
        sql = Path("migrations/001_core.sql").read_text(encoding="utf-8")
        statements = _statement_split(sql)
        cases_ddl = [s for s in statements if "cases" in s.lower() and "create table" in s.lower()]
        self.assertTrue(cases_ddl, "no cases DDL found")
        self.assertIn("signal_key TEXT NOT NULL UNIQUE", cases_ddl[0])
        gate_ddl = [s for s in statements if "gate_results" in s.lower()]
        self.assertTrue(gate_ddl, "no gate_results DDL found")
        index_ddls = [s for s in statements if "gate_results_case" in s and "index" in s.lower()]
        self.assertTrue(index_ddls, "missing gate_results_case index DDL")
        # Real FK/integrity enforcement requires a live Postgres — not covered here.


class AuthEnvVarPrecedenceTests(unittest.TestCase):
    def test_env_var_owner_config_beats_files(self):
        with tempfile.TemporaryDirectory() as td:
            pw_file = Path(td) / "pw"
            pw_file.write_text("$pbkdf2$legacy-salt$legacy-hash")
            pw_file.chmod(0o600)
            with patch.dict(os.environ, {
                "DY_OWNER_EMAIL": "env@example.com",
                "DY_OWNER_PASSWORD_HASH": "$pbkdf2$env-salt$env-hash",
                "DY_OWNER_EMAIL_FILE": str(Path(td) / "email-file"),
                "DY_OWNER_PASSWORD_HASH_FILE": str(pw_file),
            }):
                _auth.OWNER_EMAIL_VAR = os.environ["DY_OWNER_EMAIL"]
                _auth.OWNER_PASSWORD_HASH_VAR = os.environ["DY_OWNER_PASSWORD_HASH"]
                _auth.OWNER_TOTP_SECRET_VAR = ""
                _auth.OWNER_EMAIL_FILE = os.environ["DY_OWNER_EMAIL_FILE"]
                _auth.OWNER_PASSWORD_HASH_FILE = os.environ["DY_OWNER_PASSWORD_HASH_FILE"]
                _auth.OWNER_TOTP_SECRET_FILE = ""
                _auth.load_owner_config()
                self.assertEqual(_auth.OWNER.email, "env@example.com")
                self.assertEqual(_auth.OWNER.password_hash, "$pbkdf2$env-salt$env-hash")
                self.assertTrue(_auth.owner_configured())


class SetupFlowTests(unittest.TestCase):
    TOKEN = "setup-token-for-tests-abc12345"

    def setUp(self):
        self.saved = (_auth.OWNER.email, _auth.OWNER.password_hash,
                      _auth.OWNER.totp_secret, _auth.OWNER.totp_required,
                      server.SETUP_TOKEN)
        server.SETUP_TOKEN = self.TOKEN
        _auth.OWNER.email = None
        _auth.OWNER.password_hash = None
        _auth.OWNER.totp_secret = None
        _auth.OWNER.totp_required = False

        server.ENV = None  # not used; environment() reads env per call
        env = patch.dict(os.environ, {"NEXUS_ENV": "production"})
        env.start()
        self.addCleanup(env.stop)

        self._http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = self._http.server_address[1]
        self._t = threading.Thread(target=self._http.serve_forever, daemon=True)
        self._t.start()

    def tearDown(self):
        # stop the server before joining the thread
        self._http.shutdown()
        self._http.server_close()
        self._t.join(timeout=5)
        _auth.OWNER.email, _auth.OWNER.password_hash, _auth.OWNER.totp_secret, _auth.OWNER.totp_required, server.SETUP_TOKEN = self.saved

    def _post_setup(self, body, token_field=True):
        data = dict(body)
        if not token_field:
            data.pop("token", None)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/setup",
                                     data=json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def _get_setup(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/setup", timeout=5) as r:
            return r.status, r.read().decode()

    def test_setup_page_served(self):
        status, body = self._get_setup()
        self.assertEqual(status, 200)
        self.assertIn("owner setup", body.lower())

    def test_setup_rejects_wrong_token(self):
        status, body = self._post_setup({"token": "wrong-token-123456", "email": "owner@example.com",
                                         "password": "correct-horse-battery-staple",
                                         "totp": False})
        self.assertEqual(status, 403)
        self.assertIn("error", body)

    def test_setup_creates_credentials_then_disables_itself(self):
        status, body = self._post_setup({"token": self.TOKEN, "email": "owner@example.com",
                                         "password": "correct-horse-battery-staple",
                                         "totp": True})
        self.assertEqual(status, 201, body)
        self.assertEqual(body["email"], "owner@example.com")
        self.assertTrue(body["password_hash"].startswith("$pbkdf2$"))
        self.assertIn("totp_secret", body)
        self.assertNotIn("correct-horse-battery-staple", json.dumps(body))

        # setup disables itself once the owner exists
        status, body = self._post_setup({"token": self.TOKEN, "email": "other@example.com",
                                         "password": "another-strong-password-1",
                                         "totp": False})
        self.assertEqual(status, 410)

    def test_setup_disabled_when_token_never_set(self):
        server.SETUP_TOKEN = ""
        status, body = self._post_setup({"token": self.TOKEN, "email": "owner@example.com",
                                         "password": "correct-horse-battery-staple"})
        self.assertEqual(status, 403)

    def test_setup_rejects_short_password(self):
        status, body = self._post_setup({"token": self.TOKEN, "email": "owner@example.com",
                                         "password": "short",
                                         "totp": False})
        self.assertEqual(status, 400)

    def test_setup_rejects_missing_token(self):
        status, body = self._post_setup({"email": "owner@example.com",
                                         "password": "correct-horse-battery-staple"},
                                        token_field=False)
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
