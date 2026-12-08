# DY-TRADES / NEXUS-AI — Project State

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** a1885de59c682567dea0db75b4d13ce348769e9c (matches remote origin)  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Last verified:** 2026-12-08 (UTC)  
**Working tree:** Clean  
**PR #1:** OPEN, MERGEABLE, UNSTABLE, 0 reviews (arena/74bfeb06-dy-trades → main)  
**Phase 4B:** 1 of 9 gates PASS, 8 externally blocked  
**Phase 5:** Paper-only engineering AUTHORIZED (six safety defects remediated); live execution prohibited  
**Paper-only:** Enforced (`paper_only=True`, `LiveNotArmed`, `live_trading_enabled=False`)  
**Deployment:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed for Railway  
**O6:** AUTHORIZED by owner (Phase B external engagement + spending within scope)

---

## Current Status

### Engineering (Complete)
- **350 tests pass** (0 skipped with Chromium; 1 skipped without), 0 failures
- **3 new post-fill exposure tests** added covering `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT`, post-fill rejection state preservation
- Bandit 9 LOW findings, all dispositioned, unsuppressed
- Semgrep did not complete (sandbox egress blocks rule download)
- npm audit: 0 vulnerabilities
- make check: PASS
- Six Phase 5 safety defects remediated and tested
- Deployment infrastructure committed (Dockerfile, Procfile, deploy_proxy.py, requirements.txt)

### Phase 4B Acceptance Gates

| Gate | ID | Status |
|------|-----|--------|
| Regression/browser restart | regression_browser_restart | PASS |
| Security scan | security_scan | FAIL (Bandit 9 LOW; Semgrep unavailable in sandbox) |
| Independent security review | independent_security_review | BLOCKED (X2 not engaged) |
| Provider observations | provider_observations | BLOCKED (X3 not engaged; O1 not confirmed; sandbox egress blocked) |
| Trusted time | trusted_time | BLOCKED (X5 not engaged; O3 not verified; sandbox egress blocked) |
| Off-host recovery | off_host_recovery | BLOCKED (X6–X9 not engaged; local drill complete) |
| Risk/kill switch | risk_kill_switch | BLOCKED (X2 independent assessment required) |
| Evidence integrity | evidence_integrity | BLOCKED (X6 trust anchor not established) |
| Cross-system | cross_system | BLOCKED (all external gates must pass first) |

### Deployment Verification

| Check | Result |
|-------|--------|
| Server starts and binds | PASS (127.0.0.1:8000 internal, 0.0.0.0:$PORT via proxy) |
| Health endpoint | PASS (`{"ok": true, "live": {"live_available": false, "paper_only": true}}`) |
| Paper-only enforcement | PASS (all /api/live/* endpoints return errors) |
| Kill switch | PASS (on/off with CONFIRM works) |
| Market data endpoints | PASS (reader token access) |
| Cycle/run endpoint | PASS (operator token access) |
| Off-host recovery drill | PASS (SQLite backup integrity ok, isolated restore readable) |
| Binance API access | FAIL (sandbox egress: TLS EOF) |
| NTS time access | FAIL (sandbox egress: TLS EOF) |

---

## Next Executable Action

**Deployment requires infrastructure credentials** (Railway, Supabase, Vercel) that are not available in this environment. The owner stated these accounts are established but no credentials were provided.

**External acceptance requires external participants** (X1–X9) that cannot be engaged without additional owner decisions:
- O1: Binance BTCUSDT contractual access (owner confirmation needed)
- O2: Data-rights accept/decline (X4 terms needed from provider)
- O3: Authenticated NTS sources (owner + X5 verification needed)

**All internal work is complete.** The project waits on:
1. Infrastructure credentials for deployment
2. Owner decisions O1, O2, O3 (O6 already authorized)
3. External participant engagement X1–X9

---

## Active Blockers

| ID | Blocker | Responsible | Evidence Required |
|----|---------|-------------|-------------------|
| O1 | Binance BTCUSDT contractual access | Owner | Evidence of authorized access to api.binance.com for BTCUSDT |
| O2 | Data-rights accept/decline | X4 + Owner | Actual provider rights terms; accept or decline |
| O3 | Authenticated NTS sources | Owner + X5 | NTS operation verified from deployment environment |
| Infra | Railway/Supabase/Vercel credentials | Owner | Account credentials for deployment |
