# Phase 4B Owner Decision Package (O1–O6)

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Engineering freeze:** `785e74994df165b537203ad66a4fc6c667fcf16d`
**Date:** 2026-12-07 (UTC)
**Status:** All 6 decisions pending owner input. No decision is pre-filled.

---

## Purpose

This document consolidates all six owner decisions (O1–O6) required to move Phase 4B from "engineering complete and frozen" to "external acceptance execution." Each decision includes:

- What decision is required
- Available choices
- Technical implications
- Recommended choice (clearly labeled as a recommendation, not a decision)
- What happens after the decision

**The owner must complete every decision explicitly. No decision is made on the owner's behalf by this document.**

---

## Decision O1 — Provider Host Selection

### What decision is required

Select which provider host will supply genuine market observations for the `provider_observations` acceptance gate.

### Available choices

| Choice | Endpoint | Instrument | Notes |
|--------|----------|------------|-------|
| Binance | `api.binance.com` `/api/v3/klines` | BTCUSDT | Public market data, no auth required for klines, weight 2 per request, max 1000 bars per call |
| Kraken | `api.kraken.com` `/0/public/OHLC` | XBTUSDT | Public OHLC, no API authentication required |

### Technical implications

- The chosen provider determines the instrument symbol (BTCUSDT vs XBTUSDT), rate limits, symbol mapping, region restrictions, and terms of use.
- The provider must supply signed or cryptographically attributable observations with receipts. Fixtures, mocks, replays, generated bars, and health-only responses are NOT genuine.
- Sandbox egress is currently restricted — neither Binance nor Kraken is reachable from this sandbox (previous attempts: TLS EOF before HTTP). The deployment environment must allow outbound HTTPS to the chosen provider.
- The owner must have contractual access to the chosen provider.

### Risks

- If no provider is contractually authorized and accessible, `provider_observations` cannot pass, blocking Phase 4B closure.
- Provider data rights (O2) must be compatible with the owner's intended use (research, retention, redistribution).
- Provider identity, TLS, and data rights come from the provider's governance — not from the repository.

### Recommended choice

The owner should select the provider for which they already have or can most readily obtain contractual access and data rights. Do not select a provider merely because it is technically reachable — contractual authorization and data rights are prerequisites.

**Recommendation is not a decision.**

### What happens after the decision

- O1 selection is recorded in the Decision Record below.
- Enables X3 engagement (provider host operator).
- Enables O2 decision (data-rights terms from the selected provider).

### Owner decision: _______________________ (pending)

---

## Decision O2 — Provider Data-Rights Acceptance/Decline

### What decision is required

Accept or decline the provider's data-rights terms for research use, retention, and redistribution of provider data.

### Available choices

- Accept the provider's data-rights terms
- Decline the provider's data-rights terms

### Technical implications

- Acceptance authorizes DY-TRADES to use, retain, and redistribute the provider's data within the agreed scope.
- Rights evidence must include: `provider`, `instrument`, `grantee`, `scope`, `authorized_by`, `valid_from`, `valid_until`.
- Rights must be valid against the current authenticated time: `valid_from <= now < valid_until`.
- The owner accepts or declines terms offered by provider governance — the owner does NOT grant rights to itself.

### Risks

- If terms are declined, `provider_observations` cannot pass (rights evidence is required for the gate).
- If no data-governance authority (X4) is available from the provider, rights cannot be authorized.
- Rights that expire or are not currently valid will cause rejection.

### Recommended choice

Accept only if the provider's terms cover research use, retention, and redistribution for the intended scope and duration. Decline if terms are unacceptable or no data-governance authority is available — in which case Phase 4B cannot close with this provider.

**Recommendation is not a decision.**

### What happens after the decision

- O2 decision is recorded.
- If accepted: enables X4 engagement (provider data-governance authority).
- If declined: Phase 4B cannot close with this provider; owner must select a different provider (revisit O1).

### Owner decision: _______________________ (pending)

---

## Decision O3 — Authenticated Time Source Selection

### What decision is required

Select which authenticated time source(s) will be trusted for the `trusted_time` acceptance gate.

### Available choices (examples — availability and trust must be independently confirmed)

| Choice | Type | Host | Notes |
|--------|------|------|-------|
| Cloudflare NTS | NTS RFC 8915 | `time.cloudflare.com` | Anycast, free public, TCP/4460 key exchange + UDP/123 authenticated NTP |
| Meta NTS | NTS RFC 8915 | `nts.meta.com` | Free public, TCP/4460 + UDP/123 |
| Netnod NTS | NTS RFC 8915 | `nts.netnod.se` | Sweden, stratum 1, free public |
| PTB NTS | NTS RFC 8915 | `ptbtime1.ptb.de` | Germany, stratum 1, free public |
| SIDN NTS | NTS RFC 8915 | `nts.time.nl` | Netherlands, stratum 1, free public |
| RFC 3161 TSA | RFC 3161 TSA | (provider-specific) | Timestamp authority — not contacted or trusted by this project |

### Technical implications

- Trusted time must come from independently operated authenticated sources. Local wall clock, sandbox clock, and HTTPS `Date` header are NOT trusted time.
- Multiple sources are recommended for disagreement detection.
- A trust anchor (Ed25519 key or TSA certificate) must be pinned in the trust policy.
- The verifier checks `abs(offset_seconds) <= max_offset_seconds` from the policy entry.
- NTS-KE (TCP 4460) and NTP (UDP 123) destinations are outside the sandbox's outbound allowlist — no NTS result has been obtained from this environment.

### Risks

- If no authenticated time source is engaged, `trusted_time` cannot pass.
- A single time source creates a single point of failure and no disagreement detection.
- Clock accuracy and synchronization must be independently examined.

### Recommended choice

Select multiple authenticated time sources (e.g., two or more NTS servers) to enable disagreement detection. Confirm each source's identity, stratum, synchronization records, offset bounds, and freshness before trusting.

**Recommendation is not a decision.**

### What happens after the decision

- O3 selection is recorded.
- Enables X5 engagement (authenticated time service operator).
- Time source identity and trust anchor must be pinned in the trust policy (O4).

### Owner decision: _______________________ (pending)

---

## Decision O4 — Trust-Policy Format and Evidence-Path Configuration

### What decision is required

Choose file paths and policy schema for the trust system that will verify external evidence.

### Available choices

- File path for the trust policy file (schema `dy.external-evidence-policy@1`)
- File path for the evidence bundle directory
- Schema version selection (currently `dy.external-evidence-policy@1`)

### Technical implications

- The trust policy pins each signer's public key, authorized categories, independence basis, and appointing authority.
- The policy is delivered to the verifier over a separately trusted channel — never inside an evidence envelope.
- Key rotation requires a new policy delivered over a trusted channel.
- The owner configures paths but does NOT pin keys, appoint the reviewer, or assert independence.
- Evidence bundles must reference signers pinned in the policy.
- The policy file is integrity-checkable but unsigned — the owner can fabricate an unsigned local manifest, so it cannot certify independent origin.

### Risks

- If no trust policy is configured, no external evidence can be verified.
- The policy format must match what `scripts/external_evidence.py` expects (`dy.external-evidence-policy@1`).
- Evidence bundles must reference signers pinned in the policy.

### Recommended choice

Choose a secure, backed-up location for the trust policy file and evidence bundle directory. Use schema version `dy.external-evidence-policy@1`. Recommended paths:

- Trust policy: `verification-runs/trust-policy.json`
- Evidence bundle directory: `verification-runs/evidence-bundle/`

These paths are used by the acceptance script and are consistent with `scripts/external_evidence.py`.

**Recommendation is not a decision.**

### What happens after the decision

- O4 configuration is recorded.
- Trust policy template is created at the chosen path (owner fills in signer keys as participants are engaged).
- Enables X6 policy pointers (independent storage controller).

### Owner decision: _______________________ (pending)

---

## Decision O5 — Reviewer Appointment Mechanism

### What decision is required

Choose how the reviewer appointment will be recorded and verified.

### Available choices

- Policy format and evidence schema for recording the appointment
- Storage location and format for the appointment record

### Technical implications

- The reviewer appointer (X1) appoints the independent security reviewer (X2), bound to the evaluated commit, with attributable name/org/role/date.
- The owner may choose the recording mechanism but may NOT be the appointer or the reviewer.
- The appointment record must be independently attributable — the owner cannot self-appoint the reviewer.
- The appointment must be bound to the specific evaluated commit (`3bbb213b69f8b586079d03efa3f0b70593d3da21`).

### Risks

- If no appointment mechanism is established, the reviewer cannot be independently appointed, blocking `independent_security_review`.
- The appointment must be bound to the specific evaluated commit.

### Recommended choice

Establish a tamper-evident recording mechanism (e.g., signed appointment record stored alongside the trust policy in `verification-runs/`). The appointer (X1) must be a separate legal entity from the operator/owner with no financial interest in DY-TRADES.

**Recommendation is not a decision.**

### What happens after the decision

- O5 mechanism is recorded.
- Appointment template is created at the chosen location.
- Enables X1/X2 engagement (reviewer appointer appoints independent security reviewer).

### Owner decision: _______________________ (pending)

---

## Decision O6 — Proceed or Decline

### What decision is required

Decide whether to proceed to Phase B (external participant engagement) or decline.

### Available choices

- Proceed to Phase B (external participant engagement)
- Decline to proceed

### Technical implications

- Proceeding requires confirmation that X1–X9 can be engaged within the owner's authorization, that O1–O5 decisions can be made, and that the O5 mechanism is established.
- Some items may involve external spending (reviewer fees, provider data costs, time service fees, storage costs, recovery host costs, legal review).
- Declining stops the operation — Phase 4B remains incomplete.

### Risks

- Proceeding without confirmed ability to engage all required participants will result in incomplete acceptance.
- Some external participants may not be available or affordable.
- The owner may NOT weaken any acceptance gate or use `continue-on-error` to conceal failure.

### Recommended choice

Proceed only if the owner can confirm that all six decisions (O1–O5) can be satisfied and that X1–X9 can be engaged within owner authorization. Decline if any critical external requirement cannot be met.

**Recommendation is not a decision.**

### What happens after the decision

- O6 decision is recorded.
- If proceed: Phase B external engagement begins.
- If decline: Phase 4B remains incomplete; no further external acceptance steps.

---

## Decision Record (to be completed by owner)

| Decision | Owner decision | Date | Authorized by |
|----------|---------------|------|---------------|
| O1 — Provider host | ____________ | ______ | ____________ |
| O2 — Data rights accept/decline | ____________ | ______ | ____________ |
| O3 — Time source(s) | ____________ | ______ | ____________ |
| O4 — Trust policy format/paths | ____________ | ______ | ____________ |
| O5 — Appointment mechanism | ____________ | ______ | ____________ |
| O6 — Proceed/decline | ____________ | ______ | ____________ |

**No decision is pre-filled. The owner must complete each entry explicitly.**

---

## Constraints on Owner Decisions

1. The owner may nominate and contract, but may NOT self-appoint any independent party.
2. The owner may NOT treat local automation as external acceptance.
3. No decision may weaken, remove, bypass, or reinterpret any Phase 4B acceptance requirement.
4. No external participant may be appointed without their independent authorization.
5. The PR author is not appointed as any independent party (X2, X6, X7, X8, X9).
6. The repository owner is not appointed as any independent party (X2, X6, X7, X8, X9).

---

## Decisions That Can Be Made Independently (no external information needed)

| Decision | Basis |
|----------|-------|
| O4 — Trust policy format/paths | Local configuration; schema `dy.external-evidence-policy@1`; recommended paths `verification-runs/trust-policy.json` and `verification-runs/evidence-bundle/` |
| O5 — Appointment mechanism | Local recording mechanism; appointer (X1) requires external engagement |

---

## Decisions That Require Additional Information

| Decision | Missing information |
|----------|--------------------|
| O1 — Provider host | Which providers the owner has contractual access to |
| O2 — Data rights | The provider's actual data-rights offer and terms |
| O3 — Time source | Availability and trust of candidate NTS/TSA services |
| O6 — Proceed/decline | Confirmation that X1–X9 can be engaged within owner authorization |
