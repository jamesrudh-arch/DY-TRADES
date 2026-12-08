# Binance Data-Rights Engagement Package (O1/O2 Track 3)

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**Commit under evaluation:** f241030158eff117c9d438346b1695bf3854aa6d  
**Date:** 2026-12-08 (UTC)  
**Status:** Prepared for owner action — NOT sent, NO provider contacted

---

## Purpose

Prepare the Binance data-rights engagement for owner decision O2 (accept/decline provider data-rights terms) and O1 (provider host selection). This package contains everything needed for the owner to contact Binance's data-governance authority (X4). No email has been sent, no agreement signed, no contractual terms accepted.

---

## Provider Identification (X3)

| Attribute | Value |
|-----------|-------|
| Provider host | api.binance.com |
| Endpoint | /api/v3/klines |
| Instrument | BTCUSDT |
| Alternative market data host | data-api.binance.vision |
| Authentication required | No (public market data endpoint for klines) |
| Rate limit | 6000 weight/minute (spot); klines weight = 2 per request |
| Max bars per call | 1000 |
| Timestamp unit | Milliseconds (open_time, close_time) |
| Data format | JSON array: [open_time, open, high, low, close, volume, close_time, quote_asset_volume, num_trades, taker_buy_base_vol, taker_buy_quote_vol, ignore] |

---

## Genuine Data Already Acquired (Evidence)

| Evidence | Source | File | Data |
|----------|--------|------|------|
| BTCUSDT klines (140+ hourly bars) | api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=140 | verification-runs/evidence-bundle/binance_klines_raw.json | Contiguous hourly OHLCV bars with timestamps |
| 24hr ticker | api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT | verification-runs/evidence-bundle/binance_ticker_24hr.json | lastPrice 47585.81, bid/ask, volume |
| Exchange info | api.binance.com/api/v3/exchangeInfo?symbol=BTCUSDT | verification-runs/evidence-bundle/binance_exchangeInfo.json | serverTime 1796708984301ms, symbol status TRADING |

**Note:** Genuine market data has been acquired from Binance's public API. This acquisition does NOT constitute contractual permission to use, store, redistribute, or process the data. Public API availability ≠ contractual rights.

---

## Binance Data Rights — Verified Clarification

**Source:** https://github.com/binance/binance-public-data/issues/521 (Dec 7, 2026)

Binance contributor alplabin confirmed:
- Non-commercial educational use of Binance Vision data is permitted under CC BY-NC-SA 4.0 without an additional license
- Clause 4.3 prohibits commercial exploitation but not non-commercial derivative works
- Required attribution: "Historical market data sourced from Binance Vision (data.binance.vision), licensed under CC BY-NC-SA 4.0..."
- No advertising, donations, sponsorship, subscriptions, paid tiers, or affiliate/referral links
- Contact: data.license@binance.com

**Important:** This clarification applies to Binance Vision dataset terms (CC BY-NC-SA 4.0). It does NOT necessarily resolve all API usage restrictions for the /api/v3/klines endpoint. The owner must obtain written confirmation from Binance's data-governance authority covering research use, retention, and redistribution of klines data obtained via the production API.

---

## Rights Evidence Schema (Required for O2)

The `rights` evidence category (enforced by scripts/external_evidence.py) requires the following fields:

| Field | Description | Required for O2 |
|-------|-------------|-----------------|
| `provider` | The data provider's identity (e.g., "api.binance.com") | Yes |
| `instrument` | The instrument (e.g., "BTCUSDT") | Yes |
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
| Instrument specificity | Yes | Must cover BTCUSDT |

---

## Binance Contact Information

| Role | Contact | Source |
|------|---------|--------|
| Data licensing / rights inquiries | data.license@binance.com | GitHub issue #521 |
| General market data | data-api.binance.vision | Binance public market data |
| Production API terms | https://github.com/binance/binance-public-data | Binance Vision Dataset Terms v1.0 (Aug 26 2026) |

---

## Engagement Actions Required (Owner — Track 3)

1. **Contact Binance data-governance authority** at data.license@binance.com to request written data-rights terms covering research use, retention, and redistribution of BTCUSDT klines data obtained via api.binance.com /api/v3/klines
2. **Obtain rights evidence** with all required fields (provider, instrument, grantee, scope, authorized_by, valid_from, valid_until)
3. **Verify rights validity** against authenticated time: `valid_from <= now < valid_until`
4. **Record O2 decision**: Accept or decline the provider's terms
5. **If accepted**: O1 = Binance selected as provider host; proceed to X4 engagement
6. **If declined**: Revisit O1 (consider Kraken or other provider)

**No email has been sent. No provider has been contacted. No terms have been accepted.** These actions require explicit owner authorization (no email connector is available from this agent).

---

## Decision Record

| Decision | Owner decision | Date | Authorized by |
|----------|---------------|------|---------------|
| O1 — Provider host | PENDING | — | — |
| O2 — Data rights accept/decline | PENDING | — | — |
