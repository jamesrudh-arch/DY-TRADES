# DY-TRADES — Railway production process (Dockerfile builder is the reference;
# this file documents the equivalent start command for Procfile-based platforms).
# The application binds 0.0.0.0:$PORT directly. Migrations run via Railway's
# pre-deploy command (python -m nexus_ai.migrations), never at startup.
web: python -m nexus_ai.server
