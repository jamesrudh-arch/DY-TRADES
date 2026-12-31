# DY-TRADES — GitHub Codespaces (phone-first) setup

One-time, fully self-contained, **paper-only** development environment.
**No live trading, no external providers, no Railway/Supabase.**

Everything below runs on a local loopback PostgreSQL inside the codespace
(no external services). The port stays private (127.0.0.1 only — never
0.0.0.0). Secrets are read **only** from Codespaces secrets — never from
committed files.

## What the devcontainer does automatically

| Step | When | What |
|------|------|------|
| [1](#dependencies--postgres--migrations) | codespace creation (once) | install pinned deps, install local Postgres, create the dev database/role, run migrations |
| [2](#app-auto-start) | every start / restart | ensure Postgres is up, re-run migrations (idempotent), start the app with the Dockerfile's real start command (`python -m nexus_ai.server`) |

## [1] Dependencies + Postgres + migrations

`.devcontainer/post-create.sh` — installs `requirements.txt` (same pinned,
hash-checked production dependencies as the Dockerfile), installs PostgreSQL,
creates the `dy_trades` database role/database, relaxes **loopback-only** TCP
auth to `trust` (127.0.0.1/::1 only — no external interface, no credentials),
creates `/data`, and runs `python -m nexus_ai.migrations` (the same explicit
command the Railway pre-deploy step runs).

## [2] App auto-start

`.devcontainer/start-app.sh` — every time the codespace starts, it re-verifies
the database, re-runs migrations (idempotent), refuses to start on a broken or
half-migrated schema, and launches the app in the background with the
Dockerfile's real start command.

The app binds `127.0.0.1:8000` only (`NEXUS_BIND_HOST=127.0.0.1`). The port
stays **private** — keep the forwarded port private in the ports panel; do not
toggle it public.

## Owner login (one-time)

The app runs in `production` mode, so owner login is enforced. The owner login
values come from Codespaces secrets (never committed, never logged, never
echoed):

* `DY_OWNER_EMAIL` — the owner's email
* `DY_OWNER_PASSWORD_HASH` — PBKDF2-HMAC-SHA256 hash of the owner password
* `DY_OWNER_TOTP_SECRET` — optional base32 TOTP secret (enables 2FA)

Generate them with the **one helper script** (never pass the password on the
command line or as an env var — it is read hidden from the prompt and never
stored anywhere):

```sh
python3 scripts/codespaces_owner_setup.py
```

It asks for the owner email and password (hidden), confirms them, derives the
hash + optional TOTP secret using the app's own auth module, self-verifies the
hash, and prints the three values for you to paste into Codespaces secrets:

* GitHub → repo → **Settings → Secrets and variables → Codespaces → New repository secret**
* (the creation-time "recommended secrets" prompt in the Advanced options codespace
  creation flow can also capture them)

Then **stop & restart the codespace** so the app reads the secrets, and log in
at the forwarded port with the owner email + password (+ TOTP code if enabled).

The app's `/api/setup` one-time setup endpoint stays disabled (it requires a
`DY_SETUP_TOKEN`, which is not set here) — the owner is configured via
Codespaces secrets instead.

## Codespaces secrets

Declared as recommended secrets in `devcontainer.json`; people are prompted to
create them when creating a codespace via **New with options**. Codespaces
secrets are exported as environment variables inside the codespace
(`DY_OWNER_EMAIL`, `DY_OWNER_PASSWORD_HASH`, `DY_OWNER_TOTP_SECRET`) — exactly
the env-var contract `nexus_ai/auth.py` already reads.

## Do not

* Do not commit `.env` files, secrets, hashes or TOTP secrets.
* Do not set `NEXUS_BIND_HOST=0.0.0.0` (the binding guard rejects it outside
  production, and the port must stay private here anyway).
* Do not make the forwarded port public — it must stay private.
* Do not enable live execution or connect external providers.
