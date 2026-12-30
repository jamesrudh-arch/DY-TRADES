# DY-TRADES / NEXUS-AI — Dependency-Ordered Roadmap

**Source:** DY-TRADES / NEXUS-AI — Autonomous Full-Completion Master Mandate, sections 16–17  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** e5ad52b3349ab170caa9dd12f996d429479e0d04 (pushed to origin, remote matches; PR #5 head)  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Paper-only:** Enforced  
**Phase 5:** Paper-only engineering authorized (six safety defects remediated); live execution prohibited  
**O6:** AUTHORIZED (Phase B external engagement + spending within scope)  
**Deployed:** NOT DEPLOYED — blocked by missing Railway credentials and browser access

---

## Phase 4B Closure Gate (Mandatory — Must Complete Before Phase 5)

**Non-repetition milestone register: `docs/65_milestone_register.md`.** Consolidated owner actions: `docs/66_owner_actions.md`.

Phase 4B is a governance closure gate, not a documentation milestone. All nine acceptance gates must PASS with genuine external evidence before PR #1 may be merged and Phase 5 may begin.

### Current Status: 1 PASS, DATA ACQUIRED (rights pending), 7 BLOCKED

| Gate | ID | Status | Evidence Required | Blocker |
|------|-----|--------|-------------------|---------|
| Regression/browser restart | regression_browser_restart | PASS | 350 tests pass, 0 skipped (Chromium 143.0.7499.0); verified | None |
| Security scan | security_scan | INDEPENDENT VERIFICATION REQUIRED | Bandit 9 LOW dispositioned; Semgrep 0 findings (pinned rules v1.141.0, digest verified) | X2 independent adjudication needed |
| Independent security review | independent_security_review | BLOCKED | X2 signed attestation bound to evaluated commit | X1/X2 not engaged; OSTIF outreach drafted |
| Provider observations | provider_observations | DATA ACQUIRED — RIGHTS PENDING | Genuine Binance + Kraken market data obtained; Binance rights clarification from GitHub issue #521; no data-rights authorization envelope | X4 data-governance authorization needed; O1/O2 pending |
| Trusted time | trusted_time | BLOCKED | TimeNL NTS reachable; NTS-KE+NTP blocked in sandbox | X5 not engaged; deployment environment needed |
| Off-host recovery | off_host_recovery | BLOCKED | Local drill complete; X6–X9 not engaged | Independent storage, recovery keys, isolated host, witness |
| Evidence integrity | evidence_integrity | BLOCKED | X6 storage + trust anchor + independent provenance | X6 not engaged |
| Risk/kill switch | risk_kill_switch | BLOCKED | Independent assessment of residual risks | X2 reviewer not engaged |
| Cross-system | cross_system | BLOCKED | All external gates must pass first | Dependent on above |

---

## Six Phase 5 Safety Defects — REMEDIATED AND TESTED

| Defect | Description | Fix Location | Test Coverage | Status |
|--------|-------------|--------------|---------------|--------|
| S1 | Unsafe fill published without cash/fees/slippage check | `_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| S2 | Missing execution notional validation post-fill | `_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` | FIXED |
| S3 | Missing marked position/gross exposure check post-fill | `_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserved_state` | FIXED |
| S4 | Client ID reserved before durable submission | `submit_checked` → `reserve_id=False`, `register_seen` after `_apply` | `test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| S5 | Kill-switch publication not serialized | `set_kill_switch` → `_apply` transaction with lock, `emergency_stop()` before `_apply` | `test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| S6 | Failed stop write doesn't leave process stopped | `set_kill_switch` → `emergency_stop()` before `_apply` | `test_failed_stop_persistence_blocks_pending_fills` | FIXED |

---

## Deployment Architecture (Ready but Not Deployed)

| Component | Technology | Purpose | Status |
|-----------|------------|---------|--------|
| Backend | Python 3.11 stdlib HTTP server (`nexus_ai.server`) | API, paper trading engine, journal | Configured |
| Deployment proxy | `deploy_proxy.py` | Binds 0.0.0.0:$PORT → 127.0.0.1:8000 | Verified locally |
| Frontend | Static PWA (`static/index.html`, `dashboard.js`) | Dashboard UI | Committed |
| Platform | Railway | Backend hosting | Config ready; CLI not installable; browser-based deployment possible via railway.com/new; credentials needed |
| Database | SQLite file on Railway persistent volume | Paper ledger | Config ready |
| Auth | Staging token files (reader/operator) | API access control | Configured |
| CI/CD | GitHub Actions (`.github/workflows/phase4b-verification.yml`) | Automated checks | Configured |

**Browser-based deployment route confirmed:**
1. Navigate to `https://railway.com/new` in a browser
2. Select "Deploy from GitHub repo"
3. Choose `jamesrudh-arch/DY-TRADES` repository
4. Railway auto-detects Python app, reads Procfile/Dockerfile
5. Configure environment variables via dashboard
6. Generate public domain for HTTPS access
7. Add persistent volume for SQLite database

**Blocker:** No Railway API credentials; no browser-based interactive deployment from this agent.

---

## Owner Decisions Required (O1–O6)

| ID | Decision | Status | Required From | Evidence Needed |
|----|----------|--------|---------------|-----------------|
| O1 | Provider host selection (Binance/Kraken) | PENDING | Owner | Both providers reachable; genuine data acquired; owner must confirm contractual access (see verification-runs/provider-terms-analysis.md) |
| O2 | Data-rights accept/decline | PENDING | X4 (provider) + Owner | Actual provider rights terms; accept or decline (see verification-runs/provider-terms-analysis.md with Binance clarification from GitHub issue #521) |
| O3 | Authenticated time source selection | PENDING | Owner + X5 | TimeNL NTS reachable; protocol exchange needed from deployment environment with NTS-KE+NTP access |
| O4 | Trust-policy format/paths | CONFIGURED | Owner | verification-runs/trust-policy.json updated to commit f241030 |
| O5 | Reviewer appointment mechanism | CONFIGURED | Owner | verification-runs/reviewer-appointment.json updated to commit f241030 |
| O6 | Phase B proceed/decline | AUTHORIZED | Owner | Authorized |

---

## Product Roadmap Milestones (R0–R12)

| Milestone | Scope | Status |
|-----------|-------|--------|
| R0–R7 | Core platform, engine, research, risk, memory | Partially implemented |
| R8 | Broker/exchange sandbox integrations | Blocked by O1/O2 (provider rights) |
| R9 | iPhone control centre | Not started — visual evidence blocked |
| R10 | Full-system integration | Not started |
| R11 | Security, resilience, operations | Partially complete (Bandit done, Semgrep done, X2 pending) |
| R12 | Final release and handover | Not started |

**Shortest path to Phase 4B closure:**
1. Owner contacts OSTIF (derek@ostif.org) for X1/X2 security reviewer appointment — outreach draft ready at verification-runs/ostif-outreach-draft.md
2. Owner obtains data-rights authorization from Binance/Kraken (X4) — terms analysis at verification-runs/provider-terms-analysis.md; genuine data already acquired; Binance clarification from GitHub issue #521
3. Owner completes NTS protocol exchange with TimeNL or other source (X5) — requires deployment environment with NTS-KE+NTP access + root for chronyd
4. Owner deploys via Railway browser dashboard (railway.com/new) — credentials needed
5. Phase C evidence generation: signed envelopes from X2, X4, X5, X6–X9
6. Phase D acceptance execution: all 9 gates PASS
7. Phase E: X2 signs off, owner authorizes merge, PR #1 merged
