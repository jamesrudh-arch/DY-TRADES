# Phase 4B increment 4 — staging audit

2026-12-05: branch `arena/74bfeb06-dy-trades`, clean baseline
`e9ece069094125f1ad306f9489624290e88613ce`; full baseline suite 171 passed.
Reviewed Phase 4B docs 15–21 and deployment doc 14, backfill/acquisition,
raw receipts, archive and verification, provider clients, API/auth, SQLite and
backup. No hosted environment or provider credentials were supplied.

* Existing Binance backfill already commits validated hourly bars, raw response,
  observation links and cursor atomically; restart, duplicate and rollback
  tests use injected fakes. It lacks recorded HTTP status, response metadata,
  secure bounded streaming and independent origin verification. Kraken's
  latest-window worker does not preserve raw responses linked to observations.
* Provider labels and injectable mocks cannot prove origin. Historical data,
  legacy predictions and synthetic fixtures must not become verified-real
  scores just because an HTTP request or local test succeeded.
* API binds 0.0.0.0, authenticates no GET and only optionally checks a POST
  token, accepts unchecked request bodies, permits wildcard CORS and lacks TLS,
  per-role permissions or durable independent audit. It cannot safely be
  exposed as a staging administration service. No unauthenticated acquisition
  HTTP endpoint is needed: acquisition should remain a supervised process.
* Current SQLite archive permits writable application-owner access, trusts
  clock and source labels; local trigger guards are not tamper-proof. Backups
  are not encrypted/off-host and archive backup can overwrite destination.
  Existing acquisition needs a supervisor; no real deployment is verified.
* Existing local dashboard status cannot infer provider availability or genuine
  observations, and lacks independent backup/restore and integrity monitoring.
  Paper/live and promotion locks must remain unchanged.

Plan: reuse backfill and ledger; add a separately selected restricted staging
profile with loopback-only binding, required distinct file-based reader and
operator credentials, narrow endpoint permissions, bounded requests, no CORS
and sanitized access audit. This is a staging component, not a substitute for
network controls, secure operator identities, TLS/VPN or external audit. Add a
bounded HTTPS backfill transport with recorded response metadata without
promoting mocked or unauthenticated data to verified-real evidence. Test
negative controls, failure/restart and local safety; attempt real provider data
from this sandbox and document exact results. Do not claim hosted deployment,
production security or successful acquisition without external evidence.
