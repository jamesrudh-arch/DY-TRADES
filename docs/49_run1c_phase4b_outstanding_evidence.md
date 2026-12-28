# Run 1C vs Phase 4B — Outstanding-Evidence Register

**Branch:** `arena/74bfeb06-dy-trades` · **Commit:** current PR #5 head (verified by run [52383660121](https://github.com/jamesrudh-arch/DY-TRADES/actions/runs/52383660121)) · **Date:** 2026-12-28 (UTC)
**Status:** Run 1C browser gate CLOSED (local + GitHub-hosted, PASS); Phase 4B remains BLOCKED on external evidence. No acceptance claimed.
**Scope discipline:** This register separates the parts this Arena session CAN generate (locally, honestly) from the parts it CANNOT (external, independent, owner-controlled). Nothing in this file is a substitute for the external gates.

Legend:

- **Arena-generatable** = the evidence can be produced locally, in this sandbox.
- **Owner-supplied** = only the owner/an external party can produce the evidence.
- **PASS/FAIL/BLOCKED/UNVERIFIED** — never count missing evidence as PASS.

---

## 1. Local (Arena-generatable) evidence — all generated and recorded

| # | Requirement | Existing evidence (commit) | Status |
|---|---|---|---|
| L1 | Reproducible real Chromium (pinned, verified, sandboxed, web security intact) | `scripts/provision_browser.sh`; Chromium 158.0.8127.0 at `.venv/browser/chromium`; browser test PASS (sandbox on, web security on, 0 page errors) | **PASS (local)** |
| L2 | Full regression suite | 423 tests, 0 skipped (incl. 2 real-PG + 9 real-PG ladder + jsdom + restart) | **PASS (local + GitHub-hosted, run 52383660121)** |
| L3 | Security scans | Bandit 30 LOW (24 pre-existing app/acceptance-runner findings + 6 new CI tooling scripts; all LOW, 0 errors); Semgrep 0 findings / 0 errors / 0 skipped rules (pinned ref, digest-verified) | **PASS (local + GitHub-hosted)** |
| L4 | Paper-only safety suite | test_nexus 33/33 · test_phase4 19/19 · test_risk_kill_switch 10/10 — invariants intact (execution.py:49, risk.py:24, engine.py:47, server.py:385-394) | **PASS (local)** |
| L5 | Production infrastructure route matrix | test_production_infrastructure 34/34 (in-memory contract + readiness semantics) | **PASS (local)** |
| L6 | Real-PostgreSQL durable stack (local) | `tests/real_pg.py` (pinned `embedded-postgres==18.6.3`, tmp data dir, loopback-only, temp port, disposable creds, binary-verified, clean shutdown); 9-test ladder + 2 idempotency tests, all real | **PASS (local)** |
| L7 | Font licence + attribution | `static/fonts/OFL.txt` (SIL Open Font License 1.1); `ATTRIBUTION.md` (copyright 2024 The Geist Project Authors, SHA-256 table, source packages); coverage in `docs/40_runtime_dependencies_and_licences.md` | **PASS (local)** |
| L8 | Dashboard self-hosted fonts + CSP | Self-hosted fonts (7 woff2, no Google Fonts), CSP `font-src 'self'` only, `_is_font_path()` allowlist, dev unlock probes probed feed with same contract as production login | **PASS (local)** |
| L9 | Screenshot: actual app in Chromium, fonts loaded | `verification-runs/font-screenshot/dashboard.png` — Chromium 158.0.8127.0, `document.fonts.check` → Geist + Geist Mono faces loaded, 0 external font requests, 0 unexpected console errors, sandbox on | **PASS (local)** |
| L10 | Real Chromium browser gate (GitHub-hosted) | run 52383660121 at the current PR head: `regression=PASS tests_exit=0`, `semgrep_exit=0`, `bandit_exit=1` (30 LOW, expected); artifact `dy-trades-acceptance-fd03624262c3d47e49bb56bbc4f979948637482e` (id 18087506674, sha256:404afd397c9d..., retention 90d) | **PASS (GitHub-hosted)** |
| L11 | Machine-generated evidence (GitHub-hosted) | `junit.xml` (423 tests from real log), `dashboard.png` (locked dashboard, Chromium 158.0.8127.0), `manifest.json` (artifact hashes, sources, toolchain, acceptance schema/status) — built + uploaded by the workflow on every run | **PASS (GitHub-hosted)** |
| L12 | Independent security review package | `docs/64_independent_security_review_package.md` — threat model, architecture, bandit-disposition table, handoff; explicitly NOT a sign-off | **HANDBOUND TO EXTERNAL REVIEWER** |

## 2. Run 1C — status

**Run 1C browser gate is CLOSED — PASS (local).** Run 1C itself is NOT acceptance: Run 1C "acceptance" still requires the full Phase 4B chain below (no separate Run 1C acceptance is claimed by this session). The browser gate is no longer a blocker; nothing here closes Run 1C.

## 3. Phase 4B gates — status by required evidence class

| Gate | Status | Existing evidence (local) | Missing evidence | Arena-generatable? | Owner-supplied? | Precise action |
|------|--------|---------------------------|------------------|--------------------|-----------------|----------------|
| `regression_browser_restart` | **PASS** | `scripts/phase4b_acceptance.py` run 52383660121 (423 tests, 0 skips); GitHub-hosted run 52383660121 (`PASS regression=PASS tests_exit=0`, the current PR head) | — (acceptance runner output at the current PR head + GitHub-hosted artifact) | Yes (local + GitHub-hosted) | No | None — record the evidence; do NOT promote it to external acceptance |
| `security_scan` | **INDEPENDENT VERIFICATION REQUIRED** | Bandit 30 LOW (all dispositioned — 14 pre-existing app findings + CI tooling scripts; see `docs/64_independent_security_review_package.md` §12); Semgrep 0 findings, rules pinned + digest-verified | Independent security reviewer attestation (X2) | Partial (scan output only) | Yes (external reviewer) | Owner selects X2 (independent reviewer), engagement per `docs/37`; reviewer evidence must land in `docs/46` Phase C |
| `independent_security_review` | **INDEPENDENT VERIFICATION REQUIRED** | — | Reviewer appointment + sign-off bound to commit 4acae37 | **No** | Yes (external reviewer + appointer X1/X2) | **Owner action:** contract X1/X2, obtain evidence |
| `provider_observations` | **INDEPENDENT VERIFICATION REQUIRED** | — | Genuine provider data + receipts, e.g. BTCUSDT/XBTUSDT hourly bars + TLS-verified observations | **No** (no provider egress in this sandbox) | Yes (X3/X4) | **Owner action:** select providers (O1/O2), accept terms, obtain evidence per `docs/35` |
| `trusted_time` | **INDEPENDENT VERIFICATION REQUIRED** | Local untrusted clock diagnostics only | NTS (RFC 8915) or RFC 3161 TSA authenticated-time receipts | **No** | Yes (X5) | **Owner action:** select time service (O3), obtain receipts |
| `off_host_recovery` | **INDEPENDENT VERIFICATION REQUIRED** | Synthetic separate-runner fixtures only (GitHub Actions `isolated-recovery-fixtures` job) | Restore on isolated host with receipts | **No** (no separate host/network in this sandbox) | Yes (X8/X9) | **Owner action:** provision isolated recovery environment; run drill per `docs/35` |
| `risk_kill_switch` | **INDEPENDENT VERIFICATION REQUIRED** | Local tests 10/10; source invariants intact | Independent control review of local risk gate | Partial (local) | Yes (external control owner) | **Owner action:** independent control owner review |
| `cross_system` | **INDEPENDENT VERIFICATION REQUIRED** | — | Full independent chain (reviewer + time + storage + recovery + provider) | **No** | Yes (chain) | **Owner action:** no action; wait for Phase B/C to complete |
| `evidence_integrity` | **INDEPENDENT VERIFICATION REQUIRED** | Local artifacts hashed (bandit/semgrep/unittest) via acceptance runner | External storage + anchor evidence (X6) | **No** | Yes (X6) | **Owner action:** provision independent storage controller; anchor the evidence |

## 4. Production deployment — owner-controlled (not session-generatable)

| Item | Status | Arena-generatable? | Owner-supplied? | Precise action |
|------|--------|--------------------|-----------------|----------------|
| Supabase project creation + Supabase keys | NOT DONE — never touched | **No** | **Yes** | Owner creates the Supabase project; sets `SUPABASE_DB_URL` (Session-mode port 5432, never transaction port 6543); sets `DY_OWNER_*` secrets |
| Railway service creation + secrets + smoke | NOT DONE — never touched | **No** | **Yes** | Owner creates Railway service; sets Railway variables; preserves legacy `railway.toml` until owner accepts the replacement (do NOT run `railway config apply` without approval) |
| Migrations applied to production | NOT DONE | **No** | **Yes** | Owner runs `python -m nexus_ai.migrations` against Supabase; verified read-only reporting at `/api/ready` |
| Owner setup page completion | NOT DONE | **No** (server-side, needs owner creds) | **Yes** | Owner completes `/setup` once (email + password hash + optional TOTP secret); secrets stay in Railway variables |
| Deployment claim / go-live sign-off | NOT DONE | **No** | **Yes** | Owner signs off; no deployment claim is made by this session |

## 5. Explicit separation (hard rules)

1. **Run 1C ≠ Phase 4B acceptance.** Run 1C's browser gate closing locally is an evidence-completeness signal, not an acceptance. Phase 4B acceptance remains `BLOCKED` on external evidence and is never closed by this session.
2. **Nothing is marked PASS just because it is green locally.** The acceptance runner classifies Arena-generated evidence as `INDEPENDENT VERIFICATION REQUIRED` — that is the honest default.
3. **No skips are hidden.** Real-PG tests (2 idempotency + 9 ladder) now run for real via pinned embedded PostgreSQL; the suite runs with **0 skipped** under the canonical acceptance env.
4. **No historical docs are altered.** Prior evidence docs are kept as-positioned; this file supersedes only the register expectations with the current commit.
5. **No production infrastructure is created, altered or deployed** without explicit owner approval (Supabase, Railway, `railway config apply`).
