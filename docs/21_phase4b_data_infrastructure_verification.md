# Phase 4B increment 3 — data infrastructure and verification

**Incomplete.** This is a conservative partial increment, not dependable
verified multi-asset acquisition, Phase 4B completion, or Phase 5. Baseline
audit: `20_phase4b_data_infrastructure_audit.md`. Code-under-test commit:
`5ccd7af68e3832fdcd40300524c1c87031c6ba48`. Documentation is committed
subsequently; obtain its commit using `git log -1 -- docs/21_phase4b_data_infrastructure_verification.md`.

## Provider capability matrix

The matrix is about existing adapter interfaces and explicit archive mappings,
not successful provider access, validated listings, coverage, licensing or
availability. Rates, restrictions and terms must be independently checked
with each provider before use. Current health cannot be inferred from the most
recent local attempt; the dashboard labels it UNKNOWN.

| Source | Existing instrument/asset mapping | Frequency / auth / archive path | Material limitations |
|---|---|---|---|
| Binance public | BTCUSDT.SPOT, ETHUSDT.SPOT; crypto spot | Hourly latest window and explicit hourly range backfill; public endpoint, no key; operator scheduled | Source/pair identity, historical range, region access, data rights and current limits unverified. No perps. CLI waits >=1s between pages; HTTP 429/5xx retries use a limited wait budget. |
| Kraken public | BTCUSDT.SPOT, ETHUSDT.SPOT; crypto spot | Hourly bounded latest window, no key | No full history backfill; distinct venue and source; mappings, terms and current limits unverified. |
| Stooq | EURUSD, GBPUSD, USDJPY, SPY, AAPL, MSFT, AGG; FX/equities/ETF | Existing date-only daily adapter, public; **not archive integrated** | Date is not a verified UTC session close or publication time; mapping, adjusted prices and access/limits are unverified. AGG is an ETF, not a bond. |
| Cboe delayed | Existing option-chain interface | No key in adapter; **not archive integrated** | Unofficial interface; underlying and contract details, history and delay not validated. |
| FRED | UST10Y.YIELD macro series mapping | API key needed; series-dependent; **not archive integrated** | Yield is not bond OHLCV; release/revision/availability times and licensing need validation. No key was supplied. |
| EDGAR | Company facts, not market bars | No key in adapter; identifying user agent; **not archive integrated** | Filing data only; no OHLCV or reliable market-data coverage claim. |
| None integrated | SPX500 index, ES/GC/SI/CL/NG/ZC futures/commodities, BTC perpetual, TLT, other contracts | No supported archive acquisition mapping | No contract-month, exchange-session/calendar, venue, roll, tick, multiplier or publication-time verification. No substitution with proxies. |

`provider_capabilities.py` exposes supported mapped instruments, classes,
coverage, resolutions, scheduling, auth, rate-limit caveats and restrictions.
`/api/data/archive-status` shows this inventory, last local attempt and last
recorded success where available, without implying current connectivity or
source authentication. It lists unsupported archive instruments, recent
backfill jobs (50 max), conflicts, file size (DB and WAL), datasets, age,
classification and estimated internal gaps. Gap scans cover at most the first
10,000 bars per group and explicitly mark truncation; missing endpoints,
closures, halts, and provider outage vs calendar cannot be inferred. Dataset
listing is limited to 200 groups. Worker liveness remains UNKNOWN. Current
API and dashboard are not production-grade monitoring.

## Implemented acquisition and archive changes

`python3 -m nexus_ai.backfill --db /private/history.db --instrument
BTCUSDT.SPOT --start 2025-01-01T00:00:00+00:00 --end
2025-01-03T00:00:00+00:00` requests [start,end) already-closed UTC hourly bars
from the explicit Binance spot kline endpoint. Dates are examples, not evidence
of available coverage; access, rate limits and terms must first be checked.
Pages contain at most 1,000 hours; the CLI defaults to 500 and sleeps at least
one second between successful pages. The existing HTTP transport retries
429/5xx with controlled bounded backoff/Retry-After handling; it does not
retry connection errors within a page. The CLI exits nonzero on failure;
rerun the same command after a suitable operator-controlled delay to resume.
No automatic supervisor or persistent rate-limit budget exists. Existing
latest-window acquisition separately polls on a configurable interval and
performs source failover; failover does not merge venues and has no synthetic
fallback. The older application research engine has separately labelled
synthetic replay/fallback; it is not this acquisition path or verified data.

A deterministic durable job stores start, end, next timestamp and failure
state. Each accepted page must exactly cover its requested hourly grid with
valid UTC open/close times, closed OHLCV, instrument and source; a gap, bad
record, conflict or short response fails the page rather than skipping it.
Within one SQLite transaction, the original bytes, SHA-256, request parameters,
request/receipt local times, observation-ID links, bars and cursor are saved.
A rejected response is retained without links when it was received and within
the size limit. The response size check happens after the transport reads it;
HTTP status, headers, TLS certificate evidence and complete failed-network
response metadata are not stored. No secret-bearing provider URLs are accepted
by this path. Records are classified `HISTORICAL` (unverified), never
verified-real. The result of an injected mock is likewise not external evidence.

SQLite append-only guards and hashes are local consistency aids, not independent
attestation against a database owner; local receipt time is not an authenticated
publication or event time. Old rows and receipts from other workers do not gain
raw provider evidence retroactively. Zero volume is accepted by the archive but
blocks the existing archive prediction cycle and resolver; no inferred halt or
calendar event is asserted. Archive prediction eligibility also requires fresh,
continuous, point-in-time, matching-source/classification observations and
blocks conflicts and unsupported calendars. It never labels forecasts as verified
real-data forecasts; legacy forecasts remain outside primary archive scores.

`python3 scripts/verify_archive.py /private/history.db` opens the DB read-only,
runs SQLite integrity check and checks each backfill receipt's body hash,
accepted raw OHLCV/IDs and links against persisted rows. It does not verify
source authenticity, original TLS, completeness, entitlements, or tamper-proof
chain of custody. `HistoryStore.backup` uses SQLite online backup and integrity
check; restore/receipt consistency was exercised locally with mock data. It can
overwrite a destination; use a new protected path. Off-host encryption,
retention policies, monitored backups, real disaster recovery and paper-account
restoration remain unimplemented. Raw response bodies are retained indefinitely
by the application: establish provider rights, disk controls and a legally
appropriate retention policy before deployment.

## Validation preparation

`validation_splits.walk_forward_plan` constructs chronological fold plans from
caller-declared feature and label-end times, with pre-test embargo and purging
of overlapping training labels. It requires nonempty train/test sets and
ordered non-overlapping windows. It does **not** train models, verify timing,
establish disjoint discovery and final holdout datasets, persist independent
signed evaluation records, or prove statistical independence. Existing
`stat_validation.py` has CSCV/PBO discovery diagnostics, DSR approximation,
bootstrap intervals and Holm/BH correction with documented assumptions; none
prove profitability. Adequate sample size, trial accounting, selection bias and
independent held-out walk-forward evaluation remain to be established. Model
promotion and rollback remain disabled.

## Actual external connectivity and archive evidence

On 2026-12-05 in this restricted sandbox, direct requests to Binance public
time, Kraken public time, Stooq EURUSD daily and Cboe SPY delayed chain each
failed with `URLError` caused by `SSLZeroReturnError`, errno 6, `TLS/SSL
connection has been closed (EOF)`; no HTTP response was received. Outbound
policy allows only selected development hosts, not these market providers.
This is evidence of failed access here, **not proof of provider outage**.
Binance two-hour backfill reported FAILED/URLError; the existing BTCUSDT
worker attempted Binance and Kraken and reported FAILED/DataSourceError for
both. Stooq and Cboe adapter calls failed with DataSourceError. FRED was not
attempted without credentials. No suitable external hosted environment was
provided; no successful real observations, assets, historical coverage,
provider uptime or predictive performance can be claimed.

The local throwaway failed-attempt database contained zero bars. The read-only
archive verifier returned `integrity_check: ["ok"]`, zero receipts, zero
links and no errors; this is an **empty consistency check**, not a real-data
restore or connectivity verification. Mocked tests separately verify raw
receipt hashes and five linked restored bars; those fixtures are not genuine
market observations. The temporary database is not a deployable dataset.

## Tests, safety and blockers

* `python3 -m unittest discover -s tests`: **171 passed** on the code commit;
  inherited unclosed HTTP socket ResourceWarnings remain. Eight new mocked
  backfill tests cover paging, duplicates, gaps, failures/recovery, rejected
  conflicts, restart/interruption rollback, receipt linkage, backup/restore,
  tamper detection, eligibility and subsequent archive outcome resolution.
  Two synthetic split-planning tests cover purge, embargo and invalid windows.
* `python3 -m compileall -q nexus_ai scripts tests` and `git diff --check`:
  passed. There is no configured separate Python lint/type/build system or Node
  manifest in this stdlib Python repository; npm commands were not applicable
  and were not rerun in this increment.
* Local HTTP `/api/health` returned 200, paper_only true, live_available false;
  live authorise and order returned 403; local registry promotion is false.
  No external broker operation was attempted.
* Security: GETs remain unauthenticated, POST token optional, permissive CORS,
  no TLS or trusted authorization boundary. Status reports can be expensive on
  large archives even with scan limits. Do not expose publicly. Multi-process
  same-job cursor advancement is compare-and-set protected, but no durable
  distributed lease or coordinated provider-wide rate budget is implemented.
* Remaining blockers include permitted hosted real-provider access and independent
  response/receipt verification; genuine multi-asset adapters and exchange
  calendars; exact venue/contract specs, publication-time semantics and
  corporate actions; reliable full backfill, incremental orchestration, retries
  across restarts and supervision; provider identity, licensing and raw-response
  policy; safe backups and recovery; independent evaluation records and OOS;
  security hardening; legacy prediction integration and the other Phase 4B
  requirements in `17` and `19`. Phase 4B stays open; no Phase 5 work.
