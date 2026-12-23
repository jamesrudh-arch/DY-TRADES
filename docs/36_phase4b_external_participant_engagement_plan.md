# Phase 4B External Participant Engagement Plan

**Purpose:** move from documented requirements (docs/34, docs/33, docs/35) to genuine external
acceptance by identifying actual eligible participants, their technical/contractual requirements,
cost and access characteristics, and a practical first-contact sequence. No account is registered,
no service is purchased, no agreement is signed, and no credential is disclosed by this document.
No participant is claimed to have agreed to participate. All options below are candidates that the
repository owner must evaluate, contact, and authorize independently.

**Commit under evaluation:** `daa204a549e4bde1b74bc2bf2752b05a04c12536`
(branch `arena/74bfeb06-dy-trades`, base `main` at `8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab`).
**Evidence schemas implemented:** `scripts/external_evidence.py` implements
`dy.external-evidence-policy@1` and `dy.external-evidence-envelope@1` with per-category schemas for
reviewer, provider, time, recovery, storage, rights, and anchor categories (see
`docs/35_phase4b_external_acceptance_execution_package.md` section 7).

---

## 1. Independent security review organizations (X1 appointer, X2 reviewer)

The independent security reviewer must be appointed by an organization separate from the repository
owner and PR author, with no employment or financial relationship to the operator, no prior
authorship of the reviewed code, a signed conflict-of-interest disclosure, and an Ed25519 signing
key whose custody is separate from the repository and recovery keys.

### 1.1 Candidate organizations (factual, not engaged)

| Organization | Location / model | Relevant experience | Notes |
|--------------|------------------|---------------------|-------|
| OSTIF (Open Source Technology Improvement Fund) | US non-profit; coordinates audits for open-source projects; often with OpenSSF funding | Coordinated 20,000+ audit hours; Git, curl, jackson-core audits; works with X41 D-Sec | Acts as appointer/coordinator rather than sole auditor; can help appoint an independent reviewer |
| X41 D-Sec GmbH | Aachen, Germany; source-code security audit firm | Audited Git source code, nghttp3/ngtcp2 via OSTIF, Mozilla Firefox updater; publishes public reports | Direct source-code audit capability; experience with open-source tooling |
| Trail of Bits | US; security research and consulting; cryptography practice | Audited Aleo snarkOS/snarkVM; uses Semgrep and static analysis; publishes reports | Generalist security consultancy with source-code audit capability |
| NCC Group | Global; Cryptography Services practice | Audited Aleo snarkVM; enterprise and open-source clients; publishes research | Large consultancy; cryptography and application security |
| zkSecurity | US; cryptography-focused firm | Audits zero-knowledge, MPC, FHE protocols; practicing cryptographers | Narrower cryptography focus; may be less suited to general application review |
| Cure53 | Germany; open-source, browser, messaging audits | Publishes public audit reports; end-to-end reviews | Browser/security software focus; relevant given Chromium integration |
| GitHub Security Lab | GitHub open-source security research | Open-source security research; vulnerability discovery | Affiliated with GitHub (the host); independence from the repository owner must be confirmed |

### 1.2 Technical and contractual requirements
- Engagement scoped to commit `daa204a...`, covering `nexus_ai/`, `scripts/`, `static/`
- Reviewer must assess all 11 scanner findings (9 Bandit LOW, 2 Semgrep) with per-finding
  disposition: accepted as-is / requires remediation / requires compensating controls
- Reviewer must examine the process-launch boundary (Git identity validation, stripped child
  environments, isolated interpreter execution for Bandit/Semgrep) and the external-evidence
  verifier design
- Reviewer signs a category `security_review` envelope (`dy.external-evidence-envelope@1`) bound to
  `daa204a...`, stating categories assessed, commit assessed, and independence basis
- Reviewer Ed25519 public key pinned in trust policy; key custody separate from repository and
  recovery keys
- Appointment by X1 must be attributable (name, organization, role, date) and independent of the
  owner/operator

### 1.3 Cost and access
- Not researched to a quote; engagements are typically scoped and priced per engagement (person-days
  observed: e.g. X41 OSTIF nghttp3/ngtcp2 audit was 25 person-days over ~5 weeks)
- Access required: read access to repository at commit `daa204a...`, scanner JSON outputs, unittest
  log, acceptance report
- Owner authorization required: nomination, contracting, and funding of the engagement

### 1.4 Mapping to evidence schemas
- Policy `signers.reviewer-1`: `{public_key, categories: ["security_review","reviewer"], independent_of, appointed_by}`
- Envelope category `reviewer`: fields `role, independence_basis, appointing_authority,
  categories_assessed, statement, assessed_at`
- Gate `independent_security_review` → PASS only when reviewer envelope verifies and no
  unresolved critical/high findings remain

---

## 2. BTCUSDT/XBTUSDT data providers and data rights (X3 provider, X4 data-governance)

The provider must supply genuine observations over TLS with receipts; ≥140 contiguous closed hourly
bars; real elapsed horizon (default 20 hours). Fixtures, mocks, replays, generated bars, and
health-only responses are not genuine. Data rights must be authorized by the provider's
data-governance authority, not self-granted by the owner.

### 2.1 Binance

| Attribute | Detail |
|-----------|--------|
| Host / endpoint | `api.binance.com/api/v3/klines` (BTCUSDT, interval `1h`); market-data-only host `data-api.binance.vision` |
| Data depth | Daily klines from 17 August 2017; at most 1,000 candles per call |
| Auth | Public market data carries security type NONE (no key/signature/registration for unauthenticated klines) |
| Rate limits | Request-weight based; does not accumulate or carry over |
| Historical archive | `data.binance.vision` flat-file zipped CSV dumps (monthly/daily klines) |
| Terms governing REST market data | Binance Product Terms of Use (pointer from API docs; live page not confirmed readable by automated client as of 19 Sep 2026) |
| Archive licence | Binance Vision Dataset Terms v1.0 (updated 26 Aug 2026), CC BY-NC-SA 4.0; non-commercial only; commercial use requires a separate written enterprise data license agreement |
| Commercial redistribution | Prohibited without written consent: trading services on Binance quotes, data feeding/streaming services, profit from market data via advertising/referral |
| Rights contact | No specific email confirmed; Binance support / binance-public-data GitHub issues used for clarification requests |
| Sandbox reachability | Prior direct HTTPS attempt to api.binance.com failed with TLS EOF before HTTP (errno 6); egress restricted; not bypassed |

**Data-rights authorization (X4):** Binance data-governance must authorize research use, retention,
and redistribution in writing. The owner accepts or declines terms; it does not grant rights to
itself. Rights evidence fields: `provider: api.binance.com`, `instrument: BTCUSDT`,
`authorized_by: data-governance`, `valid_from`, `valid_until`.

### 2.2 Kraken

| Attribute | Detail |
|-----------|--------|
| Host / endpoint | `api.kraken.com/0/public/OHLC` (XBTUSDT, interval `60`) |
| Data depth | Up to 720 most recent completed candles plus current (uncommitted) candle; older data not available from this endpoint regardless of `since`; daily interval ~720 days; downloadable OHLCVT files for bulk history |
| Auth | Public REST endpoints, no authentication for market data |
| Rate limits | Public endpoints rate-limited by IP; 1 request/sec or less remains within limits; IP and pair limits for Trades/OHLC |
| Historical bulk | Downloadable OHLCVT files and time-and-sales files; no WebSocket replay service |
| Terms | Kraken API Notices state certain uses require prior authorization, including commercial non-personal use of publicly accessible market data; contact `marketdata@kraken.com` for commercial use |
| Sandbox reachability | Prior direct HTTPS attempt to api.kraken.com failed with TLS EOF before HTTP (errno 6); egress restricted; not bypassed |

**Data-rights authorization (X4):** Kraken (or marketdata@kraken.com) must authorize the intended
use in writing before any public redistribution or commercial use. Rights evidence fields:
`provider: api.kraken.com`, `instrument: XBTUSDT`, `authorized_by: data-governance`,
`valid_from`, `valid_until`.

### 2.3 Technical and contractual requirements
- Provider host must be contractually authorized; TLS peer certificate/hostname/chain verified
- ≥140 contiguous closed hourly bars, real elapsed horizon (default 20 hours)
- Nonempty genuine HTTPS receipts linked to observations; new persistent observations required
- Verified-real lifecycle: acquisition, receipt, archive, restart/resume, later resolution after
  horizon elapses
- Rights evidence checked against authenticated time: `valid_from <= now < valid_until`

### 2.4 Mapping to evidence schemas
- Policy `providers`: `{host, endpoint, instrument, rights_authorized_by}`
- Envelope category `provider`: fields `host, endpoint, instrument, observation_count,
  bars_received, first_bar, last_bar, receipt_sha256, tls_verified, rights_granted_by,
  data_freshness_seconds`
- Envelope category `rights`: fields `provider, instrument, grantee, scope, authorized_by,
  valid_from, valid_until`
- Gate `provider_observations` → PASS only when both `provider` and `rights` envelopes verify

### 2.5 Cost and access
- Market data endpoints are technically free/unauthenticated; commercial redistribution or enterprise
  archive access may require written license (Binance) or prior authorization (Kraken)
- Cost unknown until provider contacted; Binance commercial license has no published price
- Owner authorization required: accept/decline provider terms, select provider host

---

## 3. Authenticated time services (X5)

Authenticated UTC from multiple independently operated sources; local wall clock, sandbox clock, and
HTTPS `Date` explicitly NOT trusted. NTS (RFC 8915) or RFC 3161 TSA.

### 3.1 NTS options (RFC 8915)

| Service | Host | Notes |
|---------|------|-------|
| Cloudflare | `time.cloudflare.com` | NTS since June 2019; operates at scale |
| Meta | `nts.meta.com` | NTS RFC 8915; free; open source (github.com/facebook/time); NTS-KE at nts.meta.com, NTP served by time.meta.com after negotiation |
| Netnod | `nts.ntp.se` / `nts.netnod.se` | Free NTS; Swedish; traceable to UTC(SP) within 250 ns; caesium clocks; funded by Swedish PTS |
| Client support | chrony, ntpsec | NTS implemented; absent from stock Android/iOS time clients |

**NTS protocol:** NTS-KE over TLS 1.3 TCP 4460 (ALPN `ntske/1`), then authenticated NTP over UDP 123
with AEAD extension fields and replay protection. Requires two or more distinct authenticated sources
agreeing within tolerance; no silent downgrade to unauthenticated NTP.

### 3.2 RFC 3161 TSA options

| Service | Host / access | Notes |
|---------|---------------|-------|
| FreeTSA | `https://freetsa.org/tsr` | Free, community-run, OpenSSL/curl; no warranty, no uptime guarantee, no qualified status; basic timestamp only; TSA certificate updated 16 Mar 2026, valid to Feb 2040; ECC P-384 |
| Certum / Asseco | `time.certum.pl` | Free public basic TSA for private/non-profit use; qualified option available; audited CA since 2002 |
| DigiCert | `timestamp.digicert.com` | Free code-signing RFC 3161 TSA, not eIDAS qualified; paid qualified eIDAS via DigiCert Europe / QuoVadis (EU Trusted List) |
| SK ID Solutions | Estonia | Qualified RFC 3161 timestamps; enterprise-tier |

### 3.3 Technical and contractual requirements
- Multiple independently operated sources for disagreement detection
- Source identity, stratum/synchronization records, offset bounds, freshness
- Caller supplies authenticated observed UTC to the verifier; verifier never reads a local clock
- `abs(offset_seconds) <= max_offset_seconds` from policy entry
- Time evidence fields: `source_id, type, host, stratum, offset_seconds, authenticated, synced_at`

### 3.4 Mapping to evidence schemas
- Policy `trusted_time`: `{id, type, host, max_offset_seconds}` where type in
  `(nts, rfc3161, authenticated-https)`
- Policy `trusted_anchors`: `{id, type, value, distribution}` where type in
  `(ed25519-key, tsa-certificate)`; for RFC 3161 the anchor value is the TSA certificate
- Envelope category `time`: fields `source_id, type, host, stratum, offset_seconds,
  authenticated, synced_at`
- Envelope category `anchor`: fields `anchor_id, type, value, distribution, verified_by`
- Gate `trusted_time` → PASS only when time envelope verifies, source in policy, authenticated,
  offset within bound

### 3.5 Cost and access
- FreeTSA: free, no account; suitable as technical proof, not legal evidence
- Certum free basic TSA: free for private/non-profit; qualified is paid
- DigiCert free code-signing TSA: free; qualified paid
- Owner authorization required: selection of time source(s)

---

## 4. Independent storage with retention controls and separate key custody (X6)

A separately administered destination controlled by a party independent of the owner and operator,
with encryption, retention, access boundaries, and custody verified. Compliance-mode Object Lock
preferred (no one, including root, can delete/shorten retention). Storage controller's key separate
from recovery custodian's key (custody separation).

### 4.1 Candidate storage providers

| Provider | Feature | Notes |
|----------|---------|-------|
| AWS S3 | Object Lock: Compliance mode (no override, including root), Governance mode (bypass permission), legal hold; max 100 years retention; versioning required; cannot disable once enabled | KMS customer-managed keys or external HSM for key custody; CloudTrail audit logging with cross-account delivery |
| Google Cloud Storage | Object Retention Lock: Locked/Compliance mode permanent, Unlocked/Governance; retain-until time; bucket lien on project deletion | Cloud KMS keys; detailed audit logging |
| IBM Cloud Object Storage | Object Lock: Compliance mode (no decrease/removal before retain-until), Governance mode; legal hold; Key Protect / Hyper Protect Crypto Services | Root key protected from deletion while bucket has Object Lock enabled |

### 4.2 Technical and contractual requirements
- Independently administered (separate account/control plane from production)
- Encryption at rest with customer-controlled or external-HSM keys
- Retention controls (compliance-mode WORM preferred)
- Access boundaries recorded and verified
- Storage controller identity and key separate from recovery custodian (custody separation)
- Storage evidence fields: `controller, location, encryption, access_boundary, verified_by`

### 4.3 Mapping to evidence schemas
- Policy `independent_storage`: `{controller, location, encryption_required}`
- Envelope category `storage`: fields `controller, location, encryption, access_boundary, verified_by`
- Gate `evidence_integrity` → PASS only when `storage` and `anchor` envelopes verify

### 4.4 Cost and access
- Costs vary by provider, region, retention duration, egress; not quoted here
- Owner authorization required: configure storage pointers, accept retention/cost commitments
- No account registered or service purchased by this document

---

## 5. Independent recovery keys (X7)

Recovery/decryption keys held by an independent recovery custodian, separate from the operator,
storage controller, and reviewer. Threshold or dual-control preferred. The repository contains no
recovery keys and no plaintext secrets.

### 5.1 Technical requirements
- Independent custodian (not the operator, not the storage controller, not the reviewer)
- Threshold or dual-control key custody
- Key material distributed out-of-band, never committed to the repository
- Key rotation requires a new trust policy delivered over a trusted channel

### 5.2 Mapping to evidence schemas
- Covered indirectly via `recovery.key_custody_separated` (true) and
  `storage.controller` independence; keys themselves are not repository artifacts

### 5.3 Cost and access
- Depends on custodian arrangement (could be internal role at an independent organization or
  external key-management service); not quoted
- Owner authorization required: none to appoint (must be external); owner must accept that it does
  not control recovery keys

---

## 6. Isolated recovery environment (X8)

A separate host or network from production, dedicated to restore drills, with no shared credentials
or trust with the primary environment. Runs the same checked-out commit, restores snapshot to a new
path, verifies `PRAGMA integrity_check = ok`, SHA-256 comparison, prediction lineage.

### 6.1 Candidate models

| Model | Description | Providers / references |
|-------|-------------|----------------------|
| Isolated Recovery Environment (IRE) / clean room | Logically and physically separated enclave; no shared auth/tooling/infrastructure; one-way data flow; independent DNS/DHCP/identity; WORM storage; isolated KMS/HSM | Google Cloud IRE guidance; VMware Live Cyber Recovery (Broadcom); Scality clean room |
| Cloud cyber recovery vault | Separate AWS account; no trust relationship to production; no VPC peering; Compliance mode; customer-managed KMS keys | AWS cyber recovery reference architecture |
| Physical/operational air gap | Tape or removable media rotated offline/offsite; or vault appliance with scheduled replication window | Last-resort tier-0 copy; on-premises cost |

### 6.2 Technical and contractual requirements
- Separate host or network from production; no shared credentials/trust
- Independent identity services (does not trust production directory)
- Restored snapshot to a new path (never overwrites a published destination)
- `PRAGMA integrity_check = ok`, SHA-256 compare source vs restored, lineage verification
- Interrupted-transfer test: no partial destination published; retry with exit codes, cleanup
- Hard-kill temp file inspection and removal after verifying no operation active
- Recovery evidence fields: `isolated_host, storage_controller, snapshot_sha256,
  restore_verified, integrity_check, key_custody_separated, restored_at`

### 6.3 Mapping to evidence schemas
- Policy `recovery`: `{isolated_host, key_custody_separation_required}`
- Envelope category `recovery`: fields above
- Gate `off_host_recovery` → PASS only when `recovery` and `storage` envelopes verify

### 6.4 Cost and access
- Cloud IRE: standing cost for always-on environment plus restore/compute/egress during drills;
  on-demand provisioning lowers standing cost
- Physical air gap: media handling, hardware on hand, slower restore
- Owner authorization required: accept isolated-environment arrangement and costs

---

## 7. Independent restoration witness (X9)

The independent security reviewer (X2) or a designated independent third party witnesses transfer,
isolated restore, integrity/continuity verification, interrupted-transfer handling, and signs an
attributable restoration record bound to commit `daa204a...`.

### 7.1 Technical requirements
- Independent of operator; not the storage controller
- Signs restoration record bound to commit
- Local scripts (`staging_recovery.py`, `verify_archive.py`, `archive_evidence.py`) produce
  machine-readable local reports only — not independent evidence

### 7.2 Cost and access
- Typically folded into the independent reviewer engagement or a separate witnessing arrangement;
  not quoted

---

## 8. Summary matrix: participant → decision type → evidence category → gate

| Participant | Decision type | Evidence category | Acceptance gate |
|-------------|---------------|-------------------|-----------------|
| X1 Reviewer appointer | External (appointment) | — | — |
| X2 Independent security reviewer | External (independence attestation) | reviewer | independent_security_review |
| X3 Provider host | External (provider identity, TLS, terms) | provider | provider_observations |
| X4 Data-governance authority | External (data-rights authorization) | rights | provider_observations |
| X5 Time service(s) | External (authenticated UTC) | time | trusted_time |
| X6 Storage controller | External (separate administration, custody) | storage | evidence_integrity |
| X7 Recovery key custodian | External (key custody separation) | recovery (indirect) | off_host_recovery |
| X8 Isolated recovery environment | External (separate host/network) | recovery | off_host_recovery |
| X9 Restoration witness | External (signed restoration record) | recovery (indirect) | off_host_recovery |

Gates not covered by category envelopes: `security_scan` (scanner outputs + independent
adjudication), `risk_kill_switch` (independent assessment of residual risks), `cross_system` (full
chain), `regression_browser_restart` (local execution — already PASS).

---

## 9. Costs, access requirements, and outstanding owner authorizations

### 9.1 Costs (not quoted; all are estimates pending vendor contact)
- Independent security review: engagement-scoped (person-days model); requires owner funding and
  contracting authorization
- Provider data: technically free endpoints; commercial redistribution/enterprise archive may require
  paid written license (price unpublished for Binance; Kraken requires prior authorization)
- Authenticated time: FreeTSA and DigiCert code-signing TSA free; Certum free basic for
  private/non-profit; qualified/paid TSAs cost varies
- Independent storage: provider storage + egress + KMS/HSM key management; varies by retention and
  volume
- Recovery keys/custody: depends on custodian arrangement; not quoted
- Isolated recovery environment: standing cloud cost or on-demand provisioning; egress and compute
  during drills
- Restoration witness: typically folded into reviewer engagement or separate arrangement

### 9.2 Access requirements
- Reviewer: read access to repo at `daa204a...`, scanner JSON, unittest log, acceptance report
- Provider: network access to provider endpoint (currently blocked by sandbox egress — must be
  resolved on an authorized host)
- Time service: TCP 4460 (NTS-KE) and UDP 123 (authenticated NTP) or HTTPS to TSA
- Storage: write access to independently controlled destination; encryption key access
- Recovery environment: separate host/network; restore and validation compute
- Witness: observe transfer and restore; sign record

### 9.3 Outstanding owner authorizations
The repository owner must explicitly authorize:
1. Nomination and contracting of the independent security reviewer (O5)
2. Acceptance or decline of provider data-rights terms (O2)
3. Selection of provider host among authorized candidates (O1)
4. Selection of authenticated time source(s) (O3)
5. Configuration of trust-policy and evidence paths (O4)
6. Funding for all external engagements
7. Acceptance that the owner does NOT control recovery keys or the isolated environment

---

## 10. Practical engagement plan — first external party to contact and why

### 10.1 Recommended sequence

**Step 1 (first contact): Independent security review coordinator — OSTIF.**

**Why first:**
- The `independent_security_review` gate is a hard dependency for `risk_kill_switch` and is one of
  the two gates that cannot be satisfied by any other participant.
- OSTIF is a non-profit that specializes in appointing and coordinating independent auditors for
  open-source projects (it is not itself claiming to be the reviewer; it coordinates the
  appointment). This matches the requirement that the appointer (X1) be separate from the owner and
  that the reviewer (X2) be independent with a separate Ed25519 key and COI disclosure.
- OSTIF has a documented track record (20,000+ audit hours, public reports, OpenSSF partnership)
  and can help scope, fund, and contract the review independent of the repository owner.
- Engaging the reviewer first establishes the trust-policy signer for `security_review`, which is a
  prerequisite for the `independent_security_review` gate and for the reviewer to later act as
  restoration witness (X9) if designated.

**Step 2: Provider selection and data-rights (X3/X4).**
Contact Binance (`api.binance.com` klines) and/or Kraken (`api.kraken.com` OHLC) to confirm
current terms, commercial redistribution requirements, and obtain written data-rights authorization.
This is needed for the `provider_observations` gate and is the longest-lead item (written license
negotiation, unpublished pricing). Sandbox egress to both providers previously failed (TLS EOF) and
must be resolved on an authorized host outside the sandbox.

**Step 3: Authenticated time (X5).**
Contact/select time sources: Cloudflare `time.cloudflare.com`, Meta `nts.meta.com`, Netnod
`nts.netnod.se` for NTS; FreeTSA or Certum/DigiCert for RFC 3161. At least two independent sources
for disagreement. FreeTSA requires no account and can be used immediately for technical proof
(not legal evidence); qualified TSAs require contracting.

**Step 4: Independent storage and recovery (X6/X7/X8).**
Provision independently controlled, encrypted, retention-locked storage (AWS S3 Object Lock
Compliance mode, Google Cloud Object Retention Lock Locked mode, or IBM Cloud Object Storage Object
Lock Compliance mode) with customer-managed or external-HSM keys; appoint independent recovery key
custodian; prepare isolated recovery environment.

**Step 5: Restoration witness (X9).**
Designate the independent reviewer (X2) or an independent third party to witness the recovery drill
and sign the restoration record.

**Step 6: Evidence generation and acceptance rerun (Phase C–D of docs/35).**
Generate per-category evidence, pin keys in the trust policy, run
`scripts/phase4b_acceptance.py --external-policy --external-evidence --external-time` on the clean
checkout at `daa204a`. All evidence-backed gates must be PASS.

**Step 7: Closure and merge (Phase E of docs/35).**
Independent reviewer signs off; verify branch protection and required checks; obtain explicit merge
authorization; merge PR #1 only after all mandatory conditions are satisfied.

### 10.2 Blocking rules (restated)
- Do not modify source code, create commits, change acceptance requirements, or advance Phase 5.
- Do not register accounts, purchase services, sign agreements, or disclose credentials without
  explicit owner authorization.
- Do not claim any participant has agreed to participate.
- Do not represent synthetic acceptance tests as external acceptance.
- Do not merge PR #1 while any gate is INDEPENDENT VERIFICATION REQUIRED, FAIL, or REJECT, or while
  `mergeable_state` is unstable.

### 10.3 What this document is NOT
- It is not a contract, agreement, or engagement letter.
- It does not name any participant as having agreed.
- It does not quote prices or guarantee availability.
- It does not register any account or disclose any credential.
- It does not weaken any acceptance condition, scanner configuration, or gate.
