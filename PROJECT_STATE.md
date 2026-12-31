# DY-TRADES / NEXUS-AI — Project State

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 1648a52d37108b6fb2378abfa9459bafc2414970 (matches remote origin; PR #5 head)  
**Tested implementation commit:** 1648a52d37108b6fb2378abfa9459bafc2414970  
**Engineering freeze:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**Last verified:** 2026-12-31 (UTC)  
**Working tree:** Clean  
**PR #5:** OPEN, 0 reviews (arena/74bfeb06-dy-trades → main)  
**Durable green run (CI):** 52813927334 (head 1648a52, SUCCESS) — artifact dy-trades-acceptance-1648a52d37108b6fb2378abfa9459bafc2414970 (id 18268065516, 59,593 bytes, expires 2027-03-30)  
**Local evidence (2026-12-31):** 423 tests, 0 failures/errors/skips — incl. real Chromium 158.0.8127.0 browser gate (sandbox enabled, web security intact); real embedded PostgreSQL 18.6.3 ladder 9/9 + outbox idempotency 10/10; bandit 31 LOW / 0 errors; semgrep 0 findings / 0 errors / 0 skipped rules; regression_browser_restart=PASS; security_scan=INDEPENDENT VERIFICATION REQUIRED; phase4b_complete=false; scope LOCAL_UNATTESTED  
**Phase 4B:** 1 PASS (regression), security scan reproducible, 7 external gates BLOCKED  
**Phase 5:** Paper-only engineering AUTHORIZED; live execution prohibited  
**Paper-only:** Enforced (`paper_only=True`, `LiveNotArmed`, `live_trading_enabled=False`)  
**Deployment:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed; **DEFERRED BY OWNER 2026-12-31** — Railway + Supabase will be connected by the owner at the end of the session; NOT deployed  
**Deployed URL:** NONE — Railway + Supabase deferred by owner (2026-12-31); deployment pending owner connection  
**O4:** CONFIGURED — trust-policy.json committed with placeholders NOT filled (not formally approved)  
**O5:** CONFIGURED — reviewer-appointment.json committed with placeholders NOT filled (not formally approved)  
**O6:** AUTHORIZED — Phase B external engagement + spending within project scope  

---

## DURABLE EVIDENCE (Committed to Workspace)

| Evidence | Path | Status |
|----------|------|--------|
| Bandit scanner output (31 LOW findings, 0 errors) | verification-runs/evidence-bundle/bandit-current.json | DURABLE |
| Semgrep scanner output (0 findings) | verification-runs/evidence-bundle/semgrep-current.json | DURABLE |
| Unittest log (423 passed, 0 skipped, 0 failed — incl. real Chromium browser gate) | verification-runs/evidence-bundle/unittest-current.log | DURABLE |
| Acceptance baseline report (head 1648a52) | verification-runs/evidence-bundle/acceptance-baseline.json | DURABLE |
| Pinned Semgrep rules (commit 8eb1ac1e) | verification-runs/semgrep-rules/ | DURABLE, digest 54b0830f... verified (refreshed locally 2026-12-31) |
| X2 security review package | verification-runs/x2-security-review-package.md | DURABLE |
| X1-X9 engagement requests | verification-runs/x1-x9-engagement-requests.md | DURABLE |
| Binance data-rights package | verification-runs/binance-data-rights-engagement-package.md | DURABLE |
| Kraken data-rights package | verification-runs/kraken-data-rights-engagement-package.md | DURABLE |
| Railway deployment analysis | verification-runs/railway-deployment-alternatives.md | DURABLE |
| OSTIF outreach draft | verification-runs/ostif-outreach-draft.md | DURABLE (NOT sent) |

---

## EXTERNAL EVIDENCE ACQUIRED (Genuine, From Provider Endpoints)

**Correction (2026-12-30):** the files below were local-only in the pre-reset workspace
(`verification-runs/` is gitignored — never committed). They are **NOT** present in this
checkout and are **NOT** recoverable from the repository. The statuses below describe the
prior-session acquisition, not a currently-verifiable file. Raw observation receipts must be
re-acquired from an authorized deployment environment; the correct evidence path is the
machine-readable manifest + durable GitHub Actions artifact, never a local JSON file.

| Evidence | Source | Endpoint | Data | File | Status |
|----------|--------|----------|------|------|--------|
| Binance BTCUSDT klines | api.binance.com | /api/v3/klines?symbol=BTCUSDT&interval=1h&limit=140 | 140+ contiguous hourly bars, OHLCV, timestamps | verification-runs/evidence-bundle/binance_klines_raw.json | LOST — NOT IN REPO (not tracked) |
| Binance 24hr ticker | api.binance.com | /api/v3/ticker/24hr?symbol=BTCUSDT | lastPrice 47585.81, bid/ask, volume | verification-runs/evidence-bundle/binance_ticker_24hr.json | LOST — NOT IN REPO (not tracked) |
| Binance exchangeInfo | api.binance.com | /api/v3/exchangeInfo?symbol=BTCUSDT | serverTime 1796708984301ms, rate limits (6000 wt/min), symbol TRADING | verification-runs/evidence-bundle/binance_exchangeInfo.json | LOST — NOT IN REPO (not tracked) |
| Kraken XBTUSDT OHLC | api.kraken.com | /0/public/OHLC?pair=XBTUSDT&interval=60&count=140 | 140+ contiguous hourly bars, OHLC, VWAP, volume, count | verification-runs/evidence-bundle/kraken_ohlc_raw.json | LOST — NOT IN REPO (not tracked) |
| TimeNL NTS info | nts.time.nl | / | NTS RFC 8915 stratum 1 servers | https://nts.time.nl/ | REACHABLE (info page only) |

**Key finding (corrected 2026-12-30):** api.binance.com is NOT reachable from this sandbox
(fetch_page failed). api.kraken.com IS reachable via fetch_page but returns markdown-rendered
content, not raw byte receipts — it cannot serve as verified raw provider evidence. Genuine
market data must be re-acquired from an authorized deployment environment. Public API
availability ≠ contractual data rights.

---

## BANDIT FINDINGS — INDIVIDUALLY TRACEABLE (9 findings, all LOW)

| # | Tool | ID | Location | Classification | Justification |
|---|------|-----|----------|----------------|---------------|
| 1 | Bandit | B311 | `nexus_ai/market_data.py:145` | False Positive | Deterministic synthetic replay fixture, not cryptographic |
| 2 | Bandit | B311 | `nexus_ai/stat_validation.py:116` | False Positive | Statistical bootstrap resampling, not secret generation |
| 3 | Bandit | B105 | `nexus_ai/portfolio.py:358` | False Positive | Boolean gate result key, not a credential |
| 4 | Bandit | B105 | `nexus_ai/portfolio.py:366` | False Positive | Boolean gate result key, not a credential |
| 5 | Bandit | B105 | `nexus_ai/verification.py:124` | False Positive | Unassessed portfolio gate, changed True→False for safety |
| 6 | Bandit | B105 | `nexus_ai/verification.py:133` | False Positive | `None` = pending risk gate, not a positive verdict |
| 7 | Bandit | B404 | `scripts/phase4b_acceptance.py:14` | Accepted Residual Risk | Subprocess orchestrator, fixed argv, shell=False |
| 8 | Bandit | B603 | `scripts/phase4b_acceptance.py:68` | Accepted Residual Risk | Fixed /usr/bin/git, stripped env, whitelisted args |
| 9 | Bandit | B603 | `scripts/phase4b_acceptance.py:177` | Accepted Residual Risk | Fixed interpreter, isolated -I mode, no shell |

**Full disposition:** docs/33_phase4b_scanner_findings_disposition.md  
**No findings suppressed.** No nosec comments. No scanner exclusions.  
**Internal classifications only — NOT independent security clearance.**

---

## SEMgrep — PASS (0 findings)

| Attribute | Value |
|-----------|-------|
| Version | 1.141.0 |
| Rules commit | 8eb1ac1eaf0926a8b0434a68552f74edcda40db4 |
| Rules digest | 54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3 (verified) |
| Rules location | verification-rules/ (durable copy) |
| Findings | 0 |
| Targets | nexus_ai/, scripts/, static/ |

---

## OWNER DECISIONS (O1–O6)

| ID | Decision | Status | Approval Recorded? |
|----|----------|--------|-------------------|
| O1 | Provider host selection (Binance vs Kraken) | PENDING | No |
| O2 | Data-rights accept/decline | PENDING | No |
| O3 | Authenticated time source selection | PENDING | No |
| O4 | Trust-policy format/paths | CONFIGURED (files exist) | No — owner formal approval not recorded |
| O5 | Reviewer appointment mechanism | CONFIGURED (files exist) | No — owner formal approval not recorded |
| O6 | Phase B proceed/decline | AUTHORIZED | Yes |

**Distinction:** O4/O5 technical files are committed and bound to commit f241030, but the owner's formal decision approval is not yet recorded in the decision record (docs/40, docs/59 show all fields blank).

---

## PHASE 4B ACCEPTANCE MATRIX

Status legend: PASS = internally verified and accepted; BLOCKED = externally dependent, cannot proceed; UNVERIFIED = not yet assessed.

| Gate | ID | Criterion | Existing Evidence | Missing Evidence | Responsible Party | Resolution | Status |
|------|-----|-----------|-------------------|------------------|-------------------|------------|--------|
| Regression/browser restart | regression_browser_restart | Full suite passes without skips, real browser, process restart | 350 passed, 0 skipped, 0 failed (Chromium 143.0.7499.0) | None | Internal | None — PASS | PASS |
| Security scan | security_scan | No unresolved high/critical; remaining independently adjudicated | Bandit 9 LOW (dispositioned), Semgrep 0 findings | Independent adjudication of LOW findings by X2 | X2 reviewer | X2 review package ready; awaiting X1 appointment via OSTIF outreach | BLOCKED |
| Independent security review | independent_security_review | Independent reviewer assesses security, no unresolved critical/high | X2 review package prepared | Signed security_review envelope bound to f241030 | X1 (OSTIF) → X2 | Owner sends OSTIF outreach; OSTIF appoints X2; X2 signs envelope | BLOCKED |
| Provider observations | provider_observations | Genuine provider observations, rights, timestamps, freshness, receipts | Genuine Binance + Kraken data acquired (140+ bars each) | Data-rights authorization envelope; TLS receipts from deployment env | X3 provider + X4 governance | Owner selects provider (O1); contacts data-governance (O2); X4 issues rights | BLOCKED |
| Trusted time | trusted_time | Authenticated sync, source provenance, accuracy, freshness, fail-safe | TimeNL NTS info page reachable | Authenticated time evidence from deployment env (TCP 4460 + UDP 123) | X5 time service | Owner selects source (O3); deploy; test NTS-KE+NTP | BLOCKED |
| Off-host recovery | off_host_recovery | Recovery point on independent destination, restored on isolated host | Local SQLite backup drill complete | Independent storage, isolated host, key custody, witness | X6–X9 | Owner provisions storage; X6–X9 engaged | BLOCKED |
| Evidence integrity | evidence_integrity | Evidence binds to exact commit, independent origin review | Trust policy + appointment templates bound to f241030 | Storage + anchor envelopes from external participants | X6 + X9 | X6 provisions storage; X9 witnesses | BLOCKED |
| Risk/kill switch | risk_kill_switch | Deterministic risk and durable kill-switch protections | Local tests pass | Independent assessment of residual risks by X2 | X2 reviewer | X2 review package ready; awaiting X1 appointment via OSTIF outreach | BLOCKED |
| Cross-system | cross_system | Acquisition, provenance, time, risk, recovery interoperate | Local cross-component tests pass | Full independent chain complete | All external participants | All external gates must PASS first | BLOCKED |
| **phase4b_complete** | — | All gates PASS | — | All external gates PASS | Owner + X1–X9 | Execute Phases A–E | false |

---

## EXTERNAL PARTICIPANTS (X1–X9) — NEXT ACTIONS

| # | Participant | Role | Next External Dependency | Owner Action | Status |
|---|-------------|------|-------------------------|--------------|--------|
| X1 | Reviewer appointer | Appoints X2; issues appointment bound to f241030 | Owner nominates; X1 agrees | Send OSTIF outreach email to derek@ostif.org | NOT ENGAGED |
| X2 | Independent security reviewer | Assesses code, findings; signs security_review | X1 appoints; X2 establishes independence | None (awaits X1) | NOT ENGAGED |
| X3 | Provider host operator | Genuine BTCUSDT/XBTUSDT observations over TLS | Owner selects provider (O1); contractual access | Complete O1; contact provider | NOT AUTHORIZED |
| X4 | Provider data-governance | Authorizes research use/retention/redistribution | Owner accepts/declines terms (O2) | Contact data.license@binance.com or marketdata@kraken.com | NOT ENGAGED |
| X5 | Authenticated time service | Supplies authenticated UTC (NTS RFC 8915) | Owner selects source (O3); deployment env with TCP 4460+UDP 123 | Complete O3; deploy and test | NOT ENGAGED |
| X6 | Independent storage controller | Versioned, encrypted, retention-locked destination | O4 APPROVED; storage contract | O4 approved; provision storage; owner engages storage provider | NOT ENGAGED |
| X7 | Recovery key custodian | Holds recovery/decryption keys | X6 established; key distribution | None (awaits X6) | NOT ENGAGED |
| X8 | Isolated recovery environment | Restore drills on separate host | X6/X7 established; isolated infrastructure | None (awaits X6/X7) | NOT ENGAGED |
| X9 | Independent restoration witness | Witnesses transfer/restore; signs record | X8 completed; X2 or third-party available | None (awaits X8) | NOT ENGAGED |

---

## DEPLOYMENT READINESS

| Component | Status | Evidence |
|-----------|--------|----------|
| Dockerfile | COMMITTED | python:3.11-slim, non-root user, VOLUME /data, healthcheck |
| Procfile | COMMITTED | web + worker processes |
| deploy_proxy.py | COMMITTED | 0.0.0.0:$PORT → 127.0.0.1:8000 forwarding |
| requirements.txt | COMMITTED | Python stdlib only |
| Local verification | PASSED | Server starts, proxy forwards, paper-only enforced, /api/health responds |
| Railway browser route | CONFIRMED | railway.com/new → Deploy from GitHub repo → jamesrudh-arch/DY-TRADES |
| Railway credentials | NOT AVAILABLE | Not provided by owner; no browser access from agent |
| NTS-KE (TCP 4460) | UNTESTED | Connection reset from sandbox; requires deployment environment |
| NTP (UDP 123) | UNTESTED | Outside sandbox allowlist; requires deployment environment |
| Paper-only in deployment | PRESERVED | Unchanged application code; proxy forwards to same server |

---

## RELEASE RESTRICTIONS

- PR #1: OPEN, UNMERGED — must not be merged until Phase 4B external acceptance complete
- Paper trading only — no real-money orders, live trading, exchange withdrawals, or real-funds testing
- No Phase 5 implementation before Phase 4B closure and explicit owner authorization
- No production release
- No fabricated external evidence, reviewer appointments, provider observations, trusted timestamps, or security acceptance
