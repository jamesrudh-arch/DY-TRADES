# DY-TRADES / NEXUS-AI — Risk Register

**Branch:** arena/74bfeb06-dy-trades  
**HEAD:** dd14fe480dfe085e7d42e5343cb21fb6a3cf1d42  
**Format:** Risk ID, category, description, likelihood, impact, mitigation, owner, status

---

## Financial Risks

| Risk ID | Category | Description | Likelihood | Impact | Mitigation | Owner | Status |
|---------|----------|-------------|------------|--------|------------|-------|--------|
| FIN-01 | Real-money trading | Accidental live order execution or funded-account activity | Low | Critical | paper_only=True hard default; LiveNotArmed exception; live_trading_enabled=False; no live credentials stored; verified at runtime against running server | Engineering | Mitigated |
| FIN-02 | Unauthorized spending | External contracts, data purchases, infrastructure provisioning without owner authorization | Medium | High | O6 authorized for infrastructure spending within scope; contracts and legal terms still require separate owner approval | Owner | Open |
| FIN-03 | Provider data costs | Ongoing market data subscription costs after Phase 4B | Medium | Medium | Obtain quotes before commitment; zero-cost alternatives where available (Binance/Kraken public endpoints) | Owner | Open |

## Technical Risks

| Risk ID | Category | Description | Likelihood | Impact | Mitigation | Owner | Status |
|---------|----------|-------------|------------|--------|------------|-------|--------|
| TECH-01 | Sandbox egress | Cannot reach Binance, Kraken, or NTS time services from sandbox (TLS EOF) | High | Critical | Deployment environment (Railway) must allow outbound HTTPS; NTS-KE TCP 4460 and NTP UDP 123 outside sandbox allowlist | Owner/Infrastructure | Open |
| TECH-02 | Semgrep unavailable | Semgrep rules cannot be downloaded in sandbox; acceptance script cannot complete security_scan gate | High | High | Obtain pinned Semgrep rules (semgrep/semgrep-rules@8eb1ac1e) in deployment environment | Owner/Infrastructure | Open |
| TECH-03 | No independent reviewer | X2 not appointed; security_scan and independent_security_review gates cannot pass | High | Critical | O6 authorized; X1 nominates external org; X1 appoints X2; contracts require separate owner approval | Owner/X1 | Open |
| TECH-04 | No genuine provider data | Zero verified market observations; provider_observations gate cannot pass | High | Critical | O1 confirmation; X3 engagement; deployment environment HTTPS access | Owner/X3 | Open |
| TECH-05 | No authenticated time | Local clock, sandbox clock, HTTPS Date header not trusted; trusted_time gate cannot pass | High | Critical | O3 verification; X5 engagement; NTS RFC 8915 from deployment environment | Owner/X5 | Open |
| TECH-06 | No independent recovery storage | off_host_recovery and evidence_integrity gates cannot pass | High | Critical | X6–X9 engagement after O6 = proceed | Owner/X6–X9 | Open |
| TECH-07 | Cannot deploy from sandbox | Railway CLI not installable; Docker not available; no credentials; no connected apps | High | Critical | Owner must provide Railway API token or authorize browser-based deployment | Owner | Open |

## Security Risks

| Risk ID | Category | Description | Likelihood | Impact | Mitigation | Owner | Status |
|---------|----------|-------------|------------|--------|------------|-------|--------|
| SEC-01 | Bandit findings | 9 LOW findings unsuppressed; require independent adjudication | Medium | Medium | X2 independent security review; no blanket suppression | X2 | Open |
| SEC-02 | Semgrep findings | 2 findings on evaluator's fixed-argv subprocess calls; need independent disposition | Medium | Medium | X2 security review; rules pinned at semgrep/semgrep-rules@8eb1ac1e | X2 | Open |
| SEC-03 | No independent attestation | All external evidence categories require third-party signatures; no self-attestation permitted | High | Critical | X1–X9 engagement with Ed25519-signed envelopes | X1–X9 | Open |

## Operational Risks

| Risk ID | Category | Description | Likelihood | Impact | Mitigation | Owner | Status |
|---------|----------|-------------|------------|--------|------------|-------|--------|
| OPS-01 | Phase 5 premature start | Phase 5 prohibited until Phase 4B genuinely closes | Low | Critical | No Phase 5 code exists; explicitly blocked in docs/43 | Owner | Mitigated |
| OPS-02 | False completion claim | PR #1 must not be merged on false acceptance | Low | Critical | All 9 gates must PASS with genuine evidence before merge; separate owner authorization required | Owner | Mitigated |
| OPS-03 | External disclosure | Sensitive project material disclosed without authorization | Low | High | No external contact without explicit owner authorization | Owner | Mitigated |
| OPS-04 | Deployment credentials unavailable | Railway/Supabase/Vercel accounts established but credentials not provided | Medium | High | Owner must provide infrastructure credentials for deployment | Owner | Open |

## Legal/Compliance Risks

| Risk ID | Category | Description | Likelihood | Impact | Mitigation | Owner | Status |
|---------|----------|-------------|------------|--------|------------|-------|--------|
| LEG-01 | Data rights | Provider data-rights terms must be accepted/declined (O2); redistribution without rights prohibited | Medium | High | X4 issues rights evidence; owner accepts or declines | Owner/X4 | Open |
| LEG-02 | Jurisdiction | Provider eligibility varies by jurisdiction; account type and country restrictions | Medium | Medium | Official-source verification for each provider | Owner | Open |
