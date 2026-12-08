# DY-TRADES / NEXUS-AI — Requirements Traceability Register

**Format:** Every requirement mapped to design, code, test, evidence, and status.  
**Status values:** PROPOSED, IMPLEMENTED, UNIT-TESTED, INTEGRATION-TESTED, SANDBOX-VERIFIED, VISUALLY-VERIFIED, BLOCKED, UNVERIFIED, PASS, FAIL, DEFERRED  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 63fa6967a88b0bad17d793261907147f4af0692a  
**Deployed:** NOT DEPLOYED — blocked by missing infrastructure credentials and sandbox egress restrictions

---

## Phase 4B Acceptance Gates (Contract: phase4b_acceptance.json)

| Req ID | Requirement | Status | Evidence | Blocker |
|--------|-------------|--------|----------|---------|
| regression_browser_restart | Full regression suite passes without skips including actual sandboxed browser | PASS | unittest.log (350 passed, 0 skipped, 0 failures with Chromium 143.0.7499.0) | None |
| security_scan | Complete security scan; no unresolved high/critical | INDEPENDENT VERIFICATION REQUIRED | Bandit 9 LOW (dispositioned); Semgrep 0 findings (pinned rules v1.141.0, semgrep-rules@8eb1ac1e) | X2 independent adjudication required |
| independent_security_review | Independent reviewer assesses application security | BLOCKED | No externally attested reviewer evidence supplied | X2 not appointed; O6 authorized but reviewer not engaged |
| provider_observations | Genuine provider observations, data rights, timestamps, freshness, receipts | BLOCKED | No externally attested provider evidence supplied | O1 not confirmed; X3 not engaged; sandbox egress blocked |
| trusted_time | Authenticated synchronization, clock accuracy, freshness | BLOCKED | No authenticated time evidence supplied | O3 not verified; X5 not engaged; sandbox egress blocked |
| off_host_recovery | Recovery point on independent destination, restored on isolated host | BLOCKED | Local SQLite backup drill complete (integrity ok, isolated restore readable) | X6–X9 not engaged; independent storage not provisioned |
| risk_kill_switch | Deterministic risk and durable kill-switch protections | BLOCKED | unittest.log (all kill-switch tests pass locally) | X2 independent assessment required |
| cross_system | Acquisition, provenance, time, risk, failure handling interoperate | BLOCKED | Cross-system integration tests pass locally | All external gates must pass first |
| evidence_integrity | Evidence binds to exact evaluated commit; independent origin review | BLOCKED | Commit 63fa696, artifact SHA-256 manifest | X6 trust anchor not established |

---

## Phase 4B Owner Decisions

| Req ID | Requirement | Status | Owner Decision |
|--------|-------------|--------|----------------|
| O1 | Provider host selection | BLOCKED | Owner: Binance BTCUSDT conditional |
| O2 | Data-rights accept/decline | BLOCKED | Owner: pending provider terms from X4 |
| O3 | Authenticated time source selection | BLOCKED | Owner: Cloudflare + Netnod conditional |
| O4 | Trust-policy format/paths | PASS | Owner: APPROVED |
| O5 | Reviewer appointment mechanism | PASS | Owner: APPROVED |
| O6 | Phase B proceed/decline | AUTHORIZED | Owner: AUTHORIZED |

---

## Phase 5 Safety Defect Remediation (Six Defects — All Fixed)

| Defect ID | Description | Code Location | Test | Status |
|-----------|-------------|---------------|------|--------|
| S1 | Unsafe fill published without cash/fees/slippage check | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `tests/test_paper_post_fill_safety.py::test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| S2 | Missing execution notional validation post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `tests/test_paper_post_fill_safety.py::test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` | FIXED |
| S3 | Missing marked position/gross exposure check post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `tests/test_paper_post_fill_safety.py::test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserves_state` | FIXED |
| S4 | Client ID reserved before durable submission | `nexus_ai/paper_journal.py:submit_checked` → `reserve_id=False`, `register_seen` after `_apply` | `tests/test_paper_post_fill_safety.py::test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| S5 | Kill-switch publication not serialized | `nexus_ai/paper_journal.py:set_kill_switch` → `_apply` transaction with lock | `tests/test_paper_post_fill_safety.py::test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| S6 | Failed stop write doesn't leave process stopped | `nexus_ai/paper_journal.py:set_kill_switch` → `emergency_stop()` before `_apply` | `tests/test_paper_post_fill_safety.py::test_failed_stop_persistence_blocks_pending_fills` | FIXED |

---

## Internal Quality Results

| Check | Tool | Result | Status | Evidence Location |
|-------|------|--------|--------|-------------------|
| Unit tests | unittest | 350 passed, 0 skipped, 0 failures (with Chromium 143.0.7499.0) | PASS | /tmp/acceptance-final2/unittest.log |
| Post-fill safety tests | unittest | 10 passed, 0 failed | PASS | tests/test_paper_post_fill_safety.py |
| Security scan | Bandit | 9 LOW findings, all dispositioned, unsuppressed | INDEPENDENT VERIFICATION REQUIRED | /tmp/acceptance-final2/bandit.json |
| Security scan | Semgrep | 0 findings (pinned rules v1.141.0, semgrep-rules@8eb1ac1e) | PASS | /tmp/semgrep-run/semgrep-fixed4.json |
| Dependency scan | npm audit | 0 vulnerabilities | PASS | — |
| Code validation | make check | compileall, node --check, json.tool PASS | PASS | — |
| Paper-only enforcement | Source inspection + runtime verification | paper_only=True, LiveNotArmed, live_trading_enabled=False; verified against running server | PASS | nexus_ai/execution.py, nexus_ai/risk.py, nexus_ai/paper_journal.py; runtime test on PORT=9992 |
| Deploy proxy | Runtime verification | 0.0.0.0:$PORT → 127.0.0.1:8000 forwarding verified | PASS | deploy_proxy.py; runtime test on PORT=9991 |
| Deployment config | Dockerfile, Procfile, deploy_proxy.py, requirements.txt | Committed to HEAD 63fa696 | PASS | Dockerfile, Procfile, deploy_proxy.py, requirements.txt |
| Off-host recovery drill | SQLite backup/restore | Integrity ok; isolated restore readable; SHA-256: d0743b3f6a659fe1e55d4dc2362eaa6a1c7443ded6966dfbc3c6064bb0737c03 | PASS | Local drill at /home/user/nexus_deploy2/recovery/ |

---

## External Dependencies (Not Yet Started)

| Req ID | Dependency | Responsible Party | Status | Evidence Required |
|--------|------------|-------------------|--------|-------------------|
| X1 | Reviewer appointer (external org) | Owner nominates; X1 agrees | NOT ENGAGED | Signed appointment record bound to evaluated commit |
| X2 | Independent security reviewer | X1 appoints; owner contracts | NOT ENGAGED | Security review attestation; COI disclosure; Ed25519 key |
| X3 | Provider host operator | Owner selects provider | NOT ENGAGED | >=140 contiguous hourly BTCUSDT bars with TLS receipts |
| X4 | Provider data-governance | Provider authorizes rights | NOT ENGAGED | Rights evidence: provider, instrument, grantee, scope, authorized_by, valid_from, valid_until |
| X5 | Authenticated time service | Owner selects source(s) | NOT ENGAGED | Authenticated UTC with offset bounds and freshness |
| X6 | Independent storage controller | Owner provisions | NOT ENGAGED | Encrypted, retention-locked storage destination |
| X7 | Recovery key custodian | Custodial service | NOT ENGAGED | Key custody confirmation; threshold/dual-control |
| X8 | Isolated recovery environment | Infrastructure provider | NOT ENGAGED | Isolated restore drill; integrity_check=ok; SHA-256 match |
| X9 | Independent restoration witness | Witness designated | NOT ENGAGED | Signed restoration record bound to evaluated commit |

---

## Sandbox Restrictions (Documented)

| Restriction | Detail | Impact |
|-------------|--------|--------|
| Outbound HTTPS | Restricted; Binance and Kraken return TLS EOF before HTTP | X3 cannot acquire genuine observations from sandbox |
| NTS-KE (TCP 4460) | Outside sandbox allowlist | X5 cannot be verified from sandbox |
| NTP (UDP 123) | Outside sandbox allowlist | X5 cannot be verified from sandbox |
| GitHub releases | TLS certificate error on railway-cli binary download | Railway CLI cannot be installed |
| Docker | Not installed | Container image cannot be built locally |
| No CLI tools | railway, supabase, vercel CLIs not installed | Cannot deploy without credentials + CLI installation |
| No connected apps | No GitHub, Railway, or other connectors | Cannot use browser-based deployment integration |
| No credentials | Railway/Supabase/Vercel account credentials not in environment | Cannot authenticate to deployment platforms |
