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
    def test_apply_creates_core_tables_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "core.db")
            result = apply_migrations(db)
            self.assertIn("001_core.sql", result["applied"])
            conn = sqlite3.connect(db)
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            expected = {"_migrations", "users", "instruments", "bars", "quotes",
                        "strategies", "backtests", "cases", "gate_results",
                        "research", "fills", "positions", "lessons",
                        "settings", "alerts", "heartbeats"}
            self.assertTrue(expected <= tables, f"missing: {expected - tables}")
            # idempotency
            result2 = apply_migrations(db)
            self.assertEqual(result2["applied"], [])
            self.assertIn("001_core.sql", result2["skipped"])
            conn.close()

    def test_bars_unique_constraint(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "core.db")
            apply_migrations(db)
            conn = sqlite3.connect(db)
            conn.execute(
                "INSERT INTO bars(instrument_id, timeframe, open_time, o, h, l, c, source) VALUES(?,?,?,?,?,?,?,?)",
                ("BTCUSDT.SPOT", "1h", "2026-12-01T00:00:00+00:00", 1, 2, 0.5, 1.5, "test"))
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO bars(instrument_id, timeframe, open_time, o, h, l, c, source) VALUES(?,?,?,?,?,?,?,?)",
                    ("BTCUSDT.SPOT", "1h", "2026-12-01T00:00:00+00:00", 1, 2, 0.5, 1.5, "test"))
            conn.close()

    def test_cases_unique_signal_key_and_gate_results_fk_index(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "core.db")
            apply_migrations(db)
            conn = sqlite3.connect(db)
            conn.execute(
                "INSERT INTO cases(signal_key, instrument_id, regime, state) VALUES(?,?,?,?)",
                ("sig-1", "BTCUSDT.SPOT", "trending_up", "open"))
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO cases(signal_key, instrument_id, regime, state) VALUES(?,?,?,?)",
                    ("sig-1", "BTCUSDT.SPOT", "ranging", "open"))
            # gate_results rows reference a case id (FK-less but index exists)
            conn.execute(
                'INSERT INTO gate_results(case_id, gate, passed, "limit", at) VALUES(?,?,?,?,?)',
                (1, "data", 1, "fresh", "2026-12-05T00:00:00+00:00"))
            conn.execute("SELECT COUNT(*) FROM gate_results")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM gate_results").fetchone()[0], 1)
            conn.close()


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
