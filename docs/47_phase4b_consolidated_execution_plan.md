# Phase 4B Consolidated Execution Plan

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Engineering base commit:** `785e74994df165b537203ad66a4fc6c667fcf16d`
**Date:** 2026-12-06 (UTC)
**Status:** Phase 4B engineering complete and frozen. External acceptance blocked on O1-O6 owner decisions and X1-X9 external participant engagement.

---

## 1. Executive Summary

Phase 4B engineering is complete (347 tests pass, 0 failed, 0 skipped). All remaining work is external acceptance — requiring 6 owner decisions (O1-O6) and engagement of 9 independent external participants (X1-X9). This plan consolidates everything needed to move from the current state to Phase 4B closure and PR #1 merge authorization.

**No Phase 5 work may begin until Phase 4B is actually closed.**

---

## 2. Owner Approvals (O1-O6)

### O4 — Trust-Policy Format and Evidence-Path Configuration (LOCALLY DECIDABLE)

**Recommendation:** Approve immediately.

**Evidence-based recommendation:**
- Trust policy schema: `dy.external-evidence-policy@1` (already implemented in `scripts/external_evidence.py`)
- Trust policy file path: `verification-runs/trust-policy.json` (new directory, owner-controlled)
- Evidence bundle directory: `verification-runs/evidence-bundle/` (new directory, owner-controlled)
- These paths are local configuration only — no external dependency

**Implementation:** Create the directories and an empty trust policy template. The owner fills in signer public keys and categories as external participants are engaged.

### O5 — Reviewer Appointment Mechanism (LOCALLY DECIDABLE for mechanism; EXTERNAL for appointer)

**Recommendation:** Approve the recording mechanism immediately.

**Evidence-based recommendation:**
- Recording mechanism: Signed appointment record stored as `verification-runs/reviewer-appointment.json`
- Format: JSON with fields — appointer organization, appointer name/role, reviewer name/org/role, date, commit bound, appointment scope
- Storage: Alongside the trust policy in `verification-runs/`
- **Critical constraint:** The appointer (X1) must be a separate legal entity from the operator/owner with no financial interest in DY-TRADES. The owner may nominate but NOT self-appoint.

**Implementation:** Create the appointment record template. The appointer (X1) fills in and signs it when engaged.

### O1 — Provider Host Selection (REQUIRES OWNER INPUT)

**Information required from owner:**
- Which provider the owner has contractual access to: `api.binance.com` (BTCUSDT `/api/v3/klines`) or `api.kraken.com` (XBTUSDT `/0/public/OHLC`)
- Confirmation that the provider permits research use, retention, and redistribution of its data
- Provider's endpoint identity, TLS certificate/hostname/chain, rate limits, symbol mapping, region restrictions, terms of use

**Current sandbox constraint:** Neither Binance nor Kraken is reachable from the sandbox (previous attempts: TLS EOF before HTTP). The owner must provide an authorized host outside the sandbox or authorize egress.

### O2 — Provider Data-Rights Acceptance/Decline (REQUIRES OWNER INPUT)

**Information required from owner:**
- The provider's actual data-rights offer (scope, authorized_by, valid_from, valid_until)
- Accept or decline terms offered by provider governance
- The owner does NOT grant rights to itself

### O3 — Authenticated Time Source Selection (REQUIRES OWNER INPUT)

**Information required from owner:**
- Selection of authenticated time source(s) from available NTS (RFC 8915) or RFC 3161 TSA providers
- Verified candidates (availability and trust independently confirmed):
  - `time.cloudflare.com` (Cloudflare, anycast, NTS)
  - `nts.netnod.se` (Netnod, Sweden, stratum 1, NTS)
  - `ptbtime1.ptb.de` (PTB Germany, stratum 1, NTS)
  - `nts.meta.com` (Meta, NTS)
  - `nts.time.nl` (SIDN, Netherlands, stratum 1, NTS)
- Multiple sources recommended for disagreement detection
- NTS-KE (TCP 4460) and NTP (UDP 123) must be accessible from the deployment environment

### O6 — Proceed or Decline (REQUIRES OWNER INPUT)

**Information required from owner:**
- Confirmation that X1-X9 can be engaged within the owner's authorization
- Confirmation that O1-O4 decisions can be made
- Confirmation that the O5 mechanism is established
- Authorization for any external spending (reviewer fees, provider data costs, time service fees, storage costs, recovery host costs, legal review)

---

## 3. External Engagement Pathway (X1-X9)

### X1 — Reviewer Appointer (External Organization)

**Responsibility:** Appoints X2 (independent security reviewer); issues attributable appointment bound to commit `3bbb213...`.

**Suitable organizations:**
- **OSTIF** (Open Source Technology Improvement Fund) — contactus@ostif.org, cc helen@ostif.org. Managed 800+ vulnerabilities across 120+ open source projects. Audited git, curl, Jackson, slf4j, Inspektor Gadget, etc.
- **OpenSSF** (Open Source Security Foundation) — security audit program
- **Contracted infosec firm** — no employment or financial relationship to DY-TRADES operator

**Prerequisites:** Owner authorization to nominate and contract; organization willingness to serve as appointer.

**Can begin immediately after:** O6 = proceed and owner nominates candidate.

### X2 — Independent Security Reviewer

**Responsibility:** Assesses application security and all 11 scanner findings; signs `security_review` attestation bound to commit `3bbb213...`.

**Requirements:**
- Separate employer from operator; no financial interest in DY-TRADES
- No prior authorship of reviewed code
- Signed conflict-of-interest disclosure
- Ed25519 signing key; custody separate from repository and recovery keys

**Suitable firms:** Trail of Bits, Include Security, X-41 DSec, Shielder (via OSTIF), or other independent infosec firms.

**Can begin immediately after:** X1 appointment.

### X3 — Provider Host Operator

**Responsibility:** Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts.

**Available providers:**
- **Binance** — `api.binance.com` `/api/v3/klines` BTCUSDT; public market data also at `data-api.binance.vision` (no auth required for market data); rate limits: 6000 weight/minute spot, 300k requests/5min
- **Kraken** — `api.kraken.com` `/0/public/OHLC` XBTUSDT; public OHLC requires no API authentication

**Prerequisites:** O1 decision; contractual access; network reachability (currently blocked in sandbox — TLS EOF before HTTP).

### X4 — Provider Data-Governance Authority

**Responsibility:** Authorizes research use/retention/redistribution of provider data.

**Evidence fields:** `provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`

**Can begin immediately after:** X3 engagement; O2 decision.

### X5 — Authenticated Time Service(s)

**Responsibility:** Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) with offset bounds and freshness.

**Available sources (verified from research):**
- `time.cloudflare.com` — Cloudflare, anycast, NTS
- `nts.netnod.se` — Netnod, Sweden, stratum 1, NTS
- `ptbtime1.ptb.de` — PTB Germany, stratum 1, NTS
- `nts.meta.com` — Meta, NTS
- `nts.time.nl` — SIDN, Netherlands, stratum 1, NTS

**Prerequisites:** O3 decision; network access to NTS-KE (TCP 4460) and NTP (UDP 123).

### X6 — Independent Storage Controller

**Responsibility:** Administers versioned, encrypted, retention-locked destination for recovery snapshots.

**Available options:**
- **AWS S3 Object Lock** — Compliance or Governance mode, WORM, SEC 17a-4 assessed
- **IBM Cloud Object Storage** — Object Lock with retention periods and legal holds
- **Cloudian HyperStore** — S3 Object Lock, FIPS 140-3 Level 1, SEC 17a-4(f), FINRA 4511
- **Wasabi** — Object lock support via S3-compatible API
- **Backblaze B2** — Object lock via S3-compatible API

**Requirements:** Separately administered from owner/operator; encryption required; retention and access boundaries recorded and verified; key custody separate from recovery custodian (X7).

### X7 — Recovery Key Custodian

**Responsibility:** Holds recovery/decryption keys (threshold or dual-control preferred).

**Requirements:** Separate from operator, storage controller (X6), and reviewer (X2). Repository contains no recovery keys and no plaintext secrets.

### X8 — Isolated Recovery Environment Operator

**Responsibility:** Runs restore drills on separate host/network with no shared credentials/trust with production.

**Requirements:** Separate host or network; runs same checked-out commit (`3bbb213...`); restores to new path; verifies `PRAGMA integrity_check = ok`, SHA-256 comparison, prediction lineage.

### X9 — Independent Restoration Witness

**Responsibility:** Witnesses transfer, isolated restore, integrity/continuity checks, interrupted-transfer handling; signs restoration record.

**Requirements:** Independent witness (reviewer X2 or designated third party); separate from operator.

---

## 4. Execution Sequence

### Phase A: Owner Arrangements (immediate, no external execution)

| Step | Action | Owner Decision | Dependency |
|------|--------|---------------|------------|
| A1 | Select provider host | O1 | None |
| A2 | Accept/decline data-rights terms | O2 | X3 engagement |
| A3 | Configure trust-policy paths | O4 | None |
| A4 | Record reviewer appointment mechanism | O5 | None |
| A5 | Decide proceed/decline | O6 | O1-O5 complete |

### Phase B: External Participant Engagement

| Step | Action | External Party | Dependency |
|------|--------|---------------|------------|
| B1 | Reviewer appointer appoints security reviewer | X1 → X2 | A5 = proceed |
| B2 | Reviewer establishes independence, generates Ed25519 key | X2 | B1 |
| B3 | Provider authorizes endpoint, TLS, rate limits | X3 | A1 |
| B4 | Data-governance authority authorizes data rights | X4 | B3, A2 |
| B5 | Time service operates authenticated UTC source | X5 | A3 |
| B6 | Storage controller provisions destination | X6 | A4 |
| B7 | Recovery key custodian holds keys | X7 | A4 |
| B8 | Isolated recovery environment prepared | X8 | A4 |
| B9 | Restoration witness designated | X9 | A5 |

### Phase C: Evidence Generation

| Step | Action | External Party | Output | Dependency |
|------|--------|---------------|--------|------------|
| C1 | Provider acquisition: >=140 contiguous closed hourly BTCUSDT bars | X3 | provider.envelope.json + provider.data.json | B3 |
| C2 | Authenticated time evidence | X5 | time.envelope.json + time.data.json | B5 |
| C3 | Archive snapshotted, transferred to independent storage | X6 | storage.envelope.json + storage.data.json | B6, C1 |
| C4 | Recovery drill on isolated host | X8 | recovery.envelope.json + recovery.data.json | B8, C3 |
| C5 | Restoration witness signs record | X9 | Restoration record | C4 |
| C6 | Security reviewer assesses code, findings | X2 | reviewer.envelope.json + reviewer.data.json | B2 |

### Phase D: External Acceptance Execution

| Step | Action | Requirement |
|------|--------|-------------|
| D1 | Run acceptance script | `scripts/phase4b_acceptance.py --output verification-runs/<run-name> --external-policy verification-runs/trust-policy.json --external-evidence verification-runs/evidence-bundle/ --external-time <authenticated-UTC>` |
| D2 | All evidence-backed gates PASS | independent_security_review, provider_observations, trusted_time, off_host_recovery, evidence_integrity |
| D3 | Security scan independently adjudicated | Bandit 9 LOW + Semgrep 2, no suppression |
| D4 | Regression/browser/restart re-confirmed | 347 tests pass, 0 skipped, real Chromium PASS |
| D5 | phase4b_complete = true | All gates PASS |

### Phase E: Closure Authorization

| Step | Action | Owner Action |
|------|--------|-------------|
| E1 | Independent reviewer signs off | X2 |
| E2 | Owner reviews PR #1 | Owner |
| E3 | Verify branch protection | Needs admin/repo access (currently 403) |
| E4 | Explicit merge authorization | Owner |
| E5 | Merge PR #1 | Only after all conditions satisfied |
| E6 | Verify merge commit | Owner |

---

## 5. Completion Criteria

| Gate | Completion Criterion |
|------|---------------------|
| `independent_security_review` | Reviewer envelope verifies; no unresolved critical/high issues |
| `provider_observations` | provider + rights envelopes verify; >=140 bars; TLS verified; rights valid |
| `trusted_time` | time envelope verifies; authenticated; offset within bound |
| `off_host_recovery` | recovery + storage envelopes verify; integrity_check = ok; key custody separated |
| `evidence_integrity` | storage + anchor envelopes verify |
| `risk_kill_switch` | Independent review record (not a category envelope) |
| `cross_system` | Full independent chain complete |
| `regression_browser_restart` | 347 tests pass, 0 skipped, real Chromium PASS |
| `security_scan` | Scanner outputs present; findings independently adjudicated |

**phase4b_complete = true** only when ALL gates are PASS.

---

## 6. Dependencies and Bottlenecks

| Dependency | Type | Bottleneck Risk | Mitigation |
|------------|------|-----------------|------------|
| O1-O6 owner decisions | Owner | High — all 6 pending | Owner completes docs/40 |
| X1 reviewer appointer | External | Medium — needs organization agreement | Owner nominates OSTIF/OpenSSF/contracted firm |
| X2 independent reviewer | External | Medium — needs independence verification | X1 appoints; COI disclosure; Ed25519 key |
| X3 provider access | External | High — sandbox egress restricted; needs authorized host | Owner provides host outside sandbox |
| X5 time service | External | Low — multiple public NTS servers available | Network access to NTS-KE/TCP 4460 + NTP/UDP 123 |
| X6-X9 recovery infrastructure | External | High — separate storage, host, keys, witness | Owner provisions or contracts |
| Clean checkout for acceptance | Operational | Medium — docs/35-37 untracked | Move out of tree or commit with authorization |
| Semgrep rules | Technical | Medium — DY_SEMGREP_RULES not set | Obtain semgrep-rules at pinned commit |
| Browser dependencies | Technical | Low — already installed locally | NODE_PATH + DY_TEST_CHROMIUM set |

---

## 7. Stop Conditions

Stop immediately if:
- Any external gate returns `FAIL` or `REJECT`
- Any participant cannot demonstrate independence
- Any evidence envelope fails cryptographic verification
- The checkout is modified during evidence collection
- Any acceptance requirement is weakened or bypassed

---

## 8. Single Next Action from Owner

**Complete O1-O6 decisions in `docs/40_owner_decision_sheet.md`.**

Specifically:
1. **O4** — Approve trust-policy file path (`verification-runs/trust-policy.json`) and evidence bundle directory (`verification-runs/evidence-bundle/`) — **locally decidable, approve now**
2. **O5** — Approve reviewer appointment recording mechanism (signed JSON record in `verification-runs/`) — **locally decidable, approve now**
3. **O1** — Select provider host (Binance or Kraken) — **requires knowledge of contractual access**
4. **O2** — Accept/decline data-rights terms — **requires provider's actual offer**
5. **O3** — Select time source(s) — **requires confirmation of NTS/TSA availability**
6. **O6** — Proceed/decline — **requires confirmation X1-X9 can be engaged within authorization**

Once O6 = proceed, external engagement (Phase B) can begin immediately.

---

## 9. Safety Preservation

| Protection | Status |
|------------|--------|
| Paper-only enforcement | `LiveSession.paper_only = True` hard default; `LiveNotArmed` on live attempts; `live_trading_enabled = False` |
| No real-money transactions | Confirmed — no live order routing without explicit arm + risk approval |
| No Phase 5 implementation | Explicitly prohibited until Phase 4B actually closes |
| No fabricated evidence | All external participants independent; no self-attestation |
| No bypassing acceptance gates | Fail-closed acceptance script; all gates must PASS |
