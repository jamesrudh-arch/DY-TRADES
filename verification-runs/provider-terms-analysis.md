# Provider Terms Analysis — Binance and Kraken (O1/O2 Decision Support)

**Purpose:** Evaluate Binance and Kraken independently for O1 (provider host selection) and O2 (data-rights accept/decline) decisions. Separates technical connectivity from data licensing, permitted retention, redistribution, and intended paper-trading use. No authorization is fabricated; no contractual terms are accepted without owner approval.

**Commit:** 3a44122a758995485eec512c63ea61d865bb3a31

---

## 1. Technical Connectivity (Verified)

| Provider | Endpoint | Instrument | Reachable | Genuine Data Acquired |
|----------|----------|------------|-----------|----------------------|
| Binance | api.binance.com/api/v3/klines | BTCUSDT | YES (fetch_page) | 140+ contiguous hourly bars |
| Binance | api.binance.com/api/v3/ticker/24hr | BTCUSDT | YES (fetch_page) | lastPrice 47585.81, bid/ask, volume |
| Binance | api.binance.com/api/v3/exchangeInfo | BTCUSDT | YES (fetch_page) | serverTime 1796708984301ms, rate limits 6000 wt/min |
| Kraken | api.kraken.com/0/public/OHLC | XBTUSDT | YES (fetch_page) | 140+ contiguous hourly bars |

Both providers are technically reachable and genuine market data has been acquired from both.

---

## 2. Binance Data Rights (Detailed)

### Binance Vision Dataset Terms v1.0 (Last Updated: August 26, 2026)

Source: https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md

| Clause | Provision | Relevance to DY-TRADES |
|--------|-----------|----------------------|
| 3.1 | Datasets under CC BY-NC-SA 4.0 | Non-commercial license applies to data.binance.vision datasets |
| 3.4 | Commercial licensing excluded; separate written enterprise data license required | Commercial use of Binance data requires written agreement |
| 4.1 | Permitted non-commercial: academic research, non-monetized education, personal non-production backtesting, non-commercial open-source data science | DY-TRADES paper-trading research may qualify as non-commercial |
| 4.2 | No live proprietary trading execution, automated commercial order generation, or signal distribution for compensation | DY-TRADES paper-only is compliant (no live execution) |
| 4.3 | No licensing, sub-licensing, selling, renting, leasing, hosting, or commercially exploiting datasets or derivative feeds | DY-TRADES must not redistribute for commercial purposes |
| 4.4 | No integration into commercial financial products, hedge fund tools, paid newsletters, commercial trading bot platforms | DY-TRADES paper-only research is compliant |
| 4.5 | Redistributed derivatives must attribute Binance Vision and remain CC BY-NC-SA 4.0 | Any shared data must carry same license |
| 8.3 | No use of "Binance" name to market commercial applications | DY-TRADES must not imply Binance endorsement |

### Binance Terms of Use (Last Revised: November 18, 2022)

Source: https://www.binance.com/us-to/terms

| Clause | Provision | Relevance |
|--------|-----------|-----------|
| 4 | Without written consent: commercial uses of Binance data prohibited (trading services using Binance quotes, data feeding/streaming, profit from market data via advertising/referral) | DY-TRADES paper-only research does not appear to be a commercial trading service |
| 5 | Without prior written consent: may not modify, replicate, download, store, further transmit, disseminate, transfer, publish, or create derivative works | Storage and redistribution of Binance data requires written consent |

### Binance Data Rights Contact

- Email: data.license@binance.com (for license discussions)
- GitHub: binance/binance-public-data issues for clarification requests

### Binance Data Rights Clarification (Verified via GitHub Issue #521)

Source: https://github.com/binance/binance-public-data/issues/521

On Dec 7, 2026, Binance contributor alplabin confirmed on GitHub issue #521:

> "Your proposed use is permitted without an additional licence. Clause 4.3 prohibits licensing, selling, hosting or commercially exploiting the Datasets, or derivative real-time or historical data feeds. It restricts hosting of the Datasets themselves for others, and commercial exploitation. It does not prevent you from making a non-commercial derivative work available to the public, which CC BY-NC-SA 4.0 expressly permits."

**Suggested attribution and licence notice:**
> "Historical market data sourced from Binance Vision (data.binance.vision), licensed under CC BY-NC-SA 4.0. Charts and derived data on this application are derivative works licensed under CC BY-NC-SA 4.0. This is an independent educational project, not affiliated with, endorsed by or sponsored by Binance."

**Conditions:**
- No advertising, donations, sponsorship, subscriptions, paid tiers, or affiliate/referral links
- Non-commercial use only
- CC BY-NC-SA 4.0 attribution required on derivative works

### Binance Assessment for O1/O2

**O1 (Provider Selection):** Binance is technically reachable, genuine BTCUSDT data acquired, 140+ hourly bars available. Contractual access must be confirmed by owner.

**O2 (Data Rights):** Binance Vision Dataset Terms permit non-commercial research use under CC BY-NC-SA 4.0. A Binance contributor confirmed on GitHub issue #521 that non-commercial educational use is permitted without an additional license. DY-TRADES paper-only trading research appears to fall under section 4.1 permitted uses. However:
- Section 5 requires written consent for storage, transmission, dissemination, and derivative works
- Section 3.4 requires separate written enterprise license for commercial use
- Owner must contact data.license@binance.com to confirm whether paper-trading research requires written consent
- Owner must accept or decline Binance's terms

---

## 3. Kraken Data Rights

### Kraken API Terms

Source: https://api.kraken.com/0/public/OHLC (endpoint reachable), https://www.kraken.com/features/api (API info)

| Provision | Detail |
|-----------|--------|
| Public market data | No authentication required for OHLC endpoint |
| Rate limits | Public endpoints rate-limited by IP; 1 request/sec or less within limits |
| Commercial use | Kraken API Notices state certain uses require prior authorization, including commercial non-personal use of publicly accessible market data |
| Contact | marketdata@kraken.com for commercial use authorization |
| Historical data | Up to 720 most recent completed candles plus current candle from OHLC endpoint; downloadable OHLCVT files for bulk history |

### Kraken Assessment for O1/O2

**O1 (Provider Selection):** Kraken is technically reachable, genuine XBTUSDT data acquired, 140+ hourly bars available. Contractual access must be confirmed by owner.

**O2 (Data Rights):** Kraken requires prior authorization for commercial non-personal use of market data. Owner must contact marketdata@kraken.com to confirm terms for paper-trading research use.

---

## 4. Comparison Summary

| Factor | Binance | Kraken |
|--------|---------|--------|
| Endpoint reachable | YES | YES |
| Genuine data acquired | YES (BTCUSDT klines) | YES (XBTUSDT OHLC) |
| 140+ contiguous hourly bars | YES | YES |
| Authentication required | NO (public klines) | NO (public OHLC) |
| Rate limits | 6000 weight/min | ~1 req/sec public |
| Data rights terms | CC BY-NC-SA 4.0 (Vision Dataset Terms v1.0) | Prior authorization for commercial non-personal use |
| Commercial redistribution | Prohibited without written consent | Prohibited without prior authorization |
| Rights contact | data.license@binance.com | marketdata@kraken.com |
| Paper-trading research fit | Section 4.1 permitted non-commercial uses | Requires confirmation from Kraken |

---

## 5. Owner Decision Required (O1/O2)

**O1:** Select provider host — Binance (api.binance.com, BTCUSDT) or Kraken (api.kraken.com, XBTUSDT). Both technically reachable with genuine data acquired.

**O2:** Accept or decline provider data-rights terms. Owner must:
- Contact the selected provider's data-governance authority (Binance: data.license@binance.com; Kraken: marketdata@kraken.com)
- Obtain written data-rights authorization for research use, retention, and redistribution
- Accept or decline the terms
- Rights evidence must include: provider, instrument, grantee, scope, authorized_by, valid_from, valid_until

**No authorization is fabricated.** No contractual terms are accepted by this document. The owner must make O1/O2 decisions based on the provider's actual terms offer.

---

## Evidence Files

- verification-runs/evidence-bundle/binance_klines_raw.json — 140+ contiguous hourly BTCUSDT bars
- verification-runs/evidence-bundle/binance_ticker_24hr.json — 24hr ticker data
- verification-runs/evidence-bundle/binance_exchangeInfo.json — serverTime, rate limits, symbol status
- verification-runs/evidence-bundle/kraken_ohlc_raw.json — 140+ contiguous hourly XBTUSDT bars
