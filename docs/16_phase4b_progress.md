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
