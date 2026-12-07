# DY-TRADES / NEXUS-AI — Dependency Register

**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** 1f411416f3686831e41198914a8335386d3ca149  
**Format:** Each external resource, account, provider, reviewer, permission, quote, device or environment required and exact acquisition route.

---

## Internal Dependencies (Satisfied)

| Dependency | Source | Status | Notes |
|------------|--------|--------|-------|
| Instrument registry | nexus_ai/instruments.py | Satisfied | BTCUSDT.SPOT defined with BINANCE_PUBLIC data source |
| Allowed provider endpoints | nexus_ai/real_data.py | Satisfied | api.binance.com and api.kraken.com in allowlist |
| Acceptance script | scripts/phase4b_acceptance.py | Satisfied | 9-gate fail-closed workflow |
| Evidence validator | scripts/external_evidence.py | Satisfied | load_policy, _verify_envelope, _semantic all implemented |
| Trust-policy template | verification-runs/trust-policy.json.template | Satisfied | Template exists; active file committed with placeholders |
| Reviewer-appointment template | verification-runs/reviewer-appointment.json.template | Satisfied | Template exists; active file committed with placeholders |
| Chromium binary | 143.0.7499.0 | Satisfied | Sandbox enabled, web security enabled |
| Node.js | node --check | Satisfied | Dashboard and service worker validation |

## External Dependencies (Not Yet Started)

| Dependency | Responsible Party | Acquisition Route | Status | Evidence Required |
|------------|-------------------|-------------------|--------|-------------------|
| X1 Reviewer appointer | External organization (e.g., OSTIF) | Owner nominates; X1 agrees to serve | NOT ENGAGED | Signed appointment record bound to evaluated commit |
| X2 Independent security reviewer | External firm/individual | X1 appoints; owner contracts | NOT ENGAGED | Security review attestation; COI disclosure; Ed25519 key; independence statement |
| X3 Provider host operator | Binance or Kraken | Owner selects provider; establishes contractual access | NOT AUTHORIZED | >=140 contiguous closed hourly bars with TLS receipts |
| X4 Provider data-governance | Provider's data-governance authority | X4 authorizes research use/retention/redistribution | NOT ENGAGED | Rights evidence: provider, instrument, grantee, scope, authorized_by, valid_from, valid_until |
| X5 Authenticated time service | NTS RFC 8915 operators (Cloudflare, Netnod, etc.) | Owner selects source(s); verifies from deployment environment | NOT ENGAGED | Authenticated UTC with offset bounds and freshness |
| X6 Independent storage controller | Storage service provider | Owner provisions destination | NOT ENGAGED | Encrypted, retention-locked storage; controller separate from owner |
| X7 Recovery key custodian | Key custodial service | Separate from operator/storage/reviewer | NOT ENGAGED | Key custody confirmation; threshold/dual-control |
| X8 Isolated recovery environment | Separate host/network | No shared credentials/trust with production | NOT ENGAGED | Isolated restore drill; integrity_check=ok; SHA-256 comparison |
| X9 Independent restoration witness | Independent third party | Witness designated | NOT ENGAGED | Signed restoration record bound to evaluated commit |
| Semgrep rules | semgrep/semgrep-rules@8eb1ac1e | Pinned rules obtained externally | NOT AVAILABLE (sandbox egress blocked) | DY_SEMGREP_RULES env var pointing to pinned rules |
| Binance contractual access | Binance | Owner establishes contractual access | NOT CONFIRMED | Evidence of authorized access for BTCUSDT market data |

## Sandbox Restrictions

| Restriction | Detail | Impact |
|-------------|--------|--------|
| Outbound HTTPS | Restricted; Binance and Kraken return TLS EOF before HTTP | X3 cannot acquire genuine observations from sandbox |
| NTS-KE (TCP 4460) | Outside sandbox allowlist | X5 cannot be verified from sandbox |
| NTP (UDP 123) | Outside sandbox allowlist | X5 cannot be verified from sandbox |
| Semgrep rule download | TLS EOF to semgrep.dev | Security scan cannot complete in sandbox |
| GitHub API | 403 for code scanning/secrets/branch protection | Cannot self-verify PR branch protection |
