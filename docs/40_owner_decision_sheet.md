# Phase 4B Owner Decision Sheet (O1–O6)

**Branch:** `arena/74bfeb06-dy-trades`
**Commit:** `785e74994df165b537203ad66a4fc6c667fcf16d`
**Decision date:** 2026-12-06 (UTC)
**Purpose:** Record each owner decision required for Phase 4B external acceptance. This document does
NOT make any decision on the owner's behalf. The owner must review each item and record a decision.

---

## Decision O1 — Provider Host Selection

**Question:** Which provider host will supply genuine market observations?

**Authorized candidates:**
- `api.binance.com` — BTCUSDT `/api/v3/klines`
- `api.kraken.com` — XBTUSDT `/0/public/OHLC`

**Owner may:** Select from providers the owner has authorized access to.
**Owner may NOT:** Assert provider identity, TLS, or data rights without the provider's governance.

**Required inputs before decision:**
- Provider's endpoint identity, TLS peer certificate/hostname/chain
- Rate limits, symbol mapping, region restrictions, terms of use
- Confirmation that the provider supplies signed or cryptographically attributable observations with receipts

**Owner decision:** _______________________ (pending)

---

## Decision O2 — Provider Data-Rights Acceptance/Decline

**Question:** Does the owner accept or decline the provider's data-rights terms?

**Terms to evaluate:**
- Research use of provider data by DY-TRADES
- Retention of provider data
- Redistribution of provider data

**Owner may:** Accept or decline terms offered by provider governance.
**Owner may NOT:** Grant data rights to itself or authorize its own use of provider data.

**Required inputs before decision:**
- Provider's data-rights offer (scope, authorized_by, valid_from, valid_until)
- Provider data-governance authority (X4) confirmation

**Owner decision:** _______________________ (pending)

---

## Decision O3 — Authenticated Time Source Selection

**Question:** Which authenticated time source(s) will be trusted?

**Example candidates (availability and trust unverified — must be independently confirmed):**
- NTS (RFC 8915): `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`
- RFC 3161 TSA timestamps (e.g. freetsa — not contacted or trusted by this project)

**Owner may:** Select from available authenticated time services.
**Owner may NOT:** Treat local wall clock, sandbox clock, or HTTPS `Date` header as trusted time.

**Required inputs before decision:**
- Time service source identity, stratum/synchronization records, offset bounds, freshness
- Multiple sources for disagreement detection (recommended)
- Trust anchor (ed25519-key or tsa-certificate) pinned in policy

**Owner decision:** _______________________ (pending)

---

## Decision O4 — Trust-Policy Format and Evidence-Path Configuration

**Question:** What file paths and policy schema will the local trust system use?

**Owner may:** Choose file paths and policy schema version.
**Owner may NOT:** Pin keys, appoint the reviewer, or assert independence.

**Required inputs before decision:**
- Trust policy file location (`dy.external-evidence-policy@1`)
- Evidence bundle directory path
- Schema version selection

**Owner decision:** _______________________ (pending)

---

## Decision O5 — Reviewer Appointment Mechanism

**Question:** How will the reviewer appointment be recorded?

**Owner may:** Choose the recording mechanism (policy format, evidence schema).
**Owner may NOT:** Be the appointer or the reviewer.

**Required inputs before decision:**
- External reviewer appointer organization (X1) identity
- Appointment record storage location and format

**Owner decision:** _______________________ (pending)

---

## Decision O6 — Proceed or Decline

**Question:** Should the project proceed to external acceptance execution?

**Owner may:** Stop the operation if any external requirement cannot be satisfied.
**Owner may NOT:** Weaken any acceptance gate or use `continue-on-error` to conceal failure.

**Required inputs before decision:**
- Confirmation that X1–X9 can be engaged within the owner's authorization
- Confirmation that O1–O4 decisions can be made
- Confirmation that O5 mechanism is established

**Owner decision:** _______________________ (pending)

---

## Decision Record (to be completed by owner)

| Decision | Owner decision | Date | Authorized by |
|----------|---------------|------|---------------|
| O1 — Provider host | ____________ | ______ | ____________ |
| O2 — Data rights accept/decline | ____________ | ______ | ____________ |
| O3 — Time source(s) | ____________ | ______ | ____________ |
| O4 — Trust policy format/paths | ____________ | ______ | ____________ |
| O5 — Appointment mechanism | ____________ | ______ | ____________ |
| O6 — Proceed/decline | ____________ | ______ | ____________ |

**No decision is pre-filled. The owner must complete each entry explicitly.**

---

## Constraints on Owner Decisions

1. The owner may nominate and contract, but may NOT self-appoint any independent party.
2. The owner may NOT treat local automation as external acceptance.
3. No decision may weaken, remove, bypass, or reinterpret any Phase 4B acceptance requirement.
4. No external participant may be appointed without their independent authorization.
5. The PR author is not appointed as any independent party (X2, X6, X7, X8, X9).
6. The repository owner is not appointed as any independent party (X2, X6, X7, X8, X9).
