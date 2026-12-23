# Phase 4B Trust-Policy Template (O4)

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)
**Status:** Template for owner decision O4. No keys are pinned, no signers are appointed by this document.

---

## Purpose

Provide a trust-policy template for the `dy.external-evidence-policy@1` schema. The owner configures file paths but does NOT pin keys, appoint the reviewer, or assert independence. The policy is delivered to the verifier over a separately trusted channel — never inside an evidence envelope.

---

## Trust-Policy Schema

```json
{
  "schema": "dy.external-evidence-policy@1",
  "commit": "<40-hex SHA-1 of evaluated commit>",
  "signers": {
    "<signer-id>": {
      "public_key": "<base64-encoded Ed25519 public key>",
      "categories": ["<category>", ...],
      "independent_of": "<organization or relationship>",
      "appointed_by": "<appointing authority>"
    }
  },
  "trusted_time": {
    "sources": [
      {
        "source_id": "<source-id>",
        "type": "nts" | "tsa",
        "host": "<hostname>",
        "stratum": <number>,
        "trust_anchor": "<base64-encoded key or cert>",
        "max_offset_seconds": <number>
      }
    ]
  },
  "providers": {
    "<provider-id>": {
      "host": "<hostname>",
      "endpoint": "<URL path>",
      "instrument": "<symbol>",
      "tls_fingerprint": "<SHA-256 of TLS certificate>",
      "rate_limit": "<requests per minute>",
      "symbol_mapping": "<provider symbol to internal symbol>"
    }
  },
  "trusted_anchors": [
    {
      "anchor_id": "<anchor-id>",
      "type": "ed25519" | "tsa-cert",
      "value": "<base64-encoded value>",
      "distribution": "<how the anchor is distributed>",
      "verified_by": "<verifying party>"
    }
  ],
  "independent_storage": {
    "controller": "<storage controller identity>",
    "location": "<storage endpoint>",
    "encryption": "<encryption scheme>",
    "access_boundary": "<access control description>",
    "verified_by": "<verifying party>"
  },
  "recovery": {
    "key_custodian": "<recovery key custodian identity>",
    "isolated_host": "<isolated recovery environment identity>",
    "witness": "<restoration witness identity>"
  },
  "evidence_max_age_seconds": <max age in seconds>
}
```

---

## Recommended File Paths (O4)

| Item | Recommended path |
|------|-----------------|
| Trust policy file | `verification-runs/trust-policy.json` |
| Evidence bundle directory | `verification-runs/evidence-bundle/` |
| Appointment record | `verification-runs/reviewer-appointment.json` |

These paths are consistent with `scripts/external_evidence.py` and `scripts/phase4b_acceptance.py`.

---

## What the Owner Does NOT Do

| Action | Who does it instead |
|--------|-------------------|
| Pin signer public keys | X1 (appointer) and X2 (reviewer) provide their own keys |
| Appoint the reviewer | X1 (external organization) appoints X2 |
| Assert independence | X2 signs a COI disclosure; X1 is a separate legal entity |
| Provide time sources | X5 (time service operator) operates authenticated sources |
| Provide storage | X6 (storage controller) administers independent storage |
| Provide recovery keys | X7 (key custodian) holds keys separately |

---

## Template File

A blank trust-policy template is available at:

`verification-runs/trust-policy.json.template`

The owner copies this file to `verification-runs/trust-policy.json` and fills in signer information as external participants are engaged.

---

## Key Rotation

Key rotation requires a new policy delivered over a trusted channel. The old policy remains valid for evidence bound to the old keys until rotation is complete.
