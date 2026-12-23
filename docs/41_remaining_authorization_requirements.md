# Phase 4B Remaining Authorization Requirements

**Branch:** `arena/74bfeb06-dy-trades`
**Commit:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-06 (UTC)
**Purpose:** Precisely identify every remaining external blocker, which decisions require owner
authorization, which require an independent third party, and which can be prepared internally.

---

## 1. External Participants Requiring Independent Engagement (X1–X9)

None of these participants have been engaged. All are required for Phase 4B closure.

| # | Participant | Role | Requires owner authorization? | Requires independent third party? | Can be prepared internally? | Current status |
|---|-------------|------|------------------------------|----------------------------------|---------------------------|----------------|
| X1 | Reviewer appointer (external organization) | Appoints X2; issues attributable appointment bound to the evaluated commit | Yes — owner may nominate but not self-appoint | Yes — separate legal entity from operator/owner | No | NOT ENGAGED |
| X2 | Independent security reviewer | Assesses source, runtime, scanner findings; signs `security_review` attestation | Yes — owner may contract but not appoint | Yes — separate employer, no prior authorship, COI disclosure, Ed25519 key | No | NOT ENGAGED |
| X3 | Provider host operator | Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts | Yes — owner selects from authorized candidates | Yes — independent of DY-TRADES, contractually authorized | No | NOT AUTHORIZED (sandbox egress restricted; Binance/Kraken TLS EOF) |
| X4 | Provider data-governance authority | Authorizes research use/retention/redistribution of provider data | Yes — owner accepts/declines terms | Yes — part of or designated by provider governance | No | NOT ENGAGED |
| X5 | Authenticated time service(s) | Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) | Yes — owner selects from authorized candidates | Yes — independently operated, not the local host | No | NOT ENGAGED |
| X6 | Independent storage controller | Administers versioned, encrypted, retention-locked destination | Yes — owner configures policy pointers | Yes — separately administered from owner/operator | No | NOT ENGAGED |
| X7 | Recovery key custodian | Holds recovery/decryption keys (threshold/dual-control) | No direct owner role | Yes — separate from operator, storage controller, reviewer | No | NOT ENGAGED |
| X8 | Isolated recovery environment operator | Runs restore drills on separate host/network | No direct owner role | Yes — separate host/network, no shared trust with production | No | NOT ENGAGED |
| X9 | Independent restoration witness | Witnesses transfer, restore, integrity checks; signs restoration record | No direct owner role | Yes — reviewer X2 or designated third party | No | NOT ENGAGED |

**Summary: All 9 external participants require independent third-party engagement. None can be prepared internally.**

---

## 2. Owner Decisions Requiring Authorization (O1–O6)

| # | Decision | What the owner must decide | Can be delegated? | Current status |
|---|----------|---------------------------|-------------------|----------------|
| O1 | Provider host selection | Select among contractually authorized providers | No — owner decision | PENDING |
| O2 | Data-rights accept/decline | Accept or decline provider terms | No — owner decision | PENDING |
| O3 | Time source selection | Select authenticated time sources | No — owner decision | PENDING |
| O4 | Trust-policy format/paths | Choose file paths and policy schema | No — owner decision | PENDING |
| O5 | Appointment mechanism | Choose recording mechanism for reviewer appointment | No — owner decision | PENDING |
| O6 | Proceed/decline | Stop or proceed with external acceptance | No — owner decision | PENDING |

**Summary: All 6 owner decisions are pending. None have been made.**

---

## 3. Internally Preparable Items (No External Authorization Required)

The following items are fully prepared internally and do not require external engagement:

| Item | Status | Location |
|------|--------|----------|
| Regression test suite (347 tests pass, 0 skipped with Chromium; 1 skipped without) | Complete | `tests/` |
| Bandit scanner output (9 LOW findings, unsuppressed) | Reproducible | `scripts/phase4b_acceptance.py --output ...` |
| Semgrep scanner output (2 findings, unsuppressed) | Reproducible | `scripts/phase4b_acceptance.py --output ...` |
| Walk-forward OOS evaluation | Complete | `nexus_ai/backtest.py:run_walk_forward()` |
| PBO, Deflated Sharpe, CSCV, Holm/BH controls | Complete | `nexus_ai/stat_validation.py` |
| Risk gate, kill switch, live-disabled-by-default | Complete | `nexus_ai/risk.py` |
| Paper-only enforcement | Complete | `nexus_ai/execution.py` |
| Durable paper journal, hash-chain, restart recovery | Complete | `nexus_ai/paper_journal.py` |
| Acceptance script (fail-closed, 9-gate) | Complete | `scripts/phase4b_acceptance.py` |
| External evidence evaluator | Complete | `scripts/external_evidence.py` |
| External acceptance execution package | Complete | `docs/35` |
| External participant engagement plan | Complete | `docs/36` |
| Independent security review engagement plan | Complete | `docs/37` |
| Owner decision sheet | Prepared (empty) | `docs/40` |
| Engineering freeze record | Complete | `docs/38` |
| External acceptance readiness package | Complete | `docs/39` |

---

## 4. Items Requiring External Spending

The following items may involve costs that require owner authorization before incurring:

| Item | Potential cost | Who authorizes |
|------|---------------|----------------|
| Independent security reviewer engagement | Reviewer fees | Owner (O6 proceed decision) |
| Provider data access/rights | Data fees, API costs | Owner (O1, O2 decisions) |
| Authenticated time service | NTS/TSA service fees | Owner (O3 decision) |
| Independent storage controller | Storage service fees | Owner (O4 decision) |
| Isolated recovery environment | Host/infrastructure costs | Owner (O6 decision) |
| Legal/contractual review | Legal fees | Owner |

**No spending has been incurred or authorized to date.**

---

## 5. Items That Can Be Satisfied Without External Spending

The following acceptance criteria can be satisfied internally without external spending:

| Criterion | How | Status |
|-----------|-----|--------|
| `regression_browser_restart` (local portion) | Full unittest suite passes (347 tests, 0 failures) | PASS locally |
| `security_scan` (scanner output portion) | Bandit 9 LOW + Semgrep 2, reproducible from clean checkout | Reproducible |
| Statistical validation (PBO, Deflated Sharpe, CSCV, Holm/BH) | Implemented and tested in `stat_validation.py` | Complete |
| Walk-forward OOS evaluation | Implemented in `backtest.py` | Complete |
| Risk/kill switch local tests | All risk tests pass | Complete |
| Paper-only enforcement | Verified in `execution.py` and `risk.py` | Confirmed |

**However:** None of these constitute external acceptance. The acceptance script requires 0 skipped tests for `regression_browser_restart`. With Chromium available, 347 tests pass with 0 skipped; without Chromium, 1 test (the real browser test) skips. These are test-environment dependencies, not external spending requirements.

---

## 6. Authorization Blocking Matrix

| Gate | Blocked by | Can proceed without? |
|------|-----------|---------------------|
| `independent_security_review` | X1 + X2 engaged | No |
| `provider_observations` | X3 + X4 authorized + O1 + O2 | No |
| `trusted_time` | X5 engaged + O3 | No |
| `off_host_recovery` | X6 + X7 + X8 + X9 engaged | No |
| `evidence_integrity` | X6 + independent store | No |
| `risk_kill_switch` | X2 independent assessment | No |
| `cross_system` | All external gates complete | No |
| `regression_browser_restart` | Local (0 skipped with Chromium; 1 skipped without) | Partially — local portion passes |
| `security_scan` | Independent adjudication of LOW findings | Partially — scanner output reproducible |

**Bottom line: No external acceptance gate can pass without external participants. No gate can be faked or self-certified.**

---

## 7. X1–X9 Engagement and Verification Pathway

This section describes how each external participant can be engaged, what is required,
estimated dependencies, and whether the engagement can be initiated from this repository.

### X1 — Reviewer Appointer (External Organization)

**Role:** Appoints X2; issues attributable appointment bound to the evaluated commit.

**How to engage:** The owner nominates a candidate organization (e.g., a security
consortium such as OSTIF/OpenSSF, a contracted infosec firm, or a governing body).
The organization must independently agree to act as appointer. The owner cannot
self-appoint or treat self-review as independent.

**Prerequisites:** Owner authorization to nominate and contract; candidate organization
willingness to serve as appointer.

**Costs:** Potential engagement or administrative fees (owner-authorized).

**Can be initiated internally?** No — requires an external organization's agreement.

### X2 — Independent Security Reviewer

**Role:** Assesses application security and all 11 scanner findings; signs `security_review`
attestation bound to the evaluated commit.

**How to engage:** X1 appoints X2. X2 must establish independence (separate employer,
no financial interest, no prior authorship, signed COI disclosure, Ed25519 key with
custody separate from repository and recovery keys).

**Prerequisites:** X1 appointment; X2 independence verification; Ed25519 key generation
and out-of-band distribution.

**Costs:** Reviewer fees (owner-authorized).

**Can be initiated internally?** No — requires X1 appointment and X2 acceptance.

### X3 — Provider Host Operator

**Role:** Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts.

**How to engage:** Owner selects among contractually authorized providers (O1).
Provider must supply endpoint identity, TLS chain, rate limits, symbol mapping,
region restrictions, terms of use, and signed/cryptographically attributable
observations with receipts.

**Prerequisites:** O1 decision; contractual access; network reachability (currently
blocked in sandbox — Binance/Kraken TLS EOF, egress restricted).

**Costs:** Provider data access fees (owner-authorized).

**Can be initiated internally?** No — sandbox egress does not permit provider contact;
requires an authorized host outside the sandbox.

### X4 — Provider Data-Governance Authority

**Role:** Authorizes research use/retention/redistribution of provider data.

**How to engage:** Through the provider's designated data-governance authority.
Rights evidence must include `provider`, `instrument`, `grantee`, `scope`,
`authorized_by`, `valid_from`, `valid_until`.

**Prerequisites:** X3 engagement; provider's data-rights offer; O2 decision.

**Costs:** Potential licensing or access fees (owner-authorized).

**Can be initiated internally?** No — requires provider governance participation.

### X5 — Authenticated Time Service(s)

**Role:** Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) with offset bounds
and freshness.

**How to engage:** Owner selects among available authenticated time services (O3).
Multiple sources recommended for disagreement detection.

**Prerequisites:** O3 decision; network access to time service (NTS-KE/TCP 4460 +
NTP/UDP 123, or RFC 3161 TSA HTTPS); currently outside sandbox allowlist.

**Costs:** Potential time service fees (owner-authorized).

**Can be initiated internally?** No — requires external time service operation and
network access.

### X6 — Independent Storage Controller

**Role:** Administers versioned, encrypted, retention-locked destination for recovery
snapshots.

**How to engage:** Separately administered destination (e.g., versioned object storage
with compliance Object Lock). Encryption required; retention and access boundaries
recorded and verified.

**Prerequisites:** O4 decision (policy pointers); independent administration separate
from owner/operator.

**Costs:** Storage service fees (owner-authorized).

**Can be initiated internally?** No — requires separately administered storage.

### X7 — Recovery Key Custodian

**Role:** Holds recovery/decryption keys (threshold or dual-control preferred).

**How to engage:** Independent custodian separate from operator, storage controller,
and reviewer. Repository contains no recovery keys and no plaintext secrets.

**Prerequisites:** Key generation and out-of-band distribution; threshold/dual-control
setup.

**Costs:** Potential custodial services fees (owner-authorized).

**Can be initiated internally?** No — requires independent custodian.

### X8 — Isolated Recovery Environment Operator

**Role:** Runs restore drills on separate host/network with no shared credentials/trust
with production.

**How to engage:** Separate host or network dedicated to restore drills. Runs the same
checked-out commit. Restores to a new path. Verifies `PRAGMA integrity_check = ok`,
SHA-256 comparison, prediction lineage.

**Prerequisites:** Separate infrastructure; no shared trust with primary environment.

**Costs:** Host/infrastructure costs (owner-authorized).

**Can be initiated internally?** No — requires isolated host/network.

### X9 — Independent Restoration Witness

**Role:** Witnesses transfer, isolated restore, integrity/continuity checks, interrupted-
transfer handling; signs restoration record bound to the evaluated commit.

**How to engage:** Independent witness (reviewer X2 or designated third party).
Separate from operator.

**Prerequisites:** X2 or third-party availability; attendance at recovery drill.

**Costs:** Potential witness fees (owner-authorized).

**Can be initiated internally?** No — requires independent witness.

---

## 8. Internally Solvable Items (No External Authorization Required)

The following items are fully prepared internally:

| Item | Status | Location |
|------|--------|----------|
| Regression test suite (347 tests pass, 0 skipped) | Complete | `tests/` |
| Walk-forward OOS evaluation | Complete | `nexus_ai/backtest.py:run_walk_forward()` |
| PBO, Deflated Sharpe, CSCV, Holm/BH controls | Complete | `nexus_ai/stat_validation.py` |
| Risk gate, kill switch, live-disabled-by-default | Complete | `nexus_ai/risk.py` |
| Paper-only enforcement | Complete | `nexus_ai/execution.py` |
| Durable paper journal, hash-chain, restart recovery | Complete | `nexus_ai/paper_journal.py` |
| Acceptance script (fail-closed, 9-gate) | Complete | `scripts/phase4b_acceptance.py` |
| External evidence evaluator | Complete | `scripts/external_evidence.py` |
| Engineering freeze record | Complete | `docs/38` |
| External acceptance readiness package | Complete | `docs/39` |
| Owner decision sheet | Prepared | `docs/40` |
| Remaining authorization requirements | Complete | `docs/41` |
| Phase 4B closure procedure | Complete | `docs/42` |
| Phase 5 entry prerequisites | Complete | `docs/43` |

### Items requiring local setup (no external spending, but external files needed)

| Item | Requirement | Status |
|------|-------------|--------|
| Semgrep rules directory | `DY_SEMGREP_RULES` pointing to pinned rules (SHA-256: `54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3`) | Not in repo — must be obtained externally |
| Browser dependencies | `jsdom@26.1.0`, `playwright-core@1.57.0`, Chromium binary | Installed locally, not in repo |
| Clean checkout for acceptance | `git status --porcelain --untracked-files=normal` must be empty | Blocked by untracked docs/35-37 |

**Bottom line: No external acceptance gate can pass without external participants. No gate can be faked or self-certified.**
