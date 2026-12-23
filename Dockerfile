# DY-TRADES / NEXUS-AI — Paper trading platform
# Deployed on Railway. Binds to 0.0.0.0 via the deployment proxy;
# the internal server binds to 127.0.0.1:8000 (unchanged application code).
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies (stdlib only; no third-party packages needed)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY nexus_ai/ ./nexus_ai/
COPY static/ ./static/
COPY Makefile ./

# Deployment proxy: binds to 0.0.0.0:$PORT, forwards to internal server on 127.0.0.1:8000
COPY deploy_proxy.py ./

# Non-root user
RUN useradd -m -s /bin/bash nexus && chown -R nexus:nexus /app
USER nexus

# Railway provides $PORT; internal server listens on 127.0.0.1:8000
ENV NEXUS_BIND_HOST=127.0.0.1
ENV NEXUS_DB=/data/nexus_paper.db
ENV PORT=8000
ENV NEXUS_ENV=development

# Persistent data directory
RUN mkdir -p /data && chown nexus:nexus /data
VOLUME ["/data"]

# Start internal server on 127.0.0.1:8000, then proxy on 0.0.0.0:$PORT
CMD sh -c 'python -m nexus_ai.server & SERVER_PID=$! && sleep 2 && python deploy_proxy.py; wait $SERVER_PID'

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5)" || exit 1
