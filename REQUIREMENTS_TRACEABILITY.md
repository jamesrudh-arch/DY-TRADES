# DY-TRADES / NEXUS-AI — Requirements Traceability Register

**Format:** Every requirement mapped to design, code, test, evidence, and status.  
**Status values:** PROPOSED, IMPLEMENTED, UNIT-TESTED, INTEGRATION-TESTED, SANDBOX-VERIFIED, VISUALLY-VERIFIED, BLOCKED, UNVERIFIED, PASS, FAIL, DEFERRED  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 7b071ebf899e3fac137842e5db984257b4989061  
**Tested implementation commit:** f241030158eff117c9d438346b1695bf3854aa6d  
**Deployed:** NOT DEPLOYED — blocked by missing Railway credentials, browser access, and NTS-KE/NTP untested from sandbox


> **CURRENT STATE 2026-12-30:** this document records the f241030-era state. The canonical non-repetition milestone register is `docs/65_milestone_register.md`; the consolidated owner-action list is `docs/66_owner_actions.md`; current HEAD = `e5ad52b` (PR #5 head, durable run 52805213428, artifact 18262793180). Historical evidence below is retained as-is, not rewritten.
---

## Phase 4B Acceptance Gates (Contract: phase4b_acceptance.json)

| Req ID | Requirement | Status | Evidence | Blocker |
|--------|-------------|--------|----------|---------|
| regression_browser_restart | Full regression suite passes without skips including actual sandboxed browser | PASS | unittest.log (350 passed, 0 skipped, 0 failures with Chromium 143.0.7499.0) | None |
| security_scan | Complete security scan; no unresolved high/critical | BLOCKED | Bandit 9 LOW (dispositioned); Semgrep 0 findings (pinned rules v1.141.0, semgrep-rules@8eb1ac1e, digest 54b0830f... verified at verification-rules/) | X2 independent adjudication required; awaiting X1 appointment via OSTIF |
| independent_security_review | Independent reviewer assesses application security | BLOCKED | No externally attested reviewer evidence supplied | X1/X2 not engaged; OSTIF outreach drafted (verification-runs/ostif-outreach-draft.md) |
| provider_observations | Genuine provider observations, data rights, timestamps, freshness, receipts | DATA ACQUIRED — RIGHTS PENDING | Genuine Binance BTCUSDT klines (140+ hourly bars) + Kraken XBTUSDT OHLC (140+ bars) acquired; serverTime 1796708984301ms; rate limits documented; Binance rights clarification from GitHub issue #521 | X4 data-governance authorization needed; O1/O2 pending; no signed rights envelope yet |
| trusted_time | Authenticated synchronization, clock accuracy, freshness | BLOCKED | TimeNL NTS info page reachable (nts.time.nl) — NTS RFC 8915 stratum 1 servers confirmed operational | X5 not engaged; NTS-KE (TCP 4460) + NTP (UDP 123) blocked in sandbox; Python lacks TLS key exporter; chronyd requires root |
| off_host_recovery | Recovery point on independent destination, restored on isolated host | BLOCKED | Local SQLite backup drill complete (integrity ok, isolated restore readable) | X6–X9 not engaged; independent storage not provisioned |
| risk_kill_switch | Deterministic risk and durable kill-switch protections | BLOCKED | unittest.log (all kill-switch tests pass locally) | X2 independent assessment required |
| cross_system | Acquisition, provenance, time, risk, failure handling interoperate | BLOCKED | Cross-system integration tests pass locally | All external gates must pass first |
| evidence_integrity | Evidence binds to exact evaluated commit; independent origin review | BLOCKED | Commit f241030, artifact SHA-256 manifest | X6 trust anchor not established |

---

## Phase 4B Owner Decisions

| Req ID | Requirement | Status | Owner Decision |
|--------|-------------|--------|----------------|
| O1 | Provider host selection | OUTSTANDING | Binance (api.binance.com) and Kraken (api.kraken.com) both reachable; genuine data acquired from both; owner must confirm contractual access |
| O2 | Data-rights accept/decline | OUTSTANDING | Provider data-rights terms obtained from analysis; Binance clarification from GitHub issue #521; X4 (provider governance) not contacted |
| O3 | Authenticated time source selection | OUTSTANDING | TimeNL NTS reachable; Cloudflare HTTP 500; Meta NTS HTTP 403; NTS-KE+NTP blocked in sandbox; owner must select and verify from deployment environment |
| O4 | Trust-policy format/paths | APPROVED | verification-runs/trust-policy.json committed, bound to commit f241030; schema dy.external-evidence-policy@1 |
| O5 | Reviewer appointment mechanism | APPROVED | verification-runs/reviewer-appointment.json committed, bound to commit f241030; schema dy.reviewer-appointment@1 |
| O6 | Phase B proceed/decline | AUTHORIZED | Owner authorized Phase B external engagement |

---

## Phase 5 Safety Defect Remediation (Six Defects — All Fixed)

| Defect ID | Description | Code Location | Test | Status |
|-----------|-------------|---------------|------|--------|
| S1 | Unsafe fill published without cash/fees/slippage check | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `tests/test_paper_post_fill_safety.py::test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` | FIXED |
| S2 | Missing execution notional validation post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `tests/test_paper_post_fill_safety.py::test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` | FIXED |
| S3 | Missing marked position/gross exposure check post-fill | `nexus_ai/paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `tests/test_paper_post_fill_safety.py::test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserved_state` | FIXED |
| S4 | Client ID reserved before durable submission | `nexus_ai/paper_journal.py:submit_checked` → `reserve_id=False`, `register_seen` after `_apply` | `tests/test_paper_post_fill_safety.py::test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` | FIXED |
| S5 | Kill-switch publication not serialized | `nexus_ai/paper_journal.py:set_kill_switch` → `_apply` transaction with lock | `tests/test_paper_post_fill_safety.py::test_kill_updates_policy_and_durable_state_atomically` | FIXED |
| S6 | Failed stop write doesn't leave process stopped | `nexus_ai/paper_journal.py:set_kill_switch` → `emergency_stop()` before `_apply` | `tests/test_paper_post_fill_safety.py::test_failed_stop_persistence_blocks_pending_fills` | FIXED |

---

## Internal Quality Results

| Check | Tool | Result | Status | Evidence Location |
|-------|------|--------|--------|-------------------|
| Unit tests | unittest | 350 passed, 0 skipped, 0 failures (with Chromium 143.0.7499.0) | PASS | /tmp/acceptance-final/unittest.log |
| Post-fill safety tests | unittest | 10 passed, 0 failed | PASS | tests/test_paper_post_fill_safety.py |
| Security scan | Bandit | 9 LOW findings, all dispositioned, unsuppressed | INDEPENDENT VERIFICATION REQUIRED | /tmp/acceptance-final/bandit.json |
| Security scan | Semgrep | 0 findings (pinned rules v1.141.0, semgrep-rules@8eb1ac1e, digest verified) | PASS (local) | /tmp/acceptance-final/semgrep.json |
| Dependency scan | npm audit | 0 vulnerabilities | PASS | — |
| Code validation | make check | compileall, node --check, json.tool PASS | PASS | — |
| Paper-only enforcement | Source inspection + runtime verification | paper_only=True, LiveNotArmed, live_trading_enabled=False; verified against running server | PASS | nexus_ai/execution.py, nexus_ai/risk.py, nexus_ai/paper_journal.py; runtime test on PORT=9992 |
| Deploy proxy | Runtime verification | 0.0.0.0:$PORT → 127.0.0.1:8000 forwarding verified | PASS | deploy_proxy.py; runtime test on PORT=9991 |
| Deployment config | Dockerfile, Procfile, deploy_proxy.py, requirements.txt | Committed to HEAD f241030 | PASS | Dockerfile, Procfile, deploy_proxy.py, requirements.txt |
| Off-host recovery drill | SQLite backup/restore | Integrity ok; isolated restore readable; SHA-256: d0743b3f6a659fe1e55d4dc2362eaa6a1c7443ded6966dfbc3c6064bb0737c03 | PASS | Local drill at /home/user/nexus_deploy2/recovery/ |
| Binance market data | fetch_page API | 140+ contiguous hourly BTCUSDT bars; serverTime 1796708984301ms | GENUINE DATA ACQUIRED | verification-runs/evidence-bundle/binance_klines_raw.json |
| Kraken market data | fetch_page API | 140+ contiguous hourly XBTUSDT bars | GENUINE DATA ACQUIRED | verification-runs/evidence-bundle/kraken_ohlc_raw.json |
| TimeNL NTS | fetch_page info page | NTS RFC 8915 stratum 1 servers operational | REACHABLE (info page only) | https://nts.time.nl/ |
| OSTIF contact | ostif.org/sponsorship/ | derek@ostif.org, contactus@ostif.org, helen@ostif.org | CONTACT VERIFIED | https://ostif.org/sponsorship/ |
| OSTIF outreach | verification-runs/ostif-outreach-draft.md | Outreach email drafted, NOT sent | PREPARED | verification-runs/ostif-outreach-draft.md |
| Binance data rights | GitHub issue #521 | Binance contributor confirmed non-commercial educational use permitted under CC BY-NC-SA 4.0 | VERIFIED | https://github.com/binance/binance-public-data/issues/521 |
| Provider terms | verification-runs/provider-terms-analysis.md | Binance and Kraken terms analyzed with Binance clarification | ANALYZED | verification-runs/provider-terms-analysis.md |

---

## External Dependencies (In Progress)

| Req ID | Dependency | Responsible Party | Status | Evidence Required |
|--------|------------|-------------------|--------|-------------------|
| X1 | Reviewer appointer (external org) | Owner nominates; X1 agrees | CONTACT INFO CONFIRMED | OSTIF: derek@ostif.org, contactus@ostif.org |
| X2 | Independent security reviewer | X1 appoints; owner contracts | NOT ENGAGED | Security review attestation; COI disclosure; Ed25519 key |
| X3 | Provider host operator | Owner selects provider | DATA ACQUIRED | >=140 contiguous hourly BTCUSDT bars with TLS receipts |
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
| Outbound HTTPS (partial) | Binance/Kraken reachable via fetch_page; Cloudflare time HTTP 500; GitHub releases TLS error | Binance/Kraken data acquirable; NTS protocol exchange and GitHub binary downloads need non-sandbox environment |
| NTS-KE (TCP 4460) | Connection reset / SSL_ERROR_SYSCALL from sandbox | X5 cannot be verified from sandbox; needs deployment environment |
| NTP (UDP 123) | Outside sandbox allowlist | X5 cannot be verified from sandbox; needs deployment environment |
| Python TLS key exporter | `ssl.SSLContext.export_keying_material` not available | Cannot perform RFC 5705 key derivation for NTS-KE |
| Chrony root requirement | chronyd requires root privileges | Cannot run NTS client from sandbox |
| Docker | Not installed | Container image cannot be built locally |
| No CLI tools | railway, supabase, vercel CLIs not installed | Cannot deploy without credentials + CLI installation |
| No connected apps | GitHub unsupported, Notion disconnected, Slack unsupported | Cannot use browser-based deployment integration |
| No credentials | Railway/Supabase/Vercel account credentials not in environment | Cannot authenticate to deployment platforms |
| No email connector | No email/send capability available | Cannot send OSTIF outreach or provider contact emails |
