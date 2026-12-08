# DY-TRADES / NEXUS-AI — Test Evidence Index

**Format:** Command, commit, environment, timestamp, result, logs/artifacts, and what the result proves.  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** dd14fe480dfe085e7d42e5343cb21fb6a3cf1d42 (matches remote origin)

---

## Test Results (Commit dd14fe4)

| # | Command | Commit | Environment | Timestamp | Result | Logs/Artifacts | Proves |
|---|---------|--------|-------------|-----------|--------|----------------|--------|
| 1 | `.venv/bin/python -m unittest discover -s tests` | dd14fe4 | Linux, no Chromium binary | 2026-12-08 | 350 passed, 1 skipped, 0 failures | /tmp/acceptance-run/unittest.log | Full regression suite passes without Chromium (1 browser test skipped) |
| 2 | `.venv/bin/python -m unittest discover -s tests` | dd14fe4 | Linux, Chromium 143.0.7499.0 | 2026-12-08 | 350 passed, 0 skipped, 0 failures | — | Full regression suite passes with real Chromium |
| 3 | `make check PYTHON=.venv/bin/python NODE=node` | dd14fe4 | Linux | 2026-12-08 | PASS | — | Code compilation, JS validation, JSON manifest validity |
| 4 | `npm audit --prefix tests/ci --omit=dev --audit-level=low` | dd14fe4 | Linux | 2026-12-08 | 0 vulnerabilities | — | No known vulnerabilities in CI dependencies |
| 5 | `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json` | dd14fe4 | Linux | 2026-12-08 | 9 LOW findings, exit 1 | /tmp/acceptance-run/bandit.json | Security scan complete; all findings dispositioned in docs/33 |
| 6 | `scripts/phase4b_acceptance.py --output /tmp/acceptance-run` | dd14fe4 | Linux, clean checkout | 2026-12-08 | phase4b_complete=false; regression_browser_restart=PASS; 8 gates INDEPENDENT VERIFICATION REQUIRED or FAIL | /tmp/acceptance-run/acceptance.json | Acceptance workflow complete; external gates require external evidence |
| 7 | `.venv/bin/python -m unittest tests.test_paper_post_fill_safety -v` | dd14fe4 | Linux | 2026-12-08 | 10 passed, 0 failed | — | Six Phase 5 safety defects all have regression coverage |
| 8 | Local server runtime verification | dd14fe4 | Linux, PORT=9992, NEXUS_ENV=development | 2026-12-08 | PASS | — | Paper-only enforcement verified at runtime; all /api/live/* endpoints return errors |
| 9 | Deploy proxy runtime verification | dd14fe4 | Linux, PORT=9991 (proxy) → 9992 (server) | 2026-12-08 | PASS | — | Proxy forwards 0.0.0.0:$PORT → 127.0.0.1:8000 correctly |
| 10 | Off-host recovery drill | dd14fe4 | Linux, SQLite backup/restore | 2026-12-08 | PASS | — | Backup integrity ok; isolated restore readable; SHA-256: d0743b3f6a659fe1e55d4dc2362eaa6a1c7443ded6966dfbc3c6064bb0737c03 |
| 11 | Binance API access attempt | dd14fe4 | Linux, sandbox egress | 2026-12-08 | FAIL (TLS EOF) | — | Sandbox egress blocked; cannot reach api.binance.com from sandbox |
| 12 | NTS time access attempt | dd14fe4 | Linux, sandbox egress | 2026-12-08 | FAIL (TLS EOF) | — | Sandbox egress blocked; cannot reach time.cloudflare.com from sandbox |
| 13 | Railway CLI installation attempt | dd14fe4 | Linux, npm + curl | 2026-12-08 | FAIL (certificate error / TLS EOF) | — | Railway CLI cannot be installed from sandbox; GitHub releases blocked |

---

## Phase 5 Safety Defect Verification (Six Defects)

Per master mandate section 18, the six identified safety defects were located in the repository (docs/32 paper safety followup) and verified as fixed in code. All fixes are covered by regression tests in `tests/test_paper_post_fill_safety.py` and `tests/test_paper_journal.py`.

| # | Defect | Code Location | Regression Test | Status |
|---|--------|--------------|-----------------|--------|
| 1 | Unsafe fill published without cash/fees/slippage check | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| 2 | Missing execution notional validation post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` | FIXED |
| 3 | Missing marked position/gross exposure check post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserves_state` | FIXED |
| 4 | Client ID reserved before durable submission | `nexus_ai/paper_journal.py:submit_checked` → `reserve_id=False`, `register_seen` after `_apply` | `test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| 5 | Kill-switch publication not serialized | `nexus_ai/paper_journal.py:set_kill_switch` → `_apply` transaction with lock, `emergency_stop()` before `_apply` | `test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| 6 | Failed stop write doesn't leave process stopped | `nexus_ai/paper_journal.py:set_kill_switch` → `emergency_stop()` called before `_apply` | `test_failed_stop_persistence_blocks_pending_fills` | FIXED |

---

## Browser Test Evidence Resolution

| Report | Environment | Explanation |
|--------|-------------|-------------|
| 350 passed, 0 skipped | Environment WITH Chromium binary + `DY_TEST_CHROMIUM` set | Real Chromium execution occurred |
| 350 passed, 1 skipped | Environment WITHOUT Chromium binary or `DY_TEST_CHROMIUM` not set | `test_dashboard_browser.py` calls `self.skipTest()` when `DY_TEST_CHROMIUM` env var not set or Chromium binary not found |

This environment: No Chromium binary available, `DY_TEST_CHROMIUM` not set → browser test skips → 1 skipped. No browser test is described as passed unless a real browser execution occurred.

---

## Paper-Only Enforcement Verification

Verified across all execution boundaries:

| Boundary | Mechanism | Enforcement | Runtime Verified |
|----------|-----------|-------------|-------------------|
| LiveSession constructor | `nexus_ai/execution.py:49` | `paper_only = True` hardcoded | Yes |
| Live authorisation | `nexus_ai/execution.py:82` | `LiveNotArmed("PHASE4_PAPER_ONLY: live authorisation disabled")` | Yes |
| Live submission | `nexus_ai/execution.py:125` | `LiveNotArmed("PHASE4_PAPER_ONLY: live submission disabled")` | Yes |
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
| Test logs | /tmp/acceptance-run/unittest.log | Full acceptance test output |
| Bandit report | /tmp/acceptance-run/bandit.json | Security scan results |
| Acceptance report | /tmp/acceptance-run/acceptance.json | Structured acceptance report with all 9 gate determinations |
| Trust policy | verification-runs/trust-policy.json | Fail-closed skeleton (placeholders; not active) |
| Reviewer appointment | verification-runs/reviewer-appointment.json | Fail-closed skeleton (placeholders; not active) |
| Safety defect tests | tests/test_paper_post_fill_safety.py | Post-fill safety: cash, notional, position, gross, ID reservation, stop persistence |
| Safety defect tests | tests/test_paper_journal.py | Kill switch persistence, atomic updates, restart survival |
| Safety defect tests | tests/test_risk_kill_switch.py | Pre-trade position/gross exposure limit checks |
| Off-host recovery | /home/user/nexus_deploy2/recovery/ | SQLite backup drill (integrity ok, isolated restore readable) |
| Deployment config | Dockerfile, Procfile, deploy_proxy.py, requirements.txt | Railway deployment configuration |
| Acceptance contract | phase4b_acceptance.json | 9-gate acceptance contract |
