# Phase 4B Reviewer Appointment Template (O5)

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)
**Status:** Template for owner decision O5. No reviewer is appointed by this document.

---

## Purpose

Provide a reviewer appointment recording template. The reviewer appointer (X1) appoints the independent security reviewer (X2), bound to the evaluated commit, with attributable name/org/role/date. The owner may choose the recording mechanism but may NOT be the appointer or the reviewer.

---

## Appointment Record Schema

```json
{
  "schema": "dy.reviewer-appointment@1",
  "evaluated_commit": "3bbb213b69f8b586079d03efa3f0b70593d3da21",
  "appointer": {
    "organization": "<external organization name>",
    "representative_name": "<name>",
    "representative_role": "<role>",
    "date": "<YYYY-MM-DD>",
    "independence_statement": "<statement that org is separate from DY-TRADES operator/owner with no financial interest>"
  },
  "reviewer": {
    "name": "<reviewer name>",
    "organization": "<reviewer employer>",
    "role": "<role>",
    "ed25519_public_key": "<base64-encoded public key>",
    "key_custody": "<description of key custody, separate from repository and recovery keys>",
    "conflict_of_interest_disclosure": "<signed COI disclosure reference>",
    "prior_authorship_statement": "<statement that reviewer has no prior authorship of reviewed code>"
  },
  "appointment": {
    "date": "<YYYY-MM-DDTHH:MM:SSZ>",
    "scope": "independent security review of DY-TRADES Phase 4B acceptance work",
    "commit_bound": "3bbb213b69f8b586079d03efa3f0b70593d3da21",
    "signature": "<Ed25519 signature by appointer>"
  }
}
```

---

## Recommended File Paths (O5)

| Item | Recommended path |
|------|-----------------|
| Appointment record | `verification-runs/reviewer-appointment.json` |

---

## Independence Requirements for X2 (Reviewer)

| Requirement | Description |
|-------------|-------------|
| Separate employer | Reviewer's employer must be separate from DY-TRADES operator/owner |
| No financial interest | Reviewer must have no financial interest in DY-TRADES |
| No prior authorship | Reviewer must not have authored any of the reviewed code |
| COI disclosure | Signed conflict-of-interest disclosure required |
| Ed25519 key | Reviewer generates own Ed25519 signing key |
| Key custody | Key custody separate from repository and recovery keys |

---

## Who Appoints

| Party | Role | Can the owner do this? |
|-------|------|----------------------|
| X1 | Reviewer appointer (external organization) | No — owner nominates but does not appoint |
| X2 | Independent security reviewer | No — X1 appoints |
| Owner | Decision-maker | Chooses recording mechanism only |

---

## Template File

A blank appointment record template is available at:

`verification-runs/reviewer-appointment.json.template`

The appointer (X1) completes and signs this record when engaged.
