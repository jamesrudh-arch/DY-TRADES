# Kraken Data-Rights Engagement Package (O1/O2 Track 3)

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**Commit under evaluation:** f241030158eff117c9d438346b1695bf3854aa6d  
**Date:** 2026-12-08 (UTC)  
**Status:** Prepared for owner action — NOT sent, NO provider contacted

---

## Purpose

Prepare the Kraken data-rights engagement for owner decision O2 (accept/decline provider data-rights terms) and O1 (provider host selection). This package contains everything needed for the owner to contact Kraken's data-governance authority (X4). No email has been sent, no agreement signed, no contractual terms accepted.

---

## Provider Identification (X3)

| Attribute | Value |
|-----------|-------|
| Provider host | api.kraken.com |
| Endpoint | /0/public/OHLC |
| Instrument | XBTUSDT |
| Authentication required | No (public OHLC endpoint, no API authentication required) |
| Rate limit | Not publicly specified |
| Max bars per call | Not publicly specified |
| Timestamp unit | Seconds (Unix timestamp) |
| Data format | JSON object with pair key and array of [time, open, high, low, close, vwap, volume, count] |

---

## Genuine Data Already Acquired (Evidence)

| Evidence | Source | File | Data |
|----------|--------|------|------|
| XBTUSDT OHLC (140+ hourly bars) | api.kraken.com/0/public/OHLC?pair=XBTUSDT&interval=60&count=140 | verification-runs/evidence-bundle/kraken_ohlc_raw.json | Contiguous hourly OHLC bars with VWAP, volume, count |

**Note:** Genuine market data has been acquired from Kraken's public API. This acquisition does NOT constitute contractual permission to use, store, redistribute, or process the data. Public API availability ≠ contractual rights.

---

## Kraken Data Rights — Terms Analysis

**Source:** verification-runs/provider-terms-analysis.md (from session evidence)

Kraken requires prior authorization for commercial non-personal use of market data. Contact: marketdata@kraken.com.

**Important:** The terms analysis indicates Kraken requires prior authorization for commercial non-personal use. DY-TRADES is a paper-trading/research application. The owner must obtain written confirmation from Kraken's data-governance authority covering research use, retention, and redistribution of XBTUSDT OHLC data obtained via api.kraken.com /0/public/OHLC.

---

## Rights Evidence Schema (Required for O2)

The `rights` evidence category (enforced by scripts/external_evidence.py) requires the following fields:

| Field | Description | Required for O2 |
|-------|-------------|-----------------|
| `provider` | The data provider's identity (e.g., "api.kraken.com") | Yes |
| `instrument` | The instrument (e.g., "XBTUSDT") | Yes |
| `grantee` | The party receiving rights (DY-TRADES / repository owner) | Yes |
| `scope` | The scope of rights (research use, retention, redistribution) | Yes |
| `authorized_by` | The authorizing authority (provider data-governance, NOT the owner) | Yes |
| `valid_from` | Start of validity period (UTC timestamp) | Yes |
| `valid_until` | End of validity period (UTC timestamp) | Yes |

### Validity requirement

- Rights must be valid against the current authenticated time: `valid_from <= now < valid_until`
- Empty values for any field cause rejection

### Minimum scope requirements (all required)

| Scope element | Required? | Reason |
|---------------|-----------|--------|
| Research use | Yes | Observations used for research and acceptance verification |
| Retention | Yes | Evidence must be retained for the acceptance record |
| Redistribution | Yes | Evidence may be shared with independent reviewer and auditor |
| Duration | Yes | Must cover the full acceptance period |
| Instrument specificity | Yes | Must cover XBTUSDT |

---

## Kraken Contact Information

| Role | Contact | Source |
|------|---------|--------|
| Market data licensing / rights inquiries | marketdata@kraken.com | Provider terms analysis |
| General API | https://api.kraken.com | Kraken public API |

---

## Engagement Actions Required (Owner — Track 3)

1. **Contact Kraken data-governance authority** at marketdata@kraken.com to request written data-rights terms covering research use, retention, and redistribution of XBTUSDT OHLC data obtained via api.kraken.com /0/public/OHLC
2. **Obtain rights evidence** with all required fields (provider, instrument, grantee, scope, authorized_by, valid_from, valid_until)
3. **Verify rights validity** against authenticated time: `valid_from <= now < valid_until`
4. **Record O2 decision**: Accept or decline the provider's terms
5. **If accepted**: O1 = Kraken selected as provider host; proceed to X4 engagement
6. **If declined**: Revisit O1 (consider Binance or other provider)

**No email has been sent. No provider has been contacted. No terms have been accepted.** These actions require explicit owner authorization (no email connector is available from this agent).

---

## Decision Record

| Decision | Owner decision | Date | Authorized by |
|----------|---------------|------|---------------|
| O1 — Provider host | PENDING | — | — |
| O2 — Data rights accept/decline | PENDING | — | — |
