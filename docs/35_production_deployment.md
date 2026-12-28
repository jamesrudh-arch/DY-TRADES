# DY-TRADES — Production deployment (Supabase + Railway)

> **Status: pre-prepared, NOT deployed.** No Supabase project or Railway
> service has been created by this work, and no "connected" / "deployed"
> claim is made here. This guide is the manual runbook for the owner to
> execute. Everything below is a step the **owner** must perform; none of it
> is automatic.
>
> **Live trading remains disabled.** The application is paper-only by design:
> `paper_only=True`, `live_trading_enabled=False`, `LiveNotArmed` paths, the
> risk gate and all execution restrictions are unchanged. No live brokerage
> credentials, accounts or routes exist.

## 1. Architecture

```
Railway service (Docker container, NEXUS_ENV=production)
  ├── binds 0.0.0.0:$PORT (Railway injects PORT)
  ├── /api/ready   — readiness probe (public, no secrets)
  ├── /api/health  — liveness / status (public, no secrets)
  ├── /api/state   — protected (owner session token required)
  ├── SQLite outbox queue on the mounted volume /data (NOT the ledger)
  │     pending writes live here briefly; Supabase is the durable record
  └── Supabase Postgres (durable: candidates, decisions, orders, predictions,
        regimes, incidents, portfolio_snapshots, observations, experiments,
        heartbeats, audit_events, sessions, _migrations)
```

- **Supabase Postgres is the system of record.** The SQLite outbox is the
  pending-write buffer only; it is not consulted for reads in production and
  is disposable as a *store* — but it is correctness-critical as a *queue*:
  every enqueued event carries a stable UUID (`event_id`) assigned at enqueue
  time and never regenerated.
- **Outbox replay is idempotent.** The replay loop inserts the durable
  `processed_outbox_events` marker (migration `003_outbox_processed.sql`) in
  the **same Postgres transaction** as the ledger insert. A duplicate marker
  means the event is already durable — the ledger insert is skipped, so a
  crash between commit and SQLite marking can never insert an event twice.
  The SQLite row is marked replayed only after the Postgres commit; a failed
  write rolls back BOTH marker and ledger insert atomically, leaving the row
  pending for a later retry (never falsely marked replayed). Pending events
  are never dropped by retention — only already-replayed rows are purged.
  Markers are retained indefinitely (they protect the recovery/restoration
  window).
- **Owner sessions are durable in Postgres** (migration `002_sessions.sql`).
  The owner session survives process restarts and redeploys — and logout is
  durable (logout deletes the row; replay after logout returns 401).
- **No privileged keys in the browser.** The browser receives no database
  URL, no session secrets, no TOTP secrets, no owner credentials.

## 2. Environment variables (all server-side; none ship to the browser)

| Variable | Required | Purpose |
|---|---|---|
| `SUPABASE_DB_URL` | production | Postgres URI — Supabase **Shared Session Pooler, port 5432** (session mode). Without it the app runs outbox-local (honest, not durable). |
| `NEXUS_ENV` | production | `production` enables owner-session auth + fail-closed behaviour. `development` is local/dev (loopback-only, no owner auth). |
| `NEXUS_BIND_HOST` | production | `0.0.0.0` (Railway). Outside production only `127.0.0.1` is legal. |
| `PORT` | — | Railway injects it; do NOT set it yourself. Local default 8000. |
| `NEXUS_DB` | production | Persistent outbox path on the mounted volume, e.g. `/data/nexus_paper.db` (set in the Dockerfile). |
| `NEXUS_HEARTBEAT_INTERVAL_SECONDS` | optional | Heartbeat interval (default 60). |
| `DY_OWNER_EMAIL` | production | Owner email (the only owner account). |
| `DY_OWNER_PASSWORD_HASH` | production | PBKDF2-HMAC-SHA256 hash (`$pbkdf2$salt$digest`), NEVER the raw password. |
| `DY_OWNER_TOTP_SECRET` | optional | Base32 TOTP secret. Enables 2FA for the owner. |
| `DY_SETUP_TOKEN` | first deploy | One-time setup token gating the `/api/setup` endpoint. Keep private; setup is fail-closed without it. |
| `DY_SESSION_TTL_SECONDS` | optional | Session TTL (default 28800 = 8h). |
| `NEXUS_AUTO_MIGRATE` | optional | Default `0` (migrations never run at startup). `1` enables a startup migration behind the advisory lock — keep OFF in normal deployments. |

Never commit real values. `.env.example` is the reference.

## 3. Supabase setup (owner — manual)

1. Create a Supabase project (or use an existing one). The sandbox cannot
   provision or connect to Supabase — this step is owner-only.
2. From **Connect → Connection string → URI** in the Supabase dashboard,
   copy the **Shared Session Pooler** URI on **port 5432** for the app runtime.
   Session mode preserves the backend session state (session-level advisory
   locks, prepared statements) that the migration strategy and durable
   ledger replay rely on. Do NOT use the shared Transaction Pooler on port
   6543 for this application: transaction mode returns the connection to the
   pool after each transaction, which breaks session-level advisory locks
   and gains nothing here. The direct connection string
   (`db.<PROJECT-REF>.supabase.co:5432`) also works where the network offers
   IPv6/direct access.
3. Verify the string has the Supabase pooler host, port 5432 and the
   `/postgres` database. The string is a Postgres URI; the app does not
   require a separate Supabase "service role" key — the connection string is
   the one privileged value and must stay server-side only.
4. The app requires SSL for every non-loopback connection (sets
   `sslmode=require`); the connection string itself does not need a `?sslmode=`
   suffix — it is enforced in the driver. Do not strip or downgrade the
   encryption requirement.

**SSL / pooling / timeout / failure handling:**
- `nexus_ai/pg.py` opens connections via `psycopg` with a 10s connect
  timeout. Every non-loopback connection requires SSL (`sslmode=require`);
  loopback connections stay SSL-free for local development and testing.
- The shared Session Pooler on port 5432 is the default connection. It is the
  only pooled mode that preserves session-level state (advisory locks,
  prepared statements, temp tables), which the migration strategy and
  durable ledger replay rely on. The Transaction Pooler (port 6543) is not
  supported for this application.
- On connect failure, the app raises `PgUnavailable` and
  `/api/ready` reports `database: unreachable` and returns 503. `/api/health`
  stays 200 and reports the outage honestly.
- Session persistence failure in login fails closed with 503 — the owner is
  never handed a session that silently lives in memory.
- Logout is durable: if the durable deletion fails, the browser is told the
  logout did not happen (503) rather than being shown a false success.
- Connection strings, credentials and owner secrets are never echoed in
  errors, logs or API responses.

## 4. Railway setup (owner — manual)

1. Create a Railway service from this repository, using the **Dockerfile**
   builder (see `.railway/railway.ts`; `builder = "DOCKERFILE"`; the legacy
   `railway.toml` remains the Config-as-Code source until the migration in
   §4.3 is applied).
2. Set the required environment variables (see §2) in Railway's dashboard.
   Railway injects `PORT` automatically — do not set it.
3. Railway builds with the root `Dockerfile`. The container STARTS as root
   and the entrypoint — which is the only thing running before the drop —
   does exactly: (a) initialize the mounted `/data` volume (chown -R to
   `nexus:nexus`, chmod 750), failing closed when the directory is missing
   or unwritable; (b) drop to the non-root `nexus` user via `setpriv`
   (clears supplementary groups, no-new-privileges, empty capability sets);
   (c) exec the app as `nexus`. Direct startup, no proxy sidecar. The image
   sets `NEXUS_ENV=production`, `NEXUS_BIND_HOST=0.0.0.0` and
   `NEXUS_DB=/data/nexus_paper.db`. **No VOLUME instruction** is declared
   (Railway's Dockerfile validation rejects it) — the volume comes from the
   service config, never from the image.
4. Add the `dy-trades-paper-data` volume at `/data` (see `.railway/railway.ts`).
   It is the pending-write outbox queue only; do not treat it as durable
   ledger storage. Railway mounts volumes root-owned; that is exactly why
   the entrypoint initializes ownership before the drop (see `§4.1`).
   `RAILWAY_RUN_UID=0` is the documented alternative — it makes the app
   run as root at container start, which is NOT the strategy chosen here;
   only use it if the entrypoint is deliberately bypassed (e.g. an explicit
   owner decision).
5. `.railway/railway.ts` configures:
   - `preDeployCommand = ["python", "-m", "nexus_ai.migrations"]` — explicit,
     controlled migration execution, run BEFORE the new deployment starts.
   - `healthcheckPath = "/api/ready"` — readiness routing (not liveness).
   - `replicas = 1` — single replica; a volume is one local filesystem and
     Railway forbids replicas on volume-backed services.
   - restart policy is NOT declared: it equals Railway's default (on failure,
     max 10 retries) and declaring it would produce a permanent no-op plan
     diff every run. To change it, declare `deploy.restartPolicyType`
     deliberately.
6. `/api/ready` is public (no secrets, no connection strings) and returns
   503 **when any of these fail**: database unreachable, migrations pending or
   the migration registry missing/unreadable, failed outbox rows present
   (unrecoverable), or durable sessions unavailable in production. Pending
   outbox rows are reported honestly but do not block readiness — the durable
   backend is the system of record. `owner_setup_required` is reported
   distinctly in the payload but does not block readiness — the one-time
   `/api/setup` route stays public so the operator can complete setup while
   the deploy is up. Railway will not route traffic to the deployment until
   it passes. The readiness probe is strictly read-only: it never creates,
   migrates or mutates anything.

**Railway verification is NOT done here** — check these after the first
deploy yourself: the build succeeds, the container binds `0.0.0.0:$PORT`,
`/api/ready` returns 200, `/api/health` reports the feed honestly, and a
real browser session survives a redeploy.

### 4.1 Volume permissions (why the entrypoint exists)

Railway mounts volumes root-owned at container start, but the SQLite outbox
must live on that volume. The app must therefore not run as root just to
write files — the image's default pattern (`USER nexus`) cannot chown a
root-owned volume. The entrypoint runs as root for a single step —
`chown -R nexus:nexus /data` + `chmod 750 /data` — then drops to `nexus`
via `setpriv` (clears supplementary groups, no-new-privileges, empty
capability sets; execs the app as `nexus`). The container start → drop →
app → graceful SIGTERM shutdown chain is preserved by exec. There is no
in-memory fallback and no silent root-escape: if the volume is missing or
cannot be initialized, the entrypoint exits non-zero and the deploy is
blocked — the honest failure.

### 4.2 No horizontal scaling

The SQLite outbox + volume architecture is single-instance: a volume holds
one local filesystem and Railway does not allow replicas on volume-backed
services (see the volumes reference caveats). Do NOT raise replicas, add
regions or split the service. Horizontal scaling would require replacing
the SQLite outbox with a shared store (Supabase, already the durable record)
— out of scope for this deployment.

### 4.3 Config as Code → Infrastructure as Code (railway.toml → .railway/railway.ts)

Railway deprecated Config as Code (`railway.toml` / `railway.json`): existing
files keep working for legacy services but stop being read on **2027-01-01
(hard cutoff)**, and new services cannot opt in. The replacement is
`.railway/railway.ts` (IaC). The file mirrors the settings railway.toml
carries — Dockerfile build, explicit pre-deploy migration, /api/ready
healthcheck with timeout 100, the /data volume, single replica — and
deliberately does not restate the default restart policy (on failure, 10
retries) so plans stay clean.

**Owner-side cutover (not run here — requires Railway account access):**
1. Install the Railway CLI and link the project: `railway login && railway link`.
2. Review the file: `npx railway@latest config plan` (preview only — safe,
   no changes). Confirm no settings are lost; note that the pre-deploy
   command and healthcheck are unchanged.
3. Only after reviewing the plan: `railway config apply` (confirm
   explicitly; destructive changes are marked and).
4. Verify the service renders with `/api/ready` 200 and a real browser
   session, then delete `railway.toml` in the same change set so there is
   never two sources of truth. Do not delete railway.toml before the apply.

## 5. Migration strategy (explicit, controlled)

- Migrations never run at container startup by default (`NEXUS_AUTO_MIGRATE`
  unset/off). They run **once per deploy** in the pre-deploy command:
  `python -m nexus_ai.migrations`. Currently applied:
  `001_core.sql` (core + ledger tables), `002_sessions.sql` (hashed durable
  sessions), `003_outbox_processed.sql` (outbox idempotency markers).
- The runner takes a **Postgres advisory lock** (id `20261226`) so multiple
  workers cannot race to apply the same file. A second worker blocks on the
  lock, then re-reads `_migrations` and sees nothing pending.
- Each `migrations/*.sql` file is idempotent (`CREATE ... IF NOT EXISTS`) and
  recorded in `_migrations`. Re-running is a no-op.
- The runner fails closed: a migration error raises and the pre-deploy step
  fails, which blocks the deployment — the new release never serves against
  a half-migrated schema.
- If you need migrations at startup for a one-off, set `NEXUS_AUTO_MIGRATE=1`
  — it is behind the same advisory lock. Keep it **off** in normal
  deployments.

**Initial deploy:** apply migrations, verify `/api/ready`, then set owner
credentials. If migrations fail at pre-deploy, the deploy is blocked and the
previous release keeps serving — fix the migration and re-deploy.

**Recovery / rollback:**
- Re-run migrations on demand (they are idempotent):
  `python -m nexus_ai.migrations`
- Never hand-edit `_migrations` or re-apply a partially-applied file. If a
  migration is genuinely broken, restore from the Supabase point-in-time
  backup and re-run.
- Sessions are durable and self-expiring (`sessions.expires_at`); a fresh
  restart or redeploy keeps live sessions valid. Expired rows are discarded
  on read; logout deletes rows.

## 6. Owner setup (one-time, first deploy)

The owner is provisioned through the one-time `/api/setup` endpoint gated by
`DY_SETUP_TOKEN`. Owner credentials are never created at startup.

1. Set `DY_SETUP_TOKEN` to a long random value in Railway's dashboard.
2. POST to `/api/setup` (only reachable when the token is provided) with
   `{ "token": "<setup token>", "email": "<owner email>", "password": "<password>", "totp": false }`.
3. Copy the returned `password_hash` (and `totp_secret` if `totp: true`)
   into Railway's `DY_OWNER_PASSWORD_HASH` (and `DY_OWNER_TOTP_SECRET`) and
   restart. Never commit the password or the setup token.
4. Optionally rotate/remove `DY_SETUP_TOKEN` after setup (it is only used
   once per deploy).

See `nexus_ai/server.py` `_handle_setup` for the exact request/response
shape.

## 7. Manual checklist (owner — verify after deploy)

- [ ] Supabase project created; connection string copied (pooler preferred).
- [ ] Railway service created from the repo; Dockerfile builder selected.
- [ ] Environment variables set in Railway's dashboard (§2).
- [ ] `/data` volume attached (`dy-trades-paper-data`, `/data`).
- [ ] Build succeeds; pre-deploy migration step exits 0.
- [ ] `/api/ready` returns 200 from the public internet.
- [ ] `/api/health` shows `ok` honestly (feed UNAVAILABLE if the sandbox has
      no network; `paper_only=true`; `ledger.mode=supabase`).
- [ ] Log in via `/api/login` in a private browser; confirm the session
      survives a redeploy (durable in Postgres).
- [ ] Log out; confirm replaying the old token returns 401.
- [ ] Confirm `/api/state` without a token returns 401.
- [ ] Confirm `/api/ready` returns 503 when the database is unreachable and
      200 again when it recovers.
- [ ] Confirm the dashboard shows the SYNTHETIC_REPLAY honesty labels and no
      live-trading controls.
- [ ] Confirm no privileged keys (connection strings, hashes, tokens) appear
      in browser responses or source control.

## 8. Explicitly NOT claimed

- No Supabase project or Railway service has been created or connected.
- No live market feed or MT terminal has been verified; prices shown are
  synthetic replay values, never live quotes.
- Live trading remains disabled (`paper_only=True`, risk policy hard default
  `live_trading_enabled=False`).
- No independent security review has been performed. Run 1C acceptance remains
  BLOCKED (browser gates + independent review).
