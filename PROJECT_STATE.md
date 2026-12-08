# DY-TRADES / NEXUS-AI — Project State

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** e3ecc88b336434beec6e7647cb1928cc480fc771 (matches remote origin)  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Last verified:** 2026-12-08 (UTC)  
**Working tree:** Clean  
**PR #1:** OPEN, MERGEABLE=UNKNOWN, 0 reviews (arena/74bfeb06-dy-trades → main)  
**Phase 4B:** 1 PASS, genuine external data acquired, 8 gates need external attestation  
**Phase 5:** Paper-only engineering AUTHORIZED (six safety defects remediated); live execution prohibited  
**Paper-only:** Enforced (`paper_only=True`, `LiveNotArmed`, `live_trading_enabled=False`)  
**Deployment:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed; NOT deployed — blocked by missing Railway credentials and browser access  
**O6:** AUTHORIZED by owner (Phase B external engagement + spending within scope)  
**Deployed URL:** NONE — deployment pending

---

## EXTERNAL EVIDENCE ACQUIRED (Genuine, From Provider Endpoints)

| Evidence | Source | Endpoint | Data | Status |
|----------|--------|----------|------|--------|
| Binance BTCUSDT klines | api.binance.com | /api/v3/klines?symbol=BTCUSDT&interval=1h&limit=140 | 140+ contiguous hourly bars, OHLCV, timestamps | GENUINE — saved to verification-runs/evidence-bundle/binance_klines_raw.json |
| Binance 24hr ticker | api.binance.com | /api/v3/ticker/24hr?symbol=BTCUSDT | lastPrice 47585.81, bid/ask, volume, open/close times | GENUINE — saved to verification-runs/evidence-bundle/binance_ticker_24hr.json |
| Binance exchangeInfo | api.binance.com | /api/v3/exchangeInfo?symbol=BTCUSDT | serverTime 1796708984301ms, rate limits (6000 wt/min), symbol status TRADING | GENUINE — saved to verification-runs/evidence-bundle/binance_exchangeInfo.json |
| Kraken XBTUSDT OHLC | api.kraken.com | /0/public/OHLC?pair=XBTUSDT&interval=60&count=140 | 140+ contiguous hourly bars, OHLC, VWAP, volume, count | GENUINE — saved to verification-runs/evidence-bundle/kraken_ohlc_raw.json |
| TimeNL NTS info | nts.time.nl | / | NTS RFC 8915 stratum 1 servers (ntppool1-4.time.nl), anycast stratum 2 (any.time.nl), NTS-KE TCP 4460 + NTP UDP 123 | REACHABLE — info page loaded, protocol exchange not yet completed |

**Key finding:** Sandbox egress to Binance and Kraken IS functional via fetch_page tool (earlier session memory of TLS EOF was incorrect). TimeNL NTS servers are reachable.

---

## Verified Runtime Behavior

| Check | Result | Evidence |
|-------|--------|----------|
| Server starts and binds | PASS | `NEXUS-AI listening on 127.0.0.1:8000 (paper-only; live execution disabled)` |
| Health endpoint | PASS | `{"ok": true, "service": "nexus-ai", "feed": "SYNTHETIC_REPLAY", "live": {"live_available": false, "paper_only": true}}` |
| Deploy proxy (0.0.0.0 → 127.0.0.1:8000) | PASS | Same health response through proxy |
| Kill switch on/off | PASS | `set_kill_switch(True)` works; reset requires `confirm="CONFIRM"` |
| Live connect | PASS (rejected) | Returns error — paper-only enforced |
| Live authorise | PASS (rejected) | `LiveNotArmed("PHASE4_PAPER_ONLY: live authorisation disabled")` |
| Live order | PASS (rejected) | `LiveNotArmed("PHASE4_PAPER_ONLY: live submission disabled")` |
| Market data (development mode) | PASS | `/api/markets` returns instrument data |
| Cycle/run (development mode) | PASS | `/api/cycle` returns cycle results |
| Portfolio (development mode) | PASS | `/api/portfolio` returns portfolio snapshot |
| Off-host recovery drill | PASS | SQLite backup integrity ok; isolated restore readable |

---

## Phase 4B Acceptance Gates

| Gate | ID | Status | Evidence | Blocker |
|------|-----|--------|----------|---------|
| Regression/browser restart | regression_browser_restart | PASS | 350 tests pass, 0 skipped (Chromium 143.0.7499.0) | None |
| Security scan | security_scan | INDEPENDENT VERIFICATION REQUIRED | Bandit 9 LOW + Semgrep 0 findings verified locally; independent adjudication needed | X2 independent adjudication |
| Independent security review | independent_security_review | BLOCKED | No externally attested reviewer evidence | X1/X2 not engaged; OSTIF contact confirmed (derek@ostif.org) |
| Provider observations | provider_observations | DATA ACQUIRED — RIGHTS PENDING | Genuine Binance + Kraken market data obtained; no data-rights authorization (X4) yet | X4 data-governance authorization needed; O1/O2 pending |
| Trusted time | trusted_time | BLOCKED | TimeNL NTS servers reachable; no NTS-KE + NTP protocol exchange completed | X5 not engaged; protocol exchange needed |
| Off-host recovery | off_host_recovery | BLOCKED | Local drill complete; X6–X9 not engaged | Independent storage, recovery keys, isolated host, witness needed |
| Risk/kill switch | risk_kill_switch | BLOCKED | Local tests pass; independent assessment needed | X2 reviewer not engaged |
| Evidence integrity | evidence_integrity | BLOCKED | No storage/anchor envelopes | X6–X9 not engaged |
| Cross-system | cross_system | BLOCKED | All external gates must pass first | Dependent on above |

---

## Deployment — Browser-Based Route Confirmed

Railway supports browser-based deployment via `railway.com/new`:
1. Navigate to `https://railway.com/new` in a browser
2. Select "Deploy from GitHub repo"
3. Choose `jamesrudh-arch/DY-TRADES` repository
4. Railway auto-detects Python app, reads Procfile/Dockerfile
5. Configure environment variables via dashboard (NEXUS_ENV=staging, etc.)
6. Generate public domain for HTTPS access
7. Add persistent volume for SQLite database

**Blocker:** No Railway API credentials available; no browser-based interactive deployment possible from this agent. Owner must provide credentials or perform browser-based deployment.

---

## Deployment Blockers (Cannot Be Resolved From Sandbox)

| Blocker | Detail | Required Action |
|---------|--------|-----------------|
| Railway CLI not installable | GitHub releases blocked; no Rust compiler; source at /tmp/cli-5.78.0 | Owner must deploy via browser dashboard or provide credentials |
| No deployment credentials | Railway/Supabase/Vercel accounts established per owner, but no API tokens | Owner must provide Railway API token or authorize browser-based deployment |
| Docker not available | Cannot build/push container image locally | Owner must deploy via Railway CLI or web dashboard externally |
| No connected apps | GitHub connector unsupported; Notion disconnected; Slack unsupported | Owner must connect apps or provide external access |
| Sandbox egress (partial) | Binance/Kraken reachable via fetch_page; Cloudflare time HTTP 500; GitHub releases TLS error | Time services and GitHub binary downloads need non-sandbox environment |

---

## Active Blockers Requiring Owner Action

| ID | Blocker | Responsible | Evidence Required |
|----|---------|-------------|-------------------|
| O1 | Binance/Kraken contractual access | Owner | Evidence of authorized access to provider endpoint for market data |
| O2 | Data-rights accept/decline | X4 + Owner | Actual provider rights terms; accept or decline |
| O3 | Authenticated NTS sources | Owner + X5 | NTS operation verified from deployment environment |
| O6 | Phase B proceed/decline | Owner | **AUTHORIZED** — but external participants not yet engaged |
| Infra | Railway/Supabase/Vercel credentials | Owner | API tokens or browser-based deployment access |
| X1–X9 | External participant engagement | Owner + X1–X9 | Signed appointments, security review, provider data, NTS, recovery |

---

## Next Executable Actions

1. **Owner to contact OSTIF** (derek@ostif.org or contactus@ostif.org) for independent security reviewer appointment (X1/X2)
2. **Owner to obtain data-rights authorization** from Binance or Kraken data-governance (X4) — genuine market data already acquired
3. **Owner to complete NTS protocol exchange** with TimeNL or other authenticated time source (X5)
4. **Owner to deploy via Railway browser dashboard** (railway.com/new → Deploy from GitHub repo)
5. **Owner decisions O1, O2, O3 pending** — present with alternatives
