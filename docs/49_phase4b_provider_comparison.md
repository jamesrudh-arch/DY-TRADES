# Phase 4B Provider Comparison: Binance vs Kraken

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)
**Status:** Reference information for owner decision O1. No provider is selected by this document.

---

## Purpose

Compare Binance and Kraken as candidate provider hosts for the `provider_observations` acceptance gate. This document provides technical and contractual comparison data only. No provider is endorsed, selected, or contacted by this document.

---

## Binance

| Attribute | Value |
|-----------|-------|
| Host | `api.binance.com` |
| Endpoint | `/api/v3/klines` |
| Instrument | BTCUSDT |
| Authentication | Public market data — no API key required for klines |
| Rate limit | 6000 weight/minute (spot); klines weight = 2 per request |
| Max bars per call | 1000 |
| Data format | JSON array: [open_time, open, high, low, close, volume, close_time, quote_asset_volume, num_trades, taker_buy_base_vol, taker_buy_quote_vol, ignore] |
| Timestamp | Open time in milliseconds |
| Accessed from sandbox | FAILED — TLS EOF before HTTP (sandbox egress restricted) |
| Contractual access required | Yes — owner must establish |

### Provider data source
- Public market data also available at `data-api.binance.vision` (no auth required for market data)

### Requirements for acceptance gate
- >=140 contiguous closed hourly BTCUSDT bars
- Real elapsed horizon (default 20h)
- Receipts, TLS verification, restart/resume capability
- Signed or cryptographically attributable observations

---

## Kraken

| Attribute | Value |
|-----------|-------|
| Host | `api.kraken.com` |
| Endpoint | `/0/public/OHLC` |
| Instrument | XBTUSDT |
| Authentication | Public OHLC — no API authentication required |
| Rate limit | Not publicly specified for this endpoint |
| Max bars per call | Not publicly specified |
| Data format | JSON object with pair key and array of [time, open, high, low, close, vwap, volume, count] |
| Timestamp | Unix timestamp in seconds |
| Accessed from sandbox | FAILED — TLS EOF before HTTP (sandbox egress restricted) |
| Contractual access required | Yes — owner must establish |

### Requirements for acceptance gate
- >=140 contiguous closed hourly XBTUSDT bars
- Real elapsed horizon (default 20h)
- Receipts, TLS verification, restart/resume capability
- Signed or cryptographically attributable observations

---

## Comparison Summary

| Criterion | Binance | Kraken |
|-----------|---------|--------|
| Instrument | BTCUSDT | XBTUSDT |
| Public market data | Yes (no key for klines) | Yes (no key for OHLC) |
| Auth required | No (public endpoint) | No (public endpoint) |
| Rate limits | 6000 weight/min spot | Not publicly specified |
| Max bars/call | 1000 | Not publicly specified |
| Timestamp unit | Milliseconds | Seconds |
| Sandbox reachable | No (TLS EOF) | No (TLS EOF) |
| Contractual access needed | Yes | Yes |

---

## Critical Notes for Owner

1. **Neither provider is reachable from the sandbox.** Previous attempts to both Binance and Kraken failed with TLS EOF before HTTP. The deployment environment must allow outbound HTTPS to the chosen provider.

2. **Contractual access is required.** The owner must establish contractual access to the chosen provider before X3 can supply genuine observations.

3. **Data rights must be authorized separately.** Even with provider access, X4 (provider data-governance authority) must authorize research use, retention, and redistribution (decision O2).

4. **Instrument choice affects downstream systems.** BTCUSDT (Binance) vs XBTUSDT (Kraken) — the instrument registry must list the chosen source as research-eligible. Kraken is currently not listed as research-eligible in the instrument registry; the eligibility gate fails closed for Kraken until its mapping is independently verified and deliberately reconciled.

5. **No recommendation is made.** The owner must select based on contractual access, data rights, and operational considerations.
