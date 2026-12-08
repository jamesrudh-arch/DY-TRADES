# DY-TRADES / NEXUS-AI — Dependency Register

**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** dd14fe480dfe085e7d42e5343cb21fb6a3cf1d42  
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
| Dockerfile | Dockerfile | Satisfied | Railway deployment configuration |
| Deploy proxy | deploy_proxy.py | Satisfied | Binds 0.0.0.0:$PORT → 127.0.0.1:8000; verified locally |
| Procfile | Procfile | Satisfied | Railway process definition |
| requirements.txt | requirements.txt | Satisfied | Stdlib only, no third-party runtime deps |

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
| Railway account | Railway platform | Owner established account; credentials not provided | NOT CONFIGURED | API token, project ID, deployment region |
| Supabase account | Supabase platform | Owner established account; credentials not provided | NOT CONFIGURED | API key, project URL, service role key |
| Vercel account | Vercel platform | Owner established account; credentials not provided | NOT CONFIGURED | API token, project ID, domain |

## Deployment Infrastructure (Ready but Not Deployed)

| Component | Technology | Purpose | Status |
|-----------|------------|---------|--------|
| Backend | Python 3.11 stdlib HTTP server (nexus_ai.server) | API, paper trading engine, journal | Configured; verified locally |
| Deployment proxy | deploy_proxy.py | Binds 0.0.0.0:$PORT → 127.0.0.1:8000 | Verified locally (PORT=9991 → 9992) |
| Frontend | Static PWA (static/index.html, dashboard.js) | Dashboard UI | Committed |
| Platform | Railway | Backend hosting | Config ready; CLI not installable; credentials needed |
| Database | SQLite file on Railway persistent volume | Paper ledger | Config ready |
| Auth | Staging token files (reader/operator) | API access control | Configured |
| CI/CD | GitHub Actions (.github/workflows/phase4b-verification.yml) | Automated checks | Configured |

## Sandbox Restrictions

| Restriction | Detail | Impact |
|-------------|--------|--------|
| Outbound HTTPS | Restricted; Binance and Kraken return TLS EOF before HTTP | X3 cannot acquire genuine observations from sandbox |
| NTS-KE (TCP 4460) | Outside sandbox allowlist | X5 cannot be verified from sandbox |
| NTP (UDP 123) | Outside sandbox allowlist | X5 cannot be verified from sandbox |
| Semgrep rule download | TLS EOF to semgrep.dev | Security scan cannot complete in sandbox |
| GitHub releases | Certificate error on railway-cli download | Railway CLI cannot be installed |
| Docker | Not installed | Container image cannot be built locally |
| No CLI tools | railway, supabase, vercel CLIs not installed | Cannot deploy without credentials + CLI installation |
| No connected apps | No GitHub, Railway, or other connectors | Cannot use browser-based deployment integration |
| No credentials | Railway/Supabase/Vercel account credentials not in environment | Cannot authenticate to deployment platforms |
