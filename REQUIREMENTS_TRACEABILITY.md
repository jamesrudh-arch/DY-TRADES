# DY-TRADES / NEXUS-AI — Requirements Traceability Register

**Format:** Every requirement mapped to design, code, test, evidence, and status.  
**Status values:** PROPOSED, IMPLEMENTED, UNIT-TESTED, INTEGRATION-TESTED, SANDBOX-VERIFIED, VISUALLY-VERIFIED, BLOCKED, UNVERIFIED, PASS, FAIL, DEFERRED  
**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 1f411416f3686831e41198914a8335386d3ca149

---

## Phase 4B Acceptance Gates (Contract: phase4b_acceptance.json)

| Req ID | Requirement | Design | Code | Test | Evidence | Status | Blocker |
|--------|-------------|--------|------|------|----------|--------|---------|
| security_scan | Complete security scan; no unresolved high/critical; remaining findings independently adjudicated | scripts/external_evidence.py | scripts/phase4b_acceptance.py | Bandit, Semgrep | bandit.json, independent reviewer record | BLOCKED | X2 not engaged; Semgrep unavailable in sandbox |
| independent_security_review | Independent reviewer assesses application security and findings | scripts/external_evidence.py | scripts/phase4b_acceptance.py | — | reviewer.envelope.json + reviewer.data.json | BLOCKED | X2 not appointed; O6 not authorized |
| provider_observations | Genuine provider observations, endpoint identity, data rights, timestamps, freshness, receipts | nexus_ai/real_data.py, nexus_ai/backfill.py | scripts/phase4b_acceptance.py | — | provider.envelope.json + provider.data.json | BLOCKED | X3 not engaged; O1 not confirmed; sandbox egress blocked |
| trusted_time | Authenticated synchronization, source provenance, clock accuracy, freshness | scripts/external_evidence.py | scripts/phase4b_acceptance.py | — | time.envelope.json + time.data.json | BLOCKED | X5 not engaged; O3 not verified |
| off_host_recovery | Recovery point transferred to independent destination, restored on isolated host | scripts/external_evidence.py | scripts/phase4b_acceptance.py | — | recovery.envelope.json + recovery.data.json | BLOCKED | X6–X9 not engaged |
| evidence_integrity | Evidence binds to exact evaluated commit; integrity and independent origin review | scripts/external_evidence.py | scripts/phase4b_acceptance.py | — | manifest.json + independent evidence record | BLOCKED | X6 trust anchor not established |
| regression_browser_restart | Full regression suite passes without skips including actual sandboxed browser | — | — | unittest + Chromium | unittest.log | PASS | None |
| risk_kill_switch | Deterministic risk and durable kill-switch protections pass required tests | nexus_ai/risk.py, nexus_ai/execution.py | — | Risk/kill-switch tests | unittest.log + independent review record | BLOCKED | X2 independent assessment required |
| cross_system | Acquisition, provenance, time, risk, failure handling and recovery interoperate | — | — | Cross-system integration tests | Cross-system integration report | BLOCKED | All external gates must pass first |

---

## Phase 4B Owner Decisions

| Req ID | Requirement | Design | Code | Test | Evidence | Status | Owner Decision |
|--------|-------------|--------|------|------|----------|--------|----------------|
| O1 | Provider host selection | docs/49 | — | — | Contractual access evidence | BLOCKED | Owner: Binance BTCUSDT conditional |
| O2 | Data-rights accept/decline | docs/50 | — | — | Rights evidence from X4 | BLOCKED | Owner: pending provider terms |
| O3 | Authenticated time source selection | docs/51 | — | — | NTS verification from deployment | BLOCKED | Owner: Cloudflare + Netnod conditional |
| O4 | Trust-policy format/paths | docs/52 | scripts/external_evidence.py | load_policy validation | verification-runs/trust-policy.json | PASS | Owner: APPROVED |
| O5 | Reviewer appointment mechanism | docs/53 | scripts/external_evidence.py | _verify_envelope validation | verification-runs/reviewer-appointment.json | PASS | Owner: APPROVED |
| O6 | Proceed/decline Phase B | docs/59, docs/62 | — | — | Authorization record | BLOCKED | Owner: NOT AUTHORIZED |

---

## Internal Quality Results (Preserved — No Re-Audit Without Change Evidence)

| Check | Tool | Result | Status | Evidence Location |
|-------|------|--------|--------|-------------------|
| Unit tests | unittest | 347 passed, 0 skipped, 0 failures (Chromium 143.0.7499.0) | PASS | docs/evidence/phase4b-continuation/ |
| Unit tests (no Chromium) | unittest | 347 passed, 1 skipped | PASS | docs/evidence/phase4b-continuation/ |
| Security scan | Bandit | 9 LOW findings, all dispositioned, unsuppressed | PASS | docs/33_phase4b_scanner_findings_disposition.md |
| Dependency scan | npm audit | 0 vulnerabilities | PASS | — |
| Code validation | make check | compileall, node --check, json.tool PASS | PASS | — |
| Paper-only enforcement | Source inspection | paper_only=True, LiveNotArmed, live_trading_enabled=False | PASS | nexus_ai/execution.py, nexus_ai/risk.py |
| Phase 5 code absence | grep across nexus_ai/, scripts/, tests/ | Zero matches | PASS | — |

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
