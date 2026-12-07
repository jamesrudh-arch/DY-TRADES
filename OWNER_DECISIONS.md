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
| O6 | Proceed to Phase B external participant engagement? | NOT AUTHORIZED | External spending and contractual commitments NOT authorized | — | Owner may nominate X1 but not self-appoint X2–X9 | Yes |

---

## Phase 5 Authorization

**Status:** Prohibited.  
**Basis:** Phase 5 is explicitly blocked until Phase 4B genuinely closes (all 9 acceptance gates PASS + PR #1 merged + explicit owner authorization).  
**No Phase 5 code exists.** Zero matches across nexus_ai/, scripts/, tests/.  
**Owner authorization required:** Explicit owner authorization needed before any Phase 5 work may begin.

---

## Paper-Only Trading

**Status:** Enforced.  
**Basis:** paper_only=True hard default in nexus_ai/execution.py; LiveNotArmed raised on any live attempt; live_trading_enabled=False in nexus_ai/risk.py.  
**No real-money execution:** No live order routing without explicit arm + risk approval. No real-funds testing until entire system completed and independently validated.
