#!/usr/bin/env python3
"""Subprocess fixture: durable owner session lifecycle against real Postgres.

Spawned by tests/test_real_pg_acceptance.py to prove that a session created in
one process is durable and validatable in ANOTHER process (restart survival).

Never receives credentials on argv: the session token and the TOTP code are
passed via environment variables, the connection URL via SUPABASE_DB_URL in
the environment. Prints one JSON object to stdout (never to stderr):
  create      -> {"token": "...", "email": "..."}
  validate    -> {"ok": true/false, "email": "..."|null, "totp_verified": bool|null}
  totp-verify -> {"ok": bool, "totp_verified": bool|null}
  delete     -> {"ok": true}  |  exits 3 and prints {"error": "SessionPersistenceError"}
"""
import json
import os
import sys

sys.path.insert(0, str(os.path.dirname(os.path.abspath(__file__)) + "/.."))

from nexus_ai import auth as _auth  # noqa: E402


def _configure_owner():
    # Mirror load_owner_config()'s OWNER mutation without requiring a password
    # file: the durable session write/read path is the thing under test.
    _auth.OWNER.email = os.environ.get("DY_OWNER_EMAIL", "") or None
    _auth.OWNER.totp_secret = os.environ.get("DY_OWNER_TOTP_SECRET", "") or None
    _auth.OWNER.totp_required = bool(_auth.OWNER.totp_secret)


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "missing action"}))
        return 2
    _configure_owner()
    action = sys.argv[1]
    if action == "create":
        email = os.environ.get("DY_OWNER_EMAIL", "owner@example.com")
        totp_verified = os.environ.get("DY_OWNER_TOTP_VERIFIED", "") == "1"
        try:
            token = _auth.create_session(email, totp_verified=totp_verified)
        except Exception as exc:
            print(json.dumps({"error": type(exc).__name__}))
            return 3
        print(json.dumps({"token": token, "email": email}))
        return 0
    if action == "validate":
        token = os.environ.get("DY_TEST_TOKEN", "")
        session = _auth.validate_session(token)
        if session is None:
            print(json.dumps({"ok": False, "email": None, "totp_verified": None}))
            return 0
        print(json.dumps({"ok": True, "email": session.email, "totp_verified": session.totp_verified}))
        return 0
    if action == "totp-verify":
        token = os.environ.get("DY_TEST_TOKEN", "")
        code = os.environ.get("DY_TEST_TOTP_CODE", "")
        try:
            ok = _auth.verify_totp_session(token, code)
        except Exception:
            ok = False
        session = _auth.validate_session(token) if ok else None
        print(json.dumps({"ok": bool(ok), "totp_verified": session.totp_verified if session else None}))
        return 0
    if action == "delete":
        token = os.environ.get("DY_TEST_TOKEN", "")
        try:
            _auth.delete_session(token)
        except _auth.SessionPersistenceError:
            print(json.dumps({"error": "SessionPersistenceError"}))
            return 3
        print(json.dumps({"ok": True}))
        return 0
    print(json.dumps({"error": "unknown action"}))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
