# OSTIF Independent Security Review Outreach — DRAFT (NOT SENT)

**Purpose:** Prepare the engagement inquiry to OSTIF for the X1/X2 independent security review appointment. This draft is ready for the repository owner to send. No email has been sent, no account registered, no agreement signed.

**Contact:** derek@ostif.org, cc contactus@ostif.org, helen@ostif.org  
**Source:** https://ostif.org/sponsorship/ (verified primary source)  
**OSTIF Audit Team Open Call:** Active December 2026–January 2027 (https://ostif.org/audit-team-open-call-2026-2027/)  
**Commit under evaluation:** f241030158eff117c9d438346b1695bf3854aa6d (branch arena/74bfeb06-dy-trades)

---

## Outreach Email (Draft)

Subject: Independent security review engagement inquiry — DY-TRADES Phase 4B (commit f241030)

Dear Derek,

I am writing on behalf of the DY-TRADES open-source project (GitHub: jamesrudh-arch/DY-TRADES) to inquire about engaging the Open Source Technology Improvement Fund (OSTIF) to coordinate an independent security review of our Phase 4B acceptance work.

## Project background

DY-TRADES is a paper-only trading/research application. Live execution and model promotion are disabled. We have completed local engineering for Phase 4B, including a hardened process-launch boundary for security-scanner subprocesses, a fail-closed external-evidence verifier (dy.external-evidence-policy@1 / dy.external-evidence-envelope@1), and a nine-gate acceptance contract. All local engineering is committed at:

  Commit: f241030158eff117c9d438346b1695bf3854aa6d
  Branch: arena/74bfeb06-dy-trades
  Repository: https://github.com/jamesrudh-arch/DY-TRADES

## Local results

- 350 tests pass (0 failures, 0 skipped with real Chromium 143.0.7499.0), including process-restart acceptance
- Bandit 1.9.4: 9 findings, all LOW, 0 errors, exit 1 (none suppressed; dispositioned in docs/33)
- Semgrep 1.141.0: 0 findings with pinned rules v1.141.0 (SHA-256: 54b0830f...), rules at /tmp/semgrep-rules
- Hosted GitHub Actions run: regression PASS, security scans FAIL (findings unsuppressed), all external gates INDEPENDENT VERIFICATION REQUIRED, overall FAIL — fail-closed by design

## Engagement request

We request that OSTIF, as an independent 501(c)3 non-profit separate from the project owner and operators, coordinate and appoint an independent security reviewer to assess:

1. Source code under nexus_ai/, scripts/, and static/ at commit f241030...
2. The process-launch boundary for security-scanner subprocesses (Git identity validation, stripped child environments, isolated interpreter execution for Bandit and Semgrep)
3. All scanner findings (9 Bandit LOW + Semgrep), with per-finding disposition
4. The external-evidence verifier design and fail-closed behavior

The reviewer must be independent of the project operator, have no prior authorship of the reviewed code, sign a conflict-of-interest disclosure, and hold an Ed25519 signing key whose custody is separate from the repository and recovery keys. The review output must be a signed, commit-bound evidence envelope (category security_review) under the dy.external-evidence-envelope@1 schema, verifiable against a trust policy pinned out-of-band.

We are prepared to fund this engagement through OSTIF's sponsorship model and would welcome guidance on scoping, pricing, and the information you require from us to consider the engagement.

Per OSTIF's published sponsorship page, project inquiries may be directed to Derek at OSTIF dot org. We are available to provide repository access, scanner outputs, unittest logs, and the acceptance report to support scoping.

Thank you for your consideration.

[Owner name]
[Owner role / organization]
[Contact email]
[Date]

---

## What OSTIF must produce (X1 appointer)

- Attributable appointment record: appointing organization (OSTIF), appointed reviewer identity, role, date, bound to commit f241030...
- Confirmation that the reviewer is a separate legal entity/employer from the operator, with no financial interest in DY-TRADES and no prior authorship of the reviewed code
- Confirmation of the reviewer's Ed25519 public key and its out-of-band distribution

## What the appointed reviewer (X2) must produce

- Signed conflict-of-interest disclosure
- Category security_review envelope (dy.external-evidence-envelope@1) with payload:
  - schema: dy.external-evidence-envelope@1
  - commit: f241030158eff117c9d438346b1695bf3854aa6d
  - category: reviewer
  - signer: reviewer's signer ID (as pinned in policy)
  - nonce: 64-character lowercase hex (32 bytes), one-time
  - issued_at / expires_at: UTC YYYY-MM-DDTHH:MM:SSZ, issued <= now < expires, validity <= 1 day
  - evidence_sha256: SHA-256 of the reviewer data JSON
  - summary: non-empty string (1-4000 chars)
  - methodology: non-empty string (1-4000 chars)
- Reviewer data JSON with fields: role, independence_basis, appointing_authority, categories_assessed, statement, assessed_at
- Public audit report or attributable review record (OSTIF transparency model)

## Next step (owner action)

Send the outreach email (above) to derek@ostif.org, cc contactus@ostif.org and helen@ostif.org. Complete the bracketed placeholders. No account, agreement, or commitment is made at this stage.

---

## Status

| Item | Status |
|------|--------|
| OSTIF contact verified | PASS (derek@ostif.org, contactus@ostif.org, ostif.org/sponsorship/) |
| OSTIF open call active | PASS (Dec 2026–Jan 2027, responses by Mar 15 2027) |
| Outreach email drafted | PASS (this document, NOT sent) |
| Commit binding corrected | PASS (now references f241030; was 3a44122/daa204a) |
| Email sent to OSTIF | NOT DONE (requires owner action) |
| Reviewer appointed (X2) | NOT ENGAGED |
| security_review envelope received | NOT ENGAGED |
