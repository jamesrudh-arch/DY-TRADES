# Phase 4B audit and staged implementation plan

Date 2026-12-05. Baseline branch `arena/74bfeb06-dy-trades`, HEAD
`1f191c20f08020e69eaf20343d16e9b6d6a2a3fc`, clean working tree; `python3 -m
unittest discover -s tests` passes **109 tests**, with existing server-socket
ResourceWarnings. Audit completed before implementation. See Phase 4 reports
`12`–`14` for prior evidence and invalidated Phase 3 results.

## Findings against requirements

| Area | Actual baseline | Gap / risk |
|---|---|---|
| Providers | Binance and Kraken spot, Stooq historical; individual Cboe/FRED/EDGAR clients. Mocks test parsing. | No verified external connection; no hosted environment supplied; many requested asset classes lack usable independently verified feeds; failover circuit needs manual reset; quote sources can lack exchange timestamps; rights unverified. |
| Storage | SQLite ledger defaults to `:memory:`; observations hold metadata, not underlying bars. `scripts/backup.py` copies a live database file. | No persistent bar store, acquisition checkpoints, complete reproducible source data, safe online snapshot, scheduled collection or tested crash recovery. |
| Outcomes | Candidate metadata and resolver requiring same-source aligned supplied bars; HTTP resolver supplies no bars. | Original datasets are not durably bound to predictions, no independently collected outcomes, no market calendar/closure/expiry handling. Legacy store method can write arbitrary outcomes. Keep metrics/promotion conservative. |
| Lab | Purged fold index metadata and one backtest; sensitivity/cost reports. | Backtest doesn't train/evaluate within folds; no CSCV/PBO/DSR or independent split enforcement. |
| Governance | Application-created registry disables promotion; session is locked paper-only. | Registry is in memory; standalone registry can still enable weak legacy promotion. No independent validation, durable governance or controlled demotion. |
| Portfolio | Paper simulator and stress helpers; legacy accounting and order ledger. | Fills lack observation ID/complete assumptions; no durable portfolio restart, derivative accounting needs independent audit. |
| Dashboard/API | Existing UI and API; synthetic sections disclosed. | No worker status or persistent historical coverage; GET is unauthenticated, optional POST token, permissive CORS, no TLS. Not safe to expose publicly. |
| Deployment | Deployment discussion and local preview only. | No verified VPS, managed database, scheduler, monitoring, backup recovery or hosted connectivity. |

## Staged plan

Each increment: inspect, document, implement, negative tests, full regression,
actual local behavior check, report, commit. Preserve the live and promotion
locks and do not run legacy broker adapters against real accounts.

1. **Persistent acquisition foundation:** isolated SQLite bar store with UTC
   timestamps, exact source/classification, closed-bar and OHLCV validation,
   immutable records, conflict detection, deduplication, point-in-time queries,
   persistent attempts/checkpoints, safe SQLite online backup, and negative and
   reopen/restore tests. No synthetic data as real or unsupported calendars.
2. **Controlled worker:** explicit configured providers/instruments/intervals,
   repeated scheduled attempts, outage recovery, failure audit, bounded retries,
   graceful stop and restart from persistent state. Independent process, never
   dependent on mobile browser. Report coverage and missing intervals honestly.
3. **Accountability:** immutable information-set IDs and time-of-availability,
   independently acquired outcome snapshots, fail-closed resolution, explicit
   unresolved reasons and calendar/contract coverage. Preserve existing data;
   never assert skill from synthetic or unverified observations.
4. **Statistics and governance:** predeclared train/test cohorts, rolling OOS,
   CSCV/PBO, DSR, bootstrap and corrections with clearly stated assumptions,
   persistent experiment audit, controlled independent approval and degradation
   monitoring. Promotion remains disabled until requirements are independently
   met and the control plane is secured.
5. **Execution and portfolio:** observation-linked fills and assumptions,
   independent accounting and stress tests, persisted paper state and recovery.
6. **Operations and dashboard:** authentication and origin/TLS design, security
   review, worker/coverage metrics, deployment instructions and independent
   hosted connectivity/backup/restore checks. Run full verification and publish
   a completion report only if every user-specified criterion is satisfied.

## Constraints

Sandbox egress is restricted to GitHub/PyPI/npm; exchange/provider access
cannot be demonstrated here. No credentials or remote hosted environment have
been supplied. Local and mock tests are not real connectivity. No new external
libraries are required for the initial SQLite increment. Data-provider rights,
retention, symbols, data delays, and appropriate schedules require independent
verification before any hosted collection.
