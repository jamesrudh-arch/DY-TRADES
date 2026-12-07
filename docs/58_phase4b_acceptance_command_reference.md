# Phase 4B Acceptance Command Reference

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)

## Purpose

Provide the exact command to execute the Phase 4B acceptance script, including all required arguments, environment variables, and prerequisites.

---

## Acceptance Script Invocation

```bash
.venv/bin/python scripts/phase4b_acceptance.py \
  --output verification-runs/<run-name> \
  --external-policy verification-runs/trust-policy.json \
  --external-evidence verification-runs/evidence-bundle/ \
  --external-time <authenticated-UTC YYYY-MM-DDTHH:MM:SSZ>
```

### Required arguments

| Argument | Description | Required for |
|----------|-------------|--------------|
| `--output` | New output directory for acceptance report | Always |
| `--external-policy` | Trust policy file path | External acceptance |
| `--external-evidence` | Evidence bundle directory | External acceptance |
| `--external-time` | Authenticated observation time | External acceptance |

**All three external arguments (`--external-policy`, `--external-evidence`, `--external-time`) are required together.** Without them, external gates remain `INDEPENDENT VERIFICATION REQUIRED`.

---

## Required Environment Variables

| Variable | Purpose | Example |
|----------|---------|---------|
| `DY_SEMGREP_RULES` | Path to pinned Semgrep rules directory | `/path/to/semgrep-rules` |
| `NODE_PATH` | Path to installed node_modules | `/home/user/DY-TRADES/tests/ci/node_modules` |
| `DY_TEST_CHROMIUM` | Path to Chromium binary | `/home/user/DY-TRADES/.venv/browser/chromium` |

### Semgrep rules dependency

The acceptance script requires `DY_SEMGREP_RULES` pointing to a directory containing pinned Semgrep rules with SHA-256 digest `54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3` (semgrep/semgrep-rules commit `8eb1ac1eaf0926a8b0434a68552f74edcda40db4`). These rules are **not in the repository** and must be obtained externally.

---

## Prerequisites Before Running

### 1. Clean checkout

```bash
git status --porcelain --untracked-files=normal
```

Must be empty. Currently blocked by untracked `docs/35`, `docs/36`, `docs/37` (preserved Phase 4B engagement documents). Owner action: temporarily move these out of the working tree, or commit them with explicit authorization, before running the acceptance script.

### 2. Trust policy configured

`verification-runs/trust-policy.json` must exist with signer keys pinned.

### 3. Evidence bundle complete

`verification-runs/evidence-bundle/` must contain all 7 categories with signed envelopes and data files from external participants (X1–X9).

### 4. Authenticated time available

`--external-time` must be provided as authenticated UTC from an NTS/RFC 3161 TSA source (X5).

### 5. Browser dependencies

`jsdom@26.1.0`, `playwright-core@1.57.0`, and Chromium binary must be available. Currently installed locally.

---

## What the Script Verifies

| Check | What it verifies |
|-------|-----------------|
| Tests | Full unittest suite (347 tests), real Chromium browser test, process restart test |
| Bandit | Security scan (9 LOW findings, unsuppressed) |
| Semgrep | Pinned rules scan (2 findings, unsuppressed) |
| External gates | `independent_security_review`, `provider_observations`, `trusted_time`, `off_host_recovery`, `evidence_integrity` |

### Gate verdicts

| Verdict | Meaning |
|---------|---------|
| `PASS` | All required categories verified |
| `FAIL` | Evidence rejected or missing |
| `INDEPENDENT VERIFICATION REQUIRED` | No external evidence supplied yet |

### `phase4b_complete`

`true` only when all gates are `PASS`.

---

## Stop Conditions

Stop immediately if:
- Any external gate returns `FAIL` or `REJECT`
- Any participant cannot demonstrate independence
- Any evidence envelope fails cryptographic verification
- The checkout is modified during evidence collection
- Any acceptance requirement is weakened or bypassed
