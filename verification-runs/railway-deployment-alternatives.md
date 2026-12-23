# Railway Deployment Alternatives Analysis (Track 2)

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfebeb06-dy-trades  
**Commit under evaluation:** f241030158eff117c9d438346b1695bf3854aa6d  
**Date:** 2026-12-08 (UTC)  
**Status:** Analysis complete — deployment blocked by missing credentials and NTS requirements

---

## 1. Current Deployment Configuration (Committed at f241030)

| Component | File | Status |
|-----------|------|--------|
| Container image | Dockerfile | python:3.11-slim, binds 0.0.0.0:$PORT via deploy_proxy.py, healthcheck on /api/health |
| Process definition | Procfile | web: python server + deploy_proxy.py; worker: python server |
| Deployment proxy | deploy_proxy.py | Forwards 0.0.0.0:$PORT → 127.0.0.1:8000 |
| Dependencies | requirements.txt | Python stdlib only |
| Data directory | VOLUME /data | SQLite database at /data/nexus_paper.db |
| Environment | ENV NEXUS_ENV=development, PORT=8000 | Needs staging/production override |

### Verified Locally

- Server starts on 127.0.0.1:8000 with NEXUS_ENV=staging
- Proxy forwards 0.0.0.0:9991 → 127.0.0.1:8000
- All /api/live/* endpoints return errors (paper-only enforced)
- Health check endpoint /api/health responds

---

## 2. Railway Deployment Route (Browser-Based)

**Route confirmed:** https://railway.com/new → "Deploy from GitHub repo" → select jamesrudh-arch/DY-TRADES

**How it works:**
1. Navigate to https://railway.com/new in a browser
2. Select "Deploy from GitHub repo"
3. Choose jamesrudh-arch/DY-TRADES repository
4. Railway auto-detects Python app, reads Procfile/Dockerfile
5. Configure environment variables via dashboard (NEXUS_ENV=staging, PORT, NEXUS_DB)
6. Railway generates public domain for HTTPS access
7. Add persistent volume for SQLite database at /data

### Requirements that can be determined

| Requirement | Value | Can be verified from sandbox? |
|-------------|-------|-------------------------------|
| Container platform | Docker-compatible | Yes (Dockerfile committed) |
| Port binding | 0.0.0.0:$PORT | Yes (deploy_proxy.py) |
| Internal server | 127.0.0.1:8000 | Yes |
| Persistent storage | /data volume (SQLite) | Yes (VOLUME declared) |
| Environment variables | NEXUS_ENV, PORT, NEXUS_DB | Yes (ENV in Dockerfile) |
| HTTPS / public domain | Railway-provided domain | Yes (documented) |
| Build from GitHub | Automatic | Yes |

### Requirements that CANNOT be determined from sandbox

| Requirement | Detail | Why unknown |
|-------------|--------|-------------|
| Railway API credentials | API token or account access | Not provided by owner |
| Browser-based deployment access | No browser from this agent | Sandbox restriction |
| TCP 4460 (NTS-KE) outbound | Required for authenticated time | Railway port policy unknown |
| UDP 123 (NTP) outbound | Required for authenticated time | Railway port policy unknown |
| Railway region/location | Affects time source selection | Not known |

---

## 3. NTS Time Requirements vs. Railway Capability

**Critical finding:** The `trusted_time` acceptance gate (X5) requires authenticated UTC from NTS RFC 8915 (TCP 4460 key exchange + UDP 123 NTP) or RFC 3161 TSA.

From the sandbox:
- TCP 4460 to nts.time.nl: connection reset (SSL_ERROR_SYSCALL)
- UDP 123: outside sandbox allowlist
- Python lacks `ssl.SSLContext.export_keying_material` (no RFC 5705 key derivation)

**Railway NTS support: UNKNOWN** — Cannot be determined without Railway account access and deployment testing. The owner must:
1. Deploy to Railway (browser-based, credentials needed)
2. Test outbound TCP 4460 and UDP 123 from the deployed container
3. If supported, configure NTS client (chrony 4.3 with root, or Python with TLS key exporter)
4. If not supported, identify alternative deployment provider

---

## 4. Alternative Deployment Providers (If Railway Cannot Satisfy NTS)

If Railway cannot provide TCP 4460 (NTS-KE) and UDP 123 (NTP) outbound access, the following alternatives should be evaluated:

### Option A: Self-Hosted / VPS with Full Network Control

| Provider | Example | NTS-KE (TCP 4460) | NTP (UDP 123) | Notes |
|----------|---------|-------------------|---------------|-------|
| DigitalOcean | Droplet | YES (full control) | YES | Root access, install chrony |
| Linode | Instance | YES | YES | Root access |
| Hetzner | Cloud server | YES | YES | Root access, EU-based |
| AWS EC2 | Instance | YES (security group) | YES | Security group configuration required |

**Advantages:** Full control over outbound ports, root access for chronyd, can run NTS-KE + authenticated NTP
**Disadvantages:** Requires server management, not PaaS, higher operational overhead

### Option B: Platform with Egress Control

| Provider | Example | NTS-KE | NTP | Notes |
|----------|---------|--------|-----|-------|
| Fly.io | App platform | UNKNOWN | UNKNOWN | Need to verify egress policy |
| Render | Web service | UNKNOWN | UNKNOWN | Need to verify egress policy |
| Heroku | Dyno | Likely NO | Likely NO | Restricted egress |
| Vercel | Serverless | NO | NO | Edge functions, no persistent connections |
| Supabase | Backend | UNKNOWN | UNKNOWN | Need to verify |

**Note:** Serverless/edge platforms (Vercel, Netlify, etc.) cannot support NTS-KE (persistent TCP 4460) or authenticated NTP (UDP 123) due to their architecture.

---

## 5. Recommended Deployment Path

### Shortest path (if Railway supports NTS):
1. Owner provides Railway credentials
2. Owner deploys via railway.com/new → "Deploy from GitHub repo" → jamesrudh-arch/DY-TRADES
3. Configure env vars: NEXUS_ENV=staging, PORT=8000, NEXUS_DB=/data/nexus_paper.db
4. Add persistent volume at /data
5. Test TCP 4460 and UDP 123 from deployed container
6. If NTS works: configure chrony with TimeNL or Cloudflare NTS
7. If NTS fails: pivot to Option A (VPS)

### Fallback path (if Railway does NOT support NTS):
1. Owner provisions VPS (DigitalOcean/Linode/Hetzner) with root access
2. Deploy Docker container from jamesrudh-arch/DY-TRADES
3. Install chrony 4.3, configure NTS-KE to TimeNL/Cloudflare/PTB
4. Verify authenticated time exchange
5. Configure outbound HTTPS to Binance/Kraken for provider observations

---

## 6. Security and Durability Preservation (Regardless of Provider)

| Requirement | How Preserved |
|-------------|---------------|
| Paper-only enforcement | `paper_only=True` hardcoded, `LiveNotArmed`, `live_trading_enabled=False` — unchanged in any deployment |
| No plaintext secrets | No credentials in repository, Dockerfile, or Procfile |
| No ephemeral storage | Persistent volume at /data for SQLite database |
| No insecure time fallbacks | Local wall clock and HTTPS Date header are NOT trusted time; NTS/TSA required |
| No plaintext traffic | HTTPS only for provider APIs and Railway domain |
| No root in container | USER nexus (non-root) — chrony would need host-level root for NTS-KE |

---

## 7. Deployment Blockers Requiring Owner Action

| Blocker | Detail | Owner Action |
|---------|--------|--------------|
| Railway credentials | API token or account access not provided | Provide Railway API credentials or browser access |
| NTS-KE/TCP 4460 support | Unknown whether Railway allows outbound TCP 4460 | Deploy and test, or provision VPS |
| NTP/UDP 123 support | Unknown whether Railway allows outbound UDP 123 | Deploy and test, or provision VPS |
| Browser-based deployment | No browser access from this agent | Owner deploys via railway.com/new |
