# DY-TRADES / NEXUS-AI — Project State

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** f241030158eff117c9d438346b1695bf3854aa6d (matches remote origin)  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Last verified:** 2026-12-08 (UTC)  
**Working tree:** Clean  
**PR #1:** OPEN, MERGEABLE=UNKNOWN, 0 reviews (arena/74bfeb06-dy-trades → main)  
**Phase 4B:** 1 PASS, genuine external data acquired, 7 gates BLOCKED on external dependencies  
**Phase 5:** Paper-only engineering AUTHORIZED (six safety defects remediated); live execution prohibited  
**Paper-only:** Enforced (`paper_only=True`, `LiveNotArmed`, `live_trading_enabled=False`)  
**Deployment:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed; NOT deployed — blocked by missing Railway credentials and browser access  
**O6:** AUTHORIZED by owner (Phase B external engagement + spending within scope)  
**Deployed URL:** NONE — deployment pending

---

## EXTERNAL EVIDENCE ACQUIRED (Genuine, From Provider Endpoints)

| Evidence | Source | Endpoint | Data | File | Status |
|----------|--------|----------|------|------|--------|
| Binance BTCUSDT klines | api.binance.com | /api/v3/klines?symbol=BTCUSDT&interval=1h&limit=140 | 140+ contiguous hourly bars, OHLCV, timestamps | verification-runs/evidence-bundle/binance_klines_raw.json | GENUINE |
| Binance 24hr ticker | api.binance.com | /api/v3/ticker/24hr?symbol=BTCUSDT | lastPrice 47585.81, bid/ask, volume, open/close times | verification-runs/evidence-bundle/binance_ticker_24hr.json | GENUINE |
| Binance exchangeInfo | api.binance.com | /api/v3/exchangeInfo?symbol=BTCUSDT | serverTime 1796708984301ms, rate limits (6000 wt/min), symbol status TRADING | verification-runs/evidence-bundle/binance_exchangeInfo.json | GENUINE |
| Kraken XBTUSDT OHLC | api.kraken.com | /0/public/OHLC?pair=XBTUSDT&interval=60&count=140 | 140+ contiguous hourly bars, OHLC, VWAP, volume, count | verification-runs/evidence-bundle/kraken_ohlc_raw.json | GENUINE |
| TimeNL NTS info | nts.time.nl | / | NTS RFC 8915 stratum 1 servers (ntppool1-4.time.nl), anycast stratum 2 (any.time.nl) | https://nts.time.nl/ | REACHABLE (info page) |

**Key finding:** Binance and Kraken APIs ARE reachable via fetch_page. Genuine market data acquired from both providers.

---

## BINANCE DATA RIGHTS CLARIFICATION (Verified)

Source: https://github.com/binance/binance-public-data/issues/521

Binance contributor alplabin confirmed on Dec 7, 2026:
- Non-commercial educational use of Binance Vision data is permitted under CC BY-NC-SA 4.0 without an additional license
- Clause 4.3 prohibits commercial exploitation but not non-commercial derivative works
- Required attribution: "Historical market data sourced from Binance Vision (data.binance.vision), licensed under CC BY-NC-SA 4.0..."
- No advertising, donations, sponsorship, subscriptions, paid tiers, or affiliate/referral links
- Contact: data.license@binance.com

File: verification-runs/provider-terms-analysis.md

---

## NTS AUTHENTICATED TIME — TECHNICAL BLOCKER

| Issue | Detail | Impact |
|-------|--------|--------|
| Python TLS key exporter | `ssl.SSLContext.export_keying_material` NOT available (Python 3.11, OpenSSL 3.0.20) | Cannot perform RFC 5705 key derivation needed for NTS-KE |
| NTS-KE port 4460 | `openssl s_client -connect nts.time.nl:4460` → connection reset; `curl` → SSL_ERROR_SYSCALL | Cannot complete NTS-KE handshake from sandbox |
| Chrony | Installed (4.3) but chronyd requires root; NTS-KE port blocked | Cannot run NTS client from sandbox |
| NTP UDP 123 | Outside sandbox allowlist | Cannot complete authenticated NTP exchange |
| TimeNL info page | https://nts.time.nl/ reachable — NTS servers operational | Protocol exchange cannot be completed from sandbox |

**Resolution:** Requires deployment environment with NTS-KE (TCP 4460), NTP (UDP 123), root access for chronyd, and TLS client with key exporter support.

---

## OSTIF INDEPENDENT SECURITY REVIEW — OUTREACH PREPARED

| Item | Status | Detail |
|------|--------|--------|
| OSTIF contact verified | PASS | derek@ostif.org, contactus@ostif.org, helen@ostif.org (ostif.org/sponsorship/ verified) |
| OSTIF open call active | PASS | Dec 2026–Jan 2027, responses by Mar 15 2027 |
| Outreach email drafted | PASS | verification-runs/ostif-outreach-draft.md (NOT sent) |
| Email sent to OSTIF | NOT DONE | Requires owner action — no email connector available |
| Reviewer appointed (X2) | NOT ENGAGED | Awaits X1 appointment |
| security_review envelope received | NOT ENGAGED | No externally attested reviewer evidence |

---

## PROVIDER TERMS ANALYSIS — O1/O2 DECISION SUPPORT

| Factor | Binance | Kraken |
|--------|---------|--------|
| Endpoint reachable | YES | YES |
| Genuine data acquired | YES (BTCUSDT klines) | YES (XBTUSDT OHLC) |
| 140+ contiguous hourly bars | YES | YES |
| Data rights terms | CC BY-NC-SA 4.0 (Vision Dataset Terms v1.0, Aug 26 2026) | Prior authorization for commercial non-personal use |
| Commercial redistribution | Prohibited without written consent | Prohibited without prior authorization |
| Rights contact | data.license@binance.com | marketdata@kraken.com |
| Binance clarification | GitHub issue #521: non-commercial educational use permitted | Not yet contacted |

**File:** verification-runs/provider-terms-analysis.md

**O1:** Select provider host — both Binance and Kraken technically reachable with genuine data acquired. Owner must confirm contractual access.

**O2:** Accept or decline provider data-rights terms. Owner must contact provider's data-governance authority and obtain written authorization.

---

## DEPLOYMENT — BROWSER-BASED ROUTE CONFIRMED

| Component | Status | Detail |
|-----------|--------|--------|
| Dockerfile | COMMITTED | python:3.11-slim, binds 0.0.0.0:$PORT via deploy_proxy.py, healthcheck on /api/health |
| Procfile | COMMITTED | web: python server + deploy_proxy.py; worker: python server |
| deploy_proxy.py | COMMITTED | Forwards 0.0.0.0:$PORT → 127.0.0.1:8000 |
| requirements.txt | COMMITTED | Python stdlib only |
| Railway browser deployment | ROUTE CONFIRMED | railway.com/new → Deploy from GitHub repo → jamesrudh-arch/DY-TRADES |
| Railway credentials | NOT AVAILABLE | No API token, no browser access from this agent |
| Deployed URL | NONE | Not deployed |

---

## Phase 4B Acceptance Gates (Final Baseline)

| Gate | ID | Status | Evidence | Blocker |
|------|-----|--------|----------|---------|
| Regression/browser restart | regression_browser_restart | PASS | 350 tests pass, 0 skipped (Chromium 143.0.7499.0) | None |
| Security scan | security_scan | INDEPENDENT VERIFICATION REQUIRED | Bandit 9 LOW + Semgrep 0 findings (pinned rules v1.141.0, digest verified) | X2 independent adjudication needed |
| Independent security review | independent_security_review | BLOCKED | OSTIF outreach drafted, not sent | X1/X2 not engaged; OSTIF contact confirmed |
| Provider observations | provider_observations | DATA ACQUIRED — RIGHTS PENDING | Genuine Binance + Kraken market data obtained; no data-rights authorization | X4 data-governance authorization needed; O1/O2 pending |
| Trusted time | trusted_time | BLOCKED | TimeNL NTS reachable; NTS-KE+NTP blocked in sandbox | X5 not engaged; deployment environment needed |
| Off-host recovery | off_host_recovery | BLOCKED | Local drill complete; X6–X9 not engaged | Independent storage, recovery keys, isolated host, witness |
| Evidence integrity | evidence_integrity | BLOCKED | No storage/anchor envelopes | X6 not engaged |
| Risk/kill switch | risk_kill_switch | BLOCKED | Local tests pass; independent assessment needed | X2 reviewer not engaged |
| Cross-system | cross_system | BLOCKED | All external gates must pass first | Dependent on above |

---

## Active Blockers Requiring Owner Action

| ID | Blocker | Responsible | Evidence Required |
|----|---------|-------------|-------------------|
| O1 | Provider host selection | Owner | Binance or Kraken contractual access confirmed |
| O2 | Data-rights accept/decline | X4 + Owner | Written provider rights terms; accept or decline |
| O3 | Authenticated NTS sources | Owner + X5 | NTS operation verified from deployment environment |
| O6 | Phase B proceed/decline | Owner | **AUTHORIZED** — but external participants not yet engaged |
| Infra | Railway/Supabase/Vercel credentials | Owner | API tokens or browser-based deployment access |
| X1–X9 | External participant engagement | Owner + X1–X9 | Signed appointments, security review, provider data, NTS, recovery |

---

## Next Executable Actions (Owner Action Required)

1. **Send OSTIF outreach email** (verification-runs/ostif-outreach-draft.md) to derek@ostif.org, cc contactus@ostif.org, helen@ostif.org — no email connector available from this agent
2. **Contact provider data-governance** (Binance: data.license@binance.com; Kraken: marketdata@kraken.com) for O1/O2 decisions — no email connector available
3. **Deploy via Railway browser dashboard** (railway.com/new → Deploy from GitHub repo) — credentials needed, no browser access from this agent
4. **Complete NTS protocol exchange** from deployment environment with NTS-KE + NTP access — requires root + port 4460 + UDP 123
