# Phase 4B Owner Decision Sheet (O1–O6)

**Branch:** `arena/74bfeb06-dy-trades`
**Commit:** `841d81b1c5c5e4809e060d4facf01f62530e8780`
**Decision date:** 2026-12-06 (UTC)
**Purpose:** Present each owner decision required for Phase 4B external acceptance with
implications, choices, risks, and recommended approaches. This document does NOT make any
decision on the owner's behalf. The owner must review each item and record a decision.

---

## How to use this document

For each decision O1–O6:
1. Review the question, available choices, implications, and risks.
2. Note the recommended approach (a suggestion, not a decision).
3. Record your decision in the Decision Record at the end.
4. No decision is pre-filled. All fields are pending owner input.

---

## Decision O1 — Provider Host Selection

**Question:** Which provider host will supply genuine market observations?

**Available choices:**
- `api.binance.com` — BTCUSDT `/api/v3/klines` (public market data endpoint)
- `api.kraken.com` — XBTUSDT `/0/public/OHLC` (public market data endpoint)

**Implications:**
- The chosen provider determines the instrument symbol (BTCUSDT vs XBTUSDT), rate limits,
  symbol mapping, region restrictions, and terms of use.
- The provider must supply signed or cryptographically attributable observations with receipts.
- Fixtures, mocks, replays, generated bars, and health-only responses are NOT genuine.
- Sandbox egress is currently restricted — neither Binance nor Kraken is reachable from the
  sandbox (previous attempts ended in TLS EOF before HTTP).
- The owner must have contractual access to the chosen provider.

**Risks:**
- If no provider is contractually authorized and accessible, `provider_observations` cannot
  pass, blocking Phase 4B closure.
- Provider data rights (O2) must be compatible with the owner's intended use (research,
  retention, redistribution).
- Provider identity, TLS, and data rights come from the provider's governance — not from
  the repository.

**Recommended approach:** The owner should select the provider for which they already have
or can most readily obtain contractual access and data rights. Do not select a provider
merely because it is technically reachable — contractual authorization and data rights are
prerequisites.

**Can be recommended without additional information?** No — requires knowledge of which
providers the owner has contractual access to.

**Owner decision:** _______________________ (pending)

---

## Decision O2 — Provider Data-Rights Acceptance/Decline

**Question:** Does the owner accept or decline the provider's data-rights terms?

**Available choices:**
- Accept the provider's data-rights terms (research use, retention, redistribution)
- Decline the provider's data-rights terms

**Implications:**
- Acceptance authorizes DY-TRADES to use, retain, and redistribute the provider's data
  within the agreed scope.
- Rights evidence must include: `provider`, `instrument`, `grantee`, `scope`,
  `authorized_by`, `valid_from`, `valid_until`.
- Rights must be valid against the current authenticated time: `valid_from <= now < valid_until`.
- The owner accepts or declines terms offered by provider governance — the owner does NOT
  grant rights to itself.

**Risks:**
- If terms are declined, `provider_observations` cannot pass (rights evidence is required).
- If no data-governance authority (X4) is available from the provider, rights cannot be
  authorized.
- Rights that expire or are not currently valid will cause rejection.

**Recommended approach:** Accept only if the provider's terms cover research use, retention,
and redistribution for the intended scope and duration. Decline if terms are unacceptable
or no data-governance authority is available — in which case Phase 4B cannot close with
this provider.

**Can be recommended without additional information?** No — requires the provider's actual
data-rights offer.

**Owner decision:** _______________________ (pending)

---

## Decision O3 — Authenticated Time Source Selection

**Question:** Which authenticated time source(s) will be trusted?

**Available choices (examples — availability and trust must be independently confirmed):**
- NTS (RFC 8915): `time.cloudflare.com`, `nts.meta.com`, `nts.netnod.se`
- RFC 3161 TSA timestamps (e.g. freetsa — not contacted or trusted by this project)

**Implications:**
- Trusted time must come from independently operated authenticated sources — local wall
  clock, sandbox clock, and HTTPS `Date` header are NOT trusted time.
- Multiple sources are recommended for disagreement detection.
- A trust anchor (ed25519-key or tsa-certificate) must be pinned in the policy.
- The verifier checks `abs(offset_seconds) <= max_offset_seconds` from the policy entry.
- NTS-KE and NTP destinations are outside the sandbox's outbound allowlist — no NTS result
  has been obtained from this environment.

**Risks:**
- If no authenticated time source is engaged, `trusted_time` cannot pass.
- A single time source creates a single point of failure and no disagreement detection.
- Clock accuracy and synchronization must be independently examined.

**Recommended approach:** Select multiple authenticated time sources (e.g. two or more NTS
servers) to enable disagreement detection. Confirm each source's identity, stratum,
synchronization records, offset bounds, and freshness before trusting.

**Can be recommended without additional information?** Partially — NTS candidates are
known but their availability and trust must be independently confirmed.

**Owner decision:** _______________________ (pending)

---

## Decision O4 — Trust-Policy Format and Evidence-Path Configuration

**Question:** What file paths and policy schema will the local trust system use?

**Available choices:**
- File paths for the trust policy file (`dy.external-evidence-policy@1`)
- File paths for the evidence bundle directory
- Schema version selection (currently `dy.external-evidence-policy@1`)

**Implications:**
- The trust policy pins each signer's public key, authorized categories, independence
  basis, and appointing authority.
- The policy is delivered to the verifier over a separately trusted channel — never inside
  an evidence envelope.
- Key rotation requires a new policy delivered over a trusted channel.
- The owner configures paths but does NOT pin keys, appoint the reviewer, or assert
  independence.

**Risks:**
- If no trust policy is configured, no external evidence can be verified.
- The policy format must match what `scripts/external_evidence.py` expects
  (`dy.external-evidence-policy@1`).
- Evidence bundles must reference signers pinned in the policy.

**Recommended approach:** Choose a secure, backed-up location for the trust policy file
and evidence bundle directory. Use schema version `dy.external-evidence-policy@1`.
Ensure the policy storage is integrity-protected (the owner can fabricate an unsigned
local manifest, so it cannot certify independent origin).

**Can be recommended without additional information?** Yes — this is a local configuration
decision the owner can make independently.

**Owner decision:** _______________________ (pending)

---

## Decision O5 — Reviewer Appointment Mechanism

**Question:** How will the reviewer appointment be recorded?

**Available choices:**
- Policy format and evidence schema for recording the appointment
- Storage location and format for the appointment record

**Implications:**
- The reviewer appointer (X1) appoints the independent security reviewer (X2), bound to
  the evaluated commit, with attributable name/org/role/date.
- The owner may choose the recording mechanism but may NOT be the appointer or the
  reviewer.
- The appointment record must be independently attributable — the owner cannot self-appoint
  the reviewer.

**Risks:**
- If no appointment mechanism is established, the reviewer cannot be independently
  appointed, blocking `independent_security_review`.
- The appointment must be bound to the specific evaluated commit.

**Recommended approach:** Establish a tamper-evident recording mechanism (e.g., signed
appointment record stored alongside the trust policy). The appointer (X1) must be a
separate legal entity from the operator/owner with no financial interest in DY-TRADES.

**Can be recommended without additional information?** Yes — the recording mechanism is a
local decision, but the appointer (X1) identity requires external engagement.

**Owner decision:** _______________________ (pending)

---

## Decision O6 — Proceed or Decline

**Question:** Should the project proceed to external acceptance execution?

**Available choices:**
- Proceed to Phase B (external participant engagement)
- Decline to proceed

**Implications:**
- Proceeding requires confirmation that X1–X9 can be engaged within the owner's
  authorization, that O1–O4 decisions can be made, and that the O5 mechanism is
  established.
- Some items may involve external spending (reviewer fees, provider data costs, time
  service fees, storage costs, recovery host costs, legal review).
- Declining stops the operation — Phase 4B remains incomplete.

**Risks:**
- Proceeding without confirmed ability to engage all required participants will result in
  incomplete acceptance.
- Some external participants may not be available or affordable.
- The owner may NOT weaken any acceptance gate or use `continue-on-error` to conceal
  failure.

**Recommended approach:** Proceed only if the owner can confirm that all six decisions
(O1–O5) can be satisfied and that X1–X9 can be engaged. Decline if any critical external
requirement cannot be met.

**Can be recommended without additional information?** No — requires confirmation of
external participant availability and owner authorization for any spending.

**Owner decision:** _______________________ (pending)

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

## Decisions That Cannot Be Recommended Without Additional Information

| Decision | Missing information |
|----------|--------------------|
| O1 — Provider host | Which providers the owner has contractual access to |
| O2 — Data rights | The provider's actual data-rights offer and terms |
| O3 — Time source | Availability and trust of candidate NTS/TSA services |
| O6 — Proceed/decline | Confirmation that X1–X9 can be engaged within owner authorization |

## Decisions That Can Be Made Independently

| Decision | Basis |
|----------|-------|
| O4 — Trust policy format/paths | Local configuration; schema `dy.external-evidence-policy@1` |
| O5 — Appointment mechanism | Local recording mechanism; appointer (X1) requires external engagement |
