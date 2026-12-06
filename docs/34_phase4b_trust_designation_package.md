# Phase 4B trust and infrastructure designation package

**Purpose:** record the exact operational decisions required for Phase 4B external acceptance,
distinguishing decisions the repository owner can configure from decisions that require external
organizations. No trust anchor is invented here, no external party is named without their
authorization, and the PR author is not appointed as any independent authority. Phase 4B does not
close until the external decisions below are authorized and evidenced.

**Commit:** `29af9506eef9efd5d7e6bfb7808986e8fd8d2fff` plus the uncommitted process-boundary and
external-evidence engineering in this session.

## 1. Who appoints the independent security reviewer

**Decision required from an external organization.** The independent security reviewer must be
appointed by a party independent of the repository owner and the PR author — for example a
governing body, a security consortium (e.g. OSTIF / OpenSSF / GitHub Security Lab engagement), or
a contracted infosec firm with no employment or financial relationship to the operator. The owner
may *nominate* and *contract*, but may not *self-appoint* or treat self-review as independent. The
appointment must be attributable (name, organization, role, date) and bound to the evaluated commit
`29af9506...`.

**Owner-configurable:** the mechanism for recording the appointment (policy format, evidence
schema). **Externally required:** the appointer's identity, the reviewer's identity, and the
independence attestation.

## 2. How reviewer independence is established

**Externally required.** Independence is established by the appointer through: separate legal
entity/employer from the operator, no financial interest in DY-TRADES, no prior authorship of the
reviewed code, a signed conflict-of-interest disclosure, and a distinct cryptographic identity
(Ed25519 signing key) whose custody is separate from the repository and from any recovery key. The
reviewer's attestation must state the categories assessed (`security_review` at minimum), the
commit assessed, and the basis for independence. Local automation cannot assert this.

## 3. Cryptographic identities and key-distribution mechanisms required

**Externally required identities and distribution; owner-configurable policy format.**

Required roles and keys (all Ed25519, distributed out-of-band, never committed to the repository):

| Role | Key custody | Distribution |
|------|-------------|--------------|
| Independent security reviewer | Reviewer alone | Out-of-band to verifier, pinned in trust policy |
| Provider attestation signer | Provider alone | Out-of-band, pinned per provider host |
| Time attestation signer (NTS/TSA) | Time service alone | Authenticated via the time protocol itself |
| Recovery attestation signer | Recovery custodian alone | Out-of-band, separate from storage controller |
| Storage custody verifier | Storage controller alone | Out-of-band |
| Data-rights authorizer | Provider data governance | Contractual record + policy |

The trust policy (`dy.external-evidence-policy@1`) pins each signer's public key, authorized
categories, independence basis, and appointing authority. Key rotation requires a new policy
delivered over a trusted channel; keys inside an evidence envelope are never self-trusting.

## 4. Which provider host must supply genuine observations

**Externally required.** The provider host and endpoint must be contractually authorized and
independently identified: host (e.g. `api.binance.com` for BTCUSDT `/api/v3/klines`, or
`api.kraken.com` for XBTUSDT `/0/public/OHLC`), TLS peer certificate/hostname/chain, rate limits,
symbol mapping, region restrictions, and terms of use. The provider must supply signed or
cryptographically attributable observations with receipts; fixtures, mocks, replays, generated bars,
and health-only responses are not genuine. The owner may select among authorized providers, but
provider identity, authorization, and data rights come from the provider/its governance, not from
the repository.

## 5. Who authorizes the provider data rights

**Externally required.** The provider (or its designated data-governance authority) authorizes
research use, retention, and redistribution of its data, recorded in rights evidence
(`provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`) that
the external-evidence verifier checks against the current authenticated time. The owner accepts or
declines terms; it does not grant rights to itself.

## 6. Which authenticated time sources will be trusted

**Externally required.** Authenticated UTC from multiple independently operated sources, for example
NTS (RFC 8915, e.g. `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`) or RFC 3161 TSA
timestamps (e.g. freetsa), with source identity, stratum/synchronization records, offset bounds,
freshness, and disagreement handling. The local wall clock, sandbox clock, and HTTPS `Date` header
are explicitly NOT trusted time (they are coarse corroboration only). The verifier requires the
caller to supply authenticated observed time; it never reads a local clock.

## 7. Who controls independent storage

**Externally required.** A separately administered destination (e.g. versioned object storage with
compliance Object Lock) controlled by a party independent of the owner and the operator, with
encryption, retention, access boundaries, and custody recorded and verified. A second directory on
the same machine is not off-host storage. The storage controller's identity and key are separate
from the recovery key (custody separation).

## 8. Who controls recovery keys

**Externally required.** Recovery/decryption keys are held by an independent recovery custodian,
separate from the operator, the storage controller, and the reviewer. Threshold or dual-control is
preferred. The repository contains no recovery keys and no plaintext secrets.

## 9. Which isolated recovery environment will be used

**Externally required.** A separate host or network from production, dedicated to restore drills,
with no shared credentials or trust with the primary environment. The isolated environment runs the
same checked-out commit, restores the transferred snapshot to a new path, and verifies
`PRAGMA integrity_check = ok`, SHA-256 comparison, and prediction lineage against the preserved
source report.

## 10. Who independently witnesses and verifies restoration

**Externally required.** The independent security reviewer (or a designated independent witness)
witnesses the transfer, the isolated restore, integrity and continuity verification, and
interrupted-transfer handling, and signs an attributable restoration record bound to the commit.
Local scripts (`staging_recovery.py`, `verify_archive.py`, `archive_evidence.py`) produce machine
readable local reports only; they are not independent evidence.

## Decisions summary

| # | Decision | Owner-configurable? | Externally required? |
|---|----------|---------------------|----------------------|
| 1 | Reviewer appointer | Nomination only | Appointment + identity |
| 2 | Reviewer independence | Recording mechanism | Independence attestation |
| 3 | Crypto identities / key distribution | Policy format | Keys, custody, out-of-band distribution |
| 4 | Provider host + endpoint | Selection among authorized | Provider identity, TLS, rights, terms |
| 5 | Data rights authorization | Accept/decline terms | Authorization by provider governance |
| 6 | Authenticated time sources | Selection among authorized | Time service operation + authentication |
| 7 | Independent storage controller | Configuration of local policy | Separate administration + custody |
| 8 | Recovery keys | None | Independent custodian |
| 9 | Isolated recovery environment | None | Separate host/network |
| 10 | Witness + restoration verification | None | Independent witness + signed record |

## Status

All ten decisions are **PENDING EXTERNAL AUTHORIZATION**. No reviewer, provider, time service,
storage controller, recovery custodian, isolated host, or witness has been engaged for this
repository. Engineering can complete locally; Phase 4B external acceptance and closure cannot be
claimed until these decisions are authorized and evidenced. Do not appoint the PR author or the
repository owner as any independent party.
