"""Create private owner credential files for DY-TRADES production.

Usage (never pass the password as a command-line argument — it would appear
in shell history and process lists):

    DY_OWNER_EMAIL=owner@example.com \
    DY_OWNER_PASSWORD='your-strong-password' \
    python3 scripts/create_owner_credentials.py /data/owner [--totp] [--output-dir DIR]

What it does (fail-safe: refuses to overwrite existing files):

    <output-dir>/email              — owner email (plain text, 0600)
    <output-dir>/password_hash      — PBKDF2-HMAC-SHA256 hash (0600)
    <output-dir>/totp_secret        — optional base32 TOTP secret (0600)

Then set these Railway variables (example for /data/owner):

    DY_OWNER_EMAIL_FILE       = /data/owner/email
    DY_OWNER_PASSWORD_HASH_FILE = /data/owner/password_hash
    DY_OWNER_TOTP_SECRET_FILE = /data/owner/totp_secret   (optional, if --totp)

The owner secret files must never be committed to the repository (section A6).
They live only in the /data volume. The helper refuses to overwrite them.
"""
from __future__ import annotations

import argparse
import base64
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai.auth import hash_password


def _private_file(path: Path, content: str) -> None:
    if path.exists():
        raise SystemExit(f"refusing to overwrite existing file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + "\n", encoding="ascii")
    os.chmod(path, 0o600)


def main() -> None:
    parser = argparse.ArgumentParser(description="Create private owner credential files for DY-TRADES")
    parser.add_argument("output_dir", type=Path, help="directory to write email/hash/secret into")
    parser.add_argument("--totp", action="store_true", help="also generate an optional base32 TOTP secret")
    parser.add_argument("--print-totp-secret", action="store_true",
                         help="print the TOTP secret to the terminal once (for authenticator enrollment)")
    args = parser.parse_args()

    email = os.environ.get("DY_OWNER_EMAIL", "").strip()
    password = os.environ.get("DY_OWNER_PASSWORD", "")
    if not email or not password:
        raise SystemExit("set DY_OWNER_EMAIL and DY_OWNER_PASSWORD in the environment "
                         "(do not pass the password as a command-line argument)")
    if "@" not in email:
        raise SystemExit("DY_OWNER_EMAIL must look like an email address")
    if len(password) < 12:
        raise SystemExit("password must be at least 12 characters")

    output_dir: Path = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(output_dir, 0o700)

    _private_file(output_dir / "email", email)
    _private_file(output_dir / "password_hash", hash_password(password))

    print(f"wrote owner email + password hash to {output_dir}/")
    print("Next: set Railway variables pointing at these files (see the Railway setup notes).")

    if args.totp:
        secret = base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")
        _private_file(output_dir / "totp_secret", secret)
        print(f"wrote optional TOTP secret to {output_dir / 'totp_secret'}")
        if args.print_totp_secret:
            print()
            print("=" * 60)
            print("ONE-TIME TOTP SECRET — enter it into your authenticator app:")
            print(secret)
            print("=" * 60)
            print("This secret is printed once. Do not paste it into chat or committed files.")
            print("After enrolling, delete this terminal scrollback if your device allows.")
        else:
            print("Re-run with --print-totp-secret to print the secret for authenticator enrollment.")


if __name__ == "__main__":
    main()
