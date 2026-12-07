# DY-TRADES / NEXUS-AI — Test Evidence Index

**Format:** Command, commit, environment, timestamp, result, logs/artifacts, and what the result proves.  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 1f411416f3686831e41198914a8335386d3ca149

---

## Preserved Test Results (No Re-Audit Without Change Evidence)

| # | Command | Commit | Environment | Timestamp | Result | Logs/Artifacts | Proves |
|---|---------|--------|-------------|-----------|--------|----------------|--------|
| 1 | `.venv/bin/python -m unittest discover -s tests` | 1f411416 | Linux, Chromium 143.0.7499.0, sandbox_enabled=true, web_security_disabled=false | 2026-12-07 | 347 passed, 0 skipped, 0 failures | unittest.log | Full regression suite passes with real Chromium |
| 2 | `.venv/bin/python -m unittest discover -s tests` | 1f411416 | Linux, no Chromium binary | 2026-12-07 | 347 passed, 1 skipped, 0 failures | unittest.log | Full regression suite passes without Chromium (1 real browser test skipped) |
| 3 | `make check PYTHON=.venv/bin/python NODE=node` | 1f411416 | Linux | 2026-12-07 | PASS | compileall, node --check, json.tool | Code compilation, JS validation, JSON manifest validity |
| 4 | `npm audit --prefix tests/ci --omit=dev --audit-level=low` | 1f411416 | Linux | 2026-12-07 | 0 vulnerabilities | — | No known vulnerabilities in CI dependencies |
| 5 | `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json` | 1f411416 | Linux | 2026-12-07 | 9 LOW findings, 0 errors, exit 1 | bandit.json | Security scan complete; all findings dispositioned in docs/33 |
| 6 | `scripts/phase4b_acceptance.py --output /tmp/acceptance-clean` | 1f411416 | Linux, clean checkout | 2026-12-07 | phase4b_complete=false; regression_browser_restart=PASS; 8 gates INDEPENDENT VERIFICATION REQUIRED or FAIL | acceptance.json | Acceptance workflow internally sound; external gates require external evidence |

## Evidence Locations

| Category | Path | Description |
|----------|------|-------------|
| Test logs | docs/evidence/phase4b-continuation/ | Full current test output and complete Bandit JSON |
| Scanner disposition | docs/33_phase4b_scanner_findings_disposition.md | Bandit 9 LOW findings dispositioned |
| Acceptance report | scripts/phase4b_acceptance.py output | Structured acceptance report with all 9 gate determinations |
| Trust policy | verification-runs/trust-policy.json | Fail-closed skeleton (placeholders; not active) |
| Reviewer appointment | verification-runs/reviewer-appointment.json | Fail-closed skeleton (placeholders; not active) |

## Test Result Validity

All results above are valid for commit 1f411416f3686831e41198914a8335386d3ca149. Re-audit only if:
- Application code changes (engineering freeze at 785e749 prevents this without authorization)
- Dependencies change (npm packages, Python packages, Chromium binary)
- Environment changes (sandbox configuration, network access)
- Concrete regression is identified
