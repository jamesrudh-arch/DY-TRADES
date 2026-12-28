# DY-TRADES / NEXUS-AI — Paper trading platform (production: Railway + Supabase)
#
# The application binds 0.0.0.0:$PORT directly inside the container — the
# application itself is configured for production binding (NEXUS_BIND_HOST=0.0.0.0,
# NEXUS_ENV=production). No proxy sidecar is required or used.
#
# The SQLite outbox is retained solely as the pending-write queue (durable
# system of record is Supabase Postgres); it lives on the Railway volume
# /data so it survives container restarts. Owner sessions are durable in
# Supabase (migration 002); PostgreSQL is the source of truth.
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

# Non-root user
RUN useradd -m -s /bin/bash nexus && chown -R nexus:nexus /app
USER nexus

# Production binds 0.0.0.0; Railway injects PORT (do not hardcode it here).
# NEXUS_ENV=production enables owner-session auth + fail-closed health.
# NEXUS_DB persists the local pending-write outbox on the mounted volume;
# the durable ledger lives in Supabase Postgres (SUPABASE_DB_URL required).
ENV NEXUS_ENV=production
ENV NEXUS_BIND_HOST=0.0.0.0
ENV NEXUS_DB=/data/nexus_paper.db

# Persistent data directory for the outbox queue (Supabase is the durable record)
RUN mkdir -p /data && chown nexus:nexus /data
VOLUME ["/data"]

# Direct start; migrations run explicitly via Railway's pre-deploy command
# (python -m nexus_ai.migrations), not at container startup.
CMD ["python", "-m", "nexus_ai.server"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=5)" || exit 1
