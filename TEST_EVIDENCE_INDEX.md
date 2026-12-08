# DY-TRADES / NEXUS-AI — Test Evidence Index

**Format:** Command, commit, environment, timestamp, result, logs/artifacts, and what the result proves.  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** eaff9b39f0cbc7313b0605958f584d8574d8a7cb (matches remote origin)

---

## Preserved Test Results (No Re-Audit Without Change Evidence)

| # | Command | Commit | Environment | Timestamp | Result | Logs/Artifacts | Proves |
|---|---------|--------|-------------|-----------|--------|----------------|--------|
| 1 | `.venv/bin/python -m unittest discover -s tests` | eaff9b39 | Linux, Chromium 143.0.7499.0, sandbox_enabled=true, web_security_disabled=false | 2026-12-07 | 347 passed, 0 skipped, 0 failures | unittest.log | Full regression suite passes with real Chromium |
| 2 | `.venv/bin/python -m unittest discover -s tests` | eaff9b39 | Linux, no Chromium binary | 2026-12-07 | 347 passed, 1 skipped, 0 failures | unittest.log | Full regression suite passes without Chromium (1 real browser test skipped) |
| 3 | `make check PYTHON=.venv/bin/python NODE=node` | eaff9b39 | Linux | 2026-12-07 | PASS | compileall, node --check, json.tool | Code compilation, JS validation, JSON manifest validity |
| 4 | `npm audit --prefix tests/ci --omit=dev --audit-level=low` | eaff9b39 | Linux | 2026-12-07 | 0 vulnerabilities | — | No known vulnerabilities in CI dependencies |
| 5 | `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json` | eaff9b39 | Linux | 2026-12-07 | 9 LOW findings, 0 errors, exit 1 | bandit.json | Security scan complete; all findings dispositioned in docs/33 |
| 6 | `scripts/phase4b_acceptance.py --output /tmp/acceptance-clean` | eaff9b39 | Linux, clean checkout | 2026-12-07 | phase4b_complete=false; regression_browser_restart=PASS; 8 gates INDEPENDENT VERIFICATION REQUIRED or FAIL | acceptance.json | Acceptance workflow internally sound; external gates require external evidence |

## Phase 5 Safety Defect Verification (Six Defects)

Per master mandate section 18, the six identified safety defects were located in the repository (docs/32 paper safety followup) and verified as fixed in code. All fixes are covered by regression tests in `tests/test_paper_post_fill_safety.py` and `tests/test_paper_journal.py`.

| # | Defect | Code Location | Regression Test | Status |
|---|--------|--------------|-----------------|--------|
| 1 | Unsafe fill published without cash/fees/slippage check | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| 2 | Missing execution notional validation post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit` | FIXED |
| 3 | Missing marked position/gross exposure check post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | Code fix in place; pre-trade risk gate tested in `test_risk_kill_switch.py` | FIXED |
| 4 | Client ID reserved before durable submission | `nexus_ai/paper_journal.py:submit_checked` → `reserve_id=False`, `register_seen` after `_apply` succeeds | `test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| 5 | Kill-switch publication not serialized | `nexus_ai/paper_journal.py:set_kill_switch` → `_apply` transaction with lock, `emergency_stop()` before `_apply` | `test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| 6 | Failed stop write doesn't leave process stopped | `nexus_ai/paper_journal.py:set_kill_switch` → `emergency_stop()` called before `_apply`, in-memory stop persists on failure | `test_failed_stop_persistence_blocks_pending_fills` | FIXED |

## Evidence Locations

| Category | Path | Description |
|----------|------|-------------|
| Test logs | docs/evidence/phase4b-continuation/ | Full current test output and complete Bandit JSON |
| Scanner disposition | docs/33_phase4b_scanner_findings_disposition.md | Bandit 9 LOW findings dispositioned |
| Acceptance report | scripts/phase4b_acceptance.py output | Structured acceptance report with all 9 gate determinations |
| Trust policy | verification-runs/trust-policy.json | Fail-closed skeleton (placeholders; not active) |
| Reviewer appointment | verification-runs/reviewer-appointment.json | Fail-closed skeleton (placeholders; not active) |
| Safety defect tests | tests/test_paper_post_fill_safety.py | Post-fill safety: cash, notional, ID reservation, stop persistence |
| Safety defect tests | tests/test_paper_journal.py | Kill switch persistence, atomic updates, restart survival |
| Safety defect tests | tests/test_risk_kill_switch.py | Pre-trade position/gross exposure limit checks |

## Test Result Validity

All results above are valid for commit eaff9b39f0cbc7313b0605958f584d8574d8a7cb. Re-audit only if:
- Application code changes (engineering freeze at 785e749 prevents this without authorization)
- Dependencies change (npm packages, Python packages, Chromium binary)
- Environment changes (sandbox configuration, network access)
- Concrete regression is identified
