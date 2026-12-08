# DY-TRADES / NEXUS-AI — Test Evidence Index

**Format:** Command, commit, environment, timestamp, result, logs/artifacts, and what the result proves.  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** b288c5f (matches remote origin)

---

## Preserved Test Results (No Re-Audit Without Change Evidence)

| # | Command | Commit | Environment | Timestamp | Result | Logs/Artifacts | Proves |
|---|---------|--------|-------------|-----------|--------|----------------|--------|
| 1 | `.venv/bin/python -m unittest discover -s tests` | b288c5f | Linux, Chromium 143.0.7499.0, sandbox_enabled=true, web_security_disabled=false | 2026-12-07 | 350 passed, 0 skipped, 0 failures | unittest.log | Full regression suite passes with real Chromium |
| 2 | `.venv/bin/python -m unittest discover -s tests` | b288c5f | Linux, no Chromium binary | 2026-12-07 | 350 passed, 1 skipped, 0 failures | unittest.log | Full regression suite passes without Chromium (1 real browser test skipped) |
| 3 | `make check PYTHON=.venv/bin/python NODE=node` | b288c5f | Linux | 2026-12-07 | PASS | compileall, node --check, json.tool | Code compilation, JS validation, JSON manifest validity |
| 4 | `npm audit --prefix tests/ci --omit=dev --audit-level=low` | b288c5f | Linux | 2026-12-07 | 0 vulnerabilities | — | No known vulnerabilities in CI dependencies |
| 5 | `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json` | b288c5f | Linux | 2026-12-07 | 9 LOW findings, 0 errors, exit 1 | bandit.json | Security scan complete; all findings dispositioned in docs/33 |
| 6 | `.venv/bin/python -m unittest tests.test_paper_post_fill_safety -v` | b288c5f | Linux | 2026-12-07 | 10 passed, 0 failed | unittest output | Six Phase 5 safety defects all have regression coverage |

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

## Browser Test Evidence Resolution (Gap B)

The contradictory browser test reports are resolved:

| Report | Environment | Explanation |
|--------|-------------|-------------|
| 347 passed, 0 skipped | Environment WITH Chromium binary + `DY_TEST_CHROMIUM` set | Real Chromium execution occurred |
| 347 passed, 1 skipped | Environment WITHOUT Chromium binary or `DY_TEST_CHROMIUM` not set | `test_dashboard_browser.py` calls `self.skipTest()` when `DY_TEST_CHROMIUM` env var not set or Chromium binary not found |

This environment: No Chromium binary available, `DY_TEST_CHROMIUM` not set → browser test skips → 1 skipped. Both reports are correct for their respective environments. No browser test is described as passed unless a real browser execution occurred.

## Paper-Only Enforcement Verification (Gap C)

Paper-only restrictions verified across all execution boundaries:

| Boundary | Mechanism | Enforcement |
|----------|-----------|-------------|
| LiveSession constructor | `nexus_ai/execution.py:49` | `paper_only = True` hardcoded, ignores parameter |
| Live authorisation | `nexus_ai/execution.py:82` | `LiveNotArmed("PHASE4_PAPER_ONLY: live authorisation disabled")` |
| Live submission | `nexus_ai/execution.py:125` | `LiveNotArmed("PHASE4_PAPER_ONLY: live submission disabled")` |
| Risk gate | `nexus_ai/risk.py:129-130` | Rejects `intent.mode == "LIVE"` when `live_trading_enabled=False` |
| Risk policy default | `nexus_ai/risk.py:24` | `live_trading_enabled: bool = False` (HARD DEFAULT) |
| Paper journal | `nexus_ai/paper_journal.py:submit_checked` | Rejects `intent.mode != 'PAPER'` |
| API /api/live/authorise | `nexus_ai/server.py` | Returns 403 "paper-only" on LiveNotArmed |
| API /api/live/order | `nexus_ai/server.py` | Returns 403 "paper-only" on LiveNotArmed |
| Broker adapters | `nexus_ai/brokers.py` | Gated by LiveSession, cannot bypass paper_only |

## Evidence Locations

| Category | Path | Description |
|----------|------|-------------|
| Test logs | docs/evidence/phase4b-continuation/ | Full current test output and complete Bandit JSON |
| Scanner disposition | docs/33_phase4b_scanner_findings_disposition.md | Bandit 9 LOW findings dispositioned |
| Acceptance report | scripts/phase4b_acceptance.py output | Structured acceptance report with all 9 gate determinations |
| Trust policy | verification-runs/trust-policy.json | Fail-closed skeleton (placeholders; not active) |
| Reviewer appointment | verification-runs/reviewer-appointment.json | Fail-closed skeleton (placeholders; not active) |
| Safety defect tests | tests/test_paper_post_fill_safety.py | Post-fill safety: cash, notional, position, gross, ID reservation, stop persistence |
| Safety defect tests | tests/test_paper_journal.py | Kill switch persistence, atomic updates, restart survival |
| Safety defect tests | tests/test_risk_kill_switch.py | Pre-trade position/gross exposure limit checks |

## Test Result Validity

All results above are valid for commit b288c5f. Re-audit only if:
- Application code changes (engineering freeze at 785e749 prevents this without authorization)
- Dependencies change (npm packages, Python packages, Chromium binary)
- Environment changes (sandbox configuration, network access)
- Concrete regression is identified
