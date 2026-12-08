# DY-TRADES / NEXUS-AI — Project State

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 63fa6967a88b0bad17d793261907147f4af0692a (matches remote origin)  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Last verified:** 2026-12-08 (UTC)  
**Working tree:** Clean  
**PR #1:** OPEN, MERGEABLE, UNSTABLE, 0 reviews (arena/74bfeb06-dy-trades → main)  
**Phase 4B:** 1 of 9 gates PASS, 8 externally blocked  
**Phase 5:** Paper-only engineering AUTHORIZED (six safety defects remediated); live execution prohibited  
**Paper-only:** Enforced (`paper_only=True`, `LiveNotArmed`, `live_trading_enabled=False`)  
**Deployment:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed; NOT deployed — blocked by missing Railway credentials and CLI  
**O6:** AUTHORIZED by owner (Phase B external engagement + spending within scope)  
**Deployed URL:** NONE — deployment blocked (see blockers below)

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

| Gate | ID | Status | Blocker |
|------|-----|--------|---------|
| Regression/browser restart | regression_browser_restart | PASS | None |
| Security scan | security_scan | INDEPENDENT VERIFICATION REQUIRED | Bandit 9 LOW + Semgrep 0 findings verified locally; independent adjudication needed |
| Independent security review | independent_security_review | BLOCKED | X2 not engaged; O6 authorized but reviewer not appointed |
| Provider observations | provider_observations | BLOCKED | O1 not confirmed; X3 not engaged; sandbox egress blocked |
| Trusted time | trusted_time | BLOCKED | O3 not verified; X5 not engaged; sandbox egress blocked |
| Off-host recovery | off_host_recovery | BLOCKED | Local drill complete; X6–X9 not engaged; independent storage not provisioned |
| Risk/kill switch | risk_kill_switch | BLOCKED | X2 independent assessment required |
| Evidence integrity | evidence_integrity | BLOCKED | X6 trust anchor not established |
| Cross-system | cross_system | BLOCKED | All external gates must pass first |

---

## Deployment Blockers (Cannot Be Resolved From Sandbox)

| Blocker | Detail | Required Action |
|---------|--------|-----------------|
| Railway CLI not installable | GitHub releases domain blocked by TLS error; codeload serves source not binary; no Rust compiler available | Owner must install Railway CLI externally or provide deployment credentials |
| No deployment credentials | Railway/Supabase/Vercel accounts established per owner, but no API tokens or credentials available in environment | Owner must provide Railway API token or authorize browser-based deployment |
| Docker not available | `docker` command not found; cannot build/push container image | Owner must deploy via Railway CLI or web dashboard externally |
| Sandbox egress blocked | TLS EOF to api.binance.com, time.cloudflare.com, semgrep.dev, github.com releases | Owner must perform external steps from a non-restricted network |
| No connected apps | No GitHub, Railway, or other connectors available in this conversation | Owner must connect Railway/GitHub app or provide external access |

---

## Active Blockers Requiring Owner Action

| ID | Blocker | Responsible | Evidence Required |
|----|---------|-------------|-------------------|
| O1 | Binance BTCUSDT contractual access | Owner | Evidence of authorized access to api.binance.com for BTCUSDT /api/v3/klines |
| O2 | Data-rights accept/decline | X4 + Owner | Actual provider rights terms; accept or decline |
| O3 | Authenticated NTS sources | Owner + X5 | NTS operation verified from deployment environment |
| O6 | Phase B proceed/decline | Owner | **AUTHORIZED** — but external participants not yet engaged |
| Infra | Railway/Supabase/Vercel credentials | Owner | API tokens or browser-based deployment access |
| X1–X9 | External participant engagement | Owner + X1–X9 | Signed appointments, security review, provider data, NTS, recovery |

---

## Next Executable Action

None internally without owner-provided infrastructure credentials or external participant engagement. All internal work is complete and verified. The project waits on:

1. Owner to provide Railway API token or connect Railway app for browser-based deployment
2. Owner decisions O1, O2, O3 (O6 already authorized)
3. External participant engagement X1–X9
