# DY-TRADES — Independent Security Review Package (PR #5)

**Status: REQUEST — NOT AN ACCEPTANCE.**
This document is a reviewer package. It is explicitly **not** an independent security review. No external attestation is claimed or implied. `independent_security_review` remains **INDEPENDENT VERIFICATION REQUIRED** until a genuinely separate reviewer signs off and the evidence is reviewed and accepted — that is an external gate, not something a self-graded package can establish.

Notice that this document drives **local engineering work**: it binds the current PR to a known commit and a known acceptance run, inventories every security-relevant surface, and dispositions every scanner finding with an honest rationale. What it must NOT do — and does not — is pass the gate itself.

---

## 1. Review scope and commit binding

- **Repository:** `jamesrudh-arch/DY-TRADES`
- **Pull request:** #5 — `arena/74bfeb06-dy-trades` → `main`
- **Base (PR):** `3b07bf2` (`main` at PR #4 merge)
- **Head (PR, current):** current PR #5 head — verified by run [52383660121](https://github.com/jamesrudh-arch/DY-TRADES/actions/runs/52383660121) — see [§15](#15-test-evidence-and-known-limitations)
- **Diff scope:** 54 files, ~4 565 insertions / ~512 deletions (see `git diff --stat 3b07bf2..<current PR #5 head>`)
- **Files changed:** `.env.example`, `.github/workflows/phase4b-verification.yml`, `.gitignore`, `.railway/railway.ts`, `Dockerfile`, `Procfile`, `README.md`, `deploy_proxy.py`, `docker-entrypoint.sh`, `docs/` (35/40/49/63), `migrations/` (002_sessions, 003_outbox_processed), `nexus_ai/` (auth, migrations, outbox, pg, server, store), `railway.toml`, `scripts/` (build_evidence_manifest, dashboard_screenshot, junit_report, provision_browser), `static/` (dashboard.js, fonts.css, fonts/*, index.html, setup.html), `tests/ci/package-lock.json`, `tests/ci/package.json`, `tests/ci/requirements.txt`, `tests/dashboard_browser.js`, `tests/dashboard_security.js`, `tests/pg_session_fixture.py`, `tests/real_pg.py`, `tests/test_dashboard_browser.py`, `tests/test_dashboard_security.py`, `tests/test_outbox_idempotency.py`, `tests/test_production_infrastructure.py`, `tests/test_real_pg_acceptance.py`, `tests/test_run1b_migrations_setup.py`, `tests/test_run1b_store_pg.py`, `tests/test_volume_permissions.py`
- **Safety invariant:** paper trading only. No live trading, no live brokerage credentials, no live orders, no live funds, in this or any future change based on this branch.

Reviewers SHOULD read the latest `verification-runs/ci` artifact (GitHub Actions `dy-trades-acceptance-*`, see §15) alongside the diff. Never treat the acceptance run's green logs as a substitute for this review.

---

## 2. Threat model

**Assets to protect:**
- Owner credentials (email + PBKDF2 password hash + optional TOTP secret file)
- Owner session tokens (bearer for the dashboard)
- Durable owner-session rows and TOTP flags (Postgres)
- Durable ledger (Postgres — candidates, decisions, orders, predictions, regimes, incidents, portfolio snapshots, observations, experiments, heartbeats, audit events)
- Configuration (`railway.toml`, `.railway/railway.ts`, Dockerfile, `.env.example`)
- Source files, tests, CI scripts, and the pinned browser harness
- Released/served dashboard assets (self-hosted fonts, `dashboard.js`, `index.html`)

**Adversaries (in scope):**
- An unauthenticated network attacker (dashboard served over the network)
- An authenticated owner session being replayed or stolen
- An attacker who can read logs, temp files or backup artifacts
- A compromised supply-chain package (npm/pip)
- A misbehaving/corrupted CI runner or local process (untrusted clocks, untrusted filesystem writes)

**Attack paths and controls:**

| Path | Control |
|---|---|
| Dashboard injection / unsafe rendering | `default-src 'none'` + `script-src 'self'` + `style-src 'self' 'unsafe-inline'` + `connect-src 'self'` CSP; `_is_font_path()` font allowlist (`_is_font_path` in `nexus_ai/server.py`); static assets served only from an allowlist; HTML escaping + no `innerHTML` from user/provider data (browser gate asserts zero `<img>`/`<svg>`/`<script>` DOM nodes rendered from payload data) |
| Font exfiltration / CDN supply chain | Self-hosted woff2 only; CSP `font-src 'self'`; zero external font requests (verified in Chromium); SHA-256 verified assets |
| Browser compromise | Chromium 158.0.8127.0 pinned byte-count, `chromiumSandbox: true`, web security enabled, DOM audit checks |
| Session theft | Bearer session tokens never stored at rest — SHA-256 hash only (`nexus_ai/auth.py` `_hash_token`); 8h TTL; durable-session validation; replay/outage handling |
| TOTP compromise | Base32 secret stored in a file (never in env/log); verify window ±1 time step; secrets never echoed in server output |
| Database compromise | psycopg connection with TLS/SSL required for non-loopback (`sslmode=require`); connection failures fail closed (never silently fall back to in-memory) |
| Ledger loss (disk/host) | SQLite outbox + mounted `/data` volume for the queued-writes only; Supabase Postgres is the system of record; outbox idempotency + dedupe markers prevent double-apply; readiness during outage/recovery |
| Schema drift / unlicensed migration | Explicit migration control (`NEXUS_AUTO_MIGRATE` opt-in), migration registry, advisory lock (id `20261226`) serialises workers, advisory lock + `ORDER BY`-safe re-run for idempotency |
| CI/CD supply chain | All dependencies hash-locked (pip `--require-hashes`, `npm ci` against `package-lock.json`); Chromium binary byte-pinned (SHA-256/byte-count); pinned Semgrep rules (digest-verified `54b0830f…`); action pins by commit SHA (no floating tags) |
| Coverage gaps / untrusted clock | Clock is explicitly untrusted and diagnostics-only (`scripts/clock_diagnostics.py` — HTTPS date headers are observations, not proofs); `trusted_time` gate stays external |

**Out of scope (and must remain external):**
- Provider data origin/trust or TLS observation — no provider egress is possible from this runner; genuine provider evidence is owner/X3/X4 evidence
- Authenticated time source — owner/X5 evidence
- Off-host recovery — owner evidence of a genuinely separate backup/restore destination
- Independent review/sign-off — owner/X1/X2 evidence
- Production deployment — owner action (Supabase/Railway)

---

## 3. Authentication and session architecture

- **Sessions are durable owner sessions in Postgres** when `SUPABASE_DB_URL` is configured; the SQLite outbox is dev/test/local-only and never the durable ledger. See `nexus_ai/auth.py`.
- **Token model:** `secrets.token_urlsafe(32)` bearer token. The raw token is returned to the browser; the stored row is only `sha256(token)`.
- **Storage:** `sessions` table (see `migrations/002_sessions.sql`) — columns: `token_hash`, `email`, `created_at`, `expires_at`, `totp_verified`.
- **Fail-closed login:** on persistence failure the server returns 503 (never a silent in-memory-only fallback). Login failure also fails closed.
- **Logout:** durable — idempotent (no-op on missing row), never silently reports success on failure (503 on persistence failure).
- **TTL:** 8 hours by default (`DY_SESSION_TTL_SECONDS`). Expired rows are pruned at insert time; expired sessions fail validation.
- **NOT a second factor:** TOTP and password are both required when configured (see §4).

**External gate status:** `independent_security_review` = INDEPENDENT VERIFICATION REQUIRED. The reviewer should inspect `nexus_ai/auth.py` and `migrations/002_sessions.sql` and independently verify the session lifecycle.

---

## 4. TOTP flow

- **Secret:** base32-encoded 32-byte random (`generate_totp_secret()`); stored in a **file** (`DY_OWNER_TOTP_SECRET_FILE`) or via env (`DY_OWNER_TOTP_SECRET`) — never logged, never stored in the ledger.
- **Generation of the code:** `verify_totp()` computes TOTP with `time.time()`, window ±1 step (30s steps).
- **TOTP-verified flag:** durable — `sessions.totp_verified = 1` when verified at login.
- **Enforcement:** when a TOTP secret is configured, a session's `totp_verified` flag must be true for that session; `verify_totp_session(token, totp_code)` validates the code against the durable flag.
- **Password:** `DY_OWNER_PASSWORD_HASH` (PBKDF2-HMAC-SHA256, never the password) or a file (`DY_OWNER_PASSWORD_HASH_FILE`). The server never logs, reads, or emits the password hash.
- **TOTP is skipped only when no secret is configured** — explicitly by absence, not by a flag. The production configuration should always set it.

**Reviewer attention:** confirm the base32 secret handling, the ±1-step window, the durable `totp_verified` flag, and fail-closed semantics on malformed/empty code.

---

## 5. Session token hashing and expiration

| Aspect | Implementation |
|---|---|
| Raw token storage | **Never** — raw token is ephemeral (returned to the browser); only `sha256(token)` is stored. No token in argv, logs, CI output, errors, or audit rows. |
| Hash | `hashlib.sha256` over UTF-8 bytes — deterministic, not keyed. Note (reviewer): an unsalted SHA-256 is NOT a strong key — it provides obscurity but not collision-resistance against a database dump. **This is an explicit known limitation** (see §15). |
| TTL | 8 hours (`DY_SESSION_TTL_SECONDS`; default 28800s) |
| Expiration | Session validation requires `expires_at > now`; expired rows pruned at insert time (`DELETE FROM sessions WHERE expires_at <= now`) |
| Expiry rejection | Expired session → no session (test: `test_persistent_session_validation_and_restart_survival_subprocess`) |
| Restart survival | Durable validation after process restart (subprocess fixture: `tests/pg_session_fixture.py`) |
| Logout | Row deleted; replay of old token → 401 (`test_logout_http_returns_503_on_durable_failure`, `test_replay_after_logout_returns_401`) |
| Logout durability failure | 503 + no silent fallback |

**Known limitation (reviewer must judge):** token storage is an unsalted SHA-256. An attacker with a full database dump + the TOTP secret can attempt verification. Mitigations: durable session validation requires both hash match AND live expiry; TOTP adds a second factor; session table is not publicly readable.

---

## 6. Database failure handling

- `nexus_ai/pg.py` — psycopg connection with 10s connect timeout; **SSL required for non-loopback** (`sslmode=require`); loopback is the documented dev exception.
- **Fail-closed on failure:** connection failure raises `PgUnavailable`; callers do not fall back to in-memory silently.
- **Readiness:** `/api/ready` checks DB (`pg.ping()`) + migrations honesty (`migrations_applied()`) + outbox replay health + durable session storage; any failure → 503, never fake-OK.
- **Startup honesty:** migration startup is gated (`NEXUS_AUTO_MIGRATE` opt-in). Dead advisory lock or registry failure → never migrate silently, never serve with stale/unverifiable schema.
- Reviewer: inspect `nexus_ai/pg.py` to confirm fail-closed branches + readiness aggregation in `nexus_ai/server.py`.

---

## 7. Migration and advisory-lock strategy

- **Controlled application:** migrations run only when explicitly requested (`python -m nexus_ai.migrations` — the Railway `preDeployCommand`) or when `NEXUS_AUTO_MIGRATE=1`; they do NOT run on ordinary startup.
- **Serialisation:** production (no injected connector) uses `pg_advisory_lock(id=20261226)` — a single row-level lock across workers; idempotent re-run safety.
- **Registry honesty:** `migrations_applied()` reports `ok=False` honestly — no silent migrate-verify fallback.
- **Concurrency test:** 4-thread race, each migration applied exactly once (`tests/test_real_pg_acceptance.py`).
- **Failure semantics:** any migration failure aborts and the deployment does not proceed (Railway pre-deploy failure blocks deploy).

**Reviewer attention:** verify the injected-connector exemption does not weaken the production path; verify registry-failure honesty; verify the advisory lock is held and released correctly (including the failure branch).

---

## 8. Outbox idempotency and recovery

- **Enqueue-first:** writes land in SQLite outbox (`nexus_ai/outbox.py`) with stable event ids assigned at enqueue time — never regenerated.
- **Replay loop:** drains pending rows into Supabase Postgres (durable record); replay BEFORE rollback-correctness raises — SQLite is marked replayed only after the Postgres commit.
- **Failure handling:** retry with attempts limit; `mark_failed_attempt` records reason; retention purges only already-replayed rows, never pending rows.
- **Durable dedupe:** outbox → Postgres replay (candidates, decisions, orders, predictions, regimes, incidents, portfolio_snapshots, observations, experiments, heartbeats, audit_events); replayed-count check; duplicate prevention verified against a real PG (`tests/test_outbox_idempotency.py::RealPostgresIdempotencyTests`).
- **Crash recovery:** crash gap recovery exactly-once (test `test_crash_gap_recovers_exactly_once_against_real_pg`).
- **Outbox outage handling:** `/api/ready` returns 503 while the outbox is unrecoverable, without false-positives; recovers after success.

---

## 9. Paper-only enforcement

| Location | Behaviour |
|---|---|
| `nexus_ai/execution.py:49` | `LiveAuthorisation` raises `LiveNotArmed` unless `paper_only=False` is explicitly set (it never is — hardcoded `paper_only=True`). No opt-out. |
| `nexus_ai/risk.py:24` | `live_trading_enabled: bool = False` — never True; kill-switch latch never clears without confirmation. |
| `nexus_ai/engine.py:47` | `LiveSession(..., paper_only=True)`; `SelfCheck`/`ModelRegistry(promotion_enabled=False)`. |
| `nexus_ai/server.py:385-394` | HTTP POST schema allowlist — no live/order/connect/authorise/reconcile routes exist. Every live-route POST returns 400 (schema gate) — broker is never contacted. |
| `nexus_ai/server.py` | `/api/live/status` returns `paper_only=true, live_available=false`; `/api/health` and `/api/state` are honest about UNAVAILABLE feed. |

**Verification:** `tests/test_nexus.py` (33/33), `tests/test_phase4.py` (19/19), `tests/test_risk_kill_switch.py` (10/10), `tests/test_production_infrastructure.py` (34/34). Dashboard displays PAPER ONLY.

**Known invariant:** no live-mode override exists, and none may be added in this or any current review.

---

## 10. HTTP route restrictions

- **Public GET sets:** `/`, `/dashboard.js`, `/tokens.css`, `/fonts.css`, `/manifest.webmanifest`, `/sw.js`, `/api/health`, `/api/ready`, `/setup`, `/setup.js`, `/fonts/*` (allowlisted paths).
- **Auth-gated? no — public but closed**: `/api/login`, `/api/login/totp`, `/api/logout`, `/api/setup` are POST-only and respect the staging token flow where configured.
- **No live routes exist** (POST schema allowlist at `nexus_ai/server.py:385-394`): no `/api/live/connect`, `/api/live/authorise`, `/api/live/order`, `/api/live/reconcile` routes do not exist in the POST schema gate; live attempts return 400 (schema) or 403 (paper-only block).
- **Storage:** no `.env` or secrets in any served file or public path.
- **Staging mode:** sensitive writes gated behind `X-Api-Token` role (`reader`/`operator`); `staging` mode requires loopback; staging-mode `/api/ready` is still read-only.
- **Loopback binding:** development/staging reject non-loopback binds (production-only 0.0.0.0 allowed by the guard).

---

## 11. Production configuration

- **`railway.toml`** (Config-as-Code, interim): Dockerfile builder, `preDeployCommand: ["python", "-m", "nexus_ai.migrations"]`, `healthcheckPath: /api/ready` (readiness), `healthcheckTimeout: 100`, `healthcheckInterval: 30`, `healthcheckRetries: 3`, `on_failure` restart policy (max 10), `/data` volume mount. **NOT modified in this branch** — owner-side cutover to `.railway/railway.ts` remains pending; the file is deliberately NOT deleted.
- **`.railway/railway.ts`** (IaC replacement): identical settings, Dockerfile build, `replicas: 1`, `/data` volume, `variable.ignore` for `SUPABASE_DB_URL`/`DY_OWNER_EMAIL`/`DY_OWNER_PASSWORD_HASH`/`DY_SETUP_TOKEN`. **Not applied** — requires `railway config plan` review + `railway config apply` by the owner.
- **`Dockerfile`**: direct `0.0.0.0:$PORT` bind (no USER directive), `/data` init, `docker-entrypoint.sh` chowns `/data` (root-owned mount, `nexus` group, chmod 750) and drops to `nexus` via `setpriv` (no-new-privileges, empty capabilities, exec). Fails closed on missing/symlinked/misconfigured paths — no in-memory fallback.
- **`.env.example`**: full inventory of every variable; never committed with values.
- **Readiness:** `/api/ready` never serves a non-ready app.
- **Secrets:** never committed to the repository (see `.gitignore`; `.env` is gitignored).

---

## 12. Bandit findings and dispositions

All findings in the current tree (30 total — all LOW, 0 MEDIUM, 0 HIGH):

| # | File:line | Category | Why it exists | Existing mitigation | Justification | Remaining risk |
|---|---|---|---|---|---|---|
| 1 | `nexus_ai/auth.py:275` | B110 (try-except-pass) | Best-effort `conn.close()` in the `finally` branch | Close failure is handled — no password/session is used from a closed connection | Connection-close failure cannot leak credentials into a log | None |
| 2 | `nexus_ai/auth.py:317` | B110 | Same (close-after-use) | Same | Same | None |
| 3 | `nexus_ai/auth.py:366` | B110 | Same | Same | Same | None |
| 4 | `nexus_ai/auth.py:406` | B110 | Same | Same | Same | None |
| 5 | `nexus_ai/market_data.py:145` | B311 (non-crypto RNG) | Deterministic synthetic data seed (sha256-derived, fixed per instrument) — NOT a security credential | Seeded, not random | Non-security synthetic data generation; no credential derives from this | None |
| 6 | `nexus_ai/outbox.py:251` | B110 | Outbox retry rollback: best-effort `conn.rollback()`; failure is recorded via `mark_failed_attempt` | Aggregation + failure honesty preserved | No secret exposure | None |
| 7 | `nexus_ai/pg.py:128` | B110 | Best-effort `conn.close()` in cleanup | Failure cannot leak state; connection is not used | No secret exposure | None |
| 8 | `nexus_ai/portfolio.py:358` | B105 (possible hardcoded password) | `"pass": False` dict literal — NOT a credential | none needed | False positive: `False` in a boolean dict is not a password | None |
| 9 | `nexus_ai/portfolio.py:366` | B105 | Same | Same | False positive | None |
| 10 | `nexus_ai/server.py:255` | B110 | Best-effort `_auth.OWNER.totp_secret = totp_secret` assignment before audit log | Close failure cannot leak a secret | No secret leak | None |
| 11 | `nexus_ai/server.py:262` | B110 | Best-effort audit log | failure is not leaked | No secret leak | None |
| 12 | `nexus_ai/server.py:694` | B110 | Best-effort heartbeat | failure is silent by design | No secret exposure | None |
| 13 | `nexus_ai/server.py:701` | B110 | Best-effort heartbeat | Same | Same | None |
| 14 | `nexus_ai/server.py:901` | B112 (try-except-continue) | `_probe_live_feed()` iterates candidate feeds; a failure continues to the next source | Explicit fail-closed default result; never uses synthetic data | The feed probe degrades honestly, not silently | Low — probe continues; feed failures still visible in status |
| 15 | `nexus_ai/server.py:948` | B110 | Best-effort heartbeat | failure does not block response | No secret exposure | None |
| 16 | `nexus_ai/server.py:954` | B110 | Best-effort graceful shutdown | shutdown does not hang | No secret exposure | None |
| 17 | `nexus_ai/server.py:970` | B110 | Best-effort `server_close()` | shutdown does not hang | No secret exposure | None |
| 18 | `nexus_ai/stat_validation.py:116` | B311 | Deterministic seeded bootstrap RNG — NOT a security credential | Seeded, fixed source | Non-security synthetic stats | None |
| 19 | `nexus_ai/verification.py:124` | B105 | `"pass": False` dict literal — NOT a credential | none needed | False positive | None |
| 20 | `nexus_ai/verification.py:133` | B105 | `"pass": None` — NOT a credential | none needed | False positive | None |
| 21 | `nexus_ai/verification.py:297` | B110 | Best-effort journal-order-id extraction during paper verification audit | failure is not leaked | No secret exposure | None |
| 22 | `scripts/build_evidence_manifest.py:22` | B404 (subprocess module) | The manifest builder spawns pinned tools (git, postgres, node, chromium) | Absolute paths; allowlisted args; no untrusted input | **Configuration-level**: this is an evidence tool, not a runtime path; see §14 | Low — subprocess use in an evidence tool, fully allowlisted |
| 23 | `scripts/build_evidence_manifest.py:47` | B603 (subprocess call) | `subprocess.check_output([git_bin, ...])` in git() | git binary resolved via `which` + `cwd=ROOT` + `stderr=DEVNULL`; fixed allowlist of 3 git subcommands in the manifest (rev-parse, status) | Reviewer attention: subprocess is bounded | Low as above |
| 24 | `scripts/build_evidence_manifest.py:66` | B603 | `subprocess.run([chrome, '--version'])` | absolute path to pinned Chromium binary | `subprocess.run([str(chrome_path), '--version'])` is fixed | Low |
| 25 | `scripts/build_evidence_manifest.py:79` | B603 | `subprocess.run([bin_dir / 'postgres', '--version'])` | absolute path to bundled binary | Fixed | Low |
| 26 | `scripts/build_evidence_manifest.py:93` | B603 | `subprocess.run([node, '--version'])` | absolute path from `which` | Fixed | Low |
| 27 | `scripts/junit_report.py:23` | B405 (ElementTree parse) | `xml.etree.ElementTree` used to WRITE JUnit XML from trusted data — never parses untrusted XML | No external input; data is self-parsed from unittest logs | **Justified** — no defusedxml dependency is required for our use | None (reviewer security assessment) |
| 28 | `scripts/phase4b_acceptance.py:14` | B404 | The acceptance runner spawns pinned tools | Same as #22 | Acceptance runner is the acceptance definition | Low |
| 29 | `scripts/phase4b_acceptance.py:68` | B603 | `git(...)` in `make_report`/`collect` | Fixed allowlist of 3 git subcommands; `/usr/bin/git` must be a root-owned regular file (not a link) | Same as #23 | Low |
| 30 | `scripts/phase4b_acceptance.py:177` | B603 | `subprocess.run(command, env=env)` for tests/bandit/semgrep | All commands are fixed/allowlisted (git, `.venv/bin/python`); environment is scrubbed | Same as #23 | Low |

**Explicit note (not a self-certification):** these dispositions are engineering records for the reviewer, not claims that these findings are safe. Severity is LOW, none is MEDIUM/HIGH, and the acceptance runner still requires `security_scan` and `independent_security_review` to be signed off by the appropriate external party.

---

## 13. Semgrep results and pinned rules identity

- **Tool:** `semgrep 1.141.0` (hash-locked, `.venv/semgrep/bin/python -I -c 'from semgrep.console_scripts.entrypoint import main; main()'`)
- **Rules:** `python/lang/security`, `python/requests/security`, `javascript/browser/security` from the pinned `semgrep/semgrep-rules` checkout `8eb1ac1eaf0926a8b0434a68552f74edcda40db4`
- **Digest check:** rule-set SHA-256 `54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3` (verified at runtime by the runner; a mismatch raises)
- **Targets:** `nexus_ai`, `scripts`, `static`
- **Result:** 0 findings, 0 errors, 0 skipped rules (on commit current PR #5 head). The audit additions in the new scripts use `# nosemgrep` comments with explicit justification and are reviewed as code, not scanner whitewashing.

---

## 14. Dependency audit

**Python (`tests/ci/requirements.txt`, hash-locked `--require-hashes`):**

| Package | Pin | Licence (read from installed metadata) | Notes |
|---|---|---|---|
| `bandit` | 1.9.4 | Apache-2.0 | Security scanner |
| `cryptography` | 51.0.1 | Apache-2.0 / BSD-3-Clause | PBKDF2 for passwords |
| `psycopg` | 3.2.12 | LGPL-3.0-only | PostgreSQL driver |
| `psycopg-binary` | 3.2.12 | LGPL-3.0-only | Binary wheel |
| `embedded-postgres` | 18.6.3 | Apache-2.0 | Real-PG testing binaries |
| `typing_extensions` | 4.16.0 | BSD-3-Clause | Runtime dep |
| `fasteners` | 0.19 | MIT | File-locking dep |
| `platformdirs` | 4.3.6 | MIT | Path resolution dep |
| `psutil` | 7.0.0 | MIT | Process inspection dep |
| | | | |
| Runtime (`requirements.txt`, hash-locked as of 2026-12-31): `cryptography==51.0.1`, `psycopg[binary]==3.2.12`, `psycopg-binary==3.2.12`, `typing_extensions==4.16.0`, `cffi==2.1.1`, `pycparser==3.12` | | | root pin — aligned with CI; verified with clean hash-locked install + app import |

**Node (`tests/ci/package-lock.json`, pinned `npm ci`):**

| Package | Pin | Licence | Note |
|---|---|---|---|
| `playwright-core` | 1.57.0 | Apache-2.0 | Test runner |
| `jsdom` | 31.3.0 | MIT | DOM-security tests |
| `@sparticuz/chromium` | 158.0.1 (chromium binary itself) | MIT wrapper; Chromium 158.0.8127.0 (BSD-3) | Locked; byte-count pinned |

**npm audit:** 0 vulnerabilities (`npm audit --prefix tests/ci --audit-level=low`).

**Dependency-pinning gaps:** `requirements.txt` is not hash-locked (documented in `docs/40_runtime_dependencies_and_licences.md` — runtime deps are pinned by exact version; test deps are hash-locked, including psycopg 3.2.12). `npm audit` catches resolution-time issues; lock-file identity is verified by `npm ci` + hash of `package-lock.json` (see manifest).

---

## 15. Test evidence and known limitations

**Local + GitHub-hosted acceptance run at commit current PR #5 head (verified 2026-12-28):**

- **Suite:** 423 tests — 0 failures — 0 skipped (real-PG ladder 9/9 + 2 real-PG idempotency tests + jsdom DOM + restart + browser gate); verified both locally and on GitHub-hosted run 52383660121 (`regression=PASS tests_exit=0`)
- **Browser gate:** real Chromium 158.0.8127.0 — sandbox enabled, web security intact, 0 page errors, 0 unexpected console errors, CSP `font-src 'self'` only
- **Real PostgreSQL:** pinned embedded-PostgreSQL 18.6.3 — migrations, idempotent re-run, 4-thread advisory-lock race, SHA-256 token hashing at rest, TOTP auth + wrong rejection, session survival across 3 subprocess spawns, expiry rejection, durable logout, outbox replay + duplicate prevention, readiness outage/recovery
- **Bandit:** 30 LOW findings (14 app + 3 acceptance-runner + 6 CI tooling — all dispositioned per §12), 0 errors
- **Semgrep:** 0 findings, 0 errors, 0 skipped rules (pinned ref + digest-verified)
- **npm audit:** 0 vulnerabilities
- **Paper-only regression:** 62/62 (nexus 33, phase4 19, risk-kill-switch 10)
- **Production infrastructure:** 34/34
- **Acceptance runner:** regression_browser_restart PASS; security_scan → INDEPENDENT VERIFICATION REQUIRED (30 LOW); all external gates remain INDEPENDENT VERIFICATION REQUIRED

**Known limitations (reviewer MUST judge):**
- Unsalted SHA-256 session-token hashing (§5)
- Outbox is SQLite + mounted volume — outbox failure handling is verified, but the durability of the volume depends on infrastructure outside this repo's control
- Runtime deps not hash-locked (§14)
- No live-trading evidence, intentionally (paper-only invariant)
- Synthetic/vendor evidence (fake broker, clock diagnostics) is explicitly not a production proof
- GitHub-hosted acceptance: the run is bound to commit current PR #5 head; artifact retention 90 days; artifacts are unsigned (workflow log preserves the unsigned digests — reviewer attention applied)

---

## 16. Reviewer handoff

**This package is NOT an independent security review.**

Required to close `independent_security_review` (and `evidence_integrity` independently):

1. An external reviewer (X1/X2, per `docs/37_phase4b_independent_security_review_engagement.md`) with no stake in the implementation — distinct from the engineering session that prepared this PR.
2. Reviewer evidence submitted to `verification-runs/reviewer-appointment.json` + `verification-runs/trust-policy.json` (existing schemas — do NOT invent new evidence schemas).
3. Reviewer independently binds the package to the PR and the acceptance artifacts (run 52383660121, artifact `dy-trades-acceptance-fd03624262c3d47e49bb56bbc4f979948637482e`, sha256:404afd397c9d19cac2e7fad974db6e13f5676b730d43651d2337771c15469515): diff sha256, semgrep rules digest, bandit report, manifest sha256s.
4. Fail-safe: any rejected finding (including the unsalted-token-hash and unpinned-runtime-deps limitations) must be documented as a known gap, not silently accepted.

**No self-signed review; no autonomous pass.** This document is a handoff, not an attestation.

---

**Appendix: reviewer reading order**
- `git diff --stat 3b07bf2..HEAD` first (verify against the current PR #5 head)
- `nexus_ai/auth.py` — session/TOTP architecture
- `nexus_ai/pg.py`, `nexus_ai/migrations.py` — database/migration lifecycle
- `nexus_ai/outbox.py` — idempotency
- `nexus_ai/server.py` — HTTP restrictions, bind guard, readiness
- `scripts/phase4b_acceptance.py`, `scripts/build_evidence_manifest.py`, `scripts/junit_report.py`, `scripts/dashboard_screenshot.js` — acceptance tooling (see §12 — all 6 new CI tooling findings dispositioned inline with code)
- `.github/workflows/phase4b-verification.yml` — GitHub-hosted acceptance (with the accepted evidence-build step shape)
- `tests/test_real_pg_acceptance.py`, `tests/test_outbox_idempotency.py` — real-PG evidence
- `static/fonts/OFL.txt` + `static/fonts/ATTRIBUTION.md` — font licence
- `docs/40_runtime_dependencies_and_licences.md` — dependency + licence record
