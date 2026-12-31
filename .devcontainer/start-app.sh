#!/bin/bash
# DY-TRADES devcontainer start (Codespaces) — runs EVERY time the codespace
# (re)starts.
#
# Responsibilities:
#   1. Ensure the local loopback PostgreSQL cluster is running
#   2. Run migrations (idempotent) — fail closed if the database is broken
#   3. Start the app with the Dockerfile's real start command:
#         CMD ["python", "-m", "nexus_ai.server"]
#      The Dockerfile's entrypoint (docker-entrypoint.sh) exists to fix
#      Railway volume ownership before dropping to a non-root user; it is not
#      used here (this environment runs its own container as the codespace
#      user and has no mounted volume). Env is identical to the Dockerfile's
#      intent: production mode + paper-only + loopback bind.
#
# The app binds 127.0.0.1 only (never 0.0.0.0) — the port stays private.
# Paper-only mode stays on (the app has no live execution path).
# Secrets come exclusively from Codespaces secrets (injected as env vars).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "==> Ensuring local loopback PostgreSQL is running"
if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
  service postgresql start >/dev/null 2>&1 \
    || pg_ctlcluster "$(ls /etc/postgresql | head -1)" main start >/dev/null 2>&1 \
    || true
  for _ in $(seq 1 30); do
    pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1 && break
    sleep 1
  done
fi
pg_isready -h 127.0.0.1 -p 5432 || {
  echo "ERROR: local PostgreSQL is not ready — refusing to start the app" >&2
  exit 1
}

echo "==> Running migrations (idempotent)"
python -m nexus_ai.migrations || {
  echo "ERROR: migrations failed — refusing to start against a half-migrated schema" >&2
  exit 1
}

if pgrep -f "nexus_ai.server" >/dev/null 2>&1; then
  echo "DY-TRADES is already running (port ${PORT:-8000})"
  exit 0
fi

echo "==> Starting DY-TRADES (Dockerfile real start command)"
nohup python -m nexus_ai.server > /tmp/dy-trades-server.log 2>&1 &
sleep 1

echo "DY-TRADES started on 127.0.0.1:${PORT:-8000} (paper-only; live execution disabled)"
echo "Server log: /tmp/dy-trades-server.log"
echo "Health:     curl -s http://127.0.0.1:${PORT:-8000}/api/health"
