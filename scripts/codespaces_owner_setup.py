#!/usr/bin/env python3
"""DY-TRADES Codespaces owner-setup helper (one-time, per environment).

This is the ONE helper script for setting up owner login in a Codespace.
It securely asks for the owner email and password, and derives the remaining
login values with the app's own auth module (never a re-implementation).

What it does:
  1. Prompts for the owner email (plain — not a secret) and password (hidden
     via getpass; never echoed, never logged, never stored).
  2. Derives the remaining login values:
       - DY_OWNER_PASSWORD_HASH  (PBKDF2-HMAC-SHA256 $pbkdf2$<salt>$<digest>)
       - DY_OWNER_TOTP_SECRET    (optional base32 secret, enables 2FA)
  3. Self-verifies the hash against the password as typed — the hash is only
     shown if the verification passes.
  4. Prints the values for the owner to store as Codespaces secrets.

What it NEVER does:
  - stores the password anywhere (file, env var, cache, repo, database)
  - logs or echoes the password anywhere (stdout shows only derived values)
  - logs the password hash or TOTP secret (no logging at all)
  - writes anything outside stdout
  - reads or commits secrets from/to the repository

Usage (inside the Codespace or any checkout with the app's dependencies):
    python3 scripts/codespaces_owner_setup.py

The password is read fresh each run. The hash and TOTP secret are printed so
they can be pasted into GitHub Codespaces secrets
(Settings -> Secrets and variables -> Codespaces -> New repository secret).
Store them as SECRETS, never in the repository. Keep them secret like the
password itself: anyone holding DY_OWNER_PASSWORD_HASH can verify their own
login attempt, and anyone holding DY_OWNER_TOTP_SECRET can generate valid TOTP
codes.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

# Make the repo importable regardless of the caller's working directory.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_auth():
    try:
        from nexus_ai.auth import (
            generate_totp_secret,
            hash_password,
            verify_password,
        )
    except Exception as exc:  # noqa: BLE001 - fail closed with honest output
        print(f"error: cannot import the app's auth module: {exc}", file=sys.stderr)
        print("hint: run this from the repository root with the app's dependencies installed", file=sys.stderr)
        raise SystemExit(2)
    return hash_password, verify_password, generate_totp_secret


def _ask(prompt: str, *, secret: bool = False) -> str:
    """Read one line from the user with a visible prompt.

    Secrets are hidden with getpass when stdin is a TTY. Non-TTY stdin (tests,
    pipes) falls back to readline with a loud warning — piped input is not a
    confidential channel and must never be used with a real password.
    """
    if sys.stdin.isatty():
        return getpass.getpass(prompt) if secret else input(prompt)
    print(prompt, end="", file=sys.stderr, flush=True)
    if secret:
        print("note: stdin is not a TTY; the password read below is NOT confidential", file=sys.stderr, flush=True)
    return sys.stdin.readline().rstrip("\n")


def _prompt_yes_no(prompt: str, default: bool = True) -> bool:
    suffix = " [Y/n] " if default else " [y/N] "
    raw = _ask(prompt + suffix).strip().lower()
    if not raw:
        return default
    return raw in ("y", "yes", "1", "true", "on")


def main() -> int:
    parser = argparse.ArgumentParser(description="DY-TRADES Codespaces owner-setup helper.")
    parser.add_argument(
        "--no-totp",
        action="store_true",
        help="skip generating a TOTP secret (owner login with password only)",
    )
    args = parser.parse_args()

    hash_password, verify_password, generate_totp_secret = _load_auth()

    if sys.stdin.isatty():
        print("DY-TRADES Codespaces owner-setup")
        print("The password is hidden and never stored. Only its hash is shown,")
        print("for you to store as a Codespaces secret. Never paste it into the repo.")
        print()

    email = _ask("Owner email: ").strip()
    if not email or "@" not in email or email != email.strip():
        print("error: a valid owner email is required", file=sys.stderr)
        return 2

    password = _ask("Owner password: ", secret=True)
    if len(password) < 12:
        print("error: password must be at least 12 characters", file=sys.stderr)
        return 2
    confirm = _ask("Confirm password: ", secret=True)
    if password != confirm:
        print("error: passwords do not match", file=sys.stderr)
        return 2

    enable_totp = False if args.no_totp else _prompt_yes_no("Enable TOTP two-step login?", default=True)

    # Derive values with the app's own auth module (never a re-implementation).
    password_hash = hash_password(password)
    if not verify_password(password_hash, password):
        print("error: self-check failed — the derived hash does not verify the password", file=sys.stderr)
        return 2

    totp_secret = generate_totp_secret() if enable_totp else None

    print()
    print("=" * 72)
    print("DY-TRADES — owner login values (shown once; never stored)")
    print("=" * 72)
    print()
    print("Store these as Codespaces secrets (never commit them):")
    print("  GitHub -> Settings -> Secrets and variables -> Codespaces")
    print("  -> New repository secret (the creation-time recommended-secrets")
    print("  prompt also offers this). Then stop & restart the codespace so the")
    print("  app reads the secrets at startup.")
    print()
    print(f"DY_OWNER_EMAIL         = {email}")
    print(f"DY_OWNER_PASSWORD_HASH = {password_hash}")
    if totp_secret:
        print(f"DY_OWNER_TOTP_SECRET   = {totp_secret}")
    print()
    print("Keep the hash and TOTP secret as secret as the password itself:")
    print("anyone with the hash can attempt the owner password, and anyone")
    print("with the TOTP secret can generate valid two-step codes.")
    print()
    print("The password itself is never stored here. Re-running this script")
    print("generates a NEW hash and TOTP secret — old values stop working.")
    print()
    if not enable_totp:
        print("TOTP is disabled: owner login is password-only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
