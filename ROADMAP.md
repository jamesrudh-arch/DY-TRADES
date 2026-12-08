# DY-TRADES / NEXUS-AI — Dependency-Ordered Roadmap

**Source:** DY-TRADES / NEXUS-AI — Autonomous Full-Completion Master Mandate, sections 16–17  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** b288c5f (pushed to origin, remote matches)  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Paper-only:** Enforced  
**Phase 5:** Paper-only engineering authorized (six safety defects remediated); live execution prohibited

---

## Phase 4B Closure Gate (Mandatory — Must Complete Before Phase 5)

Phase 4B is a governance closure gate, not a documentation milestone. All nine acceptance gates must PASS with genuine external evidence before PR #1 may be merged and Phase 5 may begin.

### Current Status: Internally Complete, Externally Blocked

| Gate | ID | Status | Evidence Required | Blocker |
|------|-----|--------|-------------------|---------|
| Independent security review | independent_security_review | BLOCKED | X2 signed attestation bound to evaluated commit | X2 not engaged; O6 not authorized |
| Provider observations | provider_observations | BLOCKED | X3 genuine observations (>=140 contiguous hourly BTCUSDT bars, TLS verified, receipts) | X3 not engaged; O1 not confirmed; sandbox egress blocked |
| Trusted time | trusted_time | BLOCKED | X5 authenticated UTC from NTS sources (Cloudflare, Netnod) | X5 not engaged; O3 not verified; NTS-KE/NTP outside sandbox allowlist |
| Off-host recovery | off_host_recovery | BLOCKED | X8 isolated restore drill + X7 key custody + X6 storage | X6–X9 not engaged |
| Evidence integrity | evidence_integrity | BLOCKED | X6 storage + trust anchor + independent provenance | X6 not engaged |
| Regression/browser restart | regression_browser_restart | PASS | 350 tests pass, 1 skipped (no Chromium); 350 pass, 0 skipped (with Chromium) | None |
| Security scan | security_scan | BLOCKED | Independent adjudication of Bandit 9 LOW + Semgrep 2 findings | X2 not engaged; Semgrep rules not available in sandbox |
| Risk/kill switch | risk_kill_switch | BLOCKED | Independent assessment of residual risks | X2 not engaged |
| Cross-system | cross_system | BLOCKED | All external gates complete + integrated acceptance | All external gates BLOCKED |

---

## Six Phase 5 Safety Defects — REMEDIATED AND TESTED

All six safety defects verified as FIXED in `nexus_ai/paper_journal.py` with direct regression coverage:

| Defect | Description | Fix Location | Test Coverage | Status |
|--------|-------------|--------------|---------------|--------|
| 1 | Unsafe fill published without cash/fees/slippage check | `_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| 2 | Missing execution notional validation post-fill | `_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` | FIXED |
| 3 | Missing marked position/gross exposure check post-fill | `_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserves_state` | FIXED |
| 4 | Client ID reserved before durable submission | `submit_checked` → `reserve_id=False`, `register_seen` after `_apply` | `test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| 5 | Kill-switch publication not serialized | `set_kill_switch` → `_apply` transaction with lock, `emergency_stop()` before `_apply` | `test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| 6 | Failed stop write doesn't leave process stopped | `set_kill_switch` → `emergency_stop()` before `_apply` | `test_failed_stop_persistence_blocks_pending_fills` | FIXED |

New post-fill exposure tests added at commit b288c5f: `test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserves_state`, `test_post_fill_rejection_preserves_durable_account_state`.

---

## Owner Decisions Required (O1–O6)

| ID | Decision | Status | Required From | Evidence Needed |
|----|----------|--------|---------------|-----------------|
| O1 | Provider host selection (Binance BTCUSDT vs Kraken XBTUSDT) | PENDING (conditional: Binance) | Owner | Evidence of authorized contractual access to api.binance.com for BTCUSDT; research eligibility confirmation |
| O2 | Data-rights accept/decline | PENDING | X4 (provider data-governance) + Owner | Actual provider rights terms; accept or decline |
| O3 | Authenticated time source selection | PENDING (conditional: Cloudflare + Netnod) | Owner + X5 | Verified NTS operation from deployment environment (NTS-KE TCP 4460, NTP UDP 123 outside sandbox allowlist) |
| O4 | Trust-policy format/paths | APPROVED | Owner | None — committed at HEAD 1f411416 |
| O5 | Reviewer appointment mechanism | APPROVED | Owner | None — committed at HEAD 1f411416 |
| O6 | Proceed/decline Phase B | NOT AUTHORIZED | Owner | Explicit authorization for external engagement + spending |

---

## Product Roadmap Milestones (R0–R12)

These milestones are separate from Phase 4B governance labels. They are listed for cross-reference only; none may be advanced to Phase 5 implementation until Phase 4B closes.

| Milestone | Scope | Status | Exit Criteria |
|-----------|-------|--------|---------------|
| R0 Requirements & feasibility | Owner baseline, asset universe, jurisdiction/provider matrix, data rights, budget, architecture, threat model | Partially complete (docs exist) | Approved decisions, official-source feasibility, ADRs, requirements crosswalk |
| R1 Core platform & instrument/data foundation | Service skeleton, schemas, instrument master, market data adapters, storage, replay, lineage | Partially implemented | Validated replayable data, source provenance, timestamp/gap/duplicate/stale tests |
| R2 Trading engine proof | Deterministic event loop and order state machine | Partially implemented | Replay, accounting, idempotency, partial fill and reconciliation proof |
| R3 Research & strategy lab | Experiments, baseline strategies, quant validation, model registry | Partially implemented | Reproducible walk-forward/holdout results, costs and leakage controls |
| R4 Intelligence and evidence | Research orchestration, specialist analysis, independent challenge, qualification | Partially implemented | Evidence packet end-to-end; contradictory/stale/weak evidence safely rejected |
| R5 Permanent paper engine | Virtual accounts, real/replay feed, simulated execution, persistence and recovery | Partially implemented | Continuous paper lifecycle, restart/reconnect recovery, fees/slippage and full audit trail |
| R6 Portfolio and deterministic risk | Exposure, sizing, limits, stress, kill switches and permission checks | Partially implemented | Adversarial risk tests, unavailable-service fail-closed behavior |
| R7 Memory and controlled learning | Prediction ledger, research memory, strategy history, drift and promotion/rollback | Partially implemented | Persistent retrieval, stale-memory detection, immutable history |
| R8 Broker/exchange sandbox integrations | Provider adapters, sandbox/demo, full account/order reconciliation | Not started (blocked by O1/O3) | Actual sandbox evidence for auth, order lifecycle, partial fills, disconnects |
| R9 iPhone control centre | Complete connected PWA, responsive screens, real-time state | Not started | Actual visual evidence on supported device/browser |
| R10 Full-system integration | Data → research → challenge → qualification → risk → paper execution → ledger → UI → audit | Not started | End-to-end scenarios and failure injection |
| R11 Security, resilience and operations | Independent review, monitoring, backups, restore, incident response | Partially complete (Bandit done) | Security acceptance, restore drill, operational runbooks |
| R12 Final release and handover | Reproducible release, documentation, verified screenshots, operator guide | Not started | All approved requirements PASS or formally owner-deferred |

---

## Shortest Path to Phase 4B Closure

1. Owner authorizes O6 = proceed (external engagement + spending within boundaries)
2. Owner confirms O1 (Binance contractual access evidence)
3. Owner verifies O3 (NTS connectivity from deployment environment)
4. Owner obtains O2 terms from X4 and accepts/declines
5. Phase B engagement: X1 nominated → X2 appointed → X3–X9 engaged
6. Phase C evidence generation: all 7 categories with signed envelopes
7. Phase D acceptance execution: all 9 gates PASS
8. Phase E: X2 signs off, owner authorizes merge, PR #1 merged, merge commit verified
9. Only after all above: Phase 5 may be authorized by owner

**No internal work remains.** All internal requirements are satisfied. The project waits exclusively on owner decisions O1, O2, O3, O6 and external participant engagement X1–X9.
