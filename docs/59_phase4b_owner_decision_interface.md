# Phase 4B O1–O6 Owner Decision Interface

**Repository:** `jamesrudh-arch/DY-TRADES`  
**Branch:** `arena/74bfeb06-dy-trades`  
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`  
**Engineering freeze:** `785e74994df165b537203ad66a4fc6c667fcf16d`  
**Date:** 2026-12-07 (UTC)

---

## Purpose

Single decision interface for the six owner decisions (O1–O6) required to enter Phase 4B external acceptance. Each decision is presented with its exact question, choices, consequences, and what information the owner must supply.

**No decision is made on the owner's behalf by this document.** Recommendations are explicitly labeled as such.

---

## Decisions That Can Be Made Immediately (No External Information Required)

### O4 — Trust-Policy Format and Evidence-Path Configuration

| Element | Detail |
|---------|--------|
| **Exact question** | What file paths and schema will the local trust system use for verifying external evidence? |
| **Available choices** | Any secure file path. Schema must be `dy.external-evidence-policy@1` (the only schema `scripts/external_evidence.py` accepts). |
| **Technical consequences** | The policy pins signer public keys, authorized categories, independence basis, and appointing authority. It is delivered to the verifier over a separately trusted channel — never inside an evidence envelope. Key rotation requires a new policy over a trusted channel. |
| **Recommended option** | Trust policy: `verification-runs/trust-policy.json`; Evidence bundle: `verification-runs/evidence-bundle/`. These paths match the templates already created and the acceptance script's expected layout. |
| **Information required from owner** | None — local configuration decision. |
| **External contractual confirmation required?** | No. |
| **Blocks subsequent execution?** | Yes — without a configured trust policy, no external evidence can be verified. |

### O5 — Reviewer Appointment Mechanism

| Element | Detail |
|---------|--------|
| **Exact question** | How will the independent security reviewer appointment be recorded and verified? |
| **Available choices** | Any tamper-evident recording mechanism (e.g., signed JSON record stored alongside the trust policy). |
| **Technical consequences** | The reviewer appointer (X1) appoints the independent security reviewer (X2), bound to commit `3bbb213...`, with attributable name/org/role/date. The owner may choose the mechanism but may NOT be the appointer or reviewer. |
| **Recommended option** | Signed appointment record at `verification-runs/reviewer-appointment.json` (template already created). |
| **Information required from owner** | None for the mechanism itself. The appointer (X1) identity requires external engagement but is not part of O5. |
| **External contractual confirmation required?** | No for the mechanism; yes for the actual appointer (X1). |
| **Blocks subsequent execution?** | Yes — without a recording mechanism, the reviewer cannot be independently appointed, blocking `independent_security_review`. |

---

## Decisions Requiring External Information (Cannot Be Made Without Owner Input)

### O1 — Provider Host Selection

| Element | Detail |
|---------|--------|
| **Exact question** | Which provider host will supply genuine market observations? |
| **Available choices** | `api.binance.com` (BTCUSDT `/api/v3/klines`) or `api.kraken.com` (XBTUSDT `/0/public/OHLC`) |
| **Technical consequences** | Determines instrument symbol, rate limits, symbol mapping, TLS, terms of use. Neither provider is reachable from the sandbox (TLS EOF on both). The deployment environment must allow outbound HTTPS. |
| **Recommended option** | Select the provider for which the owner already has or can most readily obtain contractual access and data rights. |
| **Information required from owner** | Which providers the owner has contractual access to. |
| **External contractual confirmation required?** | Yes — owner must have contractual access to the chosen provider. |
| **Blocks subsequent execution?** | Yes — without O1, X3 cannot be engaged and `provider_observations` cannot pass. |

### O2 — Provider Data-Rights Acceptance/Decline

| Element | Detail |
|---------|--------|
| **Exact question** | Does the owner accept or decline the provider's data-rights terms? |
| **Available choices** | Accept or decline the provider's research use / retention / redistribution terms. |
| **Technical consequences** | Rights evidence must include: `provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`. Rights must be valid: `valid_from <= now < valid_until`. The owner accepts or declines — does not grant rights to itself. |
| **Recommended option** | Accept only if terms cover research use, retention, and redistribution for the intended scope and duration. |
| **Information required from owner** | The provider's actual data-rights offer and terms. |
| **External contractual confirmation required?** | Yes — requires provider's data-governance authority (X4). |
| **Blocks subsequent execution?** | Yes — without accepted rights, `provider_observations` cannot pass. |

### O3 — Authenticated Time Source Selection

| Element | Detail |
|---------|--------|
| **Exact question** | Which authenticated time source(s) will be trusted? |
| **Available choices** | NTS (RFC 8915): `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`, `ptbtime1.ptb.de`, `nts.time.nl`. RFC 3161 TSA (provider-specific, not pre-trusted). |
| **Technical consequences** | Must be independently operated, authenticated UTC. Local wall clock/sandbox clock/HTTPS Date header are NOT trusted time. Multiple sources recommended for disagreement detection. NTS-KE (TCP 4460) and NTP (UDP 123) are outside the sandbox allowlist. |
| **Recommended option** | Select two or more NTS servers for disagreement detection. Confirm each source's identity, stratum, offset bounds, and freshness before trusting. |
| **Information required from owner** | Availability and trust of candidate NTS/TSA services. |
| **External contractual confirmation required?** | Yes — requires time service operation and network access. |
| **Blocks subsequent execution?** | Yes — without O3, X5 cannot be engaged and `trusted_time` cannot pass. |

### O6 — Proceed or Decline

| Element | Detail |
|---------|--------|
| **Exact question** | Should the project proceed to Phase B (external participant engagement)? |
| **Available choices** | Proceed to Phase B, or decline. |
| **Technical consequences** | Proceeding requires confirmation that X1–X9 can be engaged within owner authorization, O1–O5 decisions can be made, and O5 mechanism is established. May involve external spending (reviewer fees, provider data, time service, storage, recovery, legal). |
| **Recommended option** | Proceed only if O1–O5 can be satisfied and X1–X9 can be engaged. Decline if any critical external requirement cannot be met. |
| **Information required from owner** | Confirmation that X1–X9 can be engaged within owner authorization. |
| **External contractual confirmation required?** | Yes — may involve external spending and contracts. |
| **Blocks subsequent execution?** | Yes — O6 = proceed is the prerequisite for all Phase B external engagement. |

---

## Owner Decision Record

| Decision | Owner decision (fill in) | Date | Authorized by |
|----------|-------------------------|------|---------------|
| O1 — Provider host | | | |
| O2 — Data rights accept/decline | | | |
| O3 — Time source(s) | | | |
| O4 — Trust policy format/paths | | | |
| O5 — Appointment mechanism | | | |
| O6 — Proceed/decline | | | |

---

## Constraints

1. The owner may nominate and contract, but may NOT self-appoint any independent party.
2. The owner may NOT treat local automation as external acceptance.
3. No decision may weaken, remove, bypass, or reinterpret any Phase 4B acceptance requirement.
4. No external participant may be appointed without their independent authorization.
5. The PR author and repository owner are not appointed as any independent party (X2, X6, X7, X8, X9).
