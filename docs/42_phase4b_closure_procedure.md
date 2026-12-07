# Phase 4B Exact Closure Procedure

**Branch:** `arena/74bfeb06-dy-trades`
**Commit:** `f46133a90b7dcaa5d88093e53321fc6a8e2ad996`
**Date:** 2026-12-06 (UTC)
**Purpose:** Step-by-step procedure from current state to completed Phase 4B acceptance.

No step may be skipped. No acceptance may be claimed without evidence. PR #1 is not merged by this
procedure. No real-money trading, live orders, exchange withdrawals, or real-funds testing is
permitted at any step.

---

## Phase A: Owner Arrangements (No External Execution Yet)

**Prerequisite:** Owner reviews and completes `docs/40_owner_decision_sheet.md` (O1–O6).

### Step A1 — Owner Selects Provider Host (O1)

**Owner action:** Select one provider host among contractually authorized candidates:
- `api.binance.com` — BTCUSDT `/api/v3/klines`
- `api.kraken.com` — XBTUSDT `/0/public/OHLC`

**Output:** Provider selection recorded.

**Blocker if:** No provider is contractually authorized or accessible from the deployment environment.

### Step A2 — Owner Accepts or Declines Data-Rights Terms (O2)

**Owner action:** Review the provider's data-rights offer (research use, retention, redistribution)
and accept or decline.

**Output:** Rights decision recorded.

**Blocker if:** Provider does not offer acceptable terms or no data-governance authority (X4) is available.

### Step A3 — Owner Configures Trust-Policy Paths (O4)

**Owner action:** Choose file paths and policy schema version for the trust policy
(`dy.external-evidence-policy@1`).

**Output:** Trust policy path configuration recorded.

**Blocker if:** No secure location for policy storage is available.

### Step A4 — Owner Records Reviewer Appointment Mechanism (O5)

**Owner action:** Choose the recording mechanism for reviewer appointment evidence.

**Output:** Appointment mechanism recorded.

**Blocker if:** No verifiable recording mechanism is available.

### Step A5 — Owner Decides to Proceed or Decline (O6)

**Owner action:** Based on O1–O4 feasibility, decide whether to proceed to Phase B.

**Output:** Proceed/decline decision recorded.

**Blocker if:** Any external requirement cannot be satisfied and the owner declines.

---

## Phase B: External Participant Engagement

**Prerequisite:** Phase A complete with O6 = proceed.

### Step B1 — Reviewer Appointer Appoints Security Reviewer (X1 → X2)

**External action:** An external organization (X1) appoints an independent security reviewer (X2),
bound to the evaluated commit, with attributable name/org/role/date.

**Output:** Appointment record.

**Independence requirement:** X1 is a separate legal entity from operator/owner with no financial
interest in DY-TRADES.

### Step B2 — Reviewer Establishes Independence and Generates Key (X2)

**External action:** X2 establishes independence (separate employer, COI disclosure, no prior
authorship), generates Ed25519 signing key, custody separate from repository and recovery keys.

**Output:** Independence attestation, public key distributed out-of-band.

### Step B3 — Provider and Data-Governance Authority Authorize Data Rights (X3 + X4)

**External action:** Provider (X3) publishes endpoint identity, TLS chain, rate limits, terms.
Data-governance authority (X4) authorizes research use/retention/redistribution.

**Output:** Rights evidence (`provider`, `instrument`, `grantee`, `scope`, `authorized_by`,
`valid_from`, `valid_until`).

### Step B4 — Time Service(s) Operate Authenticated UTC Source (X5)

**External action:** Time service(s) operate authenticated UTC source(s) (NTS RFC 8915 or RFC 3161
TSA), publish source identity and offset bounds.

**Output:** Time source identity, authentication records.

### Step B5 — Storage Controller Provisions Destination (X6)

**External action:** Storage controller provisions versioned, encrypted, retention-locked destination;
key custody separate from recovery custodian.

**Output:** Storage identity, encryption confirmation, access boundaries.

### Step B6 — Recovery Key Custodian Holds Keys (X7)

**External action:** Recovery custodian holds recovery/decryption keys (threshold/dual-control
preferred).

**Output:** Key custody confirmation.

### Step B7 — Isolated Recovery Environment Prepared (X8)

**External action:** Separate host/network operator prepares isolated environment, no shared
credentials/trust with production.

**Output:** Isolated environment readiness confirmation.

### Step B8 — Restoration Witness Designated (X9)

**External action:** Witness designated (reviewer X2 or independent third party).

**Output:** Witness designation.

**Output of Phase B:** Pinned trust policy (`dy.external-evidence-policy@1`), appointment record,
independence attestation, signed keys distributed out-of-band.

---

## Phase C: Evidence Generation

**Prerequisite:** Phase B complete; all participants engaged.

### Step C1 — Provider Runs Acquisition (X3)

**External action:** Provider runs acquisition on authorized host: >=140 contiguous closed hourly
BTCUSDT bars, real elapsed horizon (default 20h), receipts, TLS verification, restart/resume.

**Requirement:** Zero new persistent observations = failure.

**Output:** Provider evidence data JSON + signed envelope (category `provider`).

### Step C2 — Time Service Produces Authenticated Time Evidence (X5)

**External action:** Time service produces authenticated time evidence; multiple sources for
disagreement detection.

**Output:** Time evidence data JSON + signed envelope (category `time`).

### Step C3 — Archive Snapshotted and Transferred to Independent Storage (X6)

**External action:** Acquisition archive snapshotted, SHA-256 hashed, transferred to independent
storage via authenticated encrypted channel.

**Output:** Storage evidence data JSON + signed envelope (category `storage`).

### Step C4 — Recovery Drill on Isolated Host (X8)

**External action:** Restore to new path, integrity_check ok, SHA-256 compare, lineage verification,
interrupted-transfer test.

**Output:** Recovery evidence data JSON + signed envelope (category `recovery`).

### Step C5 — Restoration Witness Signs Record (X9)

**External action:** Witness signs restoration record bound to the evaluated commit.

**Output:** Signed restoration record.

### Step C6 — Security Reviewer Assesses Code and Findings (X2)

**External action:** Reviewer examines source code, runtime behavior, scanner outputs, and all 11
findings; signs security_review attestation bound to the evaluated commit.

**Output:** Reviewer evidence data JSON + signed envelope (category `reviewer`).

**Output of Phase C:** Per-category evidence data JSON + signed envelopes, replay store with
consumed nonces, trust policy.

---

## Phase D: External Acceptance Execution

**Prerequisite:** Phase C complete; all external evidence assembled.

### Step D1 — Verifier Runs Acceptance Script

**Command:**
```bash
.venv/bin/python scripts/phase4b_acceptance.py \
  --output verification-runs/<run-name> \
  --external-policy <trusted-policy-file> \
  --external-evidence <evidence-bundle-directory> \
  --external-time <authenticated-UTC YYYY-MM-DDTHH:MM:SSZ>
```

**Requirements:**
- Clean checkout bound to the evaluated commit (no uncommitted changes, no untracked files)
- `--external-policy`, `--external-evidence`, and `--external-time` required together
- Collection re-verifies HEAD before and after the run

### Step D2 — Every Evidence-Backed Gate Must Be PASS

| Gate | Required status |
|------|-----------------|
| `independent_security_review` | PASS |
| `provider_observations` | PASS |
| `trusted_time` | PASS |
| `off_host_recovery` | PASS |
| `evidence_integrity` | PASS |

### Step D3 — Security Scan Independently Adjudicated

- Bandit 9 LOW findings, Semgrep 2 findings — all independently adjudicated by reviewer
- No blanket suppression or exclusion
- No HIGH/CRITICAL unresolved issues

### Step D4 — Regression/Browser/Restart Re-Confirmed

- Already PASS locally (347 tests, 2 skipped due to missing browser deps)
- Re-confirmed on clean checkout

### Step D5 — Risk/Kill Switch and Cross-System

- Require full independent chain (reviewer + provider + time + recovery) to be complete

### Step D6 — phase4b_complete Must Be True

**Output:** Acceptance report with all gates PASS.

**Blocking rules:**
- Do not proceed while any gate is `INDEPENDENT VERIFICATION REQUIRED`, `FAIL`, or `REJECT`
- Do not treat local execution, synthetic recovery fixtures, or self-review as external acceptance
- Do not appoint the PR author or repository owner as any independent party

---

## Phase E: Closure Authorization

**Prerequisite:** Phase D complete with phase4b_complete = true.

### Step E1 — Independent Reviewer Signs Off (X2)

**External action:** Reviewer signs off on the acceptance report and security-review record,
bound to the evaluated commit.

### Step E2 — Repository Owner Reviews PR #1

**Owner action:** Owner (or authorized merger) reviews PR #1 with attached independent review
evidence and passing acceptance report.

### Step E3 — Verify Branch Protection and Required Checks

**Action:** Verify branch protection and required checks on main through authorized interfaces.

**Note:** Detailed protection API returned 403 with current token; this must be resolved by
someone with admin/repo access before merge.

### Step E4 — Explicit Merge Authorization Obtained

**Owner action:** Obtain explicit merge authorization.

### Step E5 — Merge PR #1

**Action:** Merge PR #1 only after every mandatory condition is satisfied.

### Step E6 — Verify Merge Commit

**Action:** Verify the resulting merge commit.

**Output:** Merge commit SHA; Phase 4B actually closed; Phase 5 may begin only after.

---

## Verification Command for Each Phase

After each phase, verify:
```bash
git rev-parse HEAD              # Must be f46133a90b7dcaa5d88093e53321fc6a8e2ad996
git status --short              # Must be clean (except 3 preserved docs)
.venv/bin/python -m unittest discover -s tests  # 347 passed, 0 skipped, 0 failures
```

---

## Stop Conditions

Stop immediately if any of the following occur:
- Any external gate returns `FAIL` or `REJECT`
- Any participant cannot demonstrate independence
- Any evidence envelope fails cryptographic verification
- The checkout is modified during evidence collection
- Any acceptance requirement is weakened or bypassed

## Procedural Notes

### Clean checkout vs. preserved untracked documents

The acceptance script requires `git status --porcelain --untracked-files=normal` to be empty before evidence collection. However, docs/35-37 (Phase 4B engagement documents) are pre-existing untracked files that must be preserved and not committed without explicit authorization.

**Owner action before running acceptance:** Temporarily move docs/35-37 out of the working tree, or commit them with explicit authorization, before running `scripts/phase4b_acceptance.py --output ...`. Restore them afterward.

### Semgrep rules dependency

The acceptance script requires `DY_SEMGREP_RULES` to point to a directory containing pinned Semgrep rules with SHA-256 digest `54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3` (semgrep/semgrep-rules commit `8eb1ac1eaf0926a8b0434a68552f74edcda40db4`). These rules are not in the repository and must be obtained externally.

**Owner action:** Obtain the pinned Semgrep rules from semgrep/semgrep-rules at the specified commit and set `DY_SEMGREP_RULES` to the local path before running the acceptance script.

### Browser dependencies

The acceptance script requires `NODE_PATH` pointing to installed `jsdom` and `playwright-core` packages, and `DY_TEST_CHROMIUM` pointing to a Chromium binary. These are test-only dependencies not committed to the repository.

**Owner action:** Install `jsdom@26.1.0` and `playwright-core@1.57.0` (e.g. via `npm install`), and provide a Chromium binary with required NSS libraries, before running the acceptance script.
