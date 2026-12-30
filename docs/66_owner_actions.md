# DY-TRADES — Consolidated Owner Actions (Phase 4B closure + roadmap)

**Purpose:** one consolidated list of required owner actions, with exact requirements and
dependencies — not a review of the completed engineering. **Nothing here is fabricated.**
Nothing is sent, purchased or provisioned without the owner's explicit action.

**Status:** Phase 4B is NOT closed. This document lists everything still required and in
what order.

**Base:** PR #5, branch arena/74bfeb06-dy-trades → main, head `e5ad52b`.

---

## Blockers requiring the owner (in dependency order)

### A. Provider host selection + data rights — BLOCKS provider_observations, R5, R8

| Field | Detail |
|-------|--------|
| **Decision required** | O1: select the provider host — Binance (`api.binance.com`, `/api/v3/klines`, BTCUSDT) or Kraken (`api.kraken.com`, `/0/public/OHLC`, XBTUSDT). Owner must own or have authorized contractual access. |
| **Decision required** | O2: accept or decline the provider's data-rights terms (research use, retention, redistribution). |
| **What the owner must do** | (1) Record O1 in `verification-runs/o1-o3-owner-decisions.md`. (2) Obtain the signed rights envelope (X4) from the provider. (3) Re-acquire genuine raw provider observations from an authorized deployment environment — the local `binance_*.json`/`kraken_ohlc_raw.json` files were lost in the 2026-12-30 fresh clone (never committed — `verification-runs/` is gitignored). |
| **Why not done by agent** | Rights are contractual owner decisions; the agent cannot self-grant rights. Data rights depend on X4 (provider governance) and O1/O2. Raw observation receipts were lost and cannot be re-obtained from this sandbox (api.binance.com unreachable; api.kraken.com only via markdown-rendered fetch, not raw-receipt capture). |
| **Consequences of waiting** | provider_observations stays rights-pending; R5/R8 stay blocked; cross_system cannot close; Phase 4B cannot close. |

### B. Independent security reviewer — BLOCKS independent_security_review, risk_kill_switch, security_scan (adjudication), cross_system

| Field | Detail |
|-------|--------|
| **Decision required** | Nominate and engage X1 (reviewer appointer). OSTIF is the documented candidate (`verification-runs/ostif-outreach-draft.md`, derek@ostif.org / contactus@ostif.org / helen@ostif.org). |
| **What the owner must do** | Send the outreach email (NOT sent by this agent — no email connector). Record the X1 signed appointment (`verification-runs/reviewer-appointment.json` — placeholders NOT filled). X2 then verifies independence, issues COI disclosure + Ed25519 key (separate custody), and signs the `security_review` envelope bound to `e5ad52b`. |
| **What the owner must NOT do** | Fill the reviewer-appointment/trust-policy placeholders. Self-appoint or self-sign. Declare the security_scan gate PASS merely because docs are complete. |
| **Consequences of waiting** | independent_security_review, risk_kill_switch (residual-risk sign-off), security_scan adjudication all stay `BLOCKED — EXTERNAL INPUT REQUIRED`. |

### C. Authenticated time source — BLOCKS trusted_time, cross_system

| Field | Detail |
|-------|--------|
| **Decision required** | O3: select the time source (TimeNL NTS RFC 8915, or an approved RFC 3161 TSA). Document the selection in `verification-runs/o1-o3-owner-decisions.md`. |
| **What the owner must do** | Run NTS-KE exchange (TCP 4460) + authenticated NTP (UDP 123) from a deployment environment with NTS-KE access. Verify identity, authentication, timestamp, cert/trust chain, receipt integrity, deviation, freshness (`scripts/clock_diagnostics.py` is untrusted Date-header checks — not trusted time). |
| **What the owner must NOT do** | Treat local wall clock / HTTPS Date headers as trusted time. Fabricate a receipt. |

### D. Off-host recovery infrastructure — BLOCKS off_host_recovery, evidence_integrity

| Field | Detail |
|-------|--------|
| **Decision required** | O7-like owner-provisioning: independent storage (X6), key custodian (X7), isolated recovery environment (X8), restoration witness (X9) |
| **What the owner must do** | Provision encrypted, retention-locked independent storage; confirm key custody separation; provision an isolated recovery host; designate an independent witness. |
| **What the owner must NOT do** | Treat a local SQLite backup or public GitHub as an independent off-host destination. Fabricate an isolation or witness record. No paid storage without explicit approval. |
| **Consequences of waiting** | off_host_recovery and evidence_integrity stay blocked; Phase 4B cannot close. |

### E. Deployment target — BLOCKS production/staging deployment, R12, R10 final integration

| Field | Detail |
|-------|--------|
| **Decision required** | O8-like owner decision: keep the documented Railway path (browser-based `railway.com/new`, Railway volume, `railway.toml` undeleted) OR explicitly authorize a non-Railway path (e.g. Vercel — currently connected but EMPTY with no projects) |
| **What the owner must do** | Either complete browser-based Railway deployment OR explicitly approve another path (Vercel, other). Do not let the agent decide. |
| **What the owner must NOT do** | Trigger `railway config apply` or any production deployment without explicit approval. Do not delete `railway.toml` before the replacement is accepted. |
| **Consequences of waiting** | R12 (release/handover) and full-system final integration remain blocked. |

### F. iPhone control centre visual evidence — BLOCKS R9 close-out

| Field | Detail |
|-------|--------|
| **Decision required** | Owner authorizes a real iPhone (or iPhone-equivalent capture path) for the R9 visual evidence |
| **What the owner must do** | Provide a physical device or authorize an authorized device-capture path. Capture viewport evidence for: Command overview, Global market observatory, Research desk, Strategy laboratory, Paper trading terminal, Portfolio/risk centre, Connections. |
| **What the owner must NOT do** | Accept generated/mock screenshots as physical-device proof (never fabricated). |

---

## What is ready to go the moment the owner unblocks

- The O1/O2/O3 documents at `verification-runs/o1-o3-owner-decisions.md` and `verification-runs/provider-terms-analysis.md` are already drafted with Binance clarification evidence (GitHub issue #521).
- The X1/X2 package is drafted at `docs/37_phase4b_independent_security_review_engagement.md` and the outreach draft is at `verification-runs/ostif-outreach-draft.md` (NOT sent).
- The local kill-switch isolated exercise is 14/14 PASS (this session, see `docs/65_milestone_register.md` §C).
- The local off-host recovery drill (SQLite backup/restore) is PASS (engineering evidence only — no independent storage yet).

---

## Exact required input from the owner (in order)

1. O1: provider selection (Binance or Kraken)
2. O2: data-rights accept/decline
3. O3: time-source selection (TimeNL NTS or approved alternative)
4. O4/O5 formal approval (currently CONFIGURED, not formally approved)
5. X1 engagement: send OSTIF outreach email (or select alternative appointer)
6. X6–X9 provisioning: independent storage, key custodian, isolated host, witness
7. Deployment target: Railway (documented) or approved alternative
8. Physical-device authorization for R9 visual evidence (or explicit exception)

**Phase 4B will then be re-evaluated by the authorised reviewer (X1/X2) and the
machine-readable acceptance record (`scripts/phase4b_acceptance.py`) re-run against
the evidence bound to `e5ad52b`.**
