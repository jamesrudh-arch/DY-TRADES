# DY-TRADES / NEXUS-AI — Paper trading platform (production: Railway + Supabase)
#
# The application binds 0.0.0.0:$PORT directly inside the container — the
# application itself is configured for production binding (NEXUS_BIND_HOST=0.0.0.0,
# NEXUS_ENV=production). No proxy sidecar is required or used.
#
# The SQLite outbox is retained solely as the pending-write queue (durable
# system of record is Supabase Postgres); it lives on the Railway volume
# /data so it survives container restarts. Railway mounts volumes ROOT-OWNED
# at container start; the entrypoint initializes the mounted volume's ownership
# and permissions, drops to the non-root user and execs the app — it never
# runs the app as root and never falls back to in-memory mode.
#
# NOTE: do NOT add a VOLUME instruction to this file — Railway's Dockerfile
# builder rejects any VOLUME instruction ("docker VOLUME ... is not supported,
# use Railway Volumes"). The /data volume is attached by Railway
# (.railway/railway.ts or railway.toml [[volumes]]), not by this image.
FROM python:3.11-slim

WORKDIR /app

# Runtime dependencies (stdlib + pinned psycopg/cryptography)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application source
COPY nexus_ai/ ./nexus_ai/
COPY static/ ./static/
COPY Makefile ./
COPY migrations/ ./migrations/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 755 /usr/local/bin/docker-entrypoint.sh

# Non-root runtime user (dbus/nologin shell — the entrypoint sets the drop).
# The container STARTS as root and the entrypoint drops to nexus before the
# app runs — see docker-entrypoint.sh.
RUN useradd -m -s /bin/bash nexus && chown -R nexus:nexus /app

# Production binds 0.0.0.0; Railway injects PORT (do not hardcode it here).
# NEXUS_ENV=production enables owner-session auth + fail-closed health.
# NEXUS_DB persists the local pending-write outbox on the mounted volume;
# the durable ledger lives in Supabase Postgres (SUPABASE_DB_URL required).
ENV NEXUS_ENV=production
ENV NEXUS_BIND_HOST=0.0.0.0
ENV NEXUS_DB=/data/nexus_paper.db

# Persistent data directory for the outbox queue (Supabase is the durable
# record). Railway mounts a volume at /data (root-owned); the entrypoint fixes
# ownership before dropping to nexus. Without a mount, /data lives in the
# image layer and the outbox survives only the container's life.
RUN mkdir -p /data && chown nexus:nexus /data

# Direct start; migrations run explicitly via Railway's pre-deploy command
# (python -m nexus_ai.migrations), not at container startup.
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["python", "-m", "nexus_ai.server"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=5)" || exit 1
