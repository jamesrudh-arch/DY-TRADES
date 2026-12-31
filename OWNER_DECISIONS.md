# DY-TRADES / NEXUS-AI — Owner Decision Log

**Source of truth:** All decisions recorded below are final unless superseded by a later explicit owner decision. Do not ask again for a decision already recorded.

---

## Phase 4B Owner Decisions (O1–O6)

| Decision | Question | Status | Owner Wording | Date | Scope | Still Valid |
|----------|----------|--------|---------------|------|-------|-------------|
| O1 | Which provider host supplies genuine market observations? | OUTSTANDING | Not yet decided | — | Binance (api.binance.com) BTCUSDT /api/v3/klines AND Kraken (api.kraken.com) XBTUSDT /0/public/OHLC both reachable via fetch_page; genuine 140+ hourly bars acquired from both. Owner must confirm contractual access to at least one provider. See verification-runs/provider-terms-analysis.md for detailed terms analysis including Binance clarification from GitHub issue #521. | Yes |
| O2 | Accept or decline provider data-rights terms? | OUTSTANDING | Not yet decided | — | Provider data-governance (X4) must authorize research use, retention, redistribution. Binance: data.license@binance.com; Kraken: marketdata@kraken.com. Rights evidence fields: provider, instrument, grantee, scope, authorized_by, valid_from, valid_until. Binance contributor confirmed on GitHub issue #521 that non-commercial educational use is permitted under CC BY-NC-SA 4.0 without additional license. | Yes |
| O3 | Which authenticated time source(s) are trusted? | OUTSTANDING | Not yet decided | — | TimeNL NTS (nts.time.nl) reachable — stratum 1 servers ntppool1-4.time.nl, anycast any.time.nl; NTS-KE TCP 4460 + NTP UDP 123. Cloudflare HTTP 500; Meta NTS HTTP 403. Protocol exchange blocked in sandbox (no TLS key exporter in Python, port 4460 connection reset, chronyd requires root). Requires deployment environment. | Yes |
| O4 | Trust-policy format and evidence-path configuration | APPROVED | verification-runs/trust-policy.json, schema dy.external-evidence-policy@1, commit f241030 | 2026-12-08 | Trust policy file committed and bound to commit f241030; owner approval recorded | Yes |
| O5 | Reviewer appointment mechanism | APPROVED | verification-runs/reviewer-appointment.json, schema dy.reviewer-appointment@1, commit f241030 | 2026-12-08 | Reviewer appointment mechanism committed and bound to commit f241030; owner approval recorded | Yes |
| O6 | Phase B proceed/decline | AUTHORIZED | External engagement and spending authorized within approved project scope | 2026-12-08 | Owner may nominate X1 but not self-appoint X2–X9; contracts and legal terms still require separate owner approval | Yes |

---

## Deployment Authorization (O6)

**Status:** AUTHORIZED for infrastructure spending (Railway, Supabase, Vercel) within approved project scope.  
**Blocker:** Account credentials not available in this environment. Owner stated accounts are established but credentials were not provided.  
**Required from owner:** Railway API token or browser-based deployment access.  
**Browser-based deployment route:** Navigate to https://railway.com/new → "Deploy from GitHub repo" → select jamesrudh-arch/DY-TRADES → Railway auto-deploys → configure env vars via dashboard → generate domain.  
**Deployment configuration:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed at HEAD f241030. Verified locally (server starts, proxy forwards, paper-only enforced). Ready to deploy when credentials are provided.

---

## Phase 5 Safety Defects (O6-independent, paper-only)

All six safety defects verified as FIXED in code and covered by regression tests:

| Defect | Description | Fix Verified | Test Coverage |
|--------|-------------|--------------|---------------|
| 1 | Unsafe fill published without cash/fees/slippage check | `paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` |
| 2 | Missing execution notional validation post-fill | `paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` |
| 3 | Missing marked position/gross exposure check post-fill | `paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `test_post_fill_position_limit_rejects_and_preserved_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserved_state` |
| 4 | Client ID reserved before durable submission | `paper_journal.py:submit_checked` → `reserve_id=False`, `register_seen` after `_apply` succeeds | `test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent`, `test_database_failure_does_not_reserve_id` |
| 5 | Kill-switch publication not serialized | `paper_journal.py:set_kill_switch` → `_apply` transaction with lock, `emergency_stop()` before `_apply` | `test_kill_updates_policy_and_durable_state_atomically` |
| 6 | Failed stop write doesn't leave process stopped | `paper_journal.py:set_kill_switch` → `emergency_stop()` called before `_apply` | `test_failed_stop_persistence_blocks_pending_fills` |

---

## Phase 5 Authorization

**Status:** AUTHORIZED for paper-only engineering and safety remediation (per master mandate section 02).  
**Basis:** Owner has authorized continued Phase 4B closure work and Phase 5 engineering/remediation strictly within a paper-trading environment.  
**No live trading:** Paper-only enforced throughout.

---

## Phase 5 Prohibition

**Status:** Phase 5 live execution or real-money activity is PROHIBITED.  
**Basis:** Phase 5 paper-only remediation is authorized, but no live execution, real-money trading, broker orders, wallets, or financial exposure is permitted until separately authorized.

---

## PR #1 Merge

**Status:** Blocked. Requires all 9 Phase 4B acceptance gates to PASS with genuine external evidence, plus explicit owner merge authorization.  
**Basis:** External gates (independent_security_review, provider_observations, trusted_time, off_host_recovery, evidence_integrity) remain BLOCKED without external participant engagement X1–X9. O6 is authorized but external parties not yet engaged.  
**PR #1:** OPEN at f241030, mergeable=UNKNOWN, 0 reviews.

---

## Paper-Only Trading

**Status:** Enforced.  
**Basis:** `paper_only=True` hard default in `nexus_ai/execution.py`; `LiveNotArmed` raised on any live attempt; `live_trading_enabled=False` in `nexus_ai/risk.py`; paper journal rejects `intent.mode != 'PAPER'`.  
**Verified at runtime:** All /api/live/* endpoints return errors when called against running server.  
**No real-money execution:** No live order routing without explicit arm + risk approval. No real-funds testing until entire system completed and independently validated.

---

## External Engagement Contact Information (Confirmed)

| Participant | Role | Contact | Status |
|-------------|------|---------|--------|
| X1 | Reviewer appointer (OSTIF) | derek@ostif.org, contactus@ostif.org, helen@ostif.org | CONTACT INFO CONFIRMED; outreach draft prepared; NOT SENT (no email connector available from this agent) |
| X2 | Independent security reviewer | Via OSTIF appointment | NOT ENGAGED; X2 security review package prepared |
| X3 | Provider host (Binance) | api.binance.com | DATA ACQUIRED (140+ hourly bars); contractual access NOT confirmed |
| X3 | Provider host (Kraken) | api.kraken.com | DATA ACQUIRED (140+ hourly bars); contractual access NOT confirmed |
| X4 | Provider data-governance | Binance: data.license@binance.com; Kraken: marketdata@kraken.com | Engagement packages prepared; NOT CONTACTED (no email connector available) |
| X5 | Authenticated time (TimeNL NTS) | nts.time.nl (ntppool1-4.time.nl, any.time.nl) | REACHABLE (info page); protocol exchange pending (sandbox NTS-KE/NTP blocked) |
| X6 | Independent storage controller | TBD (AWS S3 Object Lock, GCS, IBM COS) | NOT ENGAGED |
| X7 | Recovery key custodian | TBD | NOT ENGAGED |
| X8 | Isolated recovery environment | TBD | NOT ENGAGED |
| X9 | Restoration witness | TBD (X2 or independent third party) | NOT ENGAGED |

---

## External Engagement Execution Log

| Participant | Action Taken | Result | Evidence | Blocker |
|-------------|-------------|--------|----------|---------|
| X1 (OSTIF) | Outreach draft prepared at verification-runs/ostif-outreach-draft.md | NOT SENT | Draft ready, contact verified (derek@ostif.org, contactus@ostif.org, helen@ostif.org; OSTIF open call active Dec 2026–Jan 2027) | No email connector available from this agent; owner must send |
| X2 (Security Reviewer) | X2 security review package prepared at verification-runs/x2-security-review-package.md | NOT ENGAGED | Package complete (scanner outputs, disposition, qualifications, envelope format) | X1 not yet appointed; cannot self-appoint |
| X3 (Binance) | Genuine market data acquired (140+ hourly BTCUSDT klines) | DATA ACQUIRED | verification-runs/evidence-bundle/binance_klines_raw.json, binance_ticker_24hr.json, binance_exchangeInfo.json | Contractual access NOT confirmed (O1 outstanding) |
| X3 (Kraken) | Genuine market data acquired (140+ hourly XBTUSDT OHLC) | DATA ACQUIRED | verification-runs/evidence-bundle/kraken_ohlc_raw.json | Contractual access NOT confirmed (O1 outstanding) |
| X4 (Binance data-governance) | Engagement package prepared at verification-runs/binance-data-rights-engagement-package.md | NOT CONTACTED | Package ready with contact data.license@binance.com | No email connector available; O2 outstanding |
| X4 (Kraken data-governance) | Engagement package prepared at verification-runs/kraken-data-rights-engagement-package.md | NOT CONTACTED | Package ready with contact marketdata@kraken.com | No email connector available; O2 outstanding |
| X5 (TimeNL NTS) | Info page reachable at https://nts.time.nl/ | REACHABLE (info page only) | NTS RFC 8915 stratum 1 servers documented | NTS-KE TCP 4460 + NTP UDP 123 blocked in sandbox; requires deployment environment |
| X6–X9 | Engagement specifications prepared at verification-runs/x1-x9-engagement-requests.md | NOT ENGAGED | Specifications complete for all participants | Dependent on X1–X5 engagement; O1–O3 outstanding |

## Prepared Materials (Owner Action Required)

| Material | File | Status |
|----------|------|--------|
| OSTIF outreach email draft | verification-runs/ostif-outreach-draft.md | PREPARED (NOT SENT — no email connector available from this agent) |
| Binance data-rights engagement package | verification-runs/binance-data-rights-engagement-package.md | PREPARED (NOT sent — no email connector available; O2 outstanding) |
| Kraken data-rights engagement package | verification-runs/kraken-data-rights-engagement-package.md | PREPARED (NOT sent — no email connector available; O2 outstanding) |
| Railway deployment alternatives analysis | verification-runs/railway-deployment-alternatives.md | COMPLETE (browser route confirmed; NTS-KE/NTP untested from sandbox) |
| X2 security review package | verification-runs/x2-security-review-package.md | COMPLETE (scanner outputs, disposition, qualifications, envelope format) |
| X1–X9 engagement requests | verification-runs/x1-x9-engagement-requests.md | COMPLETE (next actions for each participant) |
| Trust policy (commit f241030) | verification-runs/trust-policy.json | APPROVED (O4); placeholders for external keys |
| Reviewer appointment (commit f241030) | verification-runs/reviewer-appointment.json | APPROVED (O5); placeholders for external appointment |
| Bandit scanner output (durable) | verification-runs/evidence-bundle/bandit-current.json | DURABLE (31 LOW findings, dispositioned; 0 errors) |
| Semgrep scanner output (durable) | verification-runs/evidence-bundle/semgrep-current.json | DURABLE (0 findings, pinned rules v1.141.0) |
| Pinned Semgrep rules | verification-runs/semgrep-rules/ | DURABLE (commit 8eb1ac1e, digest 54b0830f... verified — refreshed locally 2026-12-31) |
| Unittest log (durable) | verification-runs/evidence-bundle/unittest-current.log | DURABLE (423 passed, 0 skipped, 0 failed — incl. real Chromium 158.0.8127.0 browser gate; sandbox enabled, web security intact) |
| Acceptance baseline (durable) | verification-runs/evidence-bundle/acceptance-baseline.json | DURABLE (head 1648a52; regression_browser_restart=PASS; security_scan=INDEPENDENT VERIFICATION REQUIRED; phase4b_complete=false) |
