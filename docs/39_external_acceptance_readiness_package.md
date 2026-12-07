# Phase 4B External Acceptance Readiness Package

**Branch:** `arena/74bfeb06-dy-trades`
**Commit:** `785e74994df165b537203ad66a4fc6c667fcf16d`
**Package date:** 2026-12-06 (UTC)
**Purpose:** Complete specification of external requirements, participant obligations, evidence formats,
and closure procedure for moving Phase 4B from "engineering complete" to "external acceptance complete."

Nothing in this package represents synthetic acceptance as external acceptance. No participant is named
or engaged by this document. PR #1 is not merged by this document.

---

## 1. External Participants Required (independent organizations/individuals)

Each participant must be independent of the repository owner and of the PR author. No participant is
appointed by this document.

| # | Participant | Role | Minimum independence |
|---|-------------|------|---------------------|
| X1 | Reviewer appointer (external organization) | Appoints the independent security reviewer (X2); issues attributable appointment bound to the evaluated commit | Separate legal entity from operator/owner; no financial interest in DY-TRADES |
| X2 | Independent security reviewer | Assesses application security and all 11 scanner findings; signs `security_review` attestation | Separate employer from operator; no prior authorship of reviewed code; signed conflict-of-interest disclosure; Ed25519 key custody separate from repository and recovery keys |
| X3 | Provider host operator | Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts | Independent of DY-TRADES; contractually authorized; operates the actual market-data endpoint |
| X4 | Provider data-governance authority | Authorizes research use/retention/redistribution of provider data | Part of or designated by the provider; separate from the DY-TRADES operator |
| X5 | Authenticated time service(s) | Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) with offset bounds and freshness | Independently operated; not the local host; multiple sources recommended for disagreement detection |
| X6 | Independent storage controller | Administers versioned, encrypted, retention-locked destination for recovery snapshots | Separately administered from owner/operator; key custody separate from recovery custodian |
| X7 | Recovery key custodian | Holds recovery/decryption keys (threshold or dual-control preferred) | Separate from operator, storage controller, and reviewer |
| X8 | Isolated recovery environment operator | Runs restore drills on separate host/network with no shared credentials/trust with production | Separate host or network; no shared trust with primary environment |
| X9 | Independent restoration witness | Witnesses transfer, isolated restore, integrity/continuity checks, interrupted-transfer handling; signs restoration record | Independent witness (reviewer X2 or designated third party); separate from operator |

**All ten participants are currently NOT ENGAGED.**

---

## 2. Owner-Configurable Decisions (O1–O6)

The repository owner may make these decisions but may NOT self-declare them as independent acceptance.

| # | Decision | Owner may do | Owner may NOT do |
|---|----------|--------------|------------------|
| O1 | Select the provider host among contractually authorized candidates (e.g. `api.binance.com` `/api/v3/klines` BTCUSDT or `api.kraken.com` `/0/public/OHLC` XBTUSDT) | Select from providers the owner has authorized access to | Assert provider identity, TLS, or data rights without provider/its governance |
| O2 | Accept or decline provider data-rights terms (research use, retention, redistribution) | Accept/decline terms offered by provider governance | Grant data rights to itself or authorize its own use of provider data |
| O3 | Select authenticated time source(s) among authorized candidates (NTS per RFC 8915, RFC 3161 TSA) | Select from available authenticated time services | Treat local wall clock, sandbox clock, or HTTPS `Date` as trusted time |
| O4 | Configure the local trust-policy format and evidence-selection paths | Choose file paths and policy schema version | Pin keys, appoint the reviewer, or assert independence |
| O5 | Record the reviewer appointment mechanism (where appointment evidence is stored) | Choose the recording mechanism | Be the appointer or the reviewer |
| O6 | Decline to proceed if any external requirement cannot be satisfied | Stop the operation | Weaken any acceptance gate or use `continue-on-error` to conceal failure |

**No O1–O6 decision has been made yet. The owner must make each explicitly.**

---

## 3. Cryptographic Identity Requirements

All keys are Ed25519, distributed out-of-band, never committed to the repository.

| Role | Key custody | Distribution |
|------|-------------|--------------|
| Independent security reviewer (X2) | Reviewer alone | Out-of-band to verifier, pinned in trust policy |
| Provider attestation signer (X3) | Provider alone | Out-of-band, pinned per provider host |
| Time attestation signer (X5) | Time service alone | Authenticated via the time protocol itself |
| Recovery attestation signer (X7) | Recovery custodian alone | Out-of-band, separate from storage controller |
| Storage custody verifier (X6) | Storage controller alone | Out-of-band |
| Data-rights authorizer (X4) | Provider data governance | Contractual record + policy |

The trust policy (`dy.external-evidence-policy@1`) pins each signer's public key, authorized categories,
independence basis, and appointing authority. Key rotation requires a new policy delivered over a trusted channel.

---

## 4. Evidence Schemas

### 4.1 Trust policy schema (`dy.external-evidence-policy@1`)

Delivered to the verifier over a separately trusted channel — never inside an evidence envelope.

Top-level fields: `schema`, `commit`, `signers`, `trusted_time`, `providers`, `trusted_anchors`,
`independent_storage`, `recovery`, `evidence_max_age_seconds`.

`signers` maps signer ID to: `{public_key (base64 raw Ed25519), categories (list), independent_of (string), appointed_by (string)}`.

### 4.2 Envelope schema (`dy.external-evidence-envelope@1`)

`{payload, signature}` where payload is:

`{schema, commit, category, signer, nonce, issued_at, expires_at, evidence_sha256, summary, methodology}`

- `schema` must equal `dy.external-evidence-envelope@1`
- `commit` must equal the evaluated commit (current HEAD)
- `nonce` must be a 64-character lowercase hex string (32 bytes)
- `issued_at` / `expires_at` must be UTC `YYYY-MM-DDTHH:MM:SSZ`, with `issued <= now < expires`
  and validity window `0 < expires - issued <= 1 day`
- `evidence_sha256` must equal the SHA-256 of the corresponding `category.data.json`
- `summary` and `methodology` must be non-empty strings (1–4000 chars)
- Signature: Ed25519 over canonical JSON of the payload, verified against the signer's pinned public key
- Nonce consumption: one-time use in a persistent SQLite replay store with schema
  `attestation_nonces (nonce TEXT PRIMARY KEY NOT NULL)`, no triggers on that table, insert and
  commit in the same `BEGIN IMMEDIATE` transaction. Replayed nonces are rejected.

### 4.3 Per-category evidence data schemas and semantic checks

| Category | Required fields | Semantic checks |
|----------|----------------|-----------------|
| `reviewer` | role, independence_basis, appointing_authority, categories_assessed, statement, assessed_at | `independence_basis != 'self'`; `appointing_authority` matches signer; `security_review` in `categories_assessed`; `assessed_at` within `evidence_max_age_seconds` |
| `provider` | host, endpoint, instrument, observation_count, bars_received, first_bar, last_bar, receipt_sha256, tls_verified, rights_granted_by, data_freshness_seconds | host/instrument in policy; `rights_authorized_by` matches `rights_granted_by`; `tls_verified == true`; `observation_count >= 140`; `0 < data_freshness_seconds <= evidence_max_age_seconds` |
| `time` | source_id, type, host, stratum, offset_seconds, authenticated, synced_at | source_id in policy; `authenticated == true`; `abs(offset_seconds) <= max_offset_seconds` |
| `recovery` | isolated_host, storage_controller, snapshot_sha256, restore_verified, integrity_check, key_custody_separated, restored_at | `isolated_host` matches policy; `restore_verified == true`; `integrity_check == 'ok'`; `key_custody_separated == true` |
| `storage` | controller, location, encryption, access_boundary, verified_by | `controller` matches policy; `encryption == true` |
| `rights` | provider, instrument, grantee, scope, authorized_by, valid_from, valid_until | provider/instrument in policy; `rights_authorized_by` matches `authorized_by`; `valid_from <= now < valid_until` |
| `anchor` | anchor_id, type, value, distribution, verified_by | anchor_id in policy; type/value/distribution match |

### 4.4 Gate-to-category mapping

| Gate | Required categories |
|------|--------------------|
| `independent_security_review` | reviewer |
| `provider_observations` | provider + rights |
| `trusted_time` | time |
| `off_host_recovery` | recovery |
| `evidence_integrity` | storage + anchor |
| `risk_kill_switch` | Independent review record (not a category envelope) |
| `cross_system` | Full chain (not certified by categories alone) |
| `regression_browser_restart` | Local execution (already PASS locally) |
| `security_scan` | Scanner outputs + independent adjudication (not a category envelope) |

### 4.5 Verdict semantics

- `REQUIRED`: no verifiable evidence bundle supplied (default state; not acceptance)
- `REJECT`: any category missing, any envelope invalid, any semantic check fails, any nonce replayed,
  any signature invalid, any category not PASS
- `ACCEPT`: every required category verifies and passes all semantic checks
- A gate passes only when every category it depends on is PASS. Partial acceptance is not acceptance.

---

## 5. Provider Requirements

### 5.1 Provider selection

The owner selects one provider host among contractually authorized candidates. The provider must:

- Operate the actual market-data endpoint (BTCUSDT `/api/v3/klines` on `api.binance.com`, or
  XBTUSDT `/0/public/OHLC` on `api.kraken.com`)
- Permit TLS-verified connections with verifiable peer certificate/hostname/chain
- Supply rate limits, symbol mapping, region restrictions, and terms of use
- Supply signed or cryptographically attributable observations with receipts

**Fixtures, mocks, replays, generated bars, and health-only responses are NOT genuine and must be rejected.**

### 5.2 Data-rights authorization

The provider's data-governance authority must authorize:

- Research use, retention, and redistribution of the provider's data by DY-TRADES
- Recorded as rights evidence with fields: `provider`, `instrument`, `grantee`, `scope`,
  `authorized_by`, `valid_from`, `valid_until`
- Validated against the current authenticated time: `valid_from <= now < valid_until`

### 5.3 Minimum genuine observation coverage

- >=140 contiguous, recent, closed hourly BTCUSDT bars
- Real elapsed research/resolution horizon (default 20 hours)
- Nonempty genuine HTTPS receipts linked to observations
- Verified-real data lifecycle: acquisition, receipt, archive, restart/resume, and later resolution after the horizon elapses

---

## 6. Trusted-Time Requirements

### 6.1 Time sources

Trusted time must come from independently operated authenticated sources:

- NTS (RFC 8915): NTS-KE over TLS 1.3 TCP 4460 + authenticated NTP UDP 123, replay protection
- RFC 3161 TSA timestamps

**NOT trusted time:** local wall clock, sandbox clock, HTTPS `Date` header (coarse corroboration only).
The verifier requires the caller to supply authenticated observed UTC; it never reads a local clock.

### 6.2 Time evidence output

Signed envelope + data JSON with fields: `source_id`, `type` (`nts`, `rfc3161`, or `authenticated-https`),
`host`, `stratum`, `offset_seconds`, `authenticated` (true), `synced_at`.

The verifier checks `abs(offset_seconds) <= max_offset_seconds` from the policy entry.

### 6.3 Trust anchor for time

A trust anchor (ed25519-key or tsa-certificate) pinned in the policy, with `id`, `type`, `value`,
`distribution` (out-of-band), verified by the reviewer.

---

## 7. Recovery Requirements

### 7.1 Independent storage

- Separately administered destination (e.g. versioned object storage with compliance Object Lock)
- Encryption required; retention and access boundaries recorded and verified
- Storage controller's identity and key separate from the recovery custodian (custody separation)
- A second directory on the same machine is NOT off-host storage

### 7.2 Recovery keys

- Recovery/decryption keys held by an independent recovery custodian
- Threshold or dual-control preferred
- The repository contains no recovery keys and no plaintext secrets

### 7.3 Isolated recovery environment

- Separate host or network from production, dedicated to restore drills
- No shared credentials or trust with the primary environment
- Runs the same checked-out commit (the evaluated commit)
- Restores the transferred snapshot to a new path (never overwrites a published destination)
- Verifies `PRAGMA integrity_check = ok`, SHA-256 comparison of source vs. restored snapshot, and
  prediction lineage against the preserved source report

### 7.4 Recovery drill

- Transfer the closed verified snapshot to the independently controlled destination via an authenticated
  encrypted channel (reviewed SSH/SFTP with verified host keys)
- Record source and destination identities and transfer exit codes
- Test a deliberately interrupted transfer: confirm no partial destination was published; retry; record
  process exit, time, stale temp file cleanup, final verification
- On the isolated host, run `scripts/staging_recovery.py` with `NEXUS_ENV=staging` to copy the
  received snapshot to a new path; run `archive_evidence.py` and `verify_archive.py` on the
  restored file; compare SHA-256, bar/receipt/link counts

---

## 8. Independent Security Review Requirements

### 8.1 Scope

The independent security reviewer (X2) examines, at minimum:

- Source code under `nexus_ai/`, `scripts/`, `static/` at the evaluated commit
- Runtime behavior: the local unittest suite, sandboxed browser test, process-restart test
- Scanner outputs: Bandit JSON and Semgrep JSON reproduced from clean checkouts
- The process-launch boundary changes (Git identity validation, stripped child environments,
  isolated interpreter execution for Bandit/Semgrep)
- The external-evidence verifier (`scripts/external_evidence.py`) design and fail-closed behavior

### 8.2 The 11 scanner findings — required for independent disposition

**Bandit (9 findings, all LOW, exit 1):**

| # | ID | Location | Assessment required |
|---|----|----------|-------------------|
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

| # | ID | Location | Assessment required |
|---|----|----------|-------------------|
| S1 | dangerous-subprocess-use-audit | `scripts/phase4b_acceptance.py:62` | `check_output` without static string — same call as B8 |
| S2 | dangerous-subprocess-use-audit | `scripts/phase4b_acceptance.py:163` | `run` without static string — same call as B9 |

**Reviewer output required:** an attributable, commit-bound review record stating, for each finding,
whether it is accepted as-is, requires remediation, or requires compensating controls, with
justification. No blanket suppression or exclusion is permitted. The review record must be bound to
the evaluated commit via the `dy.external-evidence-envelope@1` schema with category `security_review`.

**Acceptance gate mapping:** `independent_security_review` passes only when the reviewer's `security_review`
envelope verifies against the pinned trust policy and the review reports no unresolved critical/high
issues. `risk_kill_switch` also requires independent assessment of residual risks.

---

## 9. Acceptance Execution Command

Once all external evidence is assembled:

```bash
.venv/bin/python scripts/phase4b_acceptance.py \
  --output verification-runs/<run-name> \
  --external-policy <trusted-policy-file> \
  --external-evidence <evidence-bundle-directory> \
  --external-time <authenticated-UTC YYYY-MM-DDTHH:MM:SSZ>
```

- `--external-policy`, `--external-evidence`, and `--external-time` are required together
- Without them, every external gate is `INDEPENDENT VERIFICATION REQUIRED` and `phase4b_complete` is false
- The checkout must be clean and bound to the evaluated commit; collection re-verifies HEAD before and after the run

---

## 10. Readiness Summary

| Requirement | Internally prepared? | Externally required? | Current status |
|-------------|---------------------|---------------------|----------------|
| Security scan artifacts | Yes (Bandit + Semgrep JSON reproducible) | Independent adjudication | Findings unsuppressed, dispositioned in docs/33 |
| Independent security review | No | Reviewer X2 appointed by X1 | NOT ENGAGED |
| Provider observations | No | Provider X3 + rights X4 | NOT AUTHORIZED (sandbox egress restricted) |
| Trusted time | No | Time service X5 | NOT ENGAGED |
| Off-host recovery | No | Storage X6 + keys X7 + host X8 + witness X9 | NOT ENGAGED |
| Evidence integrity | Local manifest only | Independent integrity-protected store | NOT ESTABLISHED |
| Risk/kill switch independent review | Local tests pass | Independent reviewer X2 | NOT ENGAGED |
| Cross-system acceptance | Local fixture tests | Full external chain | NOT ENGAGED |

**No acceptance can be claimed until all external participants are engaged and evidence is produced.**
