# Phase 4B External Acceptance Execution Package

**Purpose:** the complete, ordered set of external requirements, participants, evidence formats,
and execution sequence needed to move Phase 4B from "engineering complete" to "external acceptance
complete" and then to actual closure. No participant, credential, signature, approval, or evidence
is fabricated here. Nothing in this package represents synthetic acceptance as external acceptance.
PR #1 is not merged by this document.

**Commit under evaluation:** `daa204a549e4bde1b74bc2bf2752b05a04c12536`
(branch `arena/74bfeb06-dy-trades`, base `main` at `8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab`).
**Source documents:** `docs/34_phase4b_trust_designation_package.md`,
`docs/33_phase4b_scanner_findings_disposition.md`, `phase4b_acceptance.json`.

---

## 1. Repository-owner decisions (owner may make these; none may be self-declared as independent)

The owner is the party that controls the repository and may nominate, contract, accept, or decline.
The owner may NOT self-appoint any independent party, may not fabricate evidence, and may not treat
local automation as external acceptance.

| # | Owner decision | Owner may do | Owner may NOT do |
|---|----------------|--------------|------------------|
| O1 | Select the provider host among contractually authorized candidates (e.g. `api.binance.com` `/api/v3/klines` BTCUSDT or `api.kraken.com` `/0/public/OHLC` XBTUSDT) | Select from providers the owner has authorized access to | Assert provider identity, TLS, or data rights without provider/its governance |
| O2 | Accept or decline provider data-rights terms (research use, retention, redistribution) | Accept/decline terms offered by provider governance | Grant data rights to itself or authorize its own use of provider data |
| O3 | Select authenticated time source(s) among authorized candidates (NTS per RFC 8915, RFC 3161 TSA) | Select from available authenticated time services | Treat local wall clock, sandbox clock, or HTTPS `Date` as trusted time |
| O4 | Configure the local trust-policy format and evidence-selection paths (which policy file, which bundle directory) | Choose file paths and policy schema version | Pin keys, appoint the reviewer, or assert independence |
| O5 | Record the reviewer appointment mechanism (where the appointment evidence is stored) | Choose the recording mechanism | Be the appointer or the reviewer |
| O6 | Decline to proceed if any external requirement cannot be satisfied | Stop the operation | Weaken any acceptance gate or use `continue-on-error` to conceal failure |

---

## 2. External participants required (independent organizations/individuals)

Each participant must be independent of the repository owner and of the PR author. No participant is
named or engaged by this document; this section specifies who is required and what they must supply.

| # | Participant | Role | Independence requirement |
|---|-------------|------|--------------------------|
| X1 | Reviewer appointer (external organization) | Appoints the independent security reviewer; issues attributable appointment bound to commit `daa204a...` | Separate legal entity from operator/owner; no financial interest in DY-TRADES |
| X2 | Independent security reviewer | Assesses application security and all 11 scanner findings; signs category `security_review` attestation | Separate employer from operator; no prior authorship of reviewed code; signed conflict-of-interest disclosure; Ed25519 key custody separate from repository and recovery keys |
| X3 | Provider host operator | Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts; e.g. Binance or Kraken | Independent of DY-TRADES; contractually authorized; operates the actual market-data endpoint |
| X4 | Provider data-governance authority | Authorizes research use/retention/redistribution of provider data | Part of or designated by the provider; separate from the DY-TRADES operator |
| X5 | Authenticated time service(s) | Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) with offset bounds and freshness | Independently operated; not the local host; multiple sources recommended for disagreement detection |
| X6 | Independent storage controller | Administers the versioned, encrypted, retention-locked destination for recovery snapshots | Separately administered from owner/operator; key custody separate from recovery custodian |
| X7 | Recovery key custodian | Holds recovery/decryption keys (threshold or dual-control preferred) | Separate from operator, storage controller, and reviewer |
| X8 | Isolated recovery environment operator | Runs restore drills on a separate host/network with no shared credentials/trust with production | Separate host or network; no shared trust with primary environment |
| X9 | Independent restoration witness | Witnesses transfer, isolated restore, integrity/continuity checks, interrupted-transfer handling; signs restoration record | Independent witness (reviewer X2 or designated third party); separate from operator |

---

## 3. Independent security review instructions

### 3.1 Scope
The independent security reviewer (X2) examines, at minimum:
- Source code under `nexus_ai/`, `scripts/`, `static/` at commit `daa204a...`
- Runtime behavior: the local unittest suite, sandboxed Chromium test, process-restart test
- Scanner outputs: Bandit JSON and Semgrep JSON reproduced from clean checkouts
- The process-launch boundary changes (Git identity validation, stripped child environments,
  isolated interpreter execution for Bandit/Semgrep)
- The external-evidence verifier (`scripts/external_evidence.py`) design and fail-closed behavior

### 3.2 The 11 scanner findings — required for independent disposition

**Bandit (9 findings, all LOW, exit 1):**

| # | ID | Location | What the reviewer must assess |
|---|----|----------|------------------------------|
| B1 | B311 | `nexus_ai/market_data.py:145` | Whether `random.Random` seeded from SHA-256 in `ReplayFeed.bars` (synthetic replay fixture) is acceptable for its non-cryptographic purpose |
| B2 | B311 | `nexus_ai/stat_validation.py:116` | Whether `random.Random` circular-block bootstrap is acceptable for statistical resampling (not authentication/nonce generation) |
| B3 | B105 | `nexus_ai/portfolio.py:358` | Whether `"pass": False` boolean gate key is acceptable (not a credential) |
| B4 | B105 | `nexus_ai/portfolio.py:366` | Same as B3 (overflow-error branch) |
| B5 | B105 | `nexus_ai/verification.py:124` | Whether `"pass": False` for missing/malformed portfolio context correctly prevents unassessed qualification |
| B6 | B105 | `nexus_ai/verification.py:133` | Whether `"pass": None` for pending risk gate is acceptable |
| B7 | B404 | `scripts/phase4b_acceptance.py:14` | Whether `import subprocess` in the acceptance orchestrator is intrinsically justified and safely used |
| B8 | B603 | `scripts/phase4b_acceptance.py:62` | Whether the fixed `/usr/bin/git` invocation with identity validation and stripped environment is safe |
| B9 | B603 | `scripts/phase4b_acceptance.py:163` | Whether fixed-interpreter, isolated-mode subprocess execution for tests/Bandit/Semgrep is safe |

**Semgrep (2 findings, exit 1):**

| # | ID | Location | What the reviewer must assess |
|---|----|----------|------------------------------|
| S1 | dangerous-subprocess-use-audit | `scripts/phase4b_acceptance.py:62` | `check_output` without static string — same call as B8 |
| S2 | dangerous-subprocess-use-audit | `scripts/phase4b_acceptance.py:163` | `run` without static string — same call as B9 |

**Reviewer output required:** an attributable, commit-bound review record stating, for each finding,
whether it is accepted as-is, requires remediation, or requires compensating controls, with
justification. No blanket suppression or exclusion is permitted. The review record must be bound to
commit `daa204a...` via the `dy.external-evidence-envelope@1` schema with category `security_review`.

**Acceptance gate mapping:** `independent_security_review` passes only when the reviewer's `security_review`
envelope verifies against the pinned trust policy and the review reports no unresolved critical/high
issues. `risk_kill_switch` also requires independent assessment of residual risks.

---

## 4. Provider onboarding and data-rights authorization requirements

### 4.1 Provider selection (owner O1, externally required X3/X4)
The owner selects one provider host among contractually authorized candidates. The provider must:
- Operate the actual market-data endpoint (BTCUSDT `/api/v3/klines` on `api.binance.com`, or
  XBTUSDT `/0/public/OHLC` on `api.kraken.com`).
- Permit TLS-verified connections with verifiable peer certificate/hostname/chain.
- Supply rate limits, symbol mapping, region restrictions, and terms of use.
- Supply signed or cryptographically attributable observations with receipts.

**Fixtures, mocks, replays, generated bars, and health-only responses are NOT genuine and must be
rejected.**

### 4.2 Data-rights authorization (owner O2 accepts/declines; X4 authorizes)
The provider's data-governance authority must authorize:
- Research use, retention, and redistribution of the provider's data by DY-TRADES.
- Recorded as rights evidence with fields: `provider`, `instrument`, `grantee`, `scope`,
  `authorized_by`, `valid_from`, `valid_until`.
- Validated against the current authenticated time: `valid_from <= now < valid_until`.

### 4.3 Minimum genuine observation coverage
- ≥140 contiguous, recent, closed hourly BTCUSDT bars (per the runbook and acceptance contract).
- Real elapsed research/resolution horizon (default 20 hours).
- Nonempty genuine HTTPS receipts linked to observations; new persistent observations required
  (zero new observations is not success).
- Verified-real data lifecycle: acquisition, receipt, archive, restart/resume, and later
  resolution after the horizon elapses.

### 4.4 Provider evidence output (category `provider`)
Signed envelope + data JSON with fields:
`host`, `endpoint`, `instrument`, `observation_count` (≥140), `bars_received`, `first_bar`,
`last_bar`, `receipt_sha256`, `tls_verified` (true), `rights_granted_by` (matches policy),
`data_freshness_seconds` (must be ≤ `evidence_max_age_seconds` in policy).

**Acceptance gate mapping:** `provider_observations` passes only when the `provider` and `rights`
envelopes both verify and all semantic checks pass. `cross_system` requires the full chain.

---

## 5. Authenticated-time configuration requirements

### 5.1 Time sources (owner O3 selects; X5 operates)
Trusted time must come from independently operated authenticated sources, e.g.:
- NTS (RFC 8915): NTS-KE over TLS 1.3 TCP 4460 + authenticated NTP UDP 123, replay protection.
  Example candidates (availability and trust unverified — must be independently confirmed):
  `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`.
- RFC 3161 TSA timestamps (example: freetsa — not contacted or trusted by this project).

**NOT trusted time:** local wall clock, sandbox clock, HTTPS `Date` header (coarse corroboration
only). The verifier requires the caller to supply authenticated observed UTC; it never reads a
local clock.

### 5.2 Time evidence output (category `time`)
Signed envelope + data JSON with fields:
`source_id` (matches a policy entry), `type` (`nts`, `rfc3161`, or `authenticated-https`),
`host`, `stratum`, `offset_seconds`, `authenticated` (true), `synced_at`.
The verifier checks `abs(offset_seconds) <= max_offset_seconds` from the policy entry.

### 5.3 Trust anchor for time (category `anchor`)
A trust anchor (ed25519-key or tsa-certificate) pinned in the policy, with `id`, `type`, `value`,
`distribution` (out-of-band), verified by the reviewer.

**Acceptance gate mapping:** `trusted_time` passes only when the `time` envelope verifies, the
source is in the policy, `authenticated` is true, and the offset is within bound.

---

## 6. Independent storage and recovery deployment requirements

### 6.1 Independent storage (owner O4 configures pointers; X6 administers)
- Separately administered destination (e.g. versioned object storage with compliance Object Lock).
- Encryption required; retention and access boundaries recorded and verified.
- Storage controller's identity and key separate from the recovery custodian (custody separation).
- A second directory on the same machine is NOT off-host storage.

**Storage evidence output (category `storage`):**
Fields: `controller` (matches policy), `location`, `encryption` (true), `access_boundary`,
`verified_by`.

### 6.2 Recovery keys (X7)
- Recovery/decryption keys held by an independent recovery custodian.
- Threshold or dual-control preferred.
- The repository contains no recovery keys and no plaintext secrets.

### 6.3 Isolated recovery environment (X8)
- Separate host or network from production, dedicated to restore drills.
- No shared credentials or trust with the primary environment.
- Runs the same checked-out commit (`daa204a...`).
- Restores the transferred snapshot to a new path (never overwrites a published destination).
- Verifies `PRAGMA integrity_check = ok`, SHA-256 comparison of source vs. restored snapshot, and
  prediction lineage against the preserved source report.

### 6.4 Recovery drill (X8 executes, X9 witnesses)
- Transfer the closed verified snapshot to the independently controlled destination via an
  authenticated encrypted channel (reviewed SSH/SFTP with verified host keys).
- Record source and destination identities and transfer exit codes.
- Test a deliberately interrupted transfer: confirm no partial destination was published; retry;
  record process exit, time, stale temp file cleanup, final verification.
- A hard kill may leave a private temporary file; after verifying no operation is active, inspect
  and remove it.
- On the isolated host, run `scripts/staging_recovery.py` with `NEXUS_ENV=staging` to copy the
  received snapshot to a new path; run `archive_evidence.py` and `verify_archive.py` on the
  restored file; compare SHA-256, bar/receipt/link counts.

**Recovery evidence output (category `recovery`):**
Fields: `isolated_host` (matches policy), `storage_controller`, `snapshot_sha256`,
`restore_verified` (true), `integrity_check` (`ok`), `key_custody_separated` (true), `restored_at`.

### 6.5 Independent restoration witness (X9)
- Witnesses transfer, isolated restore, integrity and continuity verification, and interrupted-
  transfer handling.
- Signs an attributable restoration record bound to commit `daa204a...`.

**Acceptance gate mapping:** `off_host_recovery` passes only when the `recovery` and `storage`
envelopes verify and all semantic checks pass. `evidence_integrity` passes only when `storage`
and `anchor` envelopes verify.

---

## 7. Exact evidence formats and cryptographic verification requirements

### 7.1 Trust policy schema (`dy.external-evidence-policy@1`)
Delivered to the verifier over a separately trusted channel — never inside an evidence envelope.

Top-level fields: `schema`, `commit`, `signers`, `trusted_time`, `providers`,
`trusted_anchors`, `independent_storage`, `recovery`, `evidence_max_age_seconds`.

`signers` is a dict mapping signer ID to:
`{public_key (base64 raw Ed25519), categories (list), independent_of (string), appointed_by (string)}`.

### 7.2 Envelope schema (`dy.external-evidence-envelope@1`)
`{payload, signature}` where payload is:
`{schema, commit, category, signer, nonce, issued_at, expires_at, evidence_sha256, summary, methodology}`.

- `schema` must equal `dy.external-evidence-envelope@1`.
- `commit` must equal the evaluated commit (`daa204a...`).
- `nonce` must be a 64-character lowercase hex string (32 bytes).
- `issued_at` / `expires_at` must be UTC `YYYY-MM-DDTHH:MM:SSZ`, with
  `issued <= now < expires` and validity window `0 < expires - issued <= 1 day`.
- `evidence_sha256` must equal the SHA-256 of the corresponding `category.data.json`.
- `summary` and `methodology` must be non-empty strings (1–4000 chars).
- Signature: Ed25519 over canonical JSON of the payload, verified against the signer's pinned
  public key; the signer must be authorized for the envelope's `category`.
- Nonce consumption: one-time use in a persistent SQLite replay store with schema
  `attestation_nonces (nonce TEXT PRIMARY KEY NOT NULL)`, no triggers on that table, insert and
  commit in the same `BEGIN IMMEDIATE` transaction. Replayed nonces are rejected.

### 7.3 Per-category evidence data schemas

| Category | Required fields | Semantic checks performed by verifier |
|----------|----------------|-------------------------------------|
| reviewer | role, independence_basis, appointing_authority, categories_assessed, statement, assessed_at | `independence_basis != 'self'`; `appointing_authority` matches signer; `security_review` in `categories_assessed`; `assessed_at` within `evidence_max_age_seconds` |
| provider | host, endpoint, instrument, observation_count, bars_received, first_bar, last_bar, receipt_sha256, tls_verified, rights_granted_by, data_freshness_seconds | host/instrument in policy; `rights_authorized_by` matches `rights_granted_by`; `tls_verified == true`; `observation_count >= 140`; `0 < data_freshness_seconds <= evidence_max_age_seconds` |
| time | source_id, type, host, stratum, offset_seconds, authenticated, synced_at | source_id in policy; `authenticated == true`; `abs(offset_seconds) <= max_offset_seconds` |
| recovery | isolated_host, storage_controller, snapshot_sha256, restore_verified, integrity_check, key_custody_separated, restored_at | `isolated_host` matches policy; `restore_verified == true`; `integrity_check == 'ok'`; `key_custody_separated == true` |
| storage | controller, location, encryption, access_boundary, verified_by | `controller` matches policy; `encryption == true` |
| rights | provider, instrument, grantee, scope, authorized_by, valid_from, valid_until | provider/instrument in policy; `rights_authorized_by` matches `authorized_by`; `valid_from <= now < valid_until` |
| anchor | anchor_id, type, value, distribution, verified_by | anchor_id in policy; type/value/distribution match |

### 7.4 Verdict semantics
- `REQUIRED`: no verifiable evidence bundle supplied (default state; not acceptance).
- `REJECT`: any category missing, any envelope invalid, any semantic check fails, any nonce
  replayed, any signature invalid, any category not PASS.
- `ACCEPT`: every required category verifies and passes all semantic checks.
- A gate passes only when every category it depends on is PASS. Partial acceptance is not
  acceptance.

Gate-to-category mapping:
- `independent_security_review` → reviewer
- `provider_observations` → provider + rights
- `trusted_time` → time
- `off_host_recovery` → recovery
- `evidence_integrity` → storage + anchor
- `risk_kill_switch` → independent review record (not a category envelope)
- `cross_system` → full chain (not certified by categories alone)
- `regression_browser_restart` → local execution (already PASS)
- `security_scan` → scanner outputs + independent adjudication (not a category envelope)

### 7.5 How to rerun acceptance with authorized evidence
```
.venv/bin/python scripts/phase4b_acceptance.py \
  --output <new dir under ignored verification-runs/> \
  --external-policy <trusted-policy-file> \
  --external-evidence <evidence-bundle-directory> \
  --external-time <authenticated-UTC YYYY-MM-DDTHH:MM:SSZ>
```
- `--external-policy`, `--external-evidence`, and `--external-time` are required together.
- Without them, every external gate is `INDEPENDENT VERIFICATION REQUIRED` and
  `phase4b_complete` is false.
- The checkout must be clean and bound to `daa204a...`; collection re-verifies HEAD before and
  after the run.

### 7.6 Local execution state (already complete, not external acceptance)
- 313 tests pass (0 failures, 2 skips unrelated to acceptance), including real sandboxed
  Chromium and process restart.
- Bandit 9 LOW / Semgrep 2, reproducible from clean checkouts; none suppressed.
- Hosted GitHub Actions run 47664631707 on commit `daa204a`: regression PASS, security scans
  FAIL (exit 1, findings unsuppressed), all external gates `INDEPENDENT VERIFICATION REQUIRED`,
  overall FAIL — fail-closed by design.
- These are **engineering results**, not external acceptance.

---

## 8. Execution sequence with dependencies

```
Phase A: Owner arrangements (no external execution yet)
  A1. Owner selects provider host (O1) and time source(s) (O3).
  A2. Owner accepts/declines provider data-rights terms (O2).
  A3. Owner configures trust-policy path and evidence-selection paths (O4).
  A4. Owner records reviewer-appointment mechanism (O5).
      -> Outputs: provider selection, time-source selection, rights decision, policy path config.

Phase B: External participant engagement (all must be independent; none appointed by owner alone)
  B1. Reviewer appointer (X1) appoints independent security reviewer (X2), bound to commit
      daa204a..., with attributable name/org/role/date.
  B2. Reviewer (X2) establishes independence (separate employer, COI disclosure, no prior
      authorship) and generates Ed25519 signing key; custody separate from repository and
      recovery keys.
  B3. Provider (X3) and data-governance authority (X4) authorize data rights; provider
      publishes endpoint identity, TLS chain, rate limits, terms.
  B4. Time service(s) (X5) operate authenticated UTC source(s); publish source identity and
      offset bounds.
  B5. Storage controller (X6) provisions versioned, encrypted, retention-locked destination;
      key custody separate from recovery custodian.
  B6. Recovery key custodian (X7) holds keys (threshold/dual-control).
  B7. Isolated recovery environment operator (X8) prepares separate host/network.
  B8. Restoration witness (X9) designated (reviewer X2 or independent third party).
      -> Outputs: appointment record, independence attestation, signed keys distributed
         out-of-band, pinned trust policy (dy.external-evidence-policy@1).

Phase C: Evidence generation (external participants produce evidence)
  C1. Provider (X3) runs acquisition on authorized host: ≥140 contiguous closed hourly BTCUSDT
      bars, real elapsed horizon (default 20h), receipts, TLS verification, restart/resume.
      Zero new persistent observations = failure.
  C2. Time service (X5) produces authenticated time evidence; multiple sources for disagreement
      detection.
  C3. Acquisition archive is snapshotted, hashed (SHA-256), and transferred to independent
      storage (X6) via authenticated encrypted channel.
  C4. Recovery drill on isolated host (X8): restore to new path, integrity_check ok, SHA-256
      compare, lineage verification, interrupted-transfer test.
  C5. Restoration witness (X9) signs restoration record bound to commit daa204a...
  C6. Reviewer (X2) assesses source code, runtime, scanner outputs, and the 11 findings;
      signs security_review attestation bound to commit daa204a...
      -> Outputs: per-category evidence data JSON + signed envelopes (dy.external-evidence-envelope@1),
         replay store with consumed nonces, trust policy.

Phase D: External acceptance execution
  D1. Verifier runs phase4b_acceptance.py with --external-policy/--external-evidence/--external-time
      against commit daa204a... (clean checkout).
  D2. Every evidence-backed gate must be PASS: independent_security_review,
      provider_observations, trusted_time, off_host_recovery, evidence_integrity.
  D3. security_scan: scanner outputs present, 9 Bandit LOW / 2 Semgrep findings independently
      adjudicated by reviewer (no suppression), no HIGH/CRITICAL unresolved.
  D4. regression_browser_restart: already PASS locally; re-confirmed on clean checkout.
  D5. risk_kill_switch / cross_system: require the full independent chain (reviewer + provider +
      time + recovery) to be complete before they can be considered satisfied.
  D6. phase4b_complete must be true.
      -> Output: acceptance report with all gates PASS.

Phase E: Closure authorization
  E1. Independent reviewer (X2) signs off on the acceptance report and the security-review
      record, bound to commit daa204a...
  E2. Repository owner (or authorized merger) reviews PR #1 with the attached independent
      review evidence and the passing acceptance report.
  E3. Verify branch protection and required checks on main through authorized interfaces.
      (Note: detailed protection API returned 403 with the current token; this must be
      resolved by someone with admin/repo access before merge.)
  E4. Explicit merge authorization obtained.
  E5. Merge PR #1 (only after every mandatory condition is satisfied).
  E6. Verify the resulting merge commit.
      -> Output: merge commit SHA; Phase 4B actually closed; Phase 5 may begin only after.

Blocking rules:
- Do not merge PR #1 while any gate is INDEPENDENT VERIFICATION REQUIRED, FAIL, or REJECT.
- Do not merge while mergeable_state is unstable or any mandatory check fails.
- Do not treat local execution, synthetic recovery fixtures, or self-review as external acceptance.
- Do not appoint the PR author or repository owner as any independent party (X2, X6, X7, X8, X9).
- Do not weaken any acceptance condition, scanner configuration, or gate.
```

---

## 9. Current state summary

| Item | Status |
|------|--------|
| Engineering (local) | Complete at commit `daa204a`; 313 tests pass; Bandit/Semgrep reproducible; hostile-environment regressions verified |
| Hosted acceptance (run 47664631707) | Regression PASS; security scans FAIL (findings unsuppressed); external gates `INDEPENDENT VERIFICATION REQUIRED`; overall FAIL (fail-closed) |
| PR #1 | Open at `daa204a`, `mergeable_state=unstable`, no reviewers, no reviews |
| Branch protection / required checks | Could not be verified or enabled (detailed protection API: 403) |
| External acceptance | **BLOCKED** on all ten external decisions in `docs/34_phase4b_trust_designation_package.md` |
| Phase 5 | Not started; must not start until Phase 4B actually closes |

The external acceptance execution package above defines every remaining requirement. Once the
external participants are engaged and the authorized evidence is produced, the acceptance pipeline
can be rerun against the authorized evidence via the `--external-policy/--external-evidence/--external-time`
interface without weakening any requirement.
