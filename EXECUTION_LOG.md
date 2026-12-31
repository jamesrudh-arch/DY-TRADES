# DY-TRADES / NEXUS-AI — Execution Log

**Format:** Chronological log of material state changes, decisions, commits, and verifications.  
**Rule:** Update whenever state changes. Never discard or overwrite completed work.

---

## 2026-12-31 (night) — Codespaces devcontainer + owner-login helper

- Added `.devcontainer/` (devcontainer.json + post-create.sh + start-app.sh + README.md) to the current PR branch: installs pinned runtime deps, installs a local loopback PostgreSQL (dev only; Railway/Supabase NOT wired in), runs migrations, then starts the app automatically with the Dockerfile's real start command (`python -m nexus_ai.server`). Production mode + paper-only + loopback bind (127.0.0.1, never 0.0.0.0); ports forwarded privately. Secrets come ONLY from Codespaces secrets (recommended-secrets prompt declared; no secrets committed — verified by grep).
- Added ONE helper script `scripts/codespaces_owner_setup.py`: prompts for owner email + password (hidden; never stored/logged/echoed; self-verifies the hash; derives only the remaining login values — DY_OWNER_PASSWORD_HASH + optional DY_OWNER_TOTP_SECRET — via the app's own `nexus_ai.auth`, never a re-implementation). Password never accepted via argv/env; never written to disk.
- **Tested in-sandbox** (real loopback PostgreSQL 18.6.3 via the repo's pinned embedded-postgres harness, NOT the Codespaces container): helper happy-path/mismatch/short-password/bad-email/--no-totp paths; migration run (3/3 applied); production-mode app startup via the real start command; /api/ready (database ok, migrations ok, durable sessions, owner complete); owner login + TOTP login + paper-only health; full start-app.sh simulation with a stubbed pg_isready (Debian service start/pg_hba sed cannot run in this sandbox — documented below).
- **NOT testable in this sandbox (honest)**: actual GitHub Codespaces build/start (no container runtime; no Codespaces access), the recommended-secrets creation prompt, the apt-get install of PostgreSQL / service start / pg_hba relax (needs a Debian/Ubuntu container), and the phone UX — all require the Codespaces environment.

---

## 2026-12-31 (evening) — Production cryptography upgrade + audit

- **cryptography 45.0.4 -> 51.0.1** in root `requirements.txt` (was NOT hash-locked; now hash-locked with the same pins/hashes as CI): `cryptography==51.0.1` (hash-locked), `psycopg[binary]==3.2.12` + `psycopg-binary==3.2.12`, `typing_extensions==4.16.0` (psycopg runtime dep on py<3.13), `cffi==2.1.1` + `pycparser==3.12` (cryptography runtime dep). Verified with a clean hash-locked install (`pip install --require-hashes --only-binary=:all:`) and app import (nexus_ai server/auth/outbox/migrations/pg/risk/engine). docs/40 + docs/64 updated to the new pin.
- **Dockerfile rebuild NOT possible in this sandbox** — no container runtime (no docker/podman/buildah). Dockerfile itself verified consistent (no VOLUME, production binding, non-root drop, hash-locked production install path); the image build remains for the owner's deployment environment.
- **Tests rerun**: full local acceptance runner at `a2803e1` (same source tree as 0c58171 + requirements pin): 423 tests, 0 failures/errors/skips — incl. real Chromium 158.0.8127.0 browser gate (sandbox enabled, web security intact) and real embedded PostgreSQL 18.6.3 ladder; bandit 31 LOW / 0 errors; semgrep 1.141.0 0 findings / 0 errors / 0 skipped rules; regression_browser_restart=PASS; security_scan=INDEPENDENT VERIFICATION REQUIRED; phase4b_complete=false (8 external gates remain open); scope LOCAL_UNATTESTED.
- **Vulnerability audit (pip-audit 2.10.1, run 2026-12-31)**: production `requirements.txt` — **0 vulnerabilities** (cryptography 51.0.1, psycopg 3.2.12, cffi 2.1.1, pycparser 3.12, typing_extensions 4.16.0). `tests/ci/requirements.txt` — **0 vulnerabilities** (bandit 1.9.4, psycopg, embedded-postgres 18.6.3, etc.). `tests/ci/semgrep-requirements.txt` — **15 advisories in 3 packages** (semgrep 1.141.0 test tooling, NOT a production path): mcp 1.16.0 (PYSEC-2026-1617, PYSEC-2026-3482, PYSEC-2026-3483, CVE-2026-59951, CVE-2026-116685, CVE-2026-116684, CVE-2026-116686, CVE-2026-115563), opentelemetry-api 1.37.0 (CVE-2026-114603, CVE-2026-126360), wcmatch 8.5.2 (CVE-2026-132276, CVE-2026-141598) — fixing requires re-pinning semgrep + CI green verification; NOT done here. numpy/other production deps: none. npm audit (tests/ci): 0 vulnerabilities. Note: the local venv also bundles setuptools 66.1.1 (venv bootstrap, NOT in requirements.txt) which pip-audit reports advisories for — not a production dependency.

## 2026-12-31

### Local verification with real PostgreSQL + real Chromium; Railway/Supabase deferred by owner
- Aligned local branch with remote tip (fetched `origin/arena/74bfeb06-dy-trades`); working tree preserved (reset to `1648a52`, no work lost).
- Installed pinned CI toolchain in local `.venv` (bandit 1.9.4, embedded-postgres 18.6.3, psycopg 3.2.12, hash-locked).
- **Real local PostgreSQL** — embedded-postgres 18.6.3 (loopback-only, tmp data dir, disposable creds, binary-verified): real-PG acceptance ladder **9/9 PASS**; outbox idempotency **10/10 PASS** (incl. 2 real-PG tests previously skipped locally).
- **Real Chromium browser gate** — provisioned `@sparticuz/chromium@158.0.1` (Chromium 158.0.8127.0, byte-pinned 221207776) into `.venv/browser/chromium`; real Chromium against local server: PASS (sandbox enabled, web security intact, 0 page errors, 0 unexpected console errors).
- **Full local acceptance runner** (`scripts/phase4b_acceptance.py`): 423 tests, 0 failures/errors/skips; bandit 31 LOW / 0 errors (all dispositioned); semgrep 1.141.0 0 findings / 0 errors / 0 skipped rules (rules digest 54b0830f... verified locally); **regression_browser_restart=PASS**; security_scan=INDEPENDENT VERIFICATION REQUIRED; **phase4b_complete=false**; scope LOCAL_UNATTESTED.
- **Isolated kill-switch exercise** re-run: 14/14 checks PASS (engineering evidence only — does NOT close risk_kill_switch gate B7); fresh evidence at `verification-runs/evidence-bundle/kill-switch-exercise.json` (sha256 b378c2ec...).
- Refreshed tracked evidence-bundle with the fresh local run (acceptance-baseline.json = fresh `verification-runs/ci/acceptance.json`; bandit/semgrep/unittest logs; NOT PR CI evidence; local only).
- **Railway + Supabase DEFERRED BY OWNER 2026-12-31** — owner will connect them at the end of the session. Until then no deployment, no runtime evidence, no public URL. Railway readiness doc retained as reference-only. `railway config apply` NOT run; `railway.toml` NOT deleted; Vercel NOT used.
- Semgrep rules verified locally (digest 54b0830f... matches pin); pinned semgrep-rules checkout fetched from github.com (allowed host) into local gitignored `verification-runs/semgrep-rules/` — NOT committed; CI retains the pin via workflow checkout.

## 2026-12-30

### Fresh-clone recovery + Phase 4B closure + roadmap execution
- Pushed `6474a4f` (this register + owner-actions + kill-switch exercise). Durable green run 52804310544 for `6474a4f` — SUCCESS, all jobs PASS; artifact id 18262378857, sha256:1c2d64aa12c6a874914d6d197e6523895a21764ffcc2278d5bfe502b165eeb07 (59,541 bytes).
- Pushed `e5ad52b` (identity refresh to 6474a4f). Durable green run 52805213428 for `e5ad52b` — SUCCESS, all jobs PASS; artifact id 18262793180, sha256:ff33d60e0eece39a13bb296fa58654f7d801e815e5b782a9dfb8b7e2cd3373e3 (59,544 bytes).
- Pushed `01b5345` (identity refresh to e5ad52b). Durable green run 52806067220 for `01b5345` — SUCCESS, all jobs PASS; artifact id 18263589147, sha256:95c32a4ec11c31a90dd0fc395c08ceecd5accb2f0ccd642475a41a054b8d793b (59,552 bytes).
- Recovered the working tree from the fresh clone (reset to fetched remote `10e4639`); no local patch file existed in this clone; `coding-failed-restore` flag removed. HEAD = `10e4639` = remote = PR #5 head.
- Verified durable green identity: run 52384334544 (head `10e4639`, SUCCESS; all jobs PASS; artifact `dy-trades-acceptance-10e46390daafeb420cb49d35e4a6fb0799e5667d` id 18087047310, 59,211 bytes, sha256:3c2626dd0bda5802f12c1b3686ec75841ea61fba27e7b8e63e782998bfec28f4, not expired). Artifact bytes not downloadable from sandbox (HTTPS 302 to unreachable host) — metadata verified via `gh api`.
- KEY FINDING: genuine provider evidence files (binance_klines_raw.json, binance_ticker_24hr.json, binance_exchangeInfo.json, kraken_ohlc_raw.json) were local-only (never tracked) and were LOST in the fresh-clone reset. api.binance.com is unreachable from this sandbox; api.kraken.com is reachable via fetch_page but only as markdown-rendered content (no raw receipts). Genuine re-acquisition must occur on an authorized deployment environment (O1/O2/X3/X4).
- Built the non-repetition milestone register `docs/65_milestone_register.md` (Phase 4B gates + R0–R12, with dependencies/acceptance/implementation/evidence/status/next task/commit+workflow evidence). Statuses use PASS / NOT STARTED / IN PROGRESS / BLOCKED — EXTERNAL INPUT REQUIRED / UNVERIFIED. No gate marked PASS from this register.
- Built the consolidated owner-action request `docs/66_owner_actions.md` (O1/O2/O3 + X1/X2 + X6–X9 + deployment target + R9 visual evidence; exact requirements; no fabricated engagement).
- Isolated kill-switch exercise: `scripts/kill_switch_exercise.py` (new) — 14/14 checks PASS (activation, prevention, durability/restart, event recording, injected persistence failure fail-closed, no silent reset, no bypass, confirmed reset + fresh restart, live-trading blocked at authorise and execution paths). Engineering evidence only — does NOT close risk_kill_switch (X2 residual-risk sign-off pending). Evidence written to `verification-runs/evidence-bundle/kill-switch-exercise.json` (untracked local synthetic evidence).
- Updated PROJECT_STATE.md: honest HEAD/PR identity (PR #5), corrected the lost-evidence claim (Binance/Kraken files NOT present in repo), corrected O4/O5 to CONFIGURED (not formally approved).
- Vercel connector enabled by user but account is EMPTY (no projects). Per standing constraints the deployment path remains Railway; no Vercel deployment, no railway config apply, no railway.toml deletion.

---

## 2026-12-07

### 23:00–23:15 — Phase 4B documentation fixes and commit
- Fixed test-count discrepancy in docs/41 and docs/42
- Updated all commit references from f46133a to 3bbb213 in docs/40, 41, 42, 43, 45, 46, 47
- Commit: c9cce39

### 23:05–23:10 — Phase 4B owner decision package commit
- Committed all 22 untracked documentation files (docs/35–37, docs/48–62)
- Commit: 5624c91

### 23:15–23:20 — O4/O5 configuration skeletons committed
- Added narrow Git exceptions in .gitignore for verification-runs/trust-policy.json and verification-runs/reviewer-appointment.json
- Committed fail-closed skeletons bound to commit 5624c91
- Commit: 1f411416

### 23:20–23:25 — Independent verification of committed state
- Verified HEAD 1f411416 exists locally and remotely
- Ran load_policy() against committed trust-policy.json: FAILS (expected — placeholders)
- Ran make check: PASS
- Ran npm audit: 0 vulnerabilities
- Ran Bandit: 9 LOW findings, all dispositioned
- Ran test suite: 347 passed, 1 skipped
- Verified paper-only enforcement in source code
- Verified PR #1: OPEN, MERGEABLE, UNSTABLE, 0 reviews

### 23:25–23:40 — Persistent project memory files created and committed
- Created all 10 project memory files
- Commit: eaff9b39f0cbc7313b0605958f584d8574d8a7cb

### 23:40–23:50 — Six Phase 5 safety defects verified as fixed
- Located canonical defect descriptions in docs/32
- Verified each fix in code: nexus_ai/paper_journal.py
- Verified regression test coverage
- Commit: eaff9b39f0cbc7313b0605958f584d8574d8a7cb

### 00:00–00:30 — Post-fill exposure regression tests added (Gap A)
- Added 3 new tests to tests/test_paper_post_fill_safety.py
- Commit: b288c5f

### 00:30–00:45 — Full regression suite run (Gap D)
- 350 passed, 1 skipped, 0 failures

### 00:45–01:00 — Project memory files updated
- Updated all 10 project memory files
- Commit: 523b5c0

### 01:00–01:10 — Project memory files updated (second pass)
- Updated PROJECT_STATE.md, ROADMAP.md, REQUIREMENTS_TRACEABILITY.md, OWNER_DECISIONS.md, TEST_EVIDENCE_INDEX.md, EXECUTION_LOG.md, CHANGELOG.md
- Commit: acedd5e

## 2026-12-08

### 01:00–01:30 — Deployment infrastructure added (O6 authorized)
- Created Dockerfile for Railway deployment (python:3.11-slim)
- Created deploy_proxy.py (binds 0.0.0.0:$PORT → 127.0.0.1:8000, preserves unchanged application code)
- Created requirements.txt (stdlib only, no third-party runtime deps)
- Created Procfile for Railway
- Commit: a1885de59c682567dea0db75b4d13ce348769e9c

### 01:30–01:35 — Phase 4B acceptance script executed
- `scripts/phase4b_acceptance.py --output /tmp/acceptance-run`
- regression_browser_restart: PASS
- security_scan: FAIL (Bandit 9 LOW; Semgrep unavailable in sandbox)
- All external gates: INDEPENDENT VERIFICATION REQUIRED
- phase4b_complete: false
- Report saved to /tmp/acceptance-run/acceptance.json

### 01:35–01:40 — Runtime verification of running server
- Started server with NEXUS_ENV=staging, proper token files
- Health endpoint: PASS (paper_only=true, live_available=false)
- All /api/live/* endpoints: return errors (paper-only enforced)
- Kill switch on/off: PASS
- Market data, cycle endpoints: PASS with proper tokens

### 01:40–01:45 — External access attempts (sandbox egress blocked)
- Binance api.binance.com: TLS EOF (confirmed TECH-01)
- Cloudflare time.cloudflare.com: TLS EOF (confirmed TECH-05)
- Semgrep rule download: unavailable (sandbox egress blocked)

### 01:45–01:50 — Off-host recovery drill
- SQLite backup created at /home/user/nexus_deploy2/recovery/ledger_backup.db
- PRAGMA integrity_check: ok
- Isolated restore (read-only): readable, 4 paper events
- SHA-256: d0743b3f6a659fe1e55d4dc2362eaa6a1c7443ded6966dfbc3c6064bb0737c03

### 01:50–02:00 — Project memory files updated (comprehensive)
- Updated PROJECT_STATE.md, ROADMAP.md, REQUIREMENTS_TRACEABILITY.md, OWNER_DECISIONS.md, TEST_EVIDENCE_INDEX.md, EXECUTION_LOG.md, CHANGELOG.md, RISK_REGISTER.md, DEPENDENCIES.md
- Commit: dd14fe480dfe085e7d42e5343cb21fb6a3cf1d42

### 02:00–02:10 — Final runtime verification (deployment proxy + server)
- Verified server starts and binds to 127.0.0.1:8000 with paper-only mode
- Verified deploy_proxy.py forwards 0.0.0.0:9991 → 127.0.0.1:9992 correctly
- Health endpoint through proxy: PASS (paper_only=true, live_available=false)
- All internal deployment verification complete

### 02:10–02:15 — Deployment blocker assessment
- Railway CLI: cannot be installed (not on PyPI; GitHub release download blocked by sandbox certificate error)
- Docker: not installed
- No deployment credentials available (Railway/Supabase/Vercel accounts established by owner but credentials not provided)
- No connected apps (no GitHub, Railway, or other connectors in conversation)
- Sandbox egress blocked (TLS EOF to api.binance.com, time.cloudflare.com, semgrep.dev, github.com)
- Cannot deploy from this environment — owner must provide credentials or authorize browser-based deployment

---

## Next Executable Action

None internally without owner-provided infrastructure credentials or external participant engagement. All internal work is complete and verified. The project waits on:

1. Owner to provide Railway API token or connect Railway app for browser-based deployment
2. Owner decisions O1, O2, O3 (O6 already authorized)
3. External participant engagement X1–X9

---

## Active Blockers

| ID | Blocker | Responsible | Evidence Required |
|----|---------|-------------|-------------------|
| O1 | Binance BTCUSDT contractual access | Owner | Evidence of authorized access to api.binance.com for BTCUSDT |
| O2 | Data-rights accept/decline | X4 + Owner | Actual provider rights terms; accept or decline |
| O3 | Authenticated NTS sources | Owner + X5 | NTS operation verified from deployment environment |
| Infra | Railway/Supabase/Vercel credentials | Owner | API tokens or browser-based deployment access |
| X1–X9 | External participant engagement | Owner + X1–X9 | Signed appointments, security review, provider data, NTS, recovery |

---

## 2026-12-05 — Phase 1B/Run 1B: Supabase full-move close-out

Restored honest local mode. `Store` now writes to Supabase when SUPABASE_DB_URL
is configured and, otherwise, to the outbox-local working set, reporting
pending/not-ok migrations and durability rather than pretending durability.

- `nexus_ai/store.py`: two-mode ledger (Supabase when configured — writes
  through the SQLite outbox, replayed into Postgres, reads from Postgres;
  outbox-local otherwise). Journal reads (`paper_events`,
  `paper_events_latest`, `orders_rows`, `heartbeat_latest`) read the durable
  Postgres backend in pg mode and the outbox working set in local mode;
  `heartbeat()` routes through the queue+replay path so it is durable in pg
  mode.
- `nexus_ai/migrations.py` + `migrations/001_core.sql`: Supabase Postgres
  DDL (idempotent, lexical order); `apply_migrations`/`migrations_applied`
  fail closed in outbox-local mode and report pending honestly.
- `nexus_ai/outbox.py`: SQLite outbox — the ONLY SQLite role (queue, not a
  ledger); retention purge only removes replayed rows.
- `nexus_ai/pg.py`: lazy psycopg connection handling, honest fail-closed
  errors (never silent fallback).
- `nexus_ai/verification.py`: 11-gate verification + `verify_ledger()` —
  migrations, drained outbox, fresh heartbeat, balance reconciliation.
- `scripts/paper_recovery.py`: verify() is outbox-only by contract (integrity
  + outbox table + `paper_event` rows + durable engine replay check).
- `tests/test_run1b_store_pg.py`: in-memory contract fake (not Postgres) —
  migrations idempotence, writes replay + read-back, listings, journal
  round-trip/restore.
- `tests/test_run1b_migrations_setup.py`: DDL parse + idempotent apply +
  uniqueness DDL contract tests.

Suite: 365 tests, 1 error (browser-executable acceptance test; CI provisions
`.venv/browser/chromium`, this sandbox does not), 0 failures, 2 skipped.
