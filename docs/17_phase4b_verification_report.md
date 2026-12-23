# DY-TRADES Phase 4B — verification and remaining completion work

Date: 2026-12-05. **Phase 4B is incomplete. Phase 5 has not begun.** This report
summarises verified local work; it is not a claim of successful production
operation, market-data entitlement, accuracy or investment performance.
Baseline audit and plan: `15_phase4b_audit_plan.md`; increment-by-increment
implementation and assumptions: `16_phase4b_progress.md`. The earlier
Phase 4 report is `13_phase4_status_architecture.md` and deployment review is
`14_phase4_deployment.md`.

## Requirement-by-requirement status

| Requirement | Evidence / actual status |
|---|---|
| Real provider connections | **Not met.** In the sandbox, one-shot BTCUSDT collection tried Binance and Kraken and recorded FAILED/DataSourceError for each; exit code 1. External exchange access is blocked from this environment. Tests with injected providers are not connectivity evidence. No suitable externally connected host or provider credentials were supplied. |
| Provider breadth and licensing | **Not met.** Existing code includes Binance/Kraken spot, small Stooq mapping and individual Cboe/FRED/EDGAR clients. The new worker covers only BTCUSDT/ETHUSDT spot, hourly. FX, perps, ETFs, futures, commodities, options, bonds and macro still require suitable permissioned operational acquisition, exact symbol mapping and provider rights verification. |
| Persistent historical acquisition | **Partially met.** Separate SQLite archive stores source/classification/receipt and immutable-content IDs for validated closed bars; repeated worker attempts, failover and reopen/dedup tests work locally. No pagination/backfill, full coverage, calendar-aware gaps, process supervisor, hosted sustained uptime or verified real dataset yet. Worker needs a configured file path and external service manager. |
| Dataset inventory | **No verified external datasets.** The preview has no configured archive; status is NOT_CONFIGURED. Coverage endpoint reports only an optionally configured archive; synthetic fixtures in tests are not real-market inventory. |
| Prediction accountability | **Partially met, not operational end-to-end.** Separate archive-linked ledger records forecast information IDs and resolves only from subsequently received contiguous same-source closed bars. Synthetic tests verify fail-closed behaviour and restart. It is not wired to legacy candidate generation, the HTTP resolver, or scheduled acquisition; no authenticated independent forecast/outcome boundary, calendar, halt or expiry support. No independently evaluated market forecasts or market accuracy claims. Legacy regenerated replay outcome metrics were invalidated in Phase 4. |
| Strategy statistics | **Partially met.** CSCV/PBO diagnostic, deflated Sharpe approximation, seeded circular block bootstrap and Holm/BH corrections have reproducible synthetic tests. CSCV is a discovery diagnostic, not independent chronological OOS. Trial dependence, IID, stationarity and multiple-testing assumptions matter; no real-data validation or significance claim. Actual rolling OOS training/evaluation, leakage enforcement across datasets, durable experiment integration, slippage/liquidity and parameter robustness remain. |
| Model governance | **Not met.** Promotion and rollback are locked even for standalone registry construction; app status confirms promotion false. Registration and existing seed alias are in-memory; seed is unvalidated. Independent permissions, immutable evaluation/audit workflow, human-controlled approval, controlled rollback, degradation and demotion remain unimplemented. |
| Portfolio and paper execution | **Partially met.** Corrected notional P&L, futures margin/equity, commodity futures and reversal basis; zero/sub-lot volume cannot create a fill. Deterministic accounting tests pass. Perp/option and actual exchange settlement, independently audited margin/funding/expiry, durable account recovery and observation-linked fill assumptions are not complete. Prior affected simulations should be recomputed. |
| Background restart and backup | **Partially met.** Archive/checkpoints/attempts survive reopen; mocked-provider tests show next-cycle recovery; online SQLite snapshots and WAL restore were tested locally. A worker is available as a separate process but there is no verified supervisor, kill/reboot test, off-host encrypted backup or complete recovery of in-memory paper accounts. |
| Security / deployment | **Not met.** Existing API has unauthenticated GET routes, optional POST token, permissive CORS and no built-in TLS. Do not expose publicly; use a private authenticated network only while hardening. Deployment options were reviewed but no Linux/Windows VPS, cloud or managed database was provisioned or verified. Separate scheduler/supervisor, encryption, access control, monitoring and restoration must be designed and tested before operational use. |
| Dashboard | **Partial.** New read-only archive status and dataset classifications, prediction counts and recent attempt outcomes. Worker liveness is UNKNOWN; timestamps do not establish availability or continuous coverage. Full monitoring, independent validation reporting and secure authentication remain. |
| Paper-only | **Locally verified.** `/api/health` reported paper_only true/live_available false; `/api/live/authorise` and `/api/live/order` returned HTTP 403. NO_TRADE remains valid. MT4/MT5 were not expanded. |

## Reproducible verification

* `python3 -m unittest discover -s tests`: **146 passed**, Python 3.11;
  existing server tests emitted `ResourceWarning` for unclosed sockets.
* Tests include negative timestamps, incomplete and future bars, invalid OHLCV,
  source mismatch, duplicate/conflicting observations, data availability,
  failure and failover, restart/reopen, archive mutation guards, backup of WAL,
  synthetic archived outcome resolution, PBO/DSR sensitivity, corrections,
  paper-accounting identities, permission locks and local dashboard API.
* A current local server returned HTTP 200 on `/`, `/api/health`,
  `/api/data/archive-status`, and `/api/models/performance`; archive was
  `NOT_CONFIGURED`, worker liveness `UNKNOWN`, and promotion false. The live
  order and authorisation endpoints both returned 403. These are local service
  checks, **not** successful external provider connections.
* Source identifiers, caller-provided receipt clocks and SHA-256 hashes do not
  themselves prove vendor origin or protect against a database owner. Database
  triggers are not an independently controlled security boundary. Provider
  evidence and permissions must be verified separately.

## Hosting and next Phase 4B steps

Free software options include a local Linux/Windows computer running Python,
SQLite and a scheduler, subject to machine uptime and provider licensing;
limited/free cloud tiers vary. Paid options include a Linux VPS, Windows VPS
or cloud VM plus persistent storage and optionally managed database, backup
and monitoring. Costs depend on region, usage and vendor terms and have not
been verified. The iPhone dashboard is a client, never the research worker.
See `14_phase4_deployment.md` for trade-offs and security caveats.

Before declaring Phase 4B complete, obtain a suitable permissioned external
host and independently verify provider responses and licensing; implement
missing multi-asset feeds and backfill; connect immutable forecasts and a
scheduled outcome resolver to actual acquisition; establish separate held-out
evaluation; independently audit full accounting and fill provenance; implement
secure durable model governance and recovery; harden, deploy and monitor the
API and worker; run restart, security and real-data acceptance tests. Do not
start Phase 5 until the user-specified Phase 4B completion criteria are met.

## Subsequent partial increment

For the archive-first research lifecycle, code commit
`50bed4dceafc4424951d9fdc4cf2b14a59f29948` and its 161-test verification,
see `19_prediction_integration_status.md`. This advances the narrowly supported
BTC/ETH archive workflow but does not establish external provider connectivity,
continuous acquisition, independent OOS evaluation or complete Phase 4B
acceptance; the above blockers remain. Legacy prediction issuance is still a
separate workflow. No verified market performance is claimed.

## Increment 3 data infrastructure verification

Code commit `5ccd7af68e3832fdcd40300524c1c87031c6ba48` passed 171 Python
tests, but actual provider requests failed during TLS setup in this restricted
sandbox. No real data or provider availability was verified. The capability
matrix, test evidence and remaining blockers are in
`21_phase4b_data_infrastructure_verification.md`; Phase 4B is still incomplete.

## Increment 4 staging and connectivity

For code commit `8ebe6cad5b41185ddab74cba99c7fc48b64b8500`, local
regression passed 184 tests; actual Binance and Kraken requests failed during
TLS setup and no real observations were acquired. Staging is loopback-only,
not independently deployed or production-ready. Full security findings,
provider evidence, deployment and recovery procedure are in
`23_phase4b_staging_verification.md`. Phase 4B remains incomplete.
