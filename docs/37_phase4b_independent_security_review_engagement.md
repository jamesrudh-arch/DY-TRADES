# Phase 4B First External Engagement Execution Package — Independent Security Review via OSTIF

**Purpose:** establish a legitimate, independently appointed security review of the Phase 4B
acceptance work through the Open Source Technology Improvement Fund (OSTIF), as the first
external engagement in the Phase 4B external acceptance sequence. This package prepares the
engagement; it does not execute it. No account is registered, no email is sent, no agreement is
signed, no credential is disclosed, and OSTIF has not been contacted or claimed to have accepted
any engagement.

**Commit under evaluation:** `daa204a549e4bde1b74bc2bf2752b05a04c12536`
(branch `arena/74bfeb06-dy-trades`, base `main` at `8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab`).
**Source documents:** `docs/34_phase4b_trust_designation_package.md`,
`docs/35_phase4b_external_acceptance_execution_package.md`,
`docs/36_phase4b_external_participant_engagement_plan.md`,
`scripts/external_evidence.py`, `nexus_ai/attestations.py`, `phase4b_acceptance.json`.

All factual claims about OSTIF below are verified against official primary sources
(ostif.org homepage, sponsorship page, audit-team open call page, and the OpenSSF/OSTIF
Independent Security Audit Impact Report).

---

## 1. Objective

Establish a legitimate independent security-review appointment for Phase 4B through OSTIF, the
Open Source Technology Improvement Fund. The reviewer (X2) must be appointed by an organization
(X1) separate from the repository owner and PR author, must be independent of the operator, must
have no prior authorship of the reviewed code, must sign a conflict-of-interest disclosure, and
must hold an Ed25519 signing key whose custody is separate from the repository and recovery keys.

The review output must be a category `security_review` envelope (`dy.external-evidence-envelope@1`)
bound to commit `daa204a...`, which is the evidence required to satisfy the
`independent_security_review` acceptance gate and to support `risk_kill_switch`.

---

## 2. OSTIF's current official engagement process (verified against primary sources)

### 2.1 Who OSTIF is

OSTIF (Open Source Technology Improvement Fund) is described on its official website as "a
corporate non-profit dedicated to securing open source apps that we all depend on" and on its
sponsorship page as "a corporate nonprofit" and "a 501(c)3 charitable organization, keyed under
scientific research." Its stated mission is to facilitate security audits and reviews so open
source projects can significantly improve security.

### 2.2 What OSTIF does (official service model)

Per the OSTIF sponsorship page, OSTIF's role is to help projects "get through the process with as
few headaches as possible with full transparency and trust." Its published services include:

- **Assistance with Scoping** — help identify appropriate areas of code coverage and select a scope
  that gives the project the most benefit based on use-case, codebase, dependencies, and existing
  security practices.
- **Assistance with Pricing** — a network of vetted security partners bids on the project, acting
  as price control; only top security professionals with novel published research in the project's
  scope review the project.
- **Assistance with Quality Control** — OSTIF closely monitors the audit process and acts as a
  mediator in disputes over reporting and severity of security bugs; reports are revised until all
  parties are happy before public disclosure.
- **Assistance with Banking** — a place to fund-raise for a project without creating a formal
  business entity.
- **Nonprofit Status** — 501(c)3; donations are tax write-offs in the United States.
- **Remediation** — security teams seek opportunities to close classes of bugs, not just individual
  findings.
- **Transparency** — OSTIF acts as a neutral third party and publishes audit results publicly
  (short synopsis page plus full paper).

### 2.3 Official partnership process

The OSTIF sponsorship page publishes a four-step partnership process:

1. **Donate** — Corporate sponsorship; platinum sponsors can earmark funds for specific projects.
2. **Audit** — "OSTIF manages the audit from start to finish. We source bids and build the best
   team to do the work. An in-depth source code analysis and logic review is done, resulting in bug
   fixes and improvements to functionality and security."
3. **Publish** — Results are published after fixes; top sponsoring organizations get recognition.
4. **Result** — Improved software reduces risk in software stacks worldwide.

### 2.4 Official contact for project inquiries

Per the OSTIF sponsorship page: "For sponsorship or project inquiries contact us via email at Derek
at OSTIF dot org" (i.e., derek@ostif.org). OSTIF states it is "flexible and can work with you on
improving any open source project."

### 2.5 Track record (verified)

- OpenSSF blog (Feb 1, 2023): OSTIF coordinated over 20,000 hours of security audits in 2022,
  leading to over 30 critical vulnerability patches and 160 security issue fixes; projects included
  Git, curl, jackson-core/jackson-databind, and slf4J. OpenSSF and Google sponsored audits via
  OSTIF.
- OSTIF homepage: 100+ partner projects, 1000+ world class security experts, 13000+ hours of
  security review, 130+ severe bugs patched.
- OSTIF has worked with X41 D-Sec GmbH (audited Git source code and nghttp3/ngtcp2 via OSTIF).
- OSTIF runs an annual open call for security firms to join its audit team network
  (2026-2027 open call: December 2026-January 2027; applications to contactus@ostif.org cc
  helen@ostif.org; responses by March 15, 2027).

### 2.6 What this means for this project

OSTIF's official model is precisely the X1 "reviewer appointer" role required by the Phase 4B
trust designation package: OSTIF is a separate legal entity (non-profit) from the repository
owner/operator, it sources and manages the audit team, it acts as a neutral third party, and it
publishes results publicly. OSTIF does not itself perform the review in every case; it coordinates
and appoints the reviewing firm from its vetted network. This matches the requirement that the
appointer be independent and that the reviewer hold a separate Ed25519 key.

---

## 3. Whether OSTIF can formally coordinate or appoint an independent reviewer

**Assessment (based on published process, not a commitment by OSTIF):**

Yes — OSTIF's published process is consistent with formally coordinating and appointing an
independent security reviewer for this project:

- OSTIF is a separate legal entity (501(c)3 non-profit) from the repository owner and PR author.
- OSTIF "manages the audit from start to finish" and "sources bids and build[s] the best team."
- OSTIF acts as a "neutral third party" and mediates disputes over findings/severity.
- OSTIF has a vetted network of security firms (X41 D-Sec and others) with source-code audit
  capability relevant to this repository (Python application, static analysis, subprocess
  orchestration, browser integration).

**What this package does NOT claim:**
- OSTIF has been contacted.
- OSTIF has accepted or will accept an engagement.
- Any specific reviewer or firm has been selected.
- OSTIF will appoint a reviewer under this project's exact evidence schema without negotiation.

The repository owner must initiate contact and negotiate scope, price, and evidence deliverables
directly with OSTIF. OSTIF's acceptance is an external authorization that must be obtained.

---

## 4. Exact information OSTIF requires before considering an engagement

Derived from OSTIF's published sponsorship page and audit-team open call (primary sources). A
project inquiry to OSTIF should be prepared to supply:

| Information | Source | Notes for this project |
|-------------|--------|------------------------|
| Project identification and repository URL | Sponsorship page ("work with you on improving any open source project") | GitHub: jamesrudh-arch/DY-TRADES, branch arena/74bfeb06-dy-trades |
| Commit under evaluation | Sponsorship page (scope the audit) | `daa204a549e4bde1b74bc2bf2752b05a04c12536` |
| Scope of code to be reviewed | Sponsorship page ("Assistance with Scoping") | `nexus_ai/`, `scripts/`, `static/` at commit `daa204a...` |
| Use-case and security context | Sponsorship page (scoping based on use-case, dependencies, existing practices) | Paper-only trading/research application; no live execution; model promotion disabled |
| Funding / sponsorship commitment | Sponsorship page (Step 01: Donate; corporate sponsorship most effective) | Owner must authorize funding; OSTIF is 501(c)3, donations tax-deductible in US |
| Desired deliverables | Sponsorship page (Audit → Publish) | Source code analysis, logic review, findings report, public disclosure |
| Independence requirements | This package (project-specific, not an OSTIF published field) | Reviewer separate employer, no prior authorship, COI disclosure, separate Ed25519 key |

OSTIF's audit-team open call additionally shows the information OSTIF collects from auditing firms
(organization name, contact, public reports, specialties, hourly rates) — relevant because OSTIF
will source bids from its network, and the project owner may need to review bidder qualifications.

---

## 5. Mapping the proposed review scope to the Phase 4B security_review evidence schema

### 5.1 Evidence schema implemented (`scripts/external_evidence.py`)

Policy schema `dy.external-evidence-policy@1`, signer entry:
```
{public_key (base64 raw Ed25519), categories (list), independent_of (string), appointed_by (string)}
```

Envelope schema `dy.external-evidence-envelope@1`, payload:
```
{schema, commit, category, signer, nonce (64-char hex), issued_at, expires_at,
 evidence_sha256, summary, methodology}
```

Reviewer data category `reviewer` fields:
```
role, independence_basis, appointing_authority, categories_assessed, statement, assessed_at
```

Reviewer semantic checks (implemented):
- `independence_basis != 'self'`
- `appointing_authority` matches the signer's `appointed_by`
- `security_review` in `categories_assessed`
- `assessed_at` within `evidence_max_age_seconds`

### 5.2 Review scope mapped to schema fields

| Review activity | Maps to | Schema field / check |
|-----------------|---------|----------------------|
| Assess application security at commit `daa204a...` | `reviewer.data.categories_assessed` | Must include `security_review` |
| Assess all 11 scanner findings (9 Bandit LOW, 2 Semgrep) | `reviewer.data.statement` | Per-finding disposition: accepted as-is / requires remediation / requires compensating controls |
| Examine process-launch boundary (Git identity, stripped env, isolated interpreters) | `reviewer.data.statement` | Part of security review statement |
| Examine external-evidence verifier design | `reviewer.data.statement` | Part of security review statement |
| Sign envelope bound to commit `daa204a...` | `reviewer.envelope.payload.commit` | Must equal `daa204a549e4bde1b74bc2bf2752b05a04c12536` |
| State independence basis | `reviewer.data.independence_basis` | Must not be `'self'`; must describe separate employer/entity |
| State appointing authority | `reviewer.data.appointing_authority` | Must match policy signer's `appointed_by` (OSTIF, if OSTIF appoints) |
| Assessed timestamp | `reviewer.data.assessed_at` | UTC, within evidence_max_age_seconds of authenticated observed time |
| Ed25519 public key | Policy `signers.<id>.public_key` | Pinned out-of-band, separate from repository and recovery keys |
| Appointment attributable | `reviewer.data.appointing_authority` + appointment record | Name, organization, role, date, bound to commit |

### 5.3 Gate mapping

- `independent_security_review` → PASS only when reviewer envelope verifies and no unresolved
  critical/high findings remain.
- `risk_kill_switch` → requires independent assessment of residual risks (part of reviewer scope).
- `security_scan` → scanner outputs (Bandit 9 LOW, Semgrep 2) plus independent adjudication of
  findings by the reviewer.

---

## 6. Professional outreach email (draft — DO NOT SEND without explicit owner authorization)

This draft is provided for the repository owner's review. It must not be sent until the owner
authorizes contact. Bracketed fields are placeholders to be completed by the owner.

```
Subject: Independent security review engagement inquiry — DY-TRADES Phase 4B (commit daa204a)

Dear Derek,

I am writing on behalf of the DY-TRADES open-source project (GitHub:
jamesrudh-arch/DY-TRADES) to inquire about engaging the Open Source Technology Improvement Fund
(OSTIF) to coordinate an independent security review of our Phase 4B acceptance work.

Project background
------------------
DY-TRADES is a paper-only trading/research application. Live execution and model promotion are
disabled. We have completed local engineering for Phase 4B, including a hardened process-launch
boundary for security-scanner subprocesses (mitigating LD_AUDIT/LD_PRELOAD loader injection), a
fail-closed external-evidence verifier (dy.external-evidence-policy@1 / dy.external-evidence-envelope@1),
and a nine-gate acceptance contract. All local engineering is committed at:

  Commit: daa204a549e4bde1b74bc2bf2752b05a04c12536
  Branch: arena/74bfeb06-dy-trades
  Repository: https://github.com/jamesrudh-arch/DY-TRADES

Local results
-------------
- 313 tests pass (0 failures), including real sandboxed Chromium and process-restart acceptance
- Bandit 1.9.4: 9 findings, all LOW, 0 errors, exit 1 (none suppressed)
- Semgrep 1.141.0: 2 findings, 0 errors, exit 1 (none suppressed)
- Hosted GitHub Actions run 47664631707 on commit daa204a: regression PASS, security scans FAIL
  (findings unsuppressed), all external gates INDEPENDENT VERIFICATION REQUIRED, overall FAIL
  (fail-closed by design)

Engagement request
------------------
We request that OSTIF, as an independent 501(c)3 non-profit separate from the project owner and
operators, coordinate and appoint an independent security reviewer to assess:

1. Source code under nexus_ai/, scripts/, and static/ at commit daa204a...
2. The process-launch boundary for security-scanner subprocesses (Git identity validation,
   stripped child environments, isolated interpreter execution for Bandit and Semgrep)
3. All 11 scanner findings (9 Bandit LOW, 2 Semgrep), with per-finding disposition
4. The external-evidence verifier design and fail-closed behavior

The reviewer must be independent of the project operator, have no prior authorship of the reviewed
code, sign a conflict-of-interest disclosure, and hold an Ed25519 signing key whose custody is
separate from the repository and recovery keys. The review output must be a signed, commit-bound
evidence envelope (category security_review) under the dy.external-evidence-envelope@1 schema,
verifiable against a trust policy pinned out-of-band.

We are prepared to fund this engagement through OSTIF's sponsorship model and would welcome
guidance on scoping, pricing, and the information you require from us to consider the engagement.

Per OSTIF's published sponsorship page, project inquiries may be directed to Derek at OSTIF dot
org. We are available to provide repository access, scanner outputs, unittest logs, and the
acceptance report to support scoping.

Thank you for your consideration.

[Owner name]
[Owner role / organization]
[Contact email]
[Date]
```

---

## 7. Technical review brief

### 7.1 Repository overview

- **Repository:** `jamesrudh-arch/DY-TRADES` (public, GitHub)
- **Branch:** `arena/74bfeb06-dy-trades`
- **Commit under evaluation:** `daa204a549e4bde1b74bc2bf2752b05a04c12536`
- **Base commit:** `8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab` (main)
- **Application domain:** Paper-only trading/research application; live execution and model
  promotion disabled; no real-money trading.
- **Primary code under review:** `nexus_ai/` (Python application), `scripts/` (acceptance
  orchestrator, external-evidence verifier, recovery/archive tooling), `static/` (dashboard JS).

### 7.2 Acceptance requirements (nine-gate contract, `phase4b_acceptance.json`)

| Gate ID | Acceptance condition | Status at daa204a |
|---------|---------------------|-------------------|
| regression_browser_restart | Full suite passes without skips, real sandboxed browser, process restart | PASS (local + hosted) |
| security_scan | No unresolved high/critical findings; remaining findings independently adjudicated | FAIL hosted (9 Bandit LOW, 2 Semgrep, unsuppressed); needs independent adjudication |
| independent_security_review | Independent reviewer assesses security and findings, no unresolved critical/high | INDEPENDENT VERIFICATION REQUIRED (this engagement) |
| provider_observations | Genuine provider observations, rights, timestamps, freshness, receipts | INDEPENDENT VERIFICATION REQUIRED |
| trusted_time | Authenticated synchronization, source provenance, accuracy, freshness, fail-safe | INDEPENDENT VERIFICATION REQUIRED |
| off_host_recovery | Recovery point transferred, restored on isolated host, independently verified | INDEPENDENT VERIFICATION REQUIRED |
| risk_kill_switch | Deterministic risk and kill-switch protections pass tests and independent review | INDEPENDENT VERIFICATION REQUIRED (needs reviewer) |
| cross_system | Acquisition, provenance, time, risk, recovery interoperate with verified real observations | INDEPENDENT VERIFICATION REQUIRED |
| evidence_integrity | Evidence binds to exact commit, passes integrity and independent origin review | INDEPENDENT VERIFICATION REQUIRED |

This engagement addresses `independent_security_review` and supports `risk_kill_switch` and
`security_scan` adjudication.

### 7.3 Scanner findings requiring independent disposition

**Bandit (9 findings, all LOW):**
- B311 `nexus_ai/market_data.py:145` — `random.Random` for synthetic replay fixture
- B311 `nexus_ai/stat_validation.py:116` — `random.Random` for statistical bootstrap
- B105 `nexus_ai/portfolio.py:358` and `:366` — `"pass": False` boolean gate keys
- B105 `nexus_ai/verification.py:124` and `:133` — `"pass": False/None` gate keys
- B404 `scripts/phase4b_acceptance.py:14` — `import subprocess`
- B603 `scripts/phase4b_acceptance.py:62` — `subprocess.check_output` (Git)
- B603 `scripts/phase4b_acceptance.py:163` — `subprocess.run` (test runner/scanner children)

**Semgrep (2 findings):**
- dangerous-subprocess-use-audit `scripts/phase4b_acceptance.py:62` (Git `check_output`)
- dangerous-subprocess-use-audit `scripts/phase4b_acceptance.py:163` (test/scanner `run`)

**Engineering position (not independent review):** all findings are kept unsuppressed; none are
downgraded; no `nosec` comments or scanner exclusions. Disposition rationale is documented in
`docs/33_phase4b_scanner_findings_disposition.md` and requires independent adjudication.

### 7.4 Independence requirements for the reviewer

- Separate legal entity/employer from the operator and repository owner.
- No financial interest in DY-TRADES.
- No prior authorship of the reviewed code.
- Signed conflict-of-interest disclosure.
- Ed25519 signing key, custody separate from repository and recovery keys.
- Appointment attributable (name, organization, role, date) and bound to commit `daa204a...`.
- Appointed by X1 (OSTIF or equivalent), not self-appointed by the owner.

### 7.5 Expected evidence

- Category `security_review` envelope (`dy.external-evidence-envelope@1`) bound to
  `daa204a...`, signed by the reviewer's Ed25519 key.
- Reviewer data JSON with fields: role, independence_basis, appointing_authority,
  categories_assessed (includes `security_review`), statement, assessed_at.
- Attributable appointment record from OSTIF (appointer identity, reviewer identity, date).
- Public audit report (OSTIF transparency model) or attributable review record.

---

## 8. Reviewer qualification and conflict-of-interest assessment (framework)

This framework is applied by OSTIF (as appointer) and verified by the repository owner. No
specific reviewer is named or assessed in this package.

### 8.1 Qualification criteria

| Criterion | Required evidence |
|-----------|-------------------|
| Source-code security audit experience | Public reports, client references, team bios |
| Python application security review | Relevant past engagements |
| Static analysis tooling (Bandit, Semgrep) | Familiarity with the tools used in this project |
| Subprocess orchestration / process-launch security | Relevant expertise |
| Open-source audit track record | OSTIF network membership or equivalent |

### 8.2 Conflict-of-interest checks

| Check | Disqualifying condition |
|-------|------------------------|
| Employment relationship | Reviewer employed by repository owner or operator |
| Financial interest | Reviewer has financial interest in DY-TRADES |
| Prior authorship | Reviewer authored any code under review at commit `daa204a...` |
| Key custody | Reviewer's Ed25519 key shared with repository or recovery keys |
| Appointment control | Reviewer self-appointed by owner; appointment not attributable |

### 8.3 Documentation required

- Signed conflict-of-interest disclosure from the reviewer.
- Attributable appointment record from OSTIF (appointer name/org/role/date, reviewer identity).
- Reviewer Ed25519 public key, distributed out-of-band, pinned in trust policy.

---

## 9. Contractual and organizational authorizations necessary

The following must be authorized by the repository owner (or the project's governing authority)
before OSTIF contact:

| # | Authorization | Why required |
|---|---------------|--------------|
| A1 | Contact OSTIF (derek@ostif.org) with engagement inquiry | Owner must initiate; no account or agreement without authorization |
| A2 | Fund the security-review engagement | OSTIF's model is sponsorship/donation-funded; owner must authorize cost |
| A3 | Accept OSTIF's scoping and pricing | OSTIF assists with scoping and pricing; owner must approve the bid/scope |
| A4 | Grant repository read access at commit `daa204a...` | Reviewer/OSTIF needs access to source, scanner outputs, unittest log, acceptance report |
| A5 | Accept OSTIF's transparency model (public audit report) | OSTIF publishes results publicly; owner must consent to disclosure |
| A6 | Accept the appointed reviewer's independence and COI documentation | Owner verifies but does not select; OSTIF appoints |
| A7 | Decline to proceed if OSTIF cannot meet independence or evidence requirements | Owner retains the right to stop (O6 in docs/35) |

**Authorizations NOT required from the owner:**
- Selecting the specific reviewer (OSTIF appoints; owner may only accept/decline)
- Pinning the reviewer's Ed25519 key (done out-of-band by OSTIF/reviewer, recorded in policy)
- Asserting reviewer independence (that is OSTIF's and the reviewer's attestation)

---

## 10. Exact evidence OSTIF and the appointed reviewer must produce

### 10.1 From OSTIF (appointer X1)

- Attributable appointment record: appointing organization (OSTIF), appointed reviewer identity,
  role, date, bound to commit `daa204a...`.
- Confirmation that the reviewer is a separate legal entity/employer from the operator, with no
  financial interest in DY-TRADES and no prior authorship of the reviewed code.
- Confirmation of the reviewer's Ed25519 public key and its out-of-band distribution.

### 10.2 From the appointed reviewer (X2)

- Signed conflict-of-interest disclosure.
- Category `security_review` envelope (`dy.external-evidence-envelope@1`) with payload:
  - `schema`: `dy.external-evidence-envelope@1`
  - `commit`: `daa204a549e4bde1b74bc2bf2752b05a04c12536`
  - `category`: `reviewer`
  - `signer`: reviewer's signer ID (as pinned in policy)
  - `nonce`: 64-character lowercase hex (32 bytes), one-time, consumed in replay store
  - `issued_at` / `expires_at`: UTC `YYYY-MM-DDTHH:MM:SSZ`, `issued <= now < expires`,
    validity window `0 < expires - issued <= 1 day`
  - `evidence_sha256`: SHA-256 of the reviewer data JSON
  - `summary`: non-empty string (1–4000 chars)
  - `methodology`: non-empty string (1–4000 chars)
- Reviewer data JSON with fields:
  - `role`: e.g., "independent security reviewer"
  - `independence_basis`: separate organization/employer, not `'self'`
  - `appointing_authority`: must match policy signer's `appointed_by` (OSTIF, if OSTIF appoints)
  - `categories_assessed`: list including `security_review`
  - `statement`: per-finding disposition for all 11 findings plus process-launch boundary and external-evidence verifier assessment
  - `assessed_at`: UTC timestamp within `evidence_max_age_seconds`
- Public audit report or attributable review record (OSTIF transparency model).
- Verification that no unresolved critical or high findings remain.

### 10.3 Verification by the acceptance pipeline

The envelope and data are verified by `scripts/external_evidence.py` against the pinned trust
policy (`dy.external-evidence-policy@1`). The `independent_security_review` gate passes only when
the reviewer envelope verifies cryptographically and semantically. This is executed via:

```
.venv/bin/python scripts/phase4b_acceptance.py \
  --output <new dir under ignored verification-runs/> \
  --external-policy <trusted-policy-file> \
  --external-evidence <evidence-bundle-directory> \
  --external-time <authenticated-UTC YYYY-MM-DDTHH:MM:SSZ>
```

---

## 11. Verification procedure ensuring the reviewer cannot be controlled by the repository owner

This procedure is enforced by the evidence schema, the trust policy, and the acceptance pipeline —
not by the owner's say-so.

| Control | Mechanism | Enforced by |
|---------|-----------|-------------|
| Appointer separation | Policy `signers.<id>.appointed_by` names OSTIF (external), not the owner | `load_policy` + `_semantic` |
| Reviewer independence | `independence_basis != 'self'`; separate employer stated in data | `_semantic` reviewer check |
| No self-appointment | Owner cannot be `appointed_by` or the reviewer | Trust policy pinned out-of-band |
| No prior authorship | Reviewer COI disclosure and statement; verified by OSTIF/appointer | OSTIF appointment + COI |
| Separate key custody | Reviewer Ed25519 key distinct from repository and recovery keys | Policy pinning; out-of-band distribution |
| Commit binding | Envelope `commit` == `daa204a...`; collection re-verifies HEAD before and after | `verify_envelope` + `collect()` |
| Freshness | `issued <= now < expires`; validity <= 1 day; `assessed_at` within max_age | `verify_envelope` + `_semantic` |
| Replay protection | Nonce consumed once in SQLite `attestation_nonces` primary-key store | `verify_envelope` replay DB |
| Signature authenticity | Ed25519 over canonical payload, verified against pinned public key | `verify_envelope` |
| Category authorization | Signer authorized for `security_review` category | `verify_envelope` + `_semantic` |
| No suppression | Owner cannot set findings to PASS; scanner outputs remain unsuppressed | `scan_status` / `semgrep_status` in `phase4b_acceptance.py` |

**Owner's role in verification:** The owner supplies the authenticated observed time and the replay
store path, chooses the policy file and bundle directory, and runs the pipeline. The owner does
NOT sign the envelope, does not choose the reviewer, and cannot alter the cryptographic result.

---

## 12. Precise list of owner decisions and authorizations required to initiate the engagement

The repository owner must make the following decisions and grant the following authorizations
before any OSTIF contact or engagement:

1. **Authorize contact with OSTIF** — Send the engagement inquiry (Section 6 draft, completed by
   the owner) to derek@ostif.org as published on OSTIF's sponsorship page. No account, agreement,
   or commitment is made at this stage.

2. **Authorize funding for the security-review engagement** — OSTIF's model is
   sponsorship/donation-funded (501(c)3, US tax-deductible). The owner must approve the expected
   cost once OSTIF provides scoping and pricing.

3. **Accept OSTIF's scoping and pricing** — OSTIF assists with scoping (`nexus_ai/`, `scripts/`,
   `static/` at `daa204a...`) and pricing via its vetted partner network. The owner must approve
   the resulting scope and bid before work begins.

4. **Grant repository read access at commit `daa204a...`** — Provide OSTIF/the reviewer access to
   source code, scanner JSON outputs (Bandit, Semgrep), unittest log, and acceptance report.

5. **Accept OSTIF's transparency model** — Consent to public disclosure of the audit report
   (short synopsis + full paper), consistent with OSTIF's published practice.

6. **Accept the appointed reviewer and independence documentation** — Accept OSTIF's appointment
   of a specific reviewer, the reviewer's signed conflict-of-interest disclosure, and the
   reviewer's Ed25519 public key (pinned out-of-band in the trust policy). The owner does not
   select the reviewer.

7. **Reserve the right to decline** — If OSTIF cannot meet the independence requirements, evidence
   schema, or evidence_max_age_seconds constraints, the owner declines and does not proceed
   (O6 in docs/35). No partial or weakened acceptance is permitted.

**Decisions explicitly NOT made by the owner at initiation:**
- The specific reviewer identity (OSTIF appoints).
- The reviewer's Ed25519 key material (distributed out-of-band by OSTIF/reviewer).
- The assertion of reviewer independence (OSTIF's and the reviewer's attestation).
- Any provider, time, storage, or recovery decisions (those are separate external participants X3–X9).

---

## 13. Status and next steps (upon owner authorization)

| Item | Status |
|------|--------|
| OSTIF engagement process verified | PASS (primary sources: ostif.org, openssf.org) |
| OSTIF capacity to appoint independent reviewer | Consistent with published process (not a commitment) |
| Information OSTIF requires | Identified (Section 4) |
| Review scope mapped to security_review schema | Complete (Section 5) |
| Outreach email draft | Prepared (Section 6; NOT sent) |
| Technical review brief | Complete (Section 7) |
| Reviewer qualification / COI framework | Complete (Section 8) |
| Contractual / organizational authorizations | Identified (Section 9) |
| Exact evidence OSTIF and reviewer must produce | Defined (Section 10) |
| Reviewer independence verification procedure | Defined (Section 11) |
| Owner decisions and authorizations required | Listed (Section 12) |

**Next step (owner action only):** Review the outreach email draft (Section 6), complete the
bracketed placeholders, and authorize contact with OSTIF at derek@ostif.org as published on
OSTIF's sponsorship page. No email is sent, no account registered, no agreement signed, and no
credential disclosed without that explicit authorization. PR #1 remains open at `daa204a` with
`mergeable_state=unstable` and is not merged by this package.
