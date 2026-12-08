# Phase 4B X1–X9 Engagement Specifications

**Repository:** `jamesrudh-arch/DY-TRADES`  
**Branch:** `arena/74bfeb06-dy-trades`  
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`  
**Date:** 2026-12-07 (UTC)

---

## Purpose

Actionable engagement specifications for all nine external participants (X1–X9) required for Phase 4B external acceptance. Each specification includes qualification, responsibility, evidence, acceptance criteria, independence, authorization, dependencies, and completion conditions.

**No participant has been contacted or engaged.** These are specifications only — no accounts registered, no agreements signed, no credentials disclosed, no money spent.

---

## X1 — Reviewer Appointer (External Organization)

| Element | Specification |
|---------|---------------|
| **Required qualification** | Separate legal entity from the DY-TRADES operator/owner with no financial interest in DY-TRADES. Willing to serve as reviewer appointer. Examples: OSTIF, OpenSSF, contracted infosec firm. |
| **Exact responsibility** | Appoints the independent security reviewer (X2). Issues an attributable appointment record bound to commit `3bbb213...`, with appointer name/org/role/date. |
| **Required evidence** | Signed appointment record (`verification-runs/reviewer-appointment.json`) with Ed25519 signature by the appointer. |
| **Acceptance criteria** | Appointment record verifies cryptographically; appointer is independent of operator/owner; appointment is bound to the evaluated commit. |
| **Independence requirements** | Must be a separate legal entity from operator/owner. No financial interest in DY-TRADES. |
| **Required authorization** | Owner nominates candidate; X1 independently agrees to serve. Owner may contract but not appoint. |
| **Dependencies** | O6 = proceed (owner authorizes Phase B engagement). |
| **Completion conditions** | Appointment record signed and delivered over a trusted channel. X2 appointed and accepts. |

---

## X2 — Independent Security Reviewer

| Element | Specification |
|---------|---------------|
| **Required qualification** | Separate employer from DY-TRADES operator/owner. No financial interest in DY-TRADES. No prior authorship of reviewed code. Signed conflict-of-interest disclosure. Ed25519 signing key with custody separate from repository and recovery keys. |
| **Exact responsibility** | Assesses application source code, runtime behavior, and scanner outputs (Bandit 9 LOW + Semgrep 2 findings). Signs `security_review` attestation bound to commit `3bbb213...`. |
| **Required evidence** | Reviewer evidence data JSON + signed envelope (category `reviewer`). Fields: `role`, `independence_basis`, `appointing_authority`, `categories_assessed`, `statement`, `assessed_at`. |
| **Acceptance criteria** | Signature verifies against pinned public key; reviewer is authorized for `security_review` category; appointment matches signer; attestation is not stale (within `evidence_max_age_seconds`); `independence_basis != 'self'`. |
| **Independence requirements** | Separate employer, no financial interest, no prior authorship, signed COI disclosure. |
| **Required authorization** | X1 appoints X2. Owner may contract but not appoint. |
| **Dependencies** | X1 appointment. O5 appointment mechanism established. |
| **Completion conditions** | Independent security review completed and signed; attestation bound to commit `3bbb213...`; all scanner findings independently dispositioned (no blanket suppression). |

---

## X3 — Provider Host Operator

| Element | Specification |
|---------|---------------|
| **Required qualification** | Contractually authorized provider with contractual access for the owner. Must supply genuine observations over TLS with receipts. Candidates: Binance (`api.binance.com`, BTCUSDT), Kraken (`api.kraken.com`, XBTUSDT). |
| **Exact responsibility** | Runs acquisition on authorized host: >=140 contiguous closed hourly BTCUSDT/XBTUSDT bars, real elapsed horizon, receipts, TLS verification, restart/resume capability. |
| **Required evidence** | Provider evidence data JSON + signed envelope (category `provider`). Fields: `host`, `endpoint`, `instrument`, `observation_count`, `bars_received`, `first_bar`, `last_bar`, `receipt_sha256`, `tls_verified`, `rights_granted_by`, `data_freshness_seconds`. |
| **Acceptance criteria** | Provider host/instrument in trust policy; TLS verified; observation_count >= 140; data_freshness_seconds > 0 and <= evidence_max_age_seconds; rights_granted_by matches policy. |
| **Independence requirements** | Independent of DY-TRADES, contractually authorized. |
| **Required authorization** | Owner (O1) selects provider; owner establishes contractual access. Sandbox egress currently blocked — deployment environment must allow outbound HTTPS. |
| **Dependencies** | O1 decision. O2 (data rights accepted). X4 (data-governance authority). |
| **Completion conditions** | >=140 contiguous closed hourly bars acquired with receipts; TLS verified; observations archived with lineage hashing. |

---

## X4 — Provider Data-Governance Authority

| Element | Specification |
|---------|---------------|
| **Required qualification** | Designated data-governance authority within the provider's organization. Can authorize research use, retention, and redistribution of provider data. |
| **Exact responsibility** | Authorizes research use/retention/redistribution of provider data. Issues rights evidence with `authorized_by` field. |
| **Required evidence** | Rights evidence data JSON + signed envelope (category `rights`). Fields: `provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`. |
| **Acceptance criteria** | Provider/instrument in trust policy; `authorized_by` matches policy's `rights_authorized_by`; `valid_from <= now < valid_until` (currently valid). |
| **Independence requirements** | Part of or designated by provider governance — not the DY-TRADES owner. |
| **Required authorization** | Owner (O2) accepts or declines terms. X4 issues rights evidence. |
| **Dependencies** | X3 engagement (provider selected). O2 decision. |
| **Completion conditions** | Data-rights terms accepted; rights evidence signed and valid for the acceptance period. |

---

## X5 — Authenticated Time Service(s)

| Element | Specification |
|---------|---------------|
| **Required qualification** | Independently operated authenticated UTC source (NTS RFC 8915 or RFC 3161 TSA). Candidates: `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`, `ptbtime1.ptb.de`, `nts.time.nl`. |
| **Exact responsibility** | Supplies authenticated UTC with offset bounds and freshness. Multiple sources recommended for disagreement detection. |
| **Required evidence** | Time evidence data JSON + signed envelope (category `time`). Fields: `source_id`, `type`, `host`, `stratum`, `offset_seconds`, `authenticated`, `synced_at`. |
| **Acceptance criteria** | Time source in trust policy; `authenticated == true`; `abs(offset_seconds) <= max_offset_seconds`; source identity matches pinned trust anchor. |
| **Independence requirements** | Independently operated, not the local host. |
| **Required authorization** | Owner (O3) selects time source(s). Network access to NTS-KE (TCP 4460) and NTP (UDP 123) required — outside sandbox allowlist. |
| **Dependencies** | O3 decision. |
| **Completion conditions** | Authenticated time evidence from at least one (preferably multiple) NTS/TSA source(s); offset within bound; freshness confirmed. |

---

## X6 — Independent Storage Controller

| Element | Specification |
|---------|---------------|
| **Required qualification** | Separately administered destination for versioned, encrypted, retention-locked storage. Candidates: AWS S3 Object Lock, IBM Cloud Object Storage Object Lock, Cloudian HyperStore, Wasabi, Backblaze B2. |
| **Exact responsibility** | Administers the storage destination. Encryption required. Retention and access boundaries recorded and verified. |
| **Required evidence** | Storage evidence data JSON + signed envelope (category `storage`). Fields: `controller`, `location`, `encryption`, `access_boundary`, `verified_by`. |
| **Acceptance criteria** | Controller matches `independent_storage.controller` in policy; encryption present; access boundaries defined. |
| **Independence requirements** | Separately administered from owner/operator. |
| **Required authorization** | Owner (O4) configures policy pointers. Storage service contract requires owner authorization. |
| **Dependencies** | O4 decision. X3 (archive snapshots to transfer). |
| **Completion conditions** | Storage destination provisioned; archive snapshotted and transferred via authenticated encrypted channel; retention lock active. |

---

## X7 — Recovery Key Custodian

| Element | Specification |
|---------|---------------|
| **Required qualification** | Independent custodian separate from operator, storage controller (X6), and reviewer (X2). Holds recovery/decryption keys (threshold or dual-control preferred). |
| **Exact responsibility** | Holds recovery/decryption keys. No plaintext secrets in repository. |
| **Required evidence** | Key custody confirmation (part of recovery category evidence). |
| **Acceptance criteria** | Key custody separated from operator, storage controller, and reviewer. |
| **Independence requirements** | Separate from operator, storage controller, and reviewer. |
| **Required authorization** | No direct owner role. Custodial services may require owner authorization for spending. |
| **Dependencies** | X6 (storage controller). X8 (isolated recovery environment). |
| **Completion conditions** | Keys generated and distributed out-of-band; threshold/dual-control setup confirmed. |

---

## X8 — Isolated Recovery Environment Operator

| Element | Specification |
|---------|---------------|
| **Required qualification** | Separate host or network with no shared credentials or trust with production. Runs the same checked-out commit (`3bbb213...`). |
| **Exact responsibility** | Runs restore drills: restores to new path, verifies `PRAGMA integrity_check = ok`, SHA-256 comparison, prediction lineage, interrupted-transfer handling. |
| **Required evidence** | Recovery evidence data JSON + signed envelope (category `recovery`). Fields: `isolated_host`, `storage_controller`, `snapshot_sha256`, `restore_verified`, `integrity_check`, `key_custody_separated`, `restored_at`. |
| **Acceptance criteria** | `isolated_host` matches `recovery.isolated_host` in policy; `restore_verified == true`; `integrity_check == 'ok'`; `key_custody_separated == true`. |
| **Independence requirements** | Separate host/network, no shared trust with production. |
| **Required authorization** | No direct owner role. Infrastructure costs require owner authorization. |
| **Dependencies** | X6 (storage). X7 (key custody). |
| **Completion conditions** | Isolated restore completed; integrity check passed; SHA-256 comparison verified; lineage confirmed; interrupted-transfer handling tested. |

---

## X9 — Independent Restoration Witness

| Element | Specification |
|---------|---------------|
| **Required qualification** | Independent witness (reviewer X2 or designated third party). Separate from operator. |
| **Exact responsibility** | Witnesses transfer, isolated restore, integrity/continuity checks, interrupted-transfer handling. Signs restoration record bound to commit `3bbb213...`. |
| **Required evidence** | Signed restoration record. |
| **Acceptance criteria** | Witness is independent of operator; restoration record bound to evaluated commit; signature verifies. |
| **Independence requirements** | Separate from operator. |
| **Required authorization** | No direct owner role. Witness fees may require owner authorization. |
| **Dependencies** | X8 (recovery drill). X2 (if reviewer serves as witness). |
| **Completion conditions** | Witness attends recovery drill; signs restoration record; record bound to commit `3bbb213...`. |

---

## Engagement Readiness Summary

| Participant | Can be prepared internally? | Requires owner authorization? | Requires independent third party? | Current status |
|-------------|----------------------------|------------------------------|----------------------------------|----------------|
| X1 | No | Yes | Yes | NOT ENGAGED |
| X2 | No | Yes | Yes | NOT ENGAGED |
| X3 | No | Yes | Yes | NOT AUTHORIZED (sandbox egress restricted) |
| X4 | No | Yes | Yes | NOT ENGAGED |
| X5 | No | Yes | Yes | NOT ENGAGED |
| X6 | No | Yes | Yes | NOT ENGAGED |
| X7 | No | No direct | Yes | NOT ENGAGED |
| X8 | No | No direct | Yes | NOT ENGAGED |
| X9 | No | No direct | Yes | NOT ENGAGED |

**All 9 external participants require independent third-party engagement. None can be prepared internally.**
