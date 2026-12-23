# Phase 4B Acceptance Execution Checklist

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Engineering base commit:** `785e74994df165b537203ad66a4fc6c667fcf16d`
**Date:** 2026-12-07 (UTC)
**Status:** All external gates are `INDEPENDENT VERIFICATION REQUIRED`. No acceptance claimed.

---

## Purpose

Provide the Phase A–E execution checklist for moving Phase 4B from "engineering complete" to "external acceptance complete" and then to closure. This checklist tracks readiness and blocking conditions. No step represents completed external acceptance.

---

## Phase A — Owner Arrangements (O1–O6 decisions, no external execution yet)

| Step | Decision | Owner action | Status | Blocker if |
|------|----------|-------------|--------|------------|
| A1 | O1 — Provider host selection | Select `api.binance.com` (BTCUSDT) or `api.kraken.com` (XBTUSDT) | PENDING | No provider contractually authorized or accessible |
| A2 | O2 — Data-rights accept/decline | Accept or decline provider's research use/retention/redistribution terms | PENDING | No acceptable terms or no data-governance authority (X4) |
| A3 | O3 — Time source selection | Select authenticated time source(s): NTS RFC 8915 or RFC 3161 TSA | PENDING | No authenticated time source available |
| A4 | O4 — Trust-policy configuration | Choose file paths and schema for `dy.external-evidence-policy@1` | PENDING | No secure location for policy storage |
| A5 | O5 — Appointment mechanism | Choose recording mechanism for reviewer appointment evidence | PENDING | No verifiable recording mechanism |
| A6 | O6 — Proceed/decline | Decide whether to proceed to Phase B | PENDING | Any external requirement cannot be satisfied |

**All 6 owner decisions are pending. Record decisions in `docs/48_phase4b_owner_decision_package.md`.**

---

## Phase B — External Participant Engagement (X1–X9, requires O6 = proceed)

| # | Participant | Role | Status | Prerequisite |
|---|-------------|------|--------|-------------|
| X1 | Reviewer appointer | External org appoints X2; issues attributable appointment | NOT ENGAGED | O6 = proceed; owner nominates candidate |
| X2 | Independent security reviewer | Assesses code, findings; signs `security_review` attestation | NOT ENGAGED | X1 appointment; X2 independence verification |
| X3 | Provider host operator | Genuine BTCUSDT/XBTUSDT observations over TLS with receipts | NOT AUTHORIZED (sandbox egress restricted) | O1 decision; contractual access; network reachability |
| X4 | Provider data-governance | Authorizes research use/retention/redistribution | NOT ENGAGED | X3 engagement; O2 decision |
| X5 | Authenticated time service | Supplies authenticated UTC (NTS/RFC 3161 TSA) | NOT ENGAGED | O3 decision; network access |
| X6 | Independent storage controller | Versioned, encrypted, retention-locked destination | NOT ENGAGED | O4 decision |
| X7 | Recovery key custodian | Holds recovery/decryption keys (threshold/dual-control) | NOT ENGAGED | Key generation and out-of-band distribution |
| X8 | Isolated recovery environment | Separate host/network for restore drills | NOT ENGAGED | Separate infrastructure |
| X9 | Independent restoration witness | Witnesses transfer/restore; signs restoration record | NOT ENGAGED | X2 or third-party availability |

**All 9 external participants are NOT ENGAGED.**

---

## Phase C — Evidence Generation (requires Phase B complete)

| Step | Action | Required party | Output |
|------|--------|---------------|--------|
| C1 | Provider acquisition: >=140 contiguous closed hourly BTCUSDT/XBTUSDT bars, receipts, TLS verification | X3 | Provider evidence data JSON + signed envelope (category `provider`) |
| C2 | Authenticated time evidence; multiple sources for disagreement detection | X5 | Time evidence data JSON + signed envelope (category `time`) |
| C3 | Archive snapshotted, SHA-256 hashed, transferred to independent storage | X6 | Storage evidence data JSON + signed envelope (category `storage`) |
| C4 | Recovery drill on isolated host: restore, integrity_check, SHA-256 compare, interrupted-transfer test | X8 | Recovery evidence data JSON + signed envelope (category `recovery`) |
| C5 | Restoration witness signs record bound to evaluated commit | X9 | Signed restoration record |
| C6 | Security reviewer assesses code, runtime, scanner outputs, all 11 findings | X2 | Reviewer evidence data JSON + signed envelope (category `reviewer`) |

---

## Phase D — External Acceptance Execution (requires Phase C complete)

| Step | Action | Requirement |
|------|--------|-------------|
| D1 | Run acceptance script with external evidence | `scripts/phase4b_acceptance.py --output <dir> --external-policy <file> --external-evidence <dir> --external-time <UTC>` |
| D2 | All evidence-backed gates PASS | `independent_security_review`, `provider_observations`, `trusted_time`, `off_host_recovery`, `evidence_integrity` |
| D3 | Security scan independently adjudicated | Bandit 9 LOW + Semgrep 2 findings, no suppression, no HIGH/CRITICAL unresolved |
| D4 | Regression/browser/restart re-confirmed | 347 tests pass, 0 skipped, real Chromium PASS |
| D5 | Risk/kill switch and cross-system | Require full independent chain complete |
| D6 | `phase4b_complete` must be `true` | Acceptance report with all gates PASS |

**Blocking rules:**
- Do not proceed while any gate is `INDEPENDENT VERIFICATION REQUIRED`, `FAIL`, or `REJECT`
- Do not treat local execution, synthetic fixtures, or self-review as external acceptance
- Do not appoint the PR author or repository owner as any independent party

---

## Phase E — Closure Authorization (requires Phase D complete with phase4b_complete = true)

| Step | Action |
|------|--------|
| E1 | Independent reviewer (X2) signs off on acceptance report and security-review record |
| E2 | Repository owner reviews PR #1 with independent review evidence |
| E3 | Verify branch protection and required checks on main (currently 403 — needs admin/repo access) |
| E4 | Explicit merge authorization obtained |
| E5 | Merge PR #1 only after every mandatory condition is satisfied |
| E6 | Verify merge commit |

**Output:** Merge commit SHA; Phase 4B actually closed; Phase 5 may begin only after.

---

## Stop Conditions

Stop immediately if:
- Any external gate returns `FAIL` or `REJECT`
- Any participant cannot demonstrate independence
- Any evidence envelope fails cryptographic verification
- The checkout is modified during evidence collection
- Any acceptance requirement is weakened or bypassed

---

## Internally Complete Items (no external action needed)

| Item | Status | Location |
|------|--------|----------|
| Regression test suite | 347 passed, 0 skipped, 0 failed | `tests/` |
| Walk-forward OOS evaluation | Complete | `nexus_ai/backtest.py:run_walk_forward()` |
| PBO, Deflated Sharpe, CSCV, Holm/BH controls | Complete | `nexus_ai/stat_validation.py` |
| Risk gate, kill switch, live-disabled-by-default | Complete | `nexus_ai/risk.py` |
| Paper-only enforcement | CONFIRMED | `nexus_ai/execution.py`, `nexus_ai/risk.py` |
| Durable paper journal, hash-chain, restart recovery | Complete | `nexus_ai/paper_journal.py` |
| Acceptance script (fail-closed, 9-gate) | Complete | `scripts/phase4b_acceptance.py` |
| External evidence evaluator | Complete | `scripts/external_evidence.py` |
| Bandit scan | 9 LOW findings, unsuppressed | Reproducible |
| Semgrep scan | 2 findings, unsuppressed | Reproducible (requires `DY_SEMGREP_RULES`) |
| Real Chromium browser test | PASS | `tests/test_dashboard_browser.py` |
