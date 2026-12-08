# DY-TRADES / NEXUS-AI — Owner Decision Log

**Source of truth:** All decisions recorded below are final unless superseded by a later explicit owner decision. Do not ask again for a decision already recorded.

---

## Phase 4B Owner Decisions (O1–O6)

| Decision | Question | Status | Owner Wording | Date | Scope | Still Valid |
|----------|----------|--------|---------------|------|-------|-------------|
| O1 | Which provider host supplies genuine market observations? | PENDING | Binance BTCUSDT selected conditionally | — | Contractual access to api.binance.com for BTCUSDT /api/v3/klines; research eligibility must be confirmed | Yes (conditional) |
| O2 | Accept or decline provider data-rights terms? | PENDING | Not yet decided | — | Actual provider terms from X4 covering research, retention, redistribution; valid_from <= now < valid_until | Yes |
| O3 | Which authenticated time source(s) are trusted? | PENDING | Cloudflare (time.cloudflare.com) and Netnod (nts.netnod.se) selected conditionally | — | NTS RFC 8915 authenticated UTC; offset within bound; multiple sources for disagreement detection | Yes (conditional) |
| O4 | Trust-policy format and evidence-path configuration | APPROVED | verification-runs/trust-policy.json, verification-runs/evidence-bundle/, schema dy.external-evidence-policy@1 | 2026-12-07 | Local configuration only; committed at HEAD 1f411416 | Yes |
| O5 | Reviewer appointment mechanism | APPROVED | Signed appointment record at verification-runs/reviewer-appointment.json | 2026-12-07 | Local mechanism; committed at HEAD 1f411416; owner may not self-appoint reviewer | Yes |
| O6 | Proceed to Phase B external participant engagement? | AUTHORIZED | External engagement and spending authorized within approved project scope | 2026-12-08 | Owner may nominate X1 but not self-appoint X2–X9; contracts and legal terms still require separate owner approval | Yes |

---

## Deployment Authorization (O6)

**Status:** AUTHORIZED for infrastructure spending (Railway, Supabase, Vercel) within approved project scope.  
**Blocker:** Account credentials not available in this environment. Owner stated accounts are established but credentials were not provided.  
**Required from owner:** Railway API token or browser-based deployment access.  
**Deployment configuration:** Dockerfile, Procfile, deploy_proxy.py, requirements.txt committed at HEAD dd14fe4. Verified locally (server starts, proxy forwards, paper-only enforced). Ready to deploy when credentials are provided.

---

## Phase 5 Safety Defects (O6-independent, paper-only)

All six safety defects verified as FIXED in code and covered by regression tests:

| Defect | Description | Fix Verified | Test Coverage |
|--------|-------------|--------------|---------------|
| 1 | Unsafe fill published without cash/fees/slippage check | `paper_journal.py:_validate_filled_state` → `POST_FILL_INSUFFICIENT_CASH` | `test_slippage_and_fee_cannot_overdraw_account`, `test_pending_fill_rechecks_cash_on_copy` |
| 2 | Missing execution notional validation post-fill | `paper_journal.py:_validate_filled_state` → `POST_FILL_ORDER_NOTIONAL_LIMIT` | `test_actual_execution_notional_respects_limit`, `test_post_fill_rejection_preserves_durable_account_state` |
| 3 | Missing marked position/gross exposure check post-fill | `paper_journal.py:_validate_filled_state` → `POST_FILL_POSITION_LIMIT`, `POST_FILL_GROSS_EXPOSURE_LIMIT` | `test_post_fill_position_limit_rejects_and_preserves_state`, `test_post_fill_gross_exposure_limit_rejects_and_preserves_state` |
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

---

## Paper-Only Trading

**Status:** Enforced.  
**Basis:** `paper_only=True` hard default in `nexus_ai/execution.py`; `LiveNotArmed` raised on any live attempt; `live_trading_enabled=False` in `nexus_ai/risk.py`; paper journal rejects `intent.mode != 'PAPER'`.  
**Verified at runtime:** All /api/live/* endpoints return errors when called against running server.  
**No real-money execution:** No live order routing without explicit arm + risk approval. No real-funds testing until entire system completed and independently validated.
