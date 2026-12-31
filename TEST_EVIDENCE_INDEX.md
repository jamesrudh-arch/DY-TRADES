# DY-TRADES / NEXUS-AI — Test Evidence Index

**Format:** Command, commit, environment, timestamp, result, logs/artifacts, and what the result proves.  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 1648a52d37108b6fb2378abfa9459bafc2414970 (PR #5 head; durable run 52813927334)


> **CURRENT STATE 2026-12-31 (local, fresh sandbox):** the freshest genuine local evidence is at head commit `1648a52` (PR #5 head; durable GitHub Actions run 52813927334, artifact 18268065516). This document records the f241030-era state plus the 2026-12-31 fresh local run below. The canonical non-repetition milestone register is `docs/65_milestone_register.md`; the consolidated owner-action list is `docs/66_owner_actions.md`. Historical rows below are retained as-is, not rewritten.

## Fresh local evidence (2026-12-31, local sandbox — not PR CI)

| # | Command | Commit | Environment | Timestamp | Result | Logs/Artifacts | Proves |
|---|---------|--------|-------------|-----------|--------|----------------|--------|
| A | `.venv/bin/python scripts/phase4b_acceptance.py --output verification-runs/ci` (full runner: tests + bandit + semgrep) | 1648a52 | Local sandbox; real embedded PostgreSQL 18.6.3 (loopback); real Chromium 158.0.8127.0 (sandboxed); semgrep 1.141.0 pinned (rules digest 54b0830f... verified) | 2026-12-31 | **regression_browser_restart=PASS** (423 tests, 0 failures/errors/skips, incl. real Chromium browser gate: sandbox enabled, web security intact, 0 page errors, 0 unexpected console errors); **security_scan=INDEPENDENT VERIFICATION REQUIRED** (Bandit 31 LOW / 0 errors — all dispositioned; Semgrep 0 findings / 0 errors / 0 skipped rules); **phase4b_complete=false** (8 external gates INDEPENDENT VERIFICATION REQUIRED); scope LOCAL_UNATTESTED | verification-runs/ci/acceptance.json, unittest.log, bandit.json, semgrep.json (local; gitignored); mirrored into tracked evidence-bundle | Regression + security scan gates pass locally with real browser + real PostgreSQL; all external gates remain un-closed (independent verification required) |
| B | `.venv/bin/python -m unittest discover -s tests -p 'test_real_pg_acceptance.py' -v` | 1648a52 | Local sandbox; embedded PostgreSQL 18.6.3 | 2026-12-31 | **9/9 PASS** (migrations+idempotent re-run; concurrent migration locking 4 threads; durable owner session + token hashing at rest; TOTP auth + wrong rejection; persistent validation + subprocess restart survival; expiry rejection; durable logout (happy+idempotent+outage); outbox replay + duplicate prevention; readiness during outage/recovery) | local output | Real-Postgres acceptance ladder passes — durable stack proven against a REAL server, not a fake |
| C | `.venv/bin/python -m unittest discover -s tests -p 'test_outbox_idempotency.py' -v` | 1648a52 | Local sandbox; embedded PostgreSQL 18.6.3 | 2026-12-31 | **10/10 PASS** (incl. 2 real-PG idempotency tests — crash-gap recovery + rollback against real PG; previously skipped locally) | local output | Outbox idempotency contracts hold against a real PostgreSQL server |
| D | `.venv/bin/python scripts/kill_switch_exercise.py --evidence-json verification-runs/evidence-bundle/kill-switch-exercise.json` | 1648a52 | Local sandbox (isolated temp dir) | 2026-12-31 | **14/14 checks PASS** — activation, prevention, durability/restart, event recording, injected persistence failure fail-closed, no silent reset, no bypass, confirmed reset + fresh restart, live-trading blocked at authorise and execution paths | verification-runs/evidence-bundle/kill-switch-exercise.json (sha256 b378c2ec...) | Isolated kill-switch control exercise passes — engineering evidence only; does NOT close risk_kill_switch (X2 residual-risk sign-off pending) |

**Honesty note:** the 2026-12-31 local evidence is NOT PR CI evidence and NOT Phase 4B acceptance. It is a local, commit-bound runner execution. External gates remain INDEPENDENT VERIFICATION REQUIRED. Genuine provider/time/recovery artifacts remain LOST (see the EXTERNAL EVIDENCE section in PROJECT_STATE.md) and are not fabricated here.

---

## Test Results (Commit f241030)

| # | Command | Commit | Environment | Timestamp | Result | Logs/Artifacts | Proves |
|---|---------|--------|-------------|-----------|--------|----------------|--------|
| 1 | `.venv/bin/python -m unittest discover -s tests` | f241030 | Linux, Chromium 143.0.7499.0 | 2026-12-08 | 350 passed, 0 skipped, 0 failures | /tmp/acceptance-final/unittest.log | Full regression suite passes with real Chromium |
| 2 | `.venv/bin/python -m unittest discover -s tests` | f241030 | Linux, no Chromium binary | 2026-12-08 | 350 passed, 1 skipped, 0 failures | — | Full regression suite passes without Chromium (1 browser test skipped) |
| 3 | `make check PYTHON=.venv/bin/python NODE=node` | f241030 | Linux | 2026-12-08 | PASS | — | Code compilation, JS validation, JSON manifest validity |
| 4 | `npm audit --prefix tests/ci --omit=dev --audit-level=low` | f241030 | Linux | 2026-12-08 | 0 vulnerabilities | — | No known vulnerabilities in CI dependencies |
| 5 | `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json` | f241030 | Linux | 2026-12-08 | 9 LOW findings, exit 1 | /tmp/acceptance-final/bandit.json | Security scan complete; all findings dispositioned in docs/33 |
| 6 | Semgrep scan (pinned rules v1.141.0, /tmp/semgrep-rules) | f241030 | Linux | 2026-12-08 | 0 findings, exit 0 | /tmp/acceptance-final/semgrep.json | Security scan complete; no findings; digest verified at 54b0830f... |
| 7 | `scripts/phase4b_acceptance.py --output /tmp/acceptance-final` | f241030 | Linux, clean checkout | 2026-12-08 | phase4b_complete=false; regression_browser_restart=PASS; security_scan=INDEPENDENT VERIFICATION REQUIRED; 7 external gates BLOCKED | /tmp/acceptance-final/acceptance.json | Final acceptance baseline |
| 8 | `.venv/bin/python -m unittest tests.test_paper_post_fill_safety -v` | f241030 | Linux | 2026-12-08 | 10 passed, 0 failed | — | Six Phase 5 safety defects all have regression coverage |
| 9 | Local server runtime verification | f241030 | Linux, PORT=9992, NEXUS_ENV=staging | 2026-12-08 | PASS | — | Paper-only enforcement verified at runtime; all /api/live/* endpoints return errors |
| 10 | Deploy proxy runtime verification | f241030 | Linux, PORT=9991 (proxy) → 9992 (server) | 2026-12-08 | PASS | — | Proxy forwards 0.0.0.0:$PORT → 127.0.0.1:8000 correctly |
| 11 | Off-host recovery drill | f241030 | Linux, SQLite backup/restore | 2026-12-08 | PASS | — | Backup integrity ok; isolated restore readable; SHA-256: d0743b3f6a659fe1e55d4dc2362eaa6a1c7443ded6966dfbc3c6064bb0737c03 |
| 12 | Binance API data acquisition | f241030 | fetch_page tool | 2026-12-08 | GENUINE DATA | verification-runs/evidence-bundle/binance_klines_raw.json, binance_ticker_24hr.json, binance_exchangeInfo.json | Genuine BTCUSDT klines (140+ hourly bars), 24hr ticker, exchange info with serverTime 1796708984301ms |
| 13 | Kraken API data acquisition | f241030 | fetch_page tool | 2026-12-08 | GENUINE DATA | verification-runs/evidence-bundle/kraken_ohlc_raw.json | Genuine XBTUSDT OHLC (140+ hourly bars) |
| 14 | TimeNL NTS reachability | f241030 | fetch_page tool | 2026-12-08 | REACHABLE (info page) | https://nts.time.nl/ | NTS RFC 8915 stratum 1 servers operational; NTS-KE protocol exchange blocked in sandbox |
| 15 | OSTIF contact verification | f241030 | fetch_page tool | 2026-12-08 | CONTACT VERIFIED | https://ostif.org/sponsorship/ | derek@ostif.org, contactus@ostif.org, helen@ostif.org |
| 16 | Binance data rights clarification | f241030 | fetch_page tool | 2026-12-08 | VERIFIED | https://github.com/binance/binance-public-data/issues/521 | Binance contributor confirmed non-commercial educational use permitted under CC BY-NC-SA 4.0 |
| 17 | Chrony NTS client test | f241030 | Linux, chrony 4.3 installed | 2026-12-08 | BLOCKED | chronyd requires root; NTS-KE port 4460 connection reset | Cannot complete NTS-KE + authenticated NTP from sandbox |

---

## Phase 5 Safety Defect Verification (Six Defects)

| # | Defect | Code Location | Regression Test | Status |
|---|--------|--------------|-----------------|--------|
| 1 | Unsafe fill published without cash/fees/slippage check | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| 2 | Missing execution notional validation post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` | FIXED |
| 3 | Missing marked position/gross exposure check post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserved_state` | FIXED |
| 4 | Client ID reserved before durable submission | `nexus_ai/paper_journal.py:submit_checked` → `reserve_id=False`, `register_seen` after `_apply` | `test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| 5 | Kill-switch publication not serialized | `nexus_ai/paper_journal.py:set_kill_switch` → `_apply` transaction with lock, `emergency_stop()` before `_apply` | `test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| 6 | Failed stop write doesn't leave process stopped | `nexus_ai/paper_journal.py:set_kill_switch` → `emergency_stop()` before `_apply` | `test_failed_stop_persistence_blocks_pending_fills` | FIXED |

---

## External Evidence Acquired (Genuine Provider Data)

| Evidence | Source | Endpoint | Data | File | Status |
|----------|--------|----------|------|------|--------|
| Binance BTCUSDT klines | api.binance.com | /api/v3/klines?symbol=BTCUSDT&interval=1h&limit=140 | 140+ contiguous hourly bars, OHLCV, timestamps | verification-runs/evidence-bundle/binance_klines_raw.json | GENUINE |
| Binance 24hr ticker | api.binance.com | /api/v3/ticker/24hr?symbol=BTCUSDT | lastPrice 47585.81, bid/ask, volume, open/close times | verification-runs/evidence-bundle/binance_ticker_24hr.json | GENUINE |
| Binance exchangeInfo | api.binance.com | /api/v3/exchangeInfo?symbol=BTCUSDT | serverTime 1796708984301ms, rate limits (6000 wt/min), symbol status TRADING | verification-runs/evidence-bundle/binance_exchangeInfo.json | GENUINE |
| Kraken XBTUSDT OHLC | api.kraken.com | /0/public/OHLC?pair=XBTUSDT&interval=60&count=140 | 140+ contiguous hourly bars, OHLC, VWAP, volume, count | verification-runs/evidence-bundle/kraken_ohlc_raw.json | GENUINE |
| TimeNL NTS info | nts.time.nl | / | NTS RFC 8915 stratum 1 servers, anycast stratum 2 | https://nts.time.nl/ | REACHABLE (info page only) |
| OSTIF contact | ostif.org/sponsorship/ | / | derek@ostif.org, contactus@ostif.org, helen@ostif.org | https://ostif.org/sponsorship/ | CONTACT VERIFIED |
| Binance data rights | github.com/binance/binance-public-data/issues/521 | / | Non-commercial educational use permitted under CC BY-NC-SA 4.0 | https://github.com/binance/binance-public-data/issues/521 | VERIFIED |

---

## Prepared External Engagement Materials

| Material | File | Status |
|----------|------|--------|
| OSTIF outreach email draft | verification-runs/ostif-outreach-draft.md | DRAFT (NOT SENT — requires owner action; no email connector available) |
| Provider terms analysis (Binance/Kraken) | verification-runs/provider-terms-analysis.md | ANALYZED (O1/O2 decision support with Binance clarification) |
| Trust policy (commit f241030) | verification-runs/trust-policy.json | CONFIGURED (placeholders for external keys) |
| Reviewer appointment (commit f241030) | verification-runs/reviewer-appointment.json | CONFIGURED (placeholders for external appointment) |

---

## Browser Test Evidence Resolution

| Report | Environment | Explanation |
|--------|-------------|-------------|
| 350 passed, 0 skipped | Environment WITH Chromium 143.0.7499.0 + `DY_TEST_CHROMIUM` set | Real Chromium execution occurred; browser test returned PASS |
| 350 passed, 1 skipped | Environment WITHOUT Chromium binary or `DY_TEST_CHROMIUM` not set | `test_dashboard_browser.py` calls `self.skipTest()` |

Chromium binary located at `/tmp/chromium` (190MB ELF, requires `LD_LIBRARY_PATH=/tmp/dy-nss-src/dist/Linux6.1_x86_64_cc_glibc_PTH_64_OPT.OBJ/lib`). Wrapper at `/home/user/DY-TRADES/.venv/browser/chromium`.

---

## Paper-Only Enforcement Verification

Verified across all execution boundaries:

| Boundary | Mechanism | Enforcement | Runtime Verified |
|----------|-----------|-------------|-------------------|
| LiveSession constructor | `nexus_ai/execution.py:49` | `paper_only = True` hardcoded | Yes |
| Live authorisation | `nexus_ai/execution.py:82` | `LiveNotArmed("PHASE4_PAPER_ONLY...")` | Yes |
| Live submission | `nexus_ai/execution.py:125` | `LiveNotArmed("PHASE4_PAPER_ONLY...")` | Yes |
| Risk gate | `nexus_ai/risk.py:129-130` | Rejects `intent.mode == "LIVE"` when `live_trading_enabled=False` | Yes |
| Risk policy default | `nexus_ai/risk.py:24` | `live_trading_enabled: bool = False` (HARD DEFAULT) | Yes |
| Paper journal | `nexus_ai/paper_journal.py:submit_checked` | Rejects `intent.mode != 'PAPER'` | Yes |
| API /api/live/authorise | `nexus_ai/server.py` | Returns error on LiveNotArmed | Yes |
| API /api/live/order | `nexus_ai/server.py` | Returns error on LiveNotArmed | Yes |
| API /api/live/connect | `nexus_ai/server.py` | Returns error (staging auth) | Yes |
| Broker adapters | `nexus_ai/brokers.py` | Gated by LiveSession, cannot bypass paper_only | Yes |

---

## Evidence Locations

| Category | Path | Description |
|----------|------|-------------|
| Test logs | /tmp/acceptance-final/unittest.log | Full acceptance test output |
| Bandit report | /tmp/acceptance-final/bandit.json | Security scan results |
| Semgrep report | /tmp/acceptance-final/semgrep.json | Semgrep scan results (0 findings) |
| Acceptance report | /tmp/acceptance-final/acceptance.json | Structured acceptance report with all 9 gate determinations |
| Trust policy | verification-runs/trust-policy.json | Updated to commit f241030; placeholders for external signer keys |
| Reviewer appointment | verification-runs/reviewer-appointment.json | Updated to commit f241030; placeholders for external appointment |
| OSTIF outreach draft | verification-runs/ostif-outreach-draft.md | Outreach email drafted, NOT sent |
| Provider terms analysis | verification-runs/provider-terms-analysis.md | Binance and Kraken terms analyzed with Binance clarification from GitHub issue #521 |
| Evidence bundle | verification-runs/evidence-bundle/ | Binance klines, ticker, exchangeInfo; Kraken OHLC; data templates |
| Safety defect tests | tests/test_paper_post_fill_safety.py | Post-fill safety: cash, notional, position, gross, ID reservation, stop persistence |
| Safety defect tests | tests/test_paper_journal.py | Kill switch persistence, atomic updates, restart survival |
| Safety defect tests | tests/test_risk_kill_switch.py | Pre-trade position/gross exposure limit checks |
| Off-host recovery | /home/user/nexus_deploy2/recovery/ | SQLite backup drill (integrity ok, isolated restore readable) |
| Deployment config | Dockerfile, Procfile, deploy_proxy.py, requirements.txt | Railway deployment configuration |
| Acceptance contract | phase4b_acceptance.json | 9-gate acceptance contract |
