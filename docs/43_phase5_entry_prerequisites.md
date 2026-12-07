# Phase 5 Entry Prerequisites

**Branch:** `arena/74bfeb06-dy-trades`
**Commit:** `f46133a90b7dcaa5d88093e53321fc6a8e2ad996`
**Date:** 2026-12-06 (UTC)
**Purpose:** Define exactly what must be true before Phase 5 may begin.

## Mandatory Prerequisite

**Phase 4B must be actually closed.** Per `docs/35`, `docs/28`, `docs/29`, and `docs/30`:

> "Phase 5 has not started; must not start until Phase 4B actually closes."
> "Do not advance Phase 5 as a substitute for Phase 4B closure."

Phase 4B is closed only when:
1. All 9 external gates are PASS (independent_security_review, provider_observations, trusted_time,
   off_host_recovery, evidence_integrity, risk_kill_switch, cross_system)
2. regression_browser_restart is PASS
3. security_scan is PASS (or independently adjudicated)
4. phase4b_complete = true in the acceptance report
5. PR #1 is merged to main

**Current state: Phase 4B is NOT closed. Phase 5 is NOT authorized.**

---

## Phase 5 Scope (from blueprint, docs/blueprint_source.html)

Phase 5 is described as: "a permanent paper engine using live feeds, simulated execution, cohort
comparison and recovery; runs continuously through reconnect/restart, records every event,
fees/spread/slippage and supports zero trades."

| Blueprint requirement | Existing implementation (Phase 4B) | Gap to Phase 5 |
|----------------------|-----------------------------------|----------------|
| Virtual accounts consuming live feeds | `paper.py` accounts; replay/derived bars explicitly labelled | No independently verified provider feed; no genuinely observed continuous feed-driven paper pilot |
| Simulated execution, fees, spread, slippage | `paper.py` models bid/ask, impact, fees, partial fills | Model assumptions are not real fills; live-feed integration not verified |
| Cohort comparison | In-memory account cohorts; archive reporting has fixture cohort tests | No independent time-aligned observations; no durable account cohorts; no independent comparison |
| Continuous operation through reconnect/restart | Acquisition worker and archive recovery tests handle subsets | `PaperEngine` accounts/pending orders/idempotency not recovered atomically; no independent off-host recovery; no continuous live-feed run |
| Zero-trade operation | Decision and archive tests cover local NO_TRADE cases | No genuinely connected continuous pilot |

---

## Phase 5 Acceptance: NOT VERIFIED

No Phase 5 acceptance criteria can be evaluated until Phase 4B closes. The following are
identified as gaps but NOT implemented:

1. **Genuine provider feed integration** — Requires X3 provider authorized and observations flowing
2. **Authenticated time for live operation** — Requires X5 time service
3. **Independent off-host recovery for continuous operation** — Requires X6–X9
4. **Durable atomic paper event ledger** — `Store` saves snapshots, not an atomic paper event ledger
5. **Cross-asset mark provenance and freshness** — Marks are caller-supplied, not independently authenticated
6. **Performance/cohort validation at scale** — Not benchmarked

---

## What Phase 5 Must NOT Be

- Not real-money trading
- Not live exchange orders
- Not exchange withdrawals
- Not real-funds testing
- Not a substitute for Phase 4B closure
- Not initiated before Phase 4B is actually closed

---

## Phase 5 Entry Checklist (all must be true)

- [ ] Phase 4B acceptance report shows phase4b_complete = true
- [ ] PR #1 merged to main
- [ ] Independent security reviewer signed off (X2)
- [ ] Provider observations verified (>=140 contiguous closed hourly BTCUSDT bars)
- [ ] Authenticated time source verified (NTS or RFC 3161 TSA)
- [ ] Independent off-host recovery drill completed and witnessed
- [ ] Owner explicitly authorizes Phase 5 initiation

**None of these conditions are currently met.**
