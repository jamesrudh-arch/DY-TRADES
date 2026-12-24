# DY-TRADES / NEXUS-AI — Changelog

**Format:** Meaningful changes and milestone transitions.  
**Branch:** arena/74bfeb06-dy-trades

---

## Unreleased

- Phase 1B/Run 1B — Supabase full-move close-out (persistence migration):
  - Restored honest local mode: `Store` writes to Supabase when `SUPABASE_DB_URL` is configured, otherwise to the outbox working set, reporting pending/not-ok migrations and durability honestly.
  - `nexus_ai/store.py`: journal reads (`paper_events`, `paper_events_latest`, `orders_rows`, `heartbeat_latest`) read the durable Postgres backend in pg mode, the outbox working set in local mode; `heartbeat()` routes through the queue+replay path.
  - `scripts/paper_recovery.py` `verify()`: outbox-only by contract.
  - `tests/test_run1b_store_pg.py`: in-memory contract fake (not Postgres) — migrations idempotence, writes replay + read-back, listings, journal round-trip/restore.
  - `tests/test_run1b_migrations_setup.py`: DDL parse + idempotent apply + uniqueness DDL contracts.

- Persistent project memory files created: PROJECT_STATE.md, ROADMAP.md, REQUIREMENTS_TRACEABILITY.md, OWNER_DECISIONS.md, RISK_REGISTER.md, DEPENDENCIES.md, TEST_EVIDENCE_INDEX.md, VISUAL_EVIDENCE_INDEX.md, CHANGELOG.md, EXECUTION_LOG.md
- Post-fill exposure regression tests added to tests/test_paper_post_fill_safety.py:
  - test_post_fill_position_limit_rejects_and_preserves_state — POST_FILL_POSITION_LIMIT via _validate_filled_state
  - test_post_fill_gross_exposure_limit_rejects_and_preserves_state — POST_FILL_GROSS_EXPOSURE_LIMIT via _validate_filled_state
  - test_post_fill_rejection_preserves_durable_account_state — post-fill rejection preserves durable account state
- Deployment infrastructure added:
  - Dockerfile — Railway deployment (python:3.11-slim, deploy_proxy.py sidecar)
  - deploy_proxy.py — binds 0.0.0.0:$PORT → 127.0.0.1:8000, preserves unchanged application code
  - requirements.txt — stdlib only, no third-party runtime dependencies
  - Procfile — Railway process definition

## 2026-12-07 — Phase 4B Documentation and Configuration

### Added
- docs/35–37: Phase 4B external acceptance execution package, external participant engagement plan, independent security review engagement
- docs/48–62: Owner decision package, provider comparison, data-rights requirements, time source comparison, trust-policy template, reviewer-appointment template, X1–X9 readiness matrix, evidence directory structure, acceptance execution checklist, PR #1 merge-readiness checklist, acceptance command reference, owner decision interface, X1–X9 engagement specifications, execution readiness report, owner decision completion package
- verification-runs/trust-policy.json.template, reviewer-appointment.json.template, evidence-bundle/README.md, 7 category data templates
- verification-runs/trust-policy.json (O4 approved skeleton, commit-bound to 5624c91)
- verification-runs/reviewer-appointment.json (O5 approved skeleton, commit-bound to 5624c91)
- .gitignore narrow exceptions for trust-policy.json and reviewer-appointment.json

### Changed
- docs/40–47: Updated commit references from f46133a to 3bbb213
- docs/41, docs/42: Fixed test-count discrepancy (2 skipped → 0 skipped with Chromium; 1 skipped without)

## Engineering Freeze

**Last implementation commit:** 785e74994df165b537203ad66a4fc6c667fcf16d  
**All subsequent commits:** Documentation, tests, and deployment configuration only; no application code modified

## Deployment Configuration (HEAD dd14fe4)

| File | Purpose | Verified |
|------|---------|----------|
| Dockerfile | Railway deployment; python:3.11-slim; binds 127.0.0.1:8000 internally | Not built (Docker unavailable) |
| deploy_proxy.py | Binds 0.0.0.0:$PORT → 127.0.0.1:8000; infrastructure only, no application code changes | PASS (runtime test on PORT=9991) |
| Procfile | Railway web and worker process definitions | Not tested (Railway unavailable) |
| requirements.txt | Stdlib only; no third-party runtime dependencies | PASS |

## Deployment Status

**Not deployed.** Blocked by:
1. Railway CLI cannot be installed (sandbox egress blocks GitHub release download; not on PyPI)
2. Docker not installed (cannot build container image locally)
3. No deployment credentials available (owner stated accounts established but credentials not provided)
4. No connected apps (no GitHub, Railway, or other connectors)
