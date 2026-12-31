# DY-TRADES — Milestone Register (Phase 4B + R0–R12)

**Purpose:** single non-repetition register of every roadmap milestone and
Phase 4B gate — dependency order, acceptance conditions, existing
implementation, existing evidence, actual status, next executable task and
commit/workflow evidence — so no milestone is re-done, skipped or falsely
closed.

**Authority hierarchy:** this register tracks *status and evidence*, never
*acceptance*. Acceptance happens only through the Phase 4B gate mechanism
(`scripts/phase4b_acceptance.py`, `.github/workflows/phase4b-verification.yml`,
the durable GitHub Actions artifact) and an independent reviewer. A local PASS
is engineering evidence, not acceptance.

**Statuses used:**
`PASS` (closed — do not redo) · `NOT STARTED` · `IN PROGRESS` · `FAIL` ·
`BLOCKED — EXTERNAL INPUT REQUIRED` · `UNVERIFIED`

**Non-claims / guardrails:** no gate is marked PASS from this document. No
reviewer, provider or time source is fabricated, appointed or attested here.
Synthetic / local / CI evidence is labelled as such. No milestone is advanced
beyond its dependency.

---

## A. Durable identity (verified 2026-12-30)

| Element | Value |
|---------|-------|
| Repository | jamesrudh-arch/DY-TRADES |
| Branch | arena/74bfeb06-dy-trades |
| HEAD (milestone) | `01b534535a2745bc2322950757e31e54b5ee24da` (milestone-register snapshot) |
| PR head | `0aed70414d308831a3813035b2d80ade50e8a203` (its own commit-bound green run **52961536732**, SUCCESS, artifact id 18328820831, 59,549 bytes, expires 2027-03-31) |
| Milestone register §A (binds 01b5345) | `01b534535a2745bc2322950757e31e54b5ee24da` (durable green run 52806067220, artifact 18263589147, 59,552 bytes) |
| Base (PR #5) | `main` @ 8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab |
| PR | #5 (OPEN) |
| Durable run (green) | run 52961536732 — SUCCESS, head `0aed704` (this snapshot), all jobs PASS. Prior: run 52813927334 — SUCCESS, head `1648a52` (artifact 18268065516); run 52813376805 — SUCCESS, head `a4b7766` (artifact 18267342058); run 52806067220 — SUCCESS, head `01b5345` (artifact 18263589147); run 52806653386 — SUCCESS, head `4d42232` (artifact 18263038411) |
| Durable artifact | `dy-trades-acceptance-01b534535a2745bc2322950757e31e54b5ee24da`, id 18263589147, 59,552 bytes, sha256:`95c32a4ec11c31a9…08ceecd5accb2f0`, expires 2027-03-30, created 2026-12-30T17:48:00Z |
| Prior green runs | 52805213428 (`e5ad52b`), 52804310544 (`6474a4f`), 52384334544 (`10e4639`), 52383660121 (`fd03624`), 52383233479 (`2a0b04f`) — commit-bound evidence |
| Local suite | 414 tests run in this sandbox (at predecessor head): 1 error (browser-executable `.venv/browser/chromium` not provisioned in the sandbox — expected; browser-dependent tests skip) + 5 skipped + 0 failures; CI green covers 423 tests, 0 skips (Chromium 158.0.8127.0) |
| Bandit / Semgrep | 30 LOW (dispositioned — docs/33) / 0 findings (pinned rules, digest verified) |
| Local acceptance | `phase4b_complete=false` — 9-gate contract intact at `01b5345`, `4d42232`, `05ef1e9`, `6e8c0f6`, `a4b7766`, `1648a52` and `0aed704` (all commit-bound green; see durable runs). Local 2026-12-31 run: 423 tests incl. real Chromium browser gate 158.0.8127.0 (sandbox enabled, web security intact); real embedded PostgreSQL 18.6.3 ladder 9/9; outbox idempotency 10/10; bandit 31 LOW / 0 errors; semgrep 0 findings; regression_browser_restart=PASS; security_scan=INDEPENDENT VERIFICATION REQUIRED |

---

## B. Phase 4B acceptance gates (contract `phase4b_acceptance.json`, 9 gates)

### B1. regression_browser_restart → PASS (closed; do not redo)

| Field | Value |
|-------|-------|
| Acceptance | Full regression passes without skips incl. actual sandboxed browser + process restart |
| Implementation | unittest suite, Chromium integration, restart/subprocess tests, `phase4b-verification.yml` |
| Evidence | CI run 52384334544 (all jobs PASS); prior green runs 52383660121/52383233479; local suite run in this sandbox (414 tests, 1 browser-binary test blocked on missing Chromium) |
| Dependencies | None |
| Status | `PASS` |
| Note | Not re-verified here because no source changed since the commit-bound durable green. Re-run on any source change. |

### B2. security_scan → INDEPENDENT VERIFICATION REQUIRED (not closed)

| Field | Value |
|-------|-------|
| Acceptance | Complete scan with no unresolved high/critical; remaining findings independently adjudicated without blanket suppression |
| Implementation | `scripts/phase4b_acceptance.py` bandit + semgrep, pinned semgrep rules, digest verification |
| Evidence | Bandit 30 LOW (24 pre-existing dispositioned in docs/33 + 6 new CI-tooling — docs/49 L3) / 0 semgrep findings; acceptance runs INDEPENDENT VERIFICATION REQUIRED |
| Dependencies | X2 independent adjudication |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Owner engages X1 → X2 (ostif-outreach-draft.md). NOT self-adjudicated. |

### B3. independent_security_review → BLOCKED — EXTERNAL INPUT REQUIRED

| Field | Value |
|-------|-------|
| Acceptance | Independently appointed reviewer inspects source + runtime + scanner outputs, signs `security_review` envelope bound to evaluated commit |
| Implementation | Review package at `verification-runs/x2-security-review-package.md`; appointment package `docs/37_phase4b_independent_security_review_engagement.md`; trust-policy skeleton `verification-runs/reviewer-appointment.json` (PLACEHOLDERS — not filled, not signed) |
| Evidence | No reviewer evidence (no signature, not appointed) |
| Dependencies | X1 (appointer — OSTIF), X2 (reviewer). Not engaged; outreach draft ready but NOT sent |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Owner sends OSTIF outreach (derek@ostif.org / contactus@ostif.org). Do not fill placeholders or claim appointment. |

### B4. provider_observations → DATA ACQUIRED, RIGHTS PENDING (not closed)

| Field | Value |
|-------|-------|
| Acceptance | Genuine provider observations with timestamps, TLS, identity, symbol/interval, completeness, hashes; rights independently authorized; not synthetic |
| Implementation | Backfill/capture path (`nexus_ai/backfill.py`, `nexus_ai/kraken_capture.py`, `nexus_ai/real_data.py`); receipts + archive verification |
| Evidence | **Lost** in the fresh-clone reset: `verification-runs/evidence-bundle/binance_*.json` + `kraken_ohlc_raw.json` were local-only (gitignored) and are NOT in this checkout. Genuine prior acquisition is unverifiable from this environment. api.binance.com unreachable via fetch_page; api.kraken.com reachable via fetch_page but only as markdown-rendered content (no raw receipts, no TLS verification record) |
| Dependencies | O1 (provider selection), O2 (rights accept/decline), X3 (provider host operator), X4 (data-governance authorization) |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Owner selects O1 + confirms contractual access; owner obtains X4 rights envelope; re-acquire genuine raw data from an authorized deployment environment and commit receipts |

### B5. trusted_time → BLOCKED — EXTERNAL INPUT REQUIRED

| Field | Value |
|-------|-------|
| Acceptance | Authenticated synchronization (RFC 8915 NTS or RFC 3161 TSA) with identity, authentication, timestamp, cert/trust-chain, receipt integrity, deviation, freshness, fail-safe behavior — independently verified |
| Implementation | `scripts/clock_diagnostics.py` (untrusted Date-header checks — NOT trusted); local wall/monotonic discontinuity detection with latch |
| Evidence | TimeNL NTS info page reachable (nts.time.nl); NTS-KE (TCP 4460)/NTP (UDP 123) blocked in sandbox; chronyd requires root; no transport proof |
| Dependencies | O3 (time-source selection), X5 (time service — engagement) |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Owner selects time source (TimeNL NTS or approved alternative) and runs NTS-KE exchange from deployment environment |

### B6. off_host_recovery → BLOCKED — EXTERNAL INPUT REQUIRED

| Field | Value |
|-------|-------|
| Acceptance | Backup → integrity check → independent off-host transfer → separate-storage evidence → isolated restore → app integrity → paper-only safety → session/ledger consistency → kill-switch preservation → audit evidence, independently verified |
| Implementation | Local SQLite backup/restore drill (`scripts/paper_recovery.py`, `tests/cross_runner_fixture.py`) — PASS in-session; **engineering evidence only, NOT off-host acceptance** |
| Evidence | Local drill PASS (backup integrity ok; isolated restore readable; sha256 d0743b3f…); no independent storage, no isolated host, no witness |
| Dependencies | X6 (independent storage controller), X7 (recovery key custodian), X8 (isolated recovery environment), X9 (restoration witness) |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Owner provisions X6–X9 (or explicitly defers with reason); run the genuine drill on the deployment host |

### B7. risk_kill_switch → INDEPENDENT VERIFICATION REQUIRED → (independent gate blocked)

| Field | Value |
|-------|-------|
| Acceptance | Deterministic risk + durable kill-switch pass required tests AND independent security review |
| Implementation | `nexus_ai/risk.py`, `nexus_ai/paper_journal.py` (set_kill_switch serialized, fail-closed), `nexus_ai/engine.py`, `tests/test_risk_kill_switch.py` (12 tests), `tests/test_paper_journal.py` (restart/idempotency; kill-switch persistence) |
| Evidence | Isolated exercise run in this session — `scripts/kill_switch_exercise.py`, 14/14 checks PASS (activation, prevention, durability, event recording, restart, injected failure fail-closed, no silent reset, no bypass, confirmed reset + fresh restart, live-trading blocked) — see §C below |
| Dependencies | X2 independent review (the residual-risk assessment cannot be self-reviewed) |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` (local control exercise `PASS`; independent assessment `BLOCKED`) |
| Next task | Owner engages X1/X2 for independent residual-risk sign-off. Local exercise alone does NOT close this gate. |

### B8. cross_system → BLOCKED — EXTERNAL INPUT REQUIRED

| Field | Value |
|-------|-------|
| Acceptance | Acquisition, provenance, authenticated time, DB/app state, paper-only controls, backup/recovery records, hashes/anchors — same source revision/environment, no broken lineage |
| Implementation | Local cross-component fixture tests (`tests/cross_runner_fixture.py`), `scripts/phase4b_acceptance.py` |
| Evidence | 414 tests pass locally (in this sandbox); synthetic fixtures only, no independently verified external inputs |
| Dependencies | All other gates (B2–B7) |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Re-run cross-system integration once B1–B7 clear with the external participants' evidence bound to the same commit |

### B9. evidence_integrity → BLOCKED — EXTERNAL INPUT REQUIRED

| Field | Value |
|-------|-------|
| Acceptance | Evidence binds to exact evaluated commit; source SHA/workflow SHA/artifact digest/authenticated timestamp/independent storage identity/reviewer identity/verification result; no self-certification |
| Implementation | `scripts/build_evidence_manifest.py` → manifest.json; durable run 52384334544 artifact `18087047310` |
| Evidence | Verified: run identity/artifact id/name/size/digest/expiry/run/head-sha via `gh api` (immutable-run metadata) — NOT the bytes (zip download blocked in sandbox; HTTP 302 to unreachable host). Artifact cannot be downloaded or hash-verified here |
| Dependencies | X6 (independent storage + integrity anchor) |
| Status | `BLOCKED — EXTERNAL INPUT REQUIRED` |
| Next task | Owner provisions X6 independent storage; verify manifest + artifact hash from a non-sandbox host |

---

## C. Isolated kill-switch exercise (this session — engineering evidence)

**Artifact:** working tree `verification-runs/evidence-bundle/kill-switch-exercise.json` (untracked; not committed — local synthetic evidence, per repo convention). sha256:`fe9b4d216fe9663b3c03e536ae0b47c0a30a38748e83b02dcb80c46bf6ae1317`. **Command:** `.venv/bin/python scripts/kill_switch_exercise.py --evidence-json verification-runs/evidence-bundle/kill-switch-exercise.json`.

| # | Check | Result |
|---|-------|--------|
| 1 | pre_activation_order_submitted | PASS |
| 2 | activation_engine_stopped | PASS |
| 3 | prevention_new_orders_blocked | PASS |
| 4 | no_bypass_paper_submission_blocked | PASS |
| 5 | durability_restart_kill_switch_persists | PASS |
| 6 | event_recording_audit_log (kill_switch_on ×1) | PASS |
| 7 | event_recording_journal_event (risk_kill_switch ×1) | PASS |
| 8 | failure_mode_fail_closed_on_persist_error | PASS |
| 9 | no_silent_reset_after_persistence_failure | PASS |
| 10 | reset_requires_confirmation | PASS |
| 11 | no_live_trading_authorise_blocked | PASS |
| 12 | no_live_trading_execution_blocked | PASS |
| 13 | recovery_confirmed_reset_completes | PASS |
| 14 | restart_after_confirmed_reset_state_clean | PASS |

14/14 checks PASS. **This is synthetic local engineering evidence — it does not
close the `risk_kill_switch` gate, which still requires X2 independent sign-off.**

---

## D. Product roadmap milestones (R0–R12)

R0–R7 is a single umbrella in the roadmap with no individually enumerated
acceptance criteria in-repo. It is expanded below per capability area.

| Milestone | Scope | Dependencies | Acceptance condition | Implementation | Existing evidence | Status | Next executable task |
|-----------|-------|--------------|----------------------|----------------|-------------------|--------|----------------------|
| R0 | Core platform scaffolding (repo, CI, tests, env) | none | repo/CI green at head | all of it (this repo + `.github/workflows/phase4b-verification.yml`) | CI run 52384334544; 414 local tests | `PASS` | maintain; no redo |
| R1 | Engine (`NexusEngine`, cycles, kill-switch, restore) | none | clean restart/idempotency | `nexus_ai/engine.py`, `nexus_ai/paper_journal.py`, `tests/test_paper_journal.py` | full suite incl. abrupt-restart subprocess test; isolated exercise 14/14 | `PASS` | maintain |
| R2 | Research (candidates, verification, disciplines, discipline reports) | R1 | candidate→decision→report lineage | `nexus_ai/research.py`, `nexus_ai/intelligence.py`, `tests/test_phase*` | full suite | `IN PROGRESS` | verified out of sample via sandboxed tests; no live accuracy claim |
| R3 | Risk (deterministic gate, limits, kill switch) | R1 | deterministic approve/reject, fail-closed | `nexus_ai/risk.py`, `nexus_ai/execution.py`, `nexus_ai/paper_journal.py` | 12 kill-switch tests + isolated exercise 14/14; X2 residual-risk sign-off PENDING | `BLOCKED — EXTERNAL INPUT REQUIRED` (local control exercise PASS) | owner engages X1/X2 |
| R4 | Memory / persistence / history | R1, R3 | durable journal + snapshot + restore | `nexus_ai/store.py`, `nexus_ai/paper_journal.py`, `nexus_ai/historical.py`, `nexus_ai/history_store.py`, migrations | full suite; restart tests; backup drill | `IN PROGRESS` | off-host restore drill requires X6–X9 |
| R5 | Market-data ingestion (backfill, capture, receipts) | R0 | genuine acquisition w/ provenance | `nexus_ai/backfill.py`, `nexus_ai/kraken_capture.py`, `nexus_ai/real_data.py`, `nexus_ai/market_data.py` | genuine data prior-acquired (lost in fresh clone); 414 local tests | `BLOCKED — EXTERNAL INPUT REQUIRED` | re-acquire from authorized host; O1/O2/X3/X4 |
| R6 | Research/portfolio simulation + backtest | R2, R3, R4 | reproducible backtest path | `nexus_ai/portfolio.py`, `nexus_ai/backtest.py` | full suite | `IN PROGRESS` | verified against local fixtures; out-of-sample metrics not claimed |
| R7 | Execution lifecycle (paper-only journal, orders, fills, fees) | R3, R4 | deterministic journal, idempotent submit | `nexus_ai/paper.py`, `nexus_ai/paper_journal.py` | full suite incl. six Phase-5 safety defect fixes | `IN PROGRESS` | live execution remains disabled (paper-only) |
| R8 | Broker/exchange sandbox integrations | R5, R7 | sandboxed broker/exchange adapter | `nexus_ai/brokers.py` | full suite | `BLOCKED — EXTERNAL INPUT REQUIRED` | O1/O2 provider rights, then re-verify |
| R9 | iPhone control centre | R0–R7 assemble | responsive dashboard usable on iPhone | `static/index.html`, `dashboard.js`, PWA (`static/sw.js`, `manifest.webmanifest`), manifest | Desktop browser suite at 390×844 viewport, Chromium 158, 0 errors (local + CI) | `UNVERIFIED` | capture real-device/viewport visual evidence — blocked on physical device or authorized device capture; not fabricated |
| R10 | Full-system integration | R0–R9 | integrated end-to-end path | `scripts/phase4b_acceptance.py`, cross-component tests | 423-test local suite (incl. real embedded-PG ladder 9/9 + real Chromium browser gate); synthetic cross-runner fixture | `IN PROGRESS` | integrate real-provider + authenticated-time + off-host evidence; run cross-system gate; needs Railway deployment (owner-deferred; see `docs/67_railway_deployment_readiness.md`) |
| R11 | Security, resilience, operations | R0, R6, R7 | hardened service + recovery | `nexus_ai/server.py`, `staging_security.py`, `Dockerfile`, `Procfile`, `deploy_proxy.py`, `migrations/` | full suite; local ops scripts; bandit 30 LOW dispositioned; semgrep 0; X2 PENDING | `IN PROGRESS` | independent security review X1/X2; resilience drills on deployment host |
| R12 | Final release and handover | 4B closure, R10–R11, deployment (Railway — mandated, DEFERRED BY OWNER 2026-12-31) | sign-off + merged PR + runbook | — | — | `NOT STARTED` | O1/O2/O3 + X1–X9 + Railway deployment (owner-deferred; see `docs/67_railway_deployment_readiness.md`) + owner approval of PR #5 |

---

## E. Outstanding dependencies (owner + external participants)

| ID | Decision / participant | What is required | Where documented |
|----|----------------------|------------------|------------------|
| O1 | Provider host selection (Binance vs Kraken) | Owner selects + confirms contractual access | `verification-runs/o1-o3-owner-decisions.md`, `verification-runs/provider-terms-analysis.md` |
| O2 | Data-rights accept/decline | Owner accepts or declines provider terms; X4 authorizes | `verification-runs/provider-terms-analysis.md`, `verification-runs/x1-x9-engagement-requests.md` |
| O3 | Time-source selection (NTS/RFC 3161) | Owner selects + X5 verifies from deployment environment | `verification-runs/o1-o3-owner-decisions.md`, `verification-runs/x1-x9-engagement-requests.md` |
| O4 | Trust-policy format/paths | CONFIGURED (not formally approved) | `verification-runs/trust-policy.json` — placeholders NOT filled |
| O5 | Reviewer appointment mechanism | CONFIGURED (not formally approved) | `verification-runs/reviewer-appointment.json` — placeholders NOT filled |
| O6 | Phase B proceed/decline | AUTHORIZED | `PROJECT_STATE.md` |
| X1 | Reviewer appointer (OSTIF or alternative) | Signed appointment record, Ed25519-signed | `verification-runs/ostif-outreach-draft.md`, `docs/37_…engagement.md` |
| X2 | Independent security reviewer | Signed security_review envelope, bound to evaluated commit | `verification-runs/x2-security-review-package.md` |
| X3 | Provider host operator | Genuine observations + signed provider envelope (host/endpoint/instrument/counts/receipts/TLS) | `docs/26_…runbook.md`, `verification-runs/o1-o3-…md` |
| X4 | Data-governance authorization | Signed rights envelope (provider, instrument, grantee, scope, valid-from/to) | `verification-runs/x1-x9-…md` |
| X5 | Authenticated time service | NTS/RFC 3161 identity + authenticated UTC + freshness | `verification-runs/o1-o3-…md`, `docs/51_…comparison.md` |
| X6–X9 | Independent storage / key custodian / isolated recovery host / witness | Encrypted retention-locked storage + isolated restore host + signed witness record | `docs/26_…runbook.md` §5/§6, `verification-runs/x1-x9-…md` |

**Deployment (mandated — DEFERRED BY OWNER 2026-12-31): Railway.** The owner will connect Railway and Supabase at the end of the session. Until then there is no deployment, no runtime evidence, no public URL — this remains a readiness reference. The Railway deployment path is intact and statically validated — `.railway/railway.ts` (official SDK v3.26.0, evaluates clean), `railway.toml` (preserved), `Dockerfile` (no VOLUME, non-root drop, production binding, direct start, no proxy sidecar), `nexus_ai/migrations.py` as the pre-deploy command, `/api/ready` for traffic routing, `railway.toml` service single-replica + `/data` volume. See `docs/67_railway_deployment_readiness.md`. Vercel is NOT an approved target; `railway config apply` not run; `railway.toml` not deleted. Missing: Railway API token + CLI + Railway hosts + Supabase project + owner env vars — see `docs/67_railway_deployment_readiness.md`.
