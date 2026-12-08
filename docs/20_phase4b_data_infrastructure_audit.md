# Phase 4B increment 3 — baseline audit

2026-12-05, branch `arena/74bfeb06-dy-trades`, baseline
`9d9e5ca849e054aebf1d2bf66dbb35894344bb1e`, clean. Read Phase 4B docs
15–19 and inspected adapters, instrument master, acquisition, archive,
prediction ledger, status, backup and statistical diagnostics.

* Binance and Kraken map BTC/ETH USDT spot and acquire bounded latest hourly
  windows; no range backfill, durable job or raw-response receipt. Kraken's
  source is distinct from Binance; switching venues is not a continuous series.
* Stooq maps a few FX/equity/ETF symbols to daily rows but daily date-only UTC
  parsing does not establish exchange close/session or publication time. It is
  not integrated with the archive worker. Cboe options and FRED/EDGAR series
  are separate interfaces, not generic OHLCV. Futures expiries and approximate
  sessions in the instrument master cannot authenticate a contract or calendar.
  Do not infer futures, bonds or indices from proxies.
* `HistoryStore` provides immutable normalised OHLCV, source-separated keys,
  receipt cutoff, duplicate rejection, conflict detection, online backup and
  internal-gap counts. It does not preserve raw provider responses, verified
  venue/contract specifications, full calendar completeness or host identity.
* The archive-first prediction path already rejects gaps, stale data, conflict,
  zero-volume and unsupported calendars; historical source labels are explicitly
  unverified. Legacy forecasts and performance remain separate. Promotion and
  live execution remain disabled. No genuine provider success has been verified.
* Retry and scheduling exist for bounded latest windows with process supervision
  and wider backfill absent. API GET is unauthenticated, POST token optional,
  CORS permissive, no TLS. Do not publicly expose it. Provider terms and limits
  need current independent validation from a permitted host.

Plan: add a narrowly scoped Binance spot range backfill with persistent resumable
jobs, raw response receipts linked transactionally to archived observation IDs,
strict closed-hour/gap validation, no synthetic fallback, status and integrity
reporting, and tests for interruptions/failure/restart. Add a conservative
multi-asset capability matrix distinguishing adapters from archive readiness.
Preserve other feeds and prediction records; do not guess dates, calendars,
venue/contract equivalence, historical rates or data entitlements. Actual
provider hosts are not permitted sandbox egress; attempt explicitly and report
failure, never treat mock transport as evidence. Broader multi-asset normalisation,
verification and hosted operations remain incomplete.
