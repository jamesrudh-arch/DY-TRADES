# DY-TRADES — Railway Deployment Readiness (2026-12-30)

**Purpose:** state what is genuinely verified about the Railway deployment path, and the exact
missing dependency preventing an actual deployed, functioning Railway application from this
sandbox. No deployment is claimed here.

**Durable green run at the current head commit:** run **52813376805** (SUCCESS) — head `a4b7766`
(this document's predecessor snapshot), all Phase 4B verification jobs PASS. Artifact id 18267342058,
name `dy-trades-acceptance-a4b7766c475816c6c002a32b79d00d973225b627`, 59,549 bytes, expires 2027-03-30.
Prior: run 52812671613 (SUCCESS) at head `6e8c0f6`, artifact id 18266991173, 59,546 bytes; run 52807266080
(SUCCESS) at head `05ef1e9`, artifact id 18262868899, 59,553 bytes.

**Mandated platform:** Railway (owner-selected). Vercel is NOT an approved deployment target.

**DEFERRED BY OWNER (2026-12-31):** Railway and Supabase are deferred. The owner will supply the
Railway token and create the Supabase project at the end of the session. Until then this document
is a readiness/verification reference only — no deployment, verification, or evidence below
claims a deployed application. Nothing here blocks or substitutes for the owner's own connection.

---

## Verified locally (static evaluation, this sandbox)

| Check | Result | Detail |
|-------|--------|--------|
| Railway IaC loads and evaluates | **PASS** | `.railway/railway.ts` evaluated with the official `railway` TypeScript SDK (v3.26.0, `railway/iac`) — the file's default export is a callable program. No TypeScript/syntax/loader errors. |
| IaC content | matches `railway.toml` | Project `dy-trades`; 1 service `dy-trades` (DOCKERFILE builder, root `Dockerfile`); pre-deploy command `python -m nexus_ai.migrations`; healthcheck `/api/ready` (timeout 100s); `numReplicas=1` (SQLite + volume are not horizontally scalable); volume `dy-trades-paper-data` attached at `/data`. |
| IaC ignores owner-managed secrets | **PASS** | `SUPABASE_DB_URL`, `DY_OWNER_EMAIL`, `DY_OWNER_PASSWORD_HASH`, `DY_SETUP_TOKEN` are listed in `variables.ignore` — never read/written by IaC (never in source). |
| railway.toml ↔ IaC consistency | **PASS (by design)** | railway.toml carries superseded keys (`healthcheckInterval=30`, `healthcheckRetries=3`) that railway.ts deliberately drops (not real settings); restart policy 10 retries `on_failure` is Railway's documented default — railway.ts leaves it unset. Differences are intentional and documented in the IaC file itself. |
| Pre-deploy command semantics | **PASS** | `nexus_ai/migrations.py` has a `__main__` entry: applies migrations via `apply_migrations(log=print)`, prints per-file results, exits non-zero (2) on error → deploy blocked on failure (fail-closed). |
| Runtime health contract | **PASS** | `nexus_ai/server.py` exposes public `/api/health` (liveness) and `/api/ready` (readiness). `/api/ready` returns 200 only when database is configured and reachable, migrations applied, no unrecoverable outbox rows, and durable sessions available in production (otherwise 503 with honest per-check detail). `/api/ready` is the Railway traffic-routing healthcheck — matches the IaC/railway.toml contract. |
| Dockerfile / IaC consistency | **PASS** | Dockerfile: `python:3.11-slim`, stdlib + pinned psycopg, no VOLUME instruction (Railway rejects it), non-root drop to `nexus`, `NEXUS_ENV=production`, `NEXUS_BIND_HOST=0.0.0.0`, `NEXUS_DB=/data/nexus_paper.db`, direct start via `docker-entrypoint.sh`, `EXPOSE 8000`. No proxy sidecar — the app binds `0.0.0.0:$PORT` directly. |
| Image liveness check | **PASS** | Dockerfile `HEALTHCHECK` hits `http://127.0.0.1:$PORT/api/health` — the image-level liveness probe. Railway traffic routing uses `/api/ready` (per railway.toml/railway.ts). |
| paper-only safety | **PASS (by source inspection)** | `paper_only=True`, `live_trading_enabled=False`, `LiveNotArmed` enforced in `nexus_ai/execution.py`, `nexus_ai/risk.py`, `nexus_ai/engine.py`, `nexus_ai/server.py` — unchanged by this work. |

**Static evaluation is not deployment evidence.** No container image has been built (Docker is
not installed in this sandbox); no service has been provisioned; no public URL exists.

---

## Blocked — exact missing dependencies (owner-provisioned)

| # | Missing dependency | Why required | Current status |
|---|--------------------|--------------|----------------|
| 1 | **Railway API token** (or browser-based Railway dashboard access) | Required to authenticate the Railway CLI/API, inspect the account/projects/environments/services, or deploy | **MISSING** — not in env, not in `~/.config/railway`, not in `.env`, no secrets store access, not in git. Railway does not appear in the connected apps (only Vercel, unsupported for this project). |
| 2 | **Railway CLI binary** | The `railway` command is not installed; the `@railway/cli` npm package's postinstall downloads the binary from GitHub releases → HTTP 302 to an unreachable CDN (SSL_ERROR_SYSCALL) — same blocked class as elsewhere in this sandbox | **BLOCKED** (cannot install from this sandbox) |
| 3 | **Railway API hosts** (`backboard.railway.com`, `api.railway.app`) | Needed by the CLI/SDK for any account/project/service operation | **BLOCKED** — TLS handshake fails from this sandbox (SSL_ERROR_SYSCALL) |
| 4 | **Supabase project + `SUPABASE_DB_URL`** | The durable ledger (sessions, outbox replay, migrations) lives in Supabase Postgres; the app refuses to route production traffic until it is reachable | **MISSING** — owner-provisioned (`docs/35_production_deployment.md` §3); no Supabase credential in env |
| 5 | **Owner env vars** | `DY_OWNER_EMAIL`, `DY_OWNER_PASSWORD_HASH`, `DY_SETUP_TOKEN` (+ optional `DY_OWNER_TOTP_SECRET`) — owner-session auth and one-time `/api/setup` (fail-closed) are production-only | **MISSING** |
| 6 | **Connected GitHub repo** (Railway → jamesrudh-arch/DY-TRADES) | Railway needs the repo + branch + a commit SHA to build and deploy from | **MISSING** — railway.toml/railway.ts exist but no Railway service is linked |
| 7 | **Deployment environment** with Railway egress + outbound connection | Required for `railway deployment`, runtime verification, logs capture, health-check evidence | **MISSING** |

**Consequence:** no deployment, no runtime evidence, no health-check verification, no log capture
can be produced from this sandbox. This is the documented, honest state.

---

## Owner checklist to finish the deployment (required order)

1. Generate a Railway API token in the Railway dashboard (or link the Railway CLI via
   `railway login`), and supply it to the deployer (do NOT paste it into chat or source).
2. Create the Supabase project; copy the Shared Session Pooler URI (port 5432) into
   `SUPABASE_DB_URL`; set the owner env vars in the Railway dashboard (never in source).
3. Link the Railway service to `jamesrudh-arch/DY-TRADES` (branch
   `arena/74bfeb06-dy-trades` at the identifiable commit SHA — this document is at milestone
   commit `01b5345`).
4. Run the one-time setup (`/api/setup`, gated by `DY_SETUP_TOKEN`) on the deployed service.
5. Verify: public URL, `/api/ready` 200, `/api/health` 200, owner login, session durability
   across restart, outbox replay, volume persistence.
6. Capture and record: deployment logs, service status, health check results, deployed commit
   identity, and runtime evidence — as the owner-signed record, not self-certified.

**Explicitly NOT done here:** any Railway deployment; any Railway CLI install; any Vercel project;
any config apply; any `railway.toml` deletion.

**Phase 4B and independent-acceptance gates are unchanged.** A successful Railway deployment
does NOT close Phase 4B, or any security/provider/time/recovery/evidence gate. Those retain
their genuine acceptance requirements.
