-- migrations/003_outbox_processed.sql — durable outbox idempotency markers.
--
-- The SQLite outbox is the only runtime SQLite role: pending events live
-- there until they are replayed into Supabase Postgres. Without a durable
-- dedupe record, a crash between the Postgres commit and the SQLite mark
-- would replay the same event a second time (double ledger inserts).
--
-- This table records each event the moment the ledger write is committed,
-- in the SAME transaction as the ledger insert, keyed on the stable UUID
-- that SQLite assigns to the event at enqueue time. A replayed event that
-- is already recorded here is skipped — the ledger insert never happens twice.
--
-- Markers are KEPT (no retention purge) so the dedupe guarantee survives
-- the whole recovery/restoration window. Purely additive: no existing table,
-- ledger data or SQLite file is altered here.
--
-- Idempotent: CREATE TABLE/INDEX IF NOT EXISTS.

CREATE TABLE IF NOT EXISTS processed_outbox_events(
  event_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  processed_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS processed_outbox_events_kind ON processed_outbox_events(kind);
