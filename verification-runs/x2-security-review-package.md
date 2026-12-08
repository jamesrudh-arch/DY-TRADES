# X2 Independent Security Review Package

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**Tested implementation commit:** f241030158eff117c9d438346b1695bf3854aa6d  
**Documentation/evidence commit:** 079e378acd6b1c54df00d4357f5382ea11829485  
**Package date:** 2026-12-08 (UTC)  
**Status:** Prepared for X1 appointer to engage X2 independent security reviewer  
**Schema:** dy.external-evidence-envelope@1 / dy.external-evidence-policy@1

---

## 1. Purpose

This package provides everything an independent security reviewer (X2) needs to assess the DY-TRADES Phase 4B acceptance work and produce a signed `security_review` evidence envelope bound to commit `f241030...`. It is designed to be handed to X1 (reviewer appointer, e.g. OSTIF) who appoints X2.

No reviewer has been appointed. No envelope has been signed. No external engagement has occurred.

---

## 2. Evaluated Commit and Scope

| Item | Value |
|------|-------|
| Repository | https://github.com/jamesrudh-arch/DY-TRADES |
| Branch | arena/74bfeb06-dy-trades |
| Tested implementation commit | f241030158eff117c9d438346b1695bf3854aa6d |
| Base commit (main) | 8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab |
| Code under review | `nexus_ai/`, `scripts/`, `static/` at commit f241030 |
| Application domain | Paper-only trading/research application; live execution and model promotion disabled |

**Commit binding verified:**
- `verification-runs/trust-policy.json`: `"commit": "f241030..."` ✅
- `verification-runs/reviewer-appointment.json`: `"evaluated_commit": "f241030..."` and `"appointment.commit_bound": "f241030..."` ✅

---

## 3. Scanner Outputs (Durable, Reproducible)

All scanner outputs are committed to the workspace and reproducible from a clean checkout.

### 3.1 Bandit 1.9.4 — 9 findings, all LOW

**File:** `verification-runs/evidence-bundle/bandit-current.json`  
**Command:** `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json -o bandit-current.json -q`  
**Exit code:** 1 (findings present, all LOW)  
**Metrics:** 9 findings, 0 errors, 0 skipped, 9110 LOC scanned

| # | Tool | ID | Location | Severity | Confidence | Finding | Classification | Justification |
|---|------|-----|----------|----------|------------|---------|----------------|---------------|
| 1 | Bandit | B311 | `nexus_ai/market_data.py:145` | LOW | HIGH | `random.Random` seeded from SHA-256 for `ReplayFeed.bars` | False Positive | Deterministic synthetic replay fixture. Output is pinned by `test_deterministic_replay_and_bootstrap_baseline`. Not used for keys, nonces, signatures, or market decisions. No secret material on this path. |
| 2 | Bandit | B311 | `nexus_ai/stat_validation.py:116` | LOW | HIGH | `random.Random` for circular-block bootstrap | False Positive | Statistical bootstrap resampling, not authentication or secret generation. Predictability is a documented limitation of the interval method, not a vulnerability. |
| 3 | Bandit | B105 | `nexus_ai/portfolio.py:358` | LOW | MEDIUM | `"pass": False` flagged as possible hardcoded password | False Positive | Boolean gate result key, not a credential. The string `"False"` is a JSON gate field consumed by the orchestrator; Bandit's heuristic cannot distinguish it from a password. |
| 4 | Bandit | B105 | `nexus_ai/portfolio.py:366` | LOW | MEDIUM | `"pass": False` flagged as possible hardcoded password | False Positive | Same as #3 (overflow-error branch). |
| 5 | Bandit | B105 | `nexus_ai/verification.py:124` | LOW | MEDIUM | `"pass": False` flagged as possible hardcoded password | False Positive | Boolean gate result for missing/malformed portfolio context; changed from `True` to `False` precisely so an unassessed portfolio cannot qualify. |
| 6 | Bandit | B105 | `nexus_ai/verification.py:133` | LOW | MEDIUM | `"pass": None` flagged as possible hardcoded password | False Positive | `None` denotes a pending risk gate, not a positive verdict; the engine paper-order path calls `risk.evaluate` separately and places no order without approval. |
| 7 | Bandit | B404 | `scripts/phase4b_acceptance.py:14` | LOW | HIGH | `import subprocess` | Accepted Residual Risk | The acceptance evaluator is a subprocess orchestrator for Git, Bandit, Semgrep, and unittest. Fixed argv lists, `shell=False`, allowlisted child environments, fixed resolved interpreters. |
| 8 | Bandit | B603 | `scripts/phase4b_acceptance.py:68` | LOW | HIGH | `subprocess.check_output` (Git commit binding) | Accepted Residual Risk | Fixed `/usr/bin/git` (identity-validated: regular, executable, root-owned, not a symlink; never resolved via PATH or `GIT_*`), fixed argv, stripped child environment, `stderr=DEVNULL`. |
| 9 | Bandit | B603 | `scripts/phase4b_acceptance.py:177` | LOW | HIGH | `subprocess.run` (test runner / scanner children) | Accepted Residual Risk | Fixed interpreter (`CHECK_PYTHON` / `SEMGREP_PYTHON`), isolated `-I` mode, allowlisted environment, output path as single argument, no shell. |

**Full disposition:** `docs/33_phase4b_scanner_findings_disposition.md`  
**No findings suppressed.** No `nosec` comments. No scanner exclusions.

### 3.2 Semgrep 1.141.0 — 0 findings

**File:** `verification-runs/evidence-bundle/semgrep-current.json`  
**Command:** `.venv/semgrep/bin/python -I -c 'from semgrep.console_scripts.entrypoint import main; main()' scan --error --metrics=off --disable-version-check --config <rules>/python/lang/security --config <rules>/python/requests/security --config <rules>/javascript/browser/security --json --output semgrep-current.json nexus_ai scripts static`  
**Rules directory:** `verification-rules/` (pinned copy of semgrep/semgrep-rules commit `8eb1ac1eaf0926a8b0434a68552f74edcda40db4`)  
**Rules digest:** `54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3` (verified against acceptance script's `rules_digest()`)  
**Exit code:** 0 (no findings)  
**Target coverage:** `nexus_ai/`, `scripts/`, `static/`

---

## 4. Reproduction Instructions

The reviewer can reproduce all scanner results from a clean checkout at commit `f241030`:

```bash
# Bandit
.venv/bin/python -I -m bandit -r nexus_ai scripts -f json -o bandit.json -q
# Expected: exit 1, 9 LOW findings, 0 errors

# Semgrep (requires DY_SEMGREP_RULES pointing to pinned rules)
.venv/semgrep/bin/python -I -c 'from semgrep.console_scripts.entrypoint import main; main()' \
  scan --error --metrics=off --disable-version-check \
  --config $DY_SEMGREP_RULES/python/lang/security \
  --config $DY_SEMGREP_RULES/python/requests/security \
  --config $DY_SEMGREP_RULES/javascript/browser/security \
  --json --output semgrep.json nexus_ai scripts static
# Expected: exit 0, 0 findings

# Full test suite
.venv/bin/python -m unittest discover -s tests -v
# Expected: 350 passed, 0 skipped, 0 failures (with Chromium 143.0.7499.0)
```

**Browser dependency:** `DY_TEST_CHROMIUM=/home/user/DY-TRADES/.venv/browser/chromium`  
**Node dependency:** `NODE_PATH=/home/user/DY-TRADES/tests/ci/node_modules`

---

## 5. Paper-Only Enforcement (Verified at Runtime)

| Boundary | Mechanism | Enforcement | Runtime Verified |
|----------|-----------|-------------|-------------------|
| LiveSession constructor | `nexus_ai/execution.py:49` | `paper_only = True` hardcoded | Yes |
| Live authorisation | `nexus_ai/execution.py:82` | `LiveNotArmed("PHASE4_PAPER_ONLY...")` | Yes |
| Live submission | `nexus_ai/execution.py:125` | `LiveNotArmed("PHASE4_PAPER_ONLY...")` | Yes |
| Risk gate | `nexus_ai/risk.py:129-130` | Rejects `intent.mode == "LIVE"` when `live_trading_enabled=False` | Yes |
| Risk policy default | `nexus_ai/risk.py:24` | `live_trading_enabled: bool = False` (hard default) | Yes |
| Paper journal | `nexus_ai/paper_journal.py:submit_checked` | Rejects `intent.mode != 'PAPER'` | Yes |
| API /api/live/authorise | `nexus_ai/server.py` | Returns error on LiveNotArmed | Yes |
| API /api/live/order | `nexus_ai/server.py` | Returns error on LiveNotArmed | Yes |
| API /api/live/connect | `nexus_ai/server.py` | Returns error (staging auth) | Yes |

---

## 6. Required Reviewer Qualifications (X2)

| Criterion | Required Evidence |
|-----------|-------------------|
| Separate employer | Reviewer not employed by DY-TRADES operator/owner |
| No financial interest | Reviewer has no financial interest in DY-TRADES |
| No prior authorship | Reviewer did not author any code under review at commit f241030 |
| Signed COI disclosure | Conflict-of-interest disclosure signed by reviewer |
| Ed25519 signing key | Key custody separate from repository and recovery keys |
| Appointment attributable | Appointed by X1 (separate legal entity), not self-appointed |
| Source-code audit experience | Public reports, client references, team bios |
| Python application security | Relevant past engagements |
| Static analysis familiarity | Bandit, Semgrep tooling experience |

---

## 7. Required Signed security_review Envelope

The reviewer must produce a category `security_review` envelope under `dy.external-evidence-envelope@1` bound to commit `f241030158eff117c9d438346b1695bf3854aa6d`.

### Envelope payload fields:

| Field | Required Value |
|-------|---------------|
| `schema` | `dy.external-evidence-envelope@1` |
| `commit` | `f241030158eff117c9d438346b1695bf3854aa6d` |
| `category` | `reviewer` |
| `signer` | Reviewer's signer ID (as pinned in trust policy) |
| `nonce` | 64-character lowercase hex (32 bytes), one-time |
| `issued_at` | UTC `YYYY-MM-DDTHH:MM:SSZ`, `issued <= now < expires` |
| `expires_at` | UTC `YYYY-MM-DDTHH:MM:SSZ`, validity window `0 < expires - issued <= 1 day` |
| `evidence_sha256` | SHA-256 of the reviewer data JSON |
| `summary` | Non-empty string (1–4000 chars) |
| `methodology` | Non-empty string (1–4000 chars) |

### Reviewer data JSON fields:

| Field | Required Value |
|-------|---------------|
| `role` | e.g., "independent security reviewer" |
| `independence_basis` | Separate organization/employer, NOT `'self'` |
| `appointing_authority` | Must match policy signer's `appointed_by` (X1, e.g. OSTIF) |
| `categories_assessed` | List including `security_review` |
| `statement` | Per-finding disposition for all 9 Bandit findings + process-launch boundary + external-evidence verifier assessment |
| `assessed_at` | UTC timestamp within `evidence_max_age_seconds` |

### Verification controls (enforced by `scripts/external_evidence.py`):

| Control | Mechanism |
|---------|-----------|
| Appointer separation | Policy `appointed_by` names X1 (external), not the owner |
| Reviewer independence | `independence_basis != 'self'` |
| No self-appointment | Owner cannot be `appointed_by` or the reviewer |
| Separate key custody | Reviewer Ed25519 key distinct from repository and recovery keys |
| Commit binding | Envelope `commit` == `f241030...` |
| Freshness | `issued <= now < expires`; validity <= 1 day |
| Replay protection | Nonce consumed once in SQLite replay store |
| Signature authenticity | Ed25519 over canonical payload, verified against pinned public key |
| Category authorization | Signer authorized for `security_review` category |

---

## 8. Acceptance Gate Mapping

| Gate | Requirement | How X2 Review Satisfies It |
|------|-------------|---------------------------|
| `security_scan` | No unresolved high/critical; remaining findings independently adjudicated | X2 dispositions all 9 Bandit LOW findings (6 false positive, 3 accepted residual risk) |
| `independent_security_review` | Independent reviewer assesses security and findings | X2 signs `security_review` envelope bound to f241030 |
| `risk_kill_switch` | Independent assessment of residual risks | X2 statement includes risk/kill-switch residual risk assessment |

---

## 9. Evidence Locations

| Item | Path |
|------|------|
| Bandit scanner output | `verification-runs/evidence-bundle/bandit-current.json` |
| Semgrep scanner output | `verification-runs/evidence-bundle/semgrep-current.json` |
| Unittest log | `verification-runs/evidence-bundle/unittest-current.log` |
| Acceptance baseline | `verification-runs/evidence-bundle/acceptance-baseline.json` |
| Pinned Semgrep rules | `verification-rules/` (digest `54b0830f...`) |
| Scanner disposition | `docs/33_phase4b_scanner_findings_disposition.md` |
| Trust policy | `verification-runs/trust-policy.json` |
| Reviewer appointment template | `verification-runs/reviewer-appointment.json` |
| External evidence evaluator | `scripts/external_evidence.py` |
| Acceptance script | `scripts/phase4b_acceptance.py` |
| Acceptance contract | `phase4b_acceptance.json` |

---

## 10. Next Step (Owner Action)

1. Owner sends OSTIF outreach email (`verification-runs/ostif-outreach-draft.md`) to derek@ostif.org
2. OSTIF (X1) appoints independent security reviewer (X2)
3. X2 reviews this package, examines source code and scanner outputs
4. X2 signs `security_review` envelope bound to commit `f241030`
5. Envelope is verified by `scripts/external_evidence.py` against pinned trust policy

**No reviewer has been engaged. No envelope has been signed. No external verification has occurred.**
