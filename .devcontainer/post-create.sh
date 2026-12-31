#!/bin/bash
# DY-TRADES devcontainer setup (Codespaces) — runs ONCE at codespace creation.
#
# Mirrors the Dockerfile's own steps, but adapts the environment for a local
#, loopback-only, paper-only development environment:
#   1. Install the pinned runtime dependencies (same as the Dockerfile)
#   2. Install a local loopback PostgreSQL (dev only — production on Railway
#      uses Supabase, which is deliberately NOT wired in here)
#   3. Create the dev database + role (idempotent)
#   4. Relax loopback-only TCP auth to trust (loopback only — no external
#      interface ever; the app connects to 127.0.0.1:5432)
#   5. Create the /data outbox directory (same path as the Dockerfile)
#   6. Run migrations (same command as the Railway pre-deploy step)
#
# This script is NEVER allowed to read or print secrets — it reads only the
# container env (containerEnv values are non-sensitive dev-only settings).
# It never commits files, never stores credentials, never touches external
# services or repositories.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "==> [1/6] Installing pinned runtime dependencies (same as the Dockerfile)"
pip install --no-cache-dir -r requirements.txt

echo "==> [2/6] Installing local loopback PostgreSQL (dev only)"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends postgresql postgresql-contrib

echo "==> [3/6] Starting the local cluster and creating the database"
PG_MAJOR="$(ls /etc/postgresql | head -1)"
service postgresql start || pg_ctlcluster "$PG_MAJOR" main start

# Idempotent role + database creation (safe to re-run).
su - postgres -c "psql -v ON_ERROR_STOP=1 -q -c 'CREATE ROLE dy_trades LOGIN SUPERUSER;'" 2>/dev/null \
  || echo "    role 'dy_trades' already exists"
su - postgres -c "psql -v ON_ERROR_STOP=1 -q -c 'CREATE DATABASE dy_trades OWNER dy_trades;'" 2>/dev/null \
  || echo "    database 'dy_trades' already exists"

echo "==> [4/6] Relaxing loopback TCP auth to trust (127.0.0.1/::1 only)"
PG_HBA="/etc/postgresql/${PG_MAJOR}/main/pg_hba.conf"
sed -i -E 's/^(host\s+all\s+all\s+127\.0\.0\.1\/32\s+)\S+/\1trust/' "$PG_HBA"
sed -i -E 's/^(host\s+all\s+all\s+::1\/128\s+)\S+/\1trust/' "$PG_HBA"
# Fail closed and loudly if the relax did not take effect — never continue
# into a silent half-configured database.
grep -E '^host\s+all\s+all\s+127\.0\.0\.1\/32\s+trust' "$PG_HBA" >/dev/null \
  || {
    echo "ERROR: loopback TCP auth was not relaxed for 127.0.0.1/32 — refusing to continue" >&2
    echo "Current host lines:" >&2
    grep -E '^host' "$PG_HBA" >&2 || true
    exit 1
  }
service postgresql reload || pg_ctlcluster "$PG_MAJOR" main reload

echo "==> [5/6] Creating the outbox directory (same path as the Dockerfile)"
mkdir -p /data

echo "==> [6/6] Running migrations (explicit — same command as the Railway pre-deploy step)"
python -m nexus_ai.migrations

echo
echo "DY-TRADES Codespaces setup complete."
echo "Owner login values are separate: run scripts/codespaces_owner_setup.py"
echo "inside the codespace and paste the values into Codespaces secrets."
