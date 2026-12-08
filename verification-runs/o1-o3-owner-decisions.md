# O1–O3 Owner Decisions — Phase 4B External Acceptance

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** a25296c774144d90a3ef5e47c37d21f3fd6f2017  
**Tested implementation commit:** f241030158eff117c9d438346b1695bf3854aa6d  
**Date:** 2026-12-08 (UTC)  
**Status:** Prepared for owner decision — no decision made by this document

---

## Decision O1 — Provider Host Selection

### Exact decision required

Select which provider host will supply genuine market observations for the `provider_observations` acceptance gate.

### Available options

| Option | Host | Endpoint | Instrument | Auth required |
|--------|------|----------|------------|---------------|
| A | api.binance.com | /api/v3/klines | BTCUSDT | No (public market data) |
| B | api.kraken.com | /0/public/OHLC | XBTUSDT | No (public OHLC) |

### Genuine evidence already acquired (does NOT constitute contractual rights)

| Provider | Data acquired | File |
|----------|--------------|------|
| Binance | 140+ contiguous hourly BTCUSDT OHLCV bars, 24hr ticker (lastPrice 47585.81), exchangeInfo (serverTime 1796708984301ms) | verification-runs/evidence-bundle/binance_klines_raw.json, binance_ticker_24hr.json, binance_exchangeInfo.json |
| Kraken | 140+ contiguous hourly XBTUSDT OHLC bars with VWAP, volume, count | verification-runs/evidence-bundle/kraken_ohlc_raw.json |

### Technical implications

- Choice determines instrument symbol (BTCUSDT vs XBTUSDT), rate limits, symbol mapping, TLS, terms of use
- Neither provider is reachable from the sandbox (previous attempts: TLS EOF before HTTP)
- Deployment environment must allow outbound HTTPS to the chosen provider
- Instrument registry currently does NOT list Kraken as research-eligible; gate fails closed for Kraken until mapping is independently verified and reconciled

### Contractual or legal implications

- Owner must have contractual access to the chosen provider
- Owner does NOT grant rights to itself; provider data-governance (X4) authorizes rights
- Binance: CC BY-NC-SA 4.0 clarification from GitHub issue #521 (non-commercial educational use permitted without additional license, Dec 7 2026). Contact: data.license@binance.com
- Kraken: Prior authorization required for commercial non-personal use. Contact: marketdata@kraken.com
- Public API availability ≠ contractual permission to use, store, redistribute, or process data

### Recommended technically defensible option

**Select Binance (api.binance.com, BTCUSDT)** if the owner has or can obtain contractual access. Rationale:
- Public API verified reachable with genuine 140+ hourly bars acquired
- Clear rate limits (6000 weight/minute, klines weight = 2 per request)
- Max 1000 bars per call
- CC BY-NC-SA 4.0 clarification documented for non-commercial educational use
- Instrument BTCUSDT is widely supported

**Select Kraken (api.kraken.com, XBTUSDT)** only if Binance is unavailable and owner can obtain contractual access. Kraken's instrument registry mapping must be independently verified.

### Exact owner authorization required

Owner must:
1. Record O1 = Binance or Kraken in the decision record
2. Confirm they have or can obtain contractual access to the chosen provider
3. Authorize X4 engagement (provider data-governance contact)

---

## Decision O2 — Provider Data-Rights Acceptance/Decline

### Exact decision required

Accept or decline the provider's data-rights terms for research use, retention, and redistribution of provider data.

### Available options

| Option | Description |
|--------|-------------|
| A | Accept the provider's data-rights terms |
| B | Decline the provider's data-rights terms |

### Contractual or legal implications

- Acceptance authorizes DY-TRADES to use, retain, and redistribute provider data within agreed scope
- Rights evidence must include: `provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`
- Rights must be valid: `valid_from <= now < valid_until` (checked against authenticated time)
- Owner accepts or declines terms OFFERED by provider governance — owner does NOT grant rights to itself
- If declined, `provider_observations` cannot pass; owner must revisit O1

### Minimum scope requirements (all required for acceptance)

| Scope element | Required? | Reason |
|---------------|-----------|--------|
| Research use | Yes | Observations used for research and acceptance verification |
| Retention | Yes | Evidence must be retained for the acceptance record |
| Redistribution | Yes | Evidence may be shared with independent reviewer and auditor |
| Duration | Yes | Must cover the full acceptance period |
| Instrument specificity | Yes | Must cover BTCUSDT (Binance) or XBTUSDT (Kraken) |

### Recommended technically defensible option

**Accept** only if the provider's terms cover research use, retention, and redistribution for the intended scope and duration, AND a data-governance authority (X4) can issue rights evidence valid for the acceptance period.

**Decline** if terms are unacceptable, no data-governance authority is available, or rights expire before acceptance can complete.

### Exact owner authorization required

Owner must:
1. Contact provider data-governance authority (Binance: data.license@binance.com; Kraken: marketdata@kraken.com)
2. Obtain written data-rights terms covering research use, retention, redistribution
3. Record O2 = accept or decline
4. If accepted, authorize X4 to issue rights evidence envelope

---

## Decision O3 — Authenticated Time Source Selection

### Exact decision required

Select which authenticated time source(s) will be trusted for the `trusted_time` acceptance gate.

### Available options

| Source | Type | Host | NTS-KE (TCP 4460) | NTP (UDP 123) |
|--------|------|------|-------------------|---------------|
| Cloudflare | NTS RFC 8915 | time.cloudflare.com | Yes | Yes |
| Meta | NTS RFC 8915 | nts.meta.com | Yes | Yes |
| Netnod | NTS RFC 8915 | nts.netnod.se | Yes | Yes |
| PTB | NTS RFC 8915 | ptbtime1.ptb.de | Yes | Yes |
| SIDN | NTS RFC 8915 | nts.time.nl | Yes | Yes |
| (TBD) | RFC 3161 TSA | provider-specific | N/A | N/A |

### Technical implications

- Trusted time must come from independently operated authenticated sources
- Local wall clock, sandbox clock, HTTPS `Date` header are NOT trusted time
- Multiple sources recommended for disagreement detection
- Trust anchor (Ed25519 key or TSA certificate) must be pinned in trust policy
- Verifier checks `abs(offset_seconds) <= max_offset_seconds`
- NTS-KE (TCP 4460) and NTP (UDP 123) are outside the sandbox allowlist — must be tested from deployment environment

### Contractual or legal implications

- Time sources are free public services (NTS)
- No contractual relationship required for NTS sources
- RFC 3161 TSA may require provider-specific terms

### Recommended technically defensible option

**Select two or more NTS servers** (e.g., time.cloudflare.com and nts.time.nl) for disagreement detection. Confirm each source's identity, stratum, offset bounds, and freshness before trusting.

### Exact owner authorization required

Owner must:
1. Record O3 = selected time source(s)
2. Authorize deployment environment testing of NTS-KE (TCP 4460) and NTP (UDP 123)
3. Authorize trust anchor pinning in trust policy

---

## Consolidated Decision Record

| Decision | Owner decision | Date | Authorized by |
|----------|---------------|------|---------------|
| O1 — Provider host | | | |
| O2 — Data rights accept/decline | | | |
| O3 — Time source(s) | | | |

**O4, O5, O6 are already APPROVED/AUTHORIZED — do not request again.**
