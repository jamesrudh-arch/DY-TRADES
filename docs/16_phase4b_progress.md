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
