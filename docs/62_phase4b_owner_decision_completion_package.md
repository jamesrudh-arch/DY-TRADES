# Phase 4B Owner Decision Completion Package

**Repository:** `jamesrudh-arch/DY-TRADES`  
**Branch:** `arena/74bfeb06-dy-trades`  
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`  
**Engineering freeze:** `785e74994df165b537203ad66a4fc6c667fcf16d` (preserved, unchanged)  
**Date:** 2026-12-07 (UTC)  
**Status:** All six owner decisions (O1–O6) are PENDING. None have been made.

---

## Purpose

This document presents the six outstanding owner decisions required to enter Phase 4B external acceptance. Each decision includes its current status, a PROPOSED recommendation where justified (clearly marked as awaiting owner approval — not a decision), the exact information required from the owner, and the consequences of each choice.

**No decision is made on the owner's behalf.** All recommendations are explicitly labeled PROPOSED. The owner must explicitly approve or reject each.

---

## Verified Preconditions (Confirmed Against Repository)

| Item | Status | Evidence |
|------|--------|----------|
| Engineering freeze | Preserved | Last implementation commit `785e749` unchanged; all 50 commits after are docs-only |
| Test suite | 347 passed, 0 skipped, 0 failures | `unittest discover -s tests` — executed |
| Real Chromium | PASS, sandbox enabled, web security enabled | `tests/test_dashboard_browser.py` — executed |
| Paper-only enforcement | Intact | `nexus_ai/execution.py`: `paper_only=True`, `LiveNotArmed`; `nexus_ai/risk.py`: `live_trading_enabled=False` |
| Phase 5 implementation | None | Zero matches across `nexus_ai/`, `scripts/`, `tests/` |
| PR #1 | Open, MERGEABLE, 0 reviews | `gh pr view 1` — executed |
| Acceptance script | `scripts/phase4b_acceptance.py` — 9-gate fail-closed | Source inspected, imports OK |
| External evidence evaluator | `scripts/external_evidence.py` — fail-closed | Source inspected, imports OK |
| O4/O5 templates | Created | `verification-runs/trust-policy.json.template`, `verification-runs/reviewer-appointment.json.template` |
| Evidence bundle directory | Created | `verification-runs/evidence-bundle/` with 7 category templates |

---

## Decision 1: O1 — Provider Host Selection

**Current status:** PENDING  
**Blocks execution:** Yes — X3 cannot be engaged without this; `provider_observations` gate cannot pass.

| Element | Detail |
|---------|--------|
| **Exact question** | Which provider host will supply genuine market observations for the `provider_observations` acceptance gate? |
| **Available choices** | 1. `api.binance.com` — BTCUSDT `/api/v3/klines` (public market data, weight 2/request, max 1000 bars/call)<br>2. `api.kraken.com` — XBTUSDT `/0/public/OHLC` (public OHLC, no API auth required) |
| **Technical consequences** | Determines instrument symbol (BTCUSDT vs XBTUSDT), rate limits, symbol mapping, TLS, terms of use. Neither provider is reachable from the sandbox (previous attempts: TLS EOF before HTTP). The deployment environment must allow outbound HTTPS to the chosen provider. |
| **PROPOSED recommendation** | Select the provider for which the owner already has or can most readily obtain contractual access and data rights. Do not select based on technical reachability alone — contractual authorization and data rights are prerequisites. |
| **PROPOSED status** | **PROPOSED — awaiting owner approval. Not a decision.** |
| **Information required from owner** | Which providers the owner has contractual access to. |
| **External contractual confirmation required?** | Yes — owner must have contractual access to the chosen provider before X3 can supply genuine observations. |
| **Repository files affected** | None (decision recorded in this document only; no code changes). |

---

## Decision 2: O2 — Provider Data-Rights Acceptance/Decline

**Current status:** PENDING  
**Blocks execution:** Yes — without accepted rights, `provider_observations` cannot pass (rights evidence is a required category).

| Element | Detail |
|---------|--------|
| **Exact question** | Does the owner accept or decline the provider's data-rights terms for research use, retention, and redistribution? |
| **Available choices** | 1. Accept the provider's data-rights terms<br>2. Decline the provider's data-rights terms |
| **Technical consequences** | Rights evidence must include: `provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`. Rights must be currently valid: `valid_from <= now < valid_until`. The owner accepts or declines terms offered by provider governance — the owner does NOT grant rights to itself. If declined, `provider_observations` cannot pass and the owner must revisit O1 with a different provider. |
| **PROPOSED recommendation** | Accept only if the provider's terms cover research use, retention, and redistribution for the intended scope and duration. Decline if terms are unacceptable or no data-governance authority (X4) is available. |
| **PROPOSED status** | **PROPOSED — awaiting owner approval. Not a decision.** |
| **Information required from owner** | The provider's actual data-rights offer and terms. |
| **External contractual confirmation required?** | Yes — requires provider's data-governance authority (X4) to issue rights evidence. |
| **Repository files affected** | None. |

---

## Decision 3: O3 — Authenticated Time Source Selection

**Current status:** PENDING  
**Blocks execution:** Yes — X5 cannot be engaged without this; `trusted_time` gate cannot pass.

| Element | Detail |
|---------|--------|
| **Exact question** | Which authenticated time source(s) will be trusted for the `trusted_time` acceptance gate? |
| **Available choices** | NTS (RFC 8915): `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`, `ptbtime1.ptb.de`, `nts.time.nl`. RFC 3161 TSA (provider-specific, not pre-trusted by this project). |
| **Technical consequences** | Must be independently operated, authenticated UTC. Local wall clock, sandbox clock, and HTTPS `Date` header are NOT trusted time. Multiple sources recommended for disagreement detection. NTS-KE (TCP 4460) and NTP (UDP 123) are outside the sandbox outbound allowlist — no NTS result has been obtained from this environment. |
| **PROPOSED recommendation** | Select two or more NTS servers to enable disagreement detection. Confirm each source's identity, stratum, synchronization records, offset bounds, and freshness before trusting. |
| **PROPOSED status** | **PROPOSED — awaiting owner approval. Not a decision.** |
| **Information required from owner** | Availability and trust of candidate NTS/TSA services; confirmation that network access to time services is available from the deployment environment. |
| **External contractual confirmation required?** | Yes — requires time service operation and network access. |
| **Repository files affected** | None (time source identities are pinned in the trust policy after O4/O5 are configured). |

---

## Decision 4: O4 — Trust-Policy Format and Evidence-Path Configuration

**Current status:** PENDING  
**Blocks execution:** Yes — without a configured trust policy, no external evidence can be verified.

| Element | Detail |
|---------|--------|
| **Exact question** | What file paths and schema will the local trust system use for verifying external evidence? |
| **Available choices** | Any secure file path. Schema must be `dy.external-evidence-policy@1` (the only schema `scripts/external_evidence.py` accepts). |
| **Technical consequences** | The policy pins signer public keys, authorized categories, independence basis, and appointing authority. It is delivered to the verifier over a separately trusted channel — never inside an evidence envelope. Key rotation requires a new policy delivered over a trusted channel. The owner configures paths but does NOT pin keys, appoint the reviewer, or assert independence. |
| **PROPOSED recommendation** | Trust policy: `verification-runs/trust-policy.json`; Evidence bundle directory: `verification-runs/evidence-bundle/`. These paths match the templates already created and the acceptance script's expected layout. |
| **PROPOSED status** | **PROPOSED — awaiting owner approval. Not a decision.** |
| **Information required from owner** | None — local configuration decision. |
| **External contractual confirmation required?** | No. |
| **Repository files affected** | Templates already exist at `verification-runs/trust-policy.json.template` and `verification-runs/evidence-bundle/`. Owner copies template to active path when ready. |

---

## Decision 5: O5 — Reviewer Appointment Mechanism

**Current status:** PENDING  
**Blocks execution:** Yes — without a recording mechanism, the reviewer cannot be independently appointed, blocking `independent_security_review`.

| Element | Detail |
|---------|--------|
| **Exact question** | How will the independent security reviewer appointment be recorded and verified? |
| **Available choices** | Any tamper-evident recording mechanism (e.g., signed JSON record stored alongside the trust policy). |
| **Technical consequences** | The reviewer appointer (X1) appoints the independent security reviewer (X2), bound to commit `3bbb213...`, with attributable name/org/role/date. The owner may choose the mechanism but may NOT be the appointer or reviewer. The appointment record must be independently attributable — the owner cannot self-appoint the reviewer. |
| **PROPOSED recommendation** | Signed appointment record at `verification-runs/reviewer-appointment.json` (template already created). |
| **PROPOSED status** | **PROPOSED — awaiting owner approval. Not a decision.** |
| **Information required from owner** | None for the mechanism itself. The appointer (X1) identity requires external engagement but is not part of O5. |
| **External contractual confirmation required?** | No for the mechanism; yes for the actual appointer (X1). |
| **Repository files affected** | Template already exists at `verification-runs/reviewer-appointment.json.template`. Owner copies template to active path when ready. |

---

## Decision 6: O6 — Proceed or Decline

**Current status:** PENDING  
**Blocks execution:** Yes — O6 = proceed is the prerequisite for all Phase B external engagement (X1–X9).

| Element | Detail |
|---------|--------|
| **Exact question** | Should the project proceed to Phase B (external participant engagement)? |
| **Available choices** | 1. Proceed to Phase B (external participant engagement)<br>2. Decline to proceed |
| **Technical consequences** | Proceeding requires confirmation that X1–X9 can be engaged within owner authorization, O1–O5 decisions can be made, and O5 mechanism is established. May involve external spending (reviewer fees, provider data costs, time service fees, storage costs, recovery host costs, legal review). Declining stops the operation — Phase 4B remains incomplete. |
| **PROPOSED recommendation** | Proceed only if O1–O5 can be satisfied and X1–X9 can be engaged within owner authorization. Decline if any critical external requirement cannot be met. |
| **PROPOSED status** | **PROPOSED — awaiting owner approval. Not a decision.** |
| **Information required from owner** | Confirmation that X1–X9 can be engaged within owner authorization, including authorization for any external spending. |
| **External contractual confirmation required?** | Yes — may involve external spending and contracts (reviewer fees, provider data, time service, storage, recovery, legal). |
| **Repository files affected** | None. |

---

## Decisions That Can Be Completed Without External Engagement

| Decision | Can be completed internally? | Basis |
|----------|------------------------------|-------|
| O4 — Trust-policy format/paths | **Yes** | Local configuration; schema `dy.external-evidence-policy@1`; templates already created at `verification-runs/trust-policy.json.template` |
| O5 — Appointment mechanism | **Yes** | Local recording mechanism; template already created at `verification-runs/reviewer-appointment.json.template`. The actual appointer (X1) requires external engagement, but the mechanism choice does not. |

**O4 and O5 are the only two decisions that do not require external information.** Templates are already in place; the owner only needs to approve the proposed paths/mechanism and copy the templates to active files.

---

## Decisions Requiring External Information

| Decision | Missing information | Source |
|----------|--------------------|--------|
| O1 — Provider host | Which providers the owner has contractual access to | Owner knowledge |
| O2 — Data rights | The provider's actual data-rights offer and terms | Provider governance (X4) |
| O3 — Time source | Availability and trust of candidate NTS/TSA services | Time service operators (X5) |
| O6 — Proceed/decline | Confirmation that X1–X9 can be engaged within owner authorization | Owner authorization |

---

## O6 Consequences, Costs, Dependencies, and Authorization Implications

### Consequences of O6 = Proceed

| Area | Consequence |
|------|-------------|
| **Phase B engagement** | X1–X9 external participants can be engaged |
| **Spending** | Reviewer fees, provider data costs, time service fees, storage costs, recovery host costs, legal review — all require owner authorization |
| **Network access** | Sandbox egress currently blocked; deployment environment must allow outbound HTTPS to provider and NTS services |
| **Clean checkout** | Acceptance script requires `git status --porcelain --untracked-files=normal` to be empty; untracked docs/35–37 must be moved out or committed with authorization |
| **Semgrep rules** | `DY_SEMGREP_RULES` env var must point to pinned rules (SHA-256: `54b0830f...`); rules not in repo, must be obtained externally |
| **Browser dependencies** | `NODE_PATH` + `DY_TEST_CHROMIUM` must be set; already installed locally |

### Consequences of O6 = Decline

| Area | Consequence |
|------|-------------|
| **Phase 4B status** | Remains incomplete; no external acceptance claimed |
| **PR #1** | Cannot be merged (requires external acceptance) |
| **Phase 5** | Remains prohibited (not authorized until Phase 4B actually closes) |
| **Further work** | No external engagement; repository remains in current state |

### Authorization Implications

| Item | Who authorizes | Notes |
|------|---------------|-------|
| O1–O6 decisions | Repository owner | None can be delegated |
| External spending | Owner | Reviewer fees, provider data, time service, storage, recovery, legal |
| X1 nomination | Owner | Owner may nominate but NOT self-appoint |
| X2 appointment | X1 (external org) | Owner may contract but not appoint |
| PR #1 merge | Owner | Requires explicit merge authorization after all conditions satisfied |

---

## Owner Decision Record (To Be Completed by Owner)

| Decision | Owner decision | PROPOSED recommendation | Date | Authorized by |
|----------|---------------|------------------------|------|---------------|
| O1 — Provider host | ____________ | Select provider with existing contractual access | ______ | ____________ |
| O2 — Data rights accept/decline | ____________ | Accept only if terms cover research/retention/redistribution | ______ | ____________ |
| O3 — Time source(s) | ____________ | Select two or more NTS servers for disagreement detection | ______ | ____________ |
| O4 — Trust policy format/paths | ____________ | `verification-runs/trust-policy.json` + `verification-runs/evidence-bundle/` | ______ | ____________ |
| O5 — Appointment mechanism | ____________ | Signed record at `verification-runs/reviewer-appointment.json` | ______ | ____________ |
| O6 — Proceed/decline | ____________ | Proceed only if O1–O5 satisfiable and X1–X9 engageable | ______ | ____________ |

**No decision is pre-filled. All PROPOSED recommendations await explicit owner approval.**

---

## Constraints on Owner Decisions

1. The owner may nominate and contract, but may NOT self-appoint any independent party.
2. The owner may NOT treat local automation as external acceptance.
3. No decision may weaken, remove, bypass, or reinterpret any Phase 4B acceptance requirement.
4. No external participant may be appointed without their independent authorization.
5. The PR author and repository owner are not appointed as any independent party (X2, X6, X7, X8, X9).
6. Paper-only enforcement remains in effect throughout: `paper_only=True`, `LiveNotArmed`, `live_trading_enabled=False`.

---

## Shortest Legitimate Path to External Acceptance

1. **Owner completes O4 and O5** (immediately decidable; approve PROPOSED recommendations)
2. **Owner gathers information for O1, O2, O3, O6** (provider access, data rights terms, time source availability, X1–X9 engagement confirmation)
3. **Owner completes O1–O6 decisions** in this document
4. **O6 = proceed** authorizes Phase B external engagement
5. **Owner contacts X1 candidate** (e.g., OSTIF at contactus@ostif.org) — requires owner authorization for any spending
6. **X1 appoints X2** (independent security reviewer) — owner contracts but does not appoint
7. **X3 engages provider** (Binance or Kraken) — requires contractual access and sandbox egress resolution
8. **X4–X9 engaged** — data rights, time service, storage, key custody, isolated environment, witness
9. **Phase C evidence generated** — all 7 categories with signed envelopes
10. **Phase D acceptance execution** — run `scripts/phase4b_acceptance.py` with external evidence
11. **Phase E closure authorization** — X2 signs off, owner reviews PR #1, verifies branch protection, obtains merge authorization, merges PR #1

Only after all 11 steps are complete and `phase4b_complete = true` is Phase 4B genuinely closed.

---

## Cross-Check Against docs/60 and docs/61

| Element | docs/59 (interface) | docs/60 (X1–X9 specs) | docs/61 (readiness report) | This document (completion package) | Consistent? |
|---------|-------------------|----------------------|--------------------------|-----------------------------------|-------------|
| O4 immediately decidable | Yes | N/A | Yes | Yes | Yes |
| O5 immediately decidable | Yes | N/A | Yes | Yes | Yes |
| O1–O3 require external info | Yes | Yes | Yes | Yes | Yes |
| O6 blocks all Phase B | Yes | Yes (X1 dependency: O6 = proceed) | Yes | Yes | Yes |
| Paper-only preserved | Yes | N/A | Yes | Yes | Yes |
| No Phase 5 code | N/A | N/A | Yes | Yes | Yes |
| PR #1 open, unmerged | N/A | N/A | Yes | Yes | Yes |
| Templates exist | Yes (referenced) | Yes (referenced) | Yes (referenced) | Verified against filesystem | Yes |

All documents are consistent. The completion package adds no new information — it consolidates, marks recommendations as PROPOSED, and provides the decision record for owner completion.

---

## Restrictions Preserved

| Restriction | Status |
|-------------|--------|
| Paper trading only | `paper_only=True` hard default; `LiveNotArmed` on any live attempt |
| No real-money execution | No live order routing without explicit arm + risk approval |
| No Phase 5 implementation | Explicitly prohibited until Phase 4B actually closes; no Phase 5 code exists |
| No fabricated external evidence | All external participants independent; no self-attestation |
| No self-appointment of independent reviewers | Owner may not self-appoint X2 or any independent party |
| No unauthorized external communication | No OSTIF, OpenSSF, provider, or other external contact made |
| No unauthorized spending | No funds committed |
| No unauthorized PR merge | PR #1 open but unmerged; requires external acceptance first |
| Engineering freeze preserved | Last implementation commit `785e749` unchanged |
| No frozen implementation modified | No `nexus_ai/` or `scripts/` code changed |
| Existing audit history preserved | All documentation and test records intact |
