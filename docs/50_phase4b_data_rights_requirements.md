# Phase 4B Data-Rights Decision Requirements (O2)

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)
**Status:** Reference information for owner decision O2. No decision is made by this document.

---

## Purpose

Define the data-rights decision requirements for the `provider_observations` acceptance gate. The owner must accept or decline the provider's data-rights terms. This document specifies what the terms must cover and what evidence is required.

---

## Rights Evidence Schema

The `rights` evidence category (enforced by `scripts/external_evidence.py`) requires the following fields:

| Field | Description |
|-------|-------------|
| `provider` | The data provider's identity |
| `instrument` | The instrument (e.g., BTCUSDT or XBTUSDT) |
| `grantee` | The party receiving rights (DY-TRADES / repository owner) |
| `scope` | The scope of rights (research use, retention, redistribution) |
| `authorized_by` | The authorizing authority (provider data-governance, not the owner) |
| `valid_from` | Start of validity period (UTC timestamp) |
| `valid_until` | End of validity period (UTC timestamp) |

### Validity requirements

- `valid_from` and `valid_until` are required validity fields.
- Rights must be valid against the current authenticated time: `valid_from <= now < valid_until`.
- Empty values for any field cause rejection.

### Who authorizes

The owner accepts or declines terms offered by provider governance — the owner does NOT grant rights to itself. X4 (provider data-governance authority) is the `authorized_by` party.

---

## Minimum Scope Requirements

For Phase 4B acceptance, data-rights terms must cover:

| Scope element | Required? | Reason |
|---------------|-----------|--------|
| Research use | Yes | Observations are used for research and acceptance verification |
| Retention | Yes | Evidence must be retained for the acceptance record |
| Redistribution | Yes | Evidence may be shared with independent reviewer and auditor |
| Duration | Yes | Must cover the full acceptance period (`valid_from` to `valid_until`) |
| Instrument specificity | Yes | Must cover BTCUSDT (Binance) or XBTUSDT (Kraken) |

---

## Decision Points for Owner

### Accept if:

- The provider offers terms covering research use, retention, and redistribution
- The terms are valid for the intended acceptance duration
- A data-governance authority (X4) from the provider can issue rights evidence
- The rights evidence can be cryptographically bound to the evaluated commit

### Decline if:

- Terms do not cover all required scope elements
- No data-governance authority is available
- Terms expire before acceptance can complete
- Terms are unacceptable to the owner

### If declined:

- Phase 4B cannot close with this provider
- Owner must revisit O1 (provider host selection) and select a different provider
- New provider requires new data-rights terms

---

## Evidence Format Example (for reference only — not fabricated)

The `rights.data.json` evidence file would contain fields like:

```json
{
  "provider": "api.binance.com",
  "instrument": "BTCUSDT",
  "grantee": "DY-TRADES repository owner",
  "scope": "research, retention, redistribution",
  "authorized_by": "Binance data-governance authority",
  "valid_from": "2026-12-07T00:00:00Z",
  "valid_until": "2027-12-07T23:59:59Z"
}
```

**This is a format example only. No rights evidence exists in the repository. No provider has been contacted.**
