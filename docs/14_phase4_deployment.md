# Phase 4 — deployment options and resource considerations

The iPhone is a browser client, not the scheduler or database. A backend must
be running independently; closing the browser must not stop collection. The
current app **does not provide a scheduler or background collector**, so
continuous monitoring is a design objective, not an implemented capability.

| Option | Practical use | Cost and constraint |
|---|---|---|
| Local computer | Python 3.11 and SQLite; easiest for testing, private access | Software is free, but machine/network/power must stay on; sleep/reboots interrupt operation |
| Windows VPS | Existing Python app and legacy terminals if ever appropriate | Paid recurring compute/storage; no live authorisation in Phase 4; patch and secure host |
| Linux VPS | stdlib app behind private VPN/reverse proxy and service manager | Paid recurring compute/storage; commonly simpler for 24/7 operation |
| Cloud VM/container | Managed networking/storage/monitoring and scheduled jobs | Free tiers may be limited or expire; paid usage scales with compute, storage, egress and provider fees |
| Local or cloud scheduled jobs | OS scheduler / cron / managed scheduler as separate process | Can reduce compute usage; missed jobs, concurrency, retries and durable scheduling need engineering |

Avoid quoting fixed provider prices: market-data and hosting tiers, API rights,
rate limits, retention, redistribution and commercial licensing change. Check
current provider agreements and geographic restrictions before connecting.

SQLite is adequate for small single-host experiments with disciplined backups;
use a tested migration to a multi-writer managed database plus object storage
for larger continuous multi-asset collections. No volume, CPU or disk benchmarks
have been performed. Start small and measure request budget, sample rates,
retention, memory, database growth, restore time and cost before scaling.
Use encrypted backups, verify restore, monitoring/alerts, clock sync and process
supervision; do not store broker credentials or API keys in source control.

**Security blocker:** the current server has no authentication on GET routes,
POST token protection is optional, CORS is permissive and it does not terminate
TLS. Do not expose it directly to the public internet or put sensitive data on
it. Put it behind an authenticated private VPN/proxy with TLS and strict access
controls, and implement application-level authentication/authorization before
production. An iPhone may then access that private service through a suitable
secure network, independent of where the backend runs. No deployment has been
verified beyond the local sandbox preview.
