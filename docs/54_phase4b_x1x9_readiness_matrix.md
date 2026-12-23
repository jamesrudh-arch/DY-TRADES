# Phase 4B X1–X9 External Engagement Readiness Matrix

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)
**Status:** Readiness reference. No external participant has been engaged or contacted.

---

## Purpose

Provide a readiness matrix for all nine external participants (X1–X9) required for Phase 4B external acceptance. This document identifies suitable organizations/operators, their requirements, and engagement prerequisites. No participant is named as accepted or engaged by this document.

---

## X1–X9 Readiness Matrix

| # | Participant | Role | Requires owner auth? | Requires independent third party? | Can be prepared internally? | Current status | Suitable candidates (uncontacted) |
|---|-------------|------|---------------------|----------------------------------|---------------------------|----------------|-----------------------------------|
| X1 | Reviewer appointer | External org appoints X2; issues attributable appointment bound to commit | Yes — owner may nominate but not self-appoint | Yes — separate legal entity from operator/owner | No | NOT ENGAGED | OSTIF (contactus@ostif.org), OpenSSF, contracted infosec firm |
| X2 | Independent security reviewer | Assesses source, runtime, scanner findings; signs `security_review` attestation | Yes — owner may contract but not appoint | Yes — separate employer, no prior authorship, COI disclosure, Ed25519 key | No | NOT ENGAGED | Appointed by X1 from: Trail of Bits, Include Security, X-41 DSec, Shielder, etc. |
| X3 | Provider host operator | Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts | Yes — owner selects from authorized candidates | Yes — independent of DY-TRADES, contractually authorized | No | NOT AUTHORIZED (sandbox egress restricted; Binance/Kraken TLS EOF) | Binance (`api.binance.com`), Kraken (`api.kraken.com`) |
| X4 | Provider data-governance authority | Authorizes research use/retention/redistribution of provider data | Yes — owner accepts/declines terms | Yes — part of or designated by provider governance | No | NOT ENGAGED | Provider's designated data-governance authority |
| X5 | Authenticated time service(s) | Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) | Yes — owner selects from authorized candidates | Yes — independently operated, not the local host | No | NOT ENGAGED | Cloudflare `time.cloudflare.com`, Netnod `nts.netnod.se`, PTB `ptbtime1.ptb.de`, Meta `nts.meta.com`, SIDN `nts.time.nl` |
| X6 | Independent storage controller | Administers versioned, encrypted, retention-locked destination | Yes — owner configures policy pointers | Yes — separately administered from owner/operator | No | NOT ENGAGED | AWS S3 Object Lock, IBM Cloud Object Storage Object Lock, Cloudian HyperStore, Wasabi, Backblaze B2 |
| X7 | Recovery key custodian | Holds recovery/decryption keys (threshold/dual-control preferred) | No direct owner role | Yes — separate from operator, storage controller, reviewer | No | NOT ENGAGED | Independent custodian service |
| X8 | Isolated recovery environment operator | Runs restore drills on separate host/network with no shared credentials/trust with production | No direct owner role | Yes — separate host/network, no shared trust with production | No | NOT ENGAGED | Isolated host/network provider |
| X9 | Independent restoration witness | Witnesses transfer, restore, integrity checks; signs restoration record | No direct owner role | Yes — reviewer X2 or designated third party | No | NOT ENGAGED | X2 reviewer or independent third party |

---

## Engagement Prerequisites

| Step | Prerequisite | Owner action |
|------|-------------|--------------|
| O1 | Provider host selected | Choose Binance or Kraken |
| O2 | Data rights accepted/declined | Review provider's terms |
| O3 | Time source(s) selected | Choose NTS/TSA source(s) |
| O4 | Trust-policy paths configured | Set file paths and schema |
| O5 | Appointment mechanism established | Choose recording mechanism |
| O6 | Proceed/decline decided | Authorize Phase B engagement |

**All O1–O6 decisions must be complete (with O6 = proceed) before Phase B external engagement can begin.**

---

## Engagement Sequence

### Phase A: Owner Arrangements (no external execution)
1. O1–O6 decisions completed
2. O6 = proceed

### Phase B: External Participant Engagement (requires O6 = proceed)
1. X1 appointed by owner nomination; X1 agrees to serve as appointer
2. X1 appoints X2 (independent security reviewer)
3. X2 establishes independence, generates Ed25519 key, signs COI disclosure
4. X3 provider authorized (contractual access established)
5. X4 data-governance authority authorizes data rights
6. X5 time service(s) operate authenticated UTC source(s)
7. X6 storage controller provisions destination
8. X7 recovery key custodian holds keys
9. X8 isolated recovery environment prepared
10. X9 restoration witness designated

### Phase C: Evidence Generation (requires Phase B complete)
1. C1: Provider runs acquisition (>=140 contiguous closed hourly bars)
2. C2: Time service produces authenticated time evidence
3. C3: Archive snapshotted and transferred to independent storage
4. C4: Recovery drill on isolated host
5. C5: Restoration witness signs record
6. C6: Security reviewer assesses code and findings

### Phase D: External Acceptance Execution (requires Phase C complete)
1. Run acceptance script with external policy, evidence, and authenticated time
2. All evidence-backed gates PASS
3. Security scan independently adjudicated
4. Regression/browser/restart re-confirmed
5. `phase4b_complete = true`

### Phase E: Closure Authorization (requires Phase D complete)
1. X2 signs off on acceptance report
2. Owner reviews PR #1
3. Branch protection verified
4. Explicit merge authorization obtained
5. PR #1 merged
6. Merge commit verified

---

## Costs Requiring Owner Authorization

| Item | Potential cost | Authorization decision |
|------|---------------|----------------------|
| Independent security reviewer engagement | Reviewer fees | O6 |
| Provider data access/rights | Data fees, API costs | O1, O2 |
| Authenticated time service | NTS/TSA service fees | O3 |
| Independent storage controller | Storage service fees | O4 |
| Isolated recovery environment | Host/infrastructure costs | O6 |
| Legal/contractual review | Legal fees | O6 |

**No spending has been incurred or authorized to date.**
