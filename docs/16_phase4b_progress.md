# Phase 4B progress and verification

**Incomplete; no external connection, predictive skill or production deployment
has been demonstrated.** Phase 4B audit/plan: `15_phase4b_audit_plan.md`.

## Increment 1: persistent historical bar foundation

`nexus_ai.history_store.HistoryStore` provides a separate on-disk SQLite
archive of closed OHLCV bars. Immutable stream keys include instrument, source,
interval and UTC open time. SHA-256 observation identifiers include source,
classification and content. Duplicate records are idempotent, conflicting
revisions reject the entire transaction without overwriting the original, and
unclosed/invalid bars fail closed. Checkpoints are the newest recorded bar,
not assertions of contiguous history. Point-in-time queries filter both receipt
time and bar closure. Coverage reports internal gaps as calendar-unknown. SQLite
online backup plus integrity check was verified by opening the snapshot.

Receipts supplied by the caller must be trustworthy; normal production callers
should omit `received_at` and use the default local clock. The archive records
normalised bars, not raw vendor responses. Source identifiers and hashes are
not cryptographic proof of origin. No provider connection or data licence is
implied. The archive is not yet connected to the prediction resolver or the
existing application dashboard/ledger. Calendar-aware missing intervals,
provider revisions, corporate actions, and independent outcome ingestion
remain incomplete. This foundation adds no dependency.

**Verification:** 8 new archive tests and all existing tests, 117 total,
passed on Python 3.11. They cover persistence/reopen, duplicate idempotence,
conflicts, timestamps, incomplete bars, OHLCV and provenance, point-in-time
reads, gap reporting, persistent failure records and snapshot/restore. These
are synthetic/local tests, not provider connectivity. Existing server tests
continue to emit `ResourceWarning` for unclosed sockets.

## Increment 2: explicit acquisition worker

`python3 -m nexus_ai.acquisition --db /private/path/history.db --provider
binance --provider kraken --instrument BTCUSDT.SPOT --once` performs one
attempt, tries the next provider on failure, persists failure/accepted-batch
records, removes forming bars and returns nonzero if all sources fail. Omit
`--once` for a separate polling process; minimum period is 60 seconds, with
SIGTERM/SIGINT shutdown. `--provider` and `--instrument` can be repeated; only
BTCUSDT/ETHUSDT spot and hourly bars are supported. Each cycle retries all
configured sources, so a recovered source is automatically retried. The
existing archive deduplicates on process restart. No synthetic fallback is used.
Failures store exception class only, to avoid accidentally logging credentials.

The provider adapters return bounded latest windows; this is **not** a full
historical backfill, exchange calendar, persistent scheduler, or completeness
proof. Durable checkpoints do not drive pagination. An external supervisor
must restart the process; no operational deployment or sustained uptime test
has been conducted. Data provenance still requires validating provider symbol,
licence, endpoint semantics and timestamps in a suitable hosted environment.

Verification: 6 new mock-provider tests cover failure/failover, recovery,
reopen, forming/future bars, source mismatches, empty responses and stop/poll
controls; full regression **123 passed**. An actual sandbox one-shot run on
BTCUSDT tried BINANCE_PUBLIC and KRAKEN_PUBLIC: both failed with
`DataSourceError`, recorded two FAILED attempts, and exited 1. This is evidence
of failure from this host, not an exchange outage or a successful connection.

## Increment 3: archive-linked prediction ledger (isolated foundation)

`nexus_ai.accountability.PredictionLedger` stores a separate immutable forecast
record with explicit observation IDs, entry close, source/classification,
forecast time, evidence and contradictions. Each referenced observation must
already have been received and its bar must have closed by the forecast time.
Market-labelled forecasts cannot cite synthetic evidence. A resolution is a
separate write-once record, referencing same-source hourly outcome bar IDs
received after the forecast, with full sequential coverage. Bars opening before
the forecast cannot be used; if the forecast is made after the next bar opens,
the first full later bar is used. Outcomes compare the final close to the
recorded entry close, not a real-time execution price. This convention must be
predeclared when evaluating forecasts. Missing data, holidays, halts, flat
outcomes and unexpired horizons stay unresolved; no calendar inference.

**Not yet integrated with legacy application prediction generation, the HTTP
resolver, dashboard, or model promotion.** The new ledger currently accepts
caller-supplied times and IDs and trusts the local archive; it does not prove
independent acquisition, authenticated forecast time, provider authenticity,
OOS separation, or model independence. Never use it to claim verified real
prediction performance until those boundaries are secured and a hosted run is
independently checked. Legacy `Store.resolve_prediction` and the legacy engine
resolver remain separate and must not be mistaken for this new ledger. Sample
results in tests are labelled SYNTHETIC_REPLAY, not market skill.

Verification: 7 synthetic tests cover missing bars, incomplete horizons,
point-in-time information, delayed forecast alignment, persisted outcomes,
repeat-resolution idempotency and observation IDs. Full suite **130 passed**.

## Increment 4: consistent ledger backup

`scripts/backup.py` now uses SQLite's online backup API rather than copying a
potentially active database file; integrity is checked, and JSON export is read
from the snapshot. Snapshot directory names include microseconds and are not
silently reused. One local test verifies committed WAL data survives backup and
restore. Full regression **131 passed**. This is not an encrypted off-host
backup, does not schedule backups, and cannot restore paper accounts which are
still in process memory; production recovery remains incomplete.

## Increment 5: accounting corrections

Review identified three legacy defects: futures margin was deducted from cash
but omitted from marked equity; metal/energy/agriculture `.FUT` instruments
were treated as spot; and reversing a position retained the old cost basis.
These are corrected for the existing simplified initial-margin model. Reversal,
long/short futures, commodity futures and spot cost-basis invariants have local
unit tests. Zero, nonfinite or sub-lot assumed participation no longer produces
an invented fill. This is still not exchange-grade settlement: variation margin,
contract-specific units, perps and option exercise need independent review.
Existing simulated account histories based on the old accounting should not be
used as validated performance without recomputation.

The backtest had also multiplied already-notional P&L by contract multipliers
for non-`FUTURES` asset classes, inflating commodity/option P&L. That error is
corrected; prior affected backtest results are invalid and should be recomputed.
The report now explicitly states that fold metadata is **not** fold OOS
performance. Six new accounting tests and full regression **137 passed**.

## Increment 6: statistical diagnostic primitives

`stat_validation.py` implements CSCV/PBO on aligned net-of-cost return arrays,
an approximate per-period deflated Sharpe probability with externally supplied
effective-trial dispersion, a seeded circular block-bootstrap mean interval,
and Holm and Benjamini–Hochberg p-value adjustments. Inputs and assumptions
are explicit, degenerate data are rejected, and CSCV records all partitions.
**CSCV is a discovery-set overfitting diagnostic, not an independent OOS or
chronological deployment test.** DSR assumes IID returns and an honest trial
count/dispersion; bootstrap requires approximate stationarity and a defensible
block length; BH has dependence assumptions. Multiple-testing inputs must be
valid p-values for a predeclared family. These functions are not integrated
with the strategy lab, durable experiment registry or promotion system, and do
not certify statistical significance or skill.

Five reproducible synthetic tests exercise partitions, ranking, invalid input,
deflation sensitivity, seeded intervals and known correction examples. Full
regression **142 passed**. No market performance result was produced.

## Increment 7: dashboard archive visibility

`GET /api/data/archive-status` and a dashboard panel read the optional
`NEXUS_HISTORY_DB` file read-only. They expose archive classification,
observation counts/date ranges, recent attempt outcomes and separate archived
prediction/resolution counts. Missing configuration/file does not create a
store; unreadable databases return a truthful status. Worker liveness is
always UNKNOWN: an old attempt is not proof of a running service or provider
connection. Ranges are not a guarantee of continuous data.

Two tests, including an actual local HTTP request with a synthetic archived
bar, passed; full regression **144 passed**. An independent local server check
returned archive `NOT_CONFIGURED`, live availability false, promotion false,
and HTTP 403 on live authorise/order. Existing API authentication, CORS and
TLS deficiencies remain: **do not expose this server to the public Internet**.
No production dashboard or external access was verified.

## Increment 8: promotion boundary hardening

The audit found that a standalone `ModelRegistry()` could still use the old
count-only promotion path even though the application registry disabled it.
Registry promotion and rollback now remain disabled regardless of constructor
argument or public property assignment until independent governance exists.
The old implementation is retained but unreachable under the Phase-4 lock.
This protects ordinary API use, not against a process owner directly modifying
Python internals; independent operator permissions, append-only governance,
demotion, review and persistent evidence are still required. The seeded
incumbent alias is still a legacy unvalidated demonstration, not a promotion.
The prior registry test was updated to test the stronger required lock;
33 Phase-1 tests and the full suite **144 passed**.

## Increment 9: archive mutation guards

SQLite triggers reject UPDATE/DELETE of archived bars, acquisition attempts,
archive-linked forecasts and resolutions; recursive triggers are enabled on
`HistoryStore` connections so SQLite REPLACE cannot silently remove a prior
bar through that connection. Checkpoints remain mutable operational state.
Two negative tests cover attempted mutations and the full suite **146 passed**.
These are application/database safeguards, **not tamper-proof security**: a
user with database-file or schema privileges can bypass/drop triggers or open
another connection with different settings. Independent access controls and
externally verifiable audit storage remain necessary.

## Increment 10: archive-first research lifecycle (partial)

Code commit `50bed4dceafc4424951d9fdc4cf2b14a59f29948` adds archive
research-cycle resolution, conflict and correction history, source-separated
reports, bounded worker scans and dashboard/API controls. The full regression
at that commit passed 161 tests; external connectivity, complete integration
of legacy forecasts and independent validation remain unverified. Details,
methodology and exact limitations are in `19_prediction_integration_status.md`.
Phase 4B remains incomplete; live execution and promotion remain disabled.

## Increment 11: partial data infrastructure and verification

Code commit `5ccd7af68e3832fdcd40300524c1c87031c6ba48` adds a resumable
Binance spot range-backfill path, transactional raw-response receipts,
conservative capability/status reporting and chronological split planning.
The full Python suite passed 171 tests; actual market-provider attempts failed
from this restricted sandbox and no real observations were acquired. See
`20_phase4b_data_infrastructure_audit.md` and
`21_phase4b_data_infrastructure_verification.md` for scope and blockers.
Multi-asset acquisition and Phase 4B remain incomplete.

## Increment 12: restricted staging profile (partial)

Code commit `8ebe6cad5b41185ddab74cba99c7fc48b64b8500` adds an opt-in
loopback staging profile with role-separated token files and request checks,
no-overwrite private snapshots, bounded HTTPS metadata, and raw-linked Kraken
capture. Full Python regression passed 184 tests. Actual Binance and Kraken
requests failed in the restricted sandbox; no genuine observations were
acquired. A hosted environment, independent authentication, market-data
verification and production security remain unverified. See audit `22` and
verification/deployment procedure `23`. Phase 4B remains incomplete.
