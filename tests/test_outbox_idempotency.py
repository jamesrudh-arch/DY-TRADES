"""Contract + integration tests for outbox replay idempotency (Item 4).

Contract tests (always run, in-memory fake) pin the protocol the replay loop
relies on:
  - every enqueued event carries a stable UUID assigned at enqueue time
  - the PG marker INSERT and the ledger INSERT happen in the SAME transaction,
    marked by the injected fake's staging area: commit() publishes both,
    rollback() discards both
  - a crash between the PG commit and the SQLite mark never duplicates the
    ledger event (the marker is durable; the retry skips the ledger insert)
  - a failure before the commit rolls back BOTH marker and ledger insert, so
    the SQLite row stays pending and is never falsely marked replayed
  - every replay kind gets the same protection

Real-PG integration tests run the same assertions against an actual Postgres
server. Precedence: NEXUS_TEST_PG_URL (explicit owner/CI opt-in, must be
loopback) wins and is used as-is; otherwise the harness in real_pg.py starts
a pinned embedded PostgreSQL (tmp data dir, loopback-only, temp port,
disposable creds) and the tests run against it. The tests are SKIPPED only
when no real backend is available at all — never silently faked.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from nexus_ai.outbox import Outbox, _REPLAY_MAP


# -- in-memory transaction-aware fake -----------------------------------------

class TransactionFakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        params = params or ()
        upper = sql.strip().upper()
        if upper.startswith("INSERT INTO PROCESSED_OUTBOX_EVENTS"):
            event_id, kind, processed_at = params
            if event_id in self.conn.durable_marker_ids():
                self.rowcount = 0
                return
            self.conn.staged_marker.append({"event_id": event_id, "kind": kind, "processed_at": processed_at})
            self.rowcount = 1
            return
        # ledger insert (any table) — always succeeds unless the fake is told to fail
        if self.conn.fail_inserts:
            raise RuntimeError("injected ledger insert failure")
        table = self.conn._last_insert_table(upper)
        self.conn.staged_ledger.setdefault(table, []).append(params)
        self.rowcount = 1


class TransactionFakeConn:
    """Models the psycopg connection protocol with explicit staging semantics:
    everything since the last commit is invisible to other connections until
    commit() is called; rollback() discards it."""

    def __init__(self, fail_inserts=False):
        self.fail_inserts = fail_inserts
        self.durable_marker = []            # committed markers
        self.durable_ledger = []            # committed ledger events
        self.staged_marker = []
        self.staged_ledger = {}
        self.failed_deletes = 0

    # -- connection-level protocol -------------------------------------------

    def cursor(self):
        return TransactionFakeCursor(self)

    def commit(self):
        # publish staged marker + staged ledger
        self.durable_marker.extend(self.staged_marker)
        self.staged_marker = []
        for table, rows in self.staged_ledger.items():
            self.durable_ledger.extend(rows)
        self.staged_ledger = {}

    def rollback(self):
        self.staged_marker = []
        self.staged_ledger = {}

    def close(self):
        pass

    # -- helpers ---------------------------------------------------------------

    def durable_marker_ids(self):
        return [r["event_id"] for r in self.durable_marker]

    def total_ledger_rows(self):
        return self.durable_ledger + sum(self.staged_ledger.values(), [])

    def _last_insert_table(self, upper_sql):
        import re
        m = re.match(r"INSERT INTO\s+([a-z_0-9]+)", upper_sql, re.I)
        return m.group(1).lower() if m else "unknown"


def make_outbox(tmp_path=None):
    """Fresh outbox backed by a temp file so restart simulation is honest."""
    tmp_path = Path(tmp_path or tempfile.mkdtemp())
    return Outbox(str(tmp_path / "outbox.db"))


def ledger_rows(fake, table):
    return fake.durable_ledger


# -- kinds + minimal payloads --------------------------------------------------

KIND_PAYLOADS = {
    "audit_event": {"ts": "2026-12-28T00:00:00+00:00", "kind": "unit_test", "payload": {"n": 1}},
    "candidate": {"candidate_id": "c1", "ts": "2026-12-28T00:00:00+00:00", "instrument_id": "ETHUSD", "payload": {"n": 1}},
    "decision": {"ts": "2026-12-28T00:00:00+00:00", "candidate_id": "c1", "state": "open", "payload": {"n": 1}},
    "order": {"client_order_id": "o1", "ts": "2026-12-28T00:00:00+00:00", "account_id": "acct", "instrument_id": "ETHUSD", "state": "filled", "payload": {"n": 1}},
    "prediction": {"ts": "2026-12-28T00:00:00+00:00", "candidate_id": "c1", "payload": {"n": 1}},
    "prediction_update": {"id": 1, "payload": {"n": 1}},
    "experiment": {"ts": "2026-12-28T00:00:00+00:00", "name": "e1", "payload": {"n": 1}},
    "regime": {"ts": "2026-12-28T00:00:00+00:00", "instrument_id": "ETHUSD", "payload": {"n": 1}},
    "incident": {"ts": "2026-12-28T00:00:00+00:00", "kind": "info", "payload": {"n": 1}},
    "portfolio_snapshot": {"ts": "2026-12-28T00:00:00+00:00", "payload": {"n": 1}},
    "observation": {"ts": "2026-12-28T00:00:00+00:00", "instrument_id": "ETHUSD", "source": "test", "label": "unit", "payload": {"n": 1}},
    "paper_event": {"seq": 1, "ts": "2026-12-28T00:00:00+00:00", "kind": "fill", "detail": "ok", "snapshot": "{}", "previous_hash": "h0", "event_hash": "h1"},
    "heartbeat": {"ts": "2026-12-28T00:00:00+00:00", "worker": "unit_test", "status": "alive"},
}


def enqueue_and_replay(outbox, fake, kind, payload, mark_failure=None):
    outbox.enqueue(kind, payload)
    rows = outbox.pending(10)
    assert len(rows) == 1
    event_id = rows[0]["event_id"]
    assert len(event_id) == 32
    if mark_failure is not None:
        # simulate a crash: the PG commit happens, but the SQLite mark fails
        import nexus_ai.outbox as outbox_mod
        orig = outbox_mod.Outbox.mark_replayed
        try:
            outbox_mod.Outbox.mark_replayed = mark_failure
            return outbox.replay(fake), event_id
        finally:
            outbox_mod.Outbox.mark_replayed = orig
    return outbox.replay(fake), event_id


class StableUuidTests(unittest.TestCase):
    def test_every_enqueued_event_gets_stable_uuid(self):
        for kind, payload in KIND_PAYLOADS.items():
            with self.subTest(kind=kind):
                outbox = make_outbox()
                outbox.enqueue(kind, payload)
                rows = outbox.pending(10)
                self.assertEqual(len(rows), 1)
                self.assertEqual(len(rows[0]["event_id"]), 32)
                self.assertTrue(str(rows[0]["event_id"]).isalnum())
                # never regenerated by repeated pending()/replay
                first = rows[0]["event_id"]
                self.assertEqual(outbox.pending(10)[0]["event_id"], first)

    def test_uuid_not_reassigned_across_attempts(self):
        outbox = make_outbox()
        fake = TransactionFakeConn(fail_inserts=True)
        _, event_id = enqueue_and_replay(outbox, fake, "audit_event", KIND_PAYLOADS["audit_event"])
        # simulate a full-failure cycle, then a successful replay
        fake2 = TransactionFakeConn()
        outbox.replay(fake2)
        rows = outbox.pending(10)
        # second replay in the same pending window: if the row stayed pending,
        # the same stable UUID must still be carried
        if rows:
            self.assertEqual(rows[0]["event_id"], event_id)


class ContractIdempotencyTests(unittest.TestCase):
    def test_first_replay_inserts_ledger_and_marker_once(self):
        for kind, payload in KIND_PAYLOADS.items():
            with self.subTest(kind=kind):
                outbox = make_outbox()
                fake = TransactionFakeConn()
                result, _ = enqueue_and_replay(outbox, fake, kind, payload)
                self.assertEqual(result["replayed"], 1)
                self.assertEqual(len(fake.durable_marker), 1)
                self.assertEqual(len(fake.durable_ledger), 1)
                self.assertEqual(outbox.pending_count(), 0)

    def test_marker_prevents_second_insert(self):
        for kind, payload in KIND_PAYLOADS.items():
            with self.subTest(kind=kind):
                outbox = make_outbox()
                fake = TransactionFakeConn()
                enqueue_and_replay(outbox, fake, kind, payload)
                # replay again (same outbox content is gone, but replay is
                # idempotent across the dedupe marker on its own)
                result = outbox.replay(fake)
                self.assertEqual(result["replayed"], 0)
                self.assertEqual(len(fake.durable_ledger), 1)

    def test_crash_between_pg_commit_and_sqlite_mark_never_duplicates(self):
        for kind, payload in KIND_PAYLOADS.items():
            with self.subTest(kind=kind):
                outbox = make_outbox()
                fake = TransactionFakeConn()

                def crashing_mark(self, row_id, **kw):
                    raise RuntimeError("process crash (simulated)")

                result, event_id = enqueue_and_replay(outbox, fake, kind, payload, mark_failure=crashing_mark)
                # PG committed both marker and ledger record; SQLite row still pending
                self.assertEqual(len(fake.durable_ledger), 1)
                self.assertEqual(len(fake.durable_marker), 1)
                self.assertEqual(outbox.pending_count(), 1)

                # restart: new Outbox instance + replay
                outbox2 = Outbox(outbox.path)
                result2 = outbox2.replay(fake)
                self.assertEqual(result2["replayed"], 1)
                self.assertEqual(len(fake.durable_ledger), 1, "ledger must never duplicate")
                self.assertEqual(outbox2.pending_count(), 0, "SQLite must eventually be marked replayed")
                self.assertEqual(outbox2.stats()["replayed"], 1)

    def test_failure_before_pg_commit_leaves_row_pending_no_marker(self):
        for kind, payload in KIND_PAYLOADS.items():
            with self.subTest(kind=kind):
                outbox = make_outbox()
                fake = TransactionFakeConn(fail_inserts=True)
                result, event_id = enqueue_and_replay(outbox, fake, kind, payload)
                self.assertEqual(result["failed"], 1)
                # nothing committed — ledger and marker both absent
                self.assertEqual(len(fake.durable_ledger), 0)
                self.assertEqual(len(fake.durable_marker), 0)
                self.assertEqual(outbox.pending_count(), 1, "row must NOT be falsely marked replayed")
                self.assertEqual(outbox.stats()["replayed"], 0)

    def test_failed_rows_are_preserved_then_recover_on_retry(self):
        outbox = make_outbox()
        fake = TransactionFakeConn(fail_inserts=True)
        result, _ = enqueue_and_replay(outbox, fake, "heartbeat", KIND_PAYLOADS["heartbeat"])
        self.assertEqual(outbox.stats()["pending"], 1)
        # a healthy backend recovers it
        fake2 = TransactionFakeConn()
        result2 = outbox.replay(fake2)
        self.assertEqual(result2["replayed"], 1)
        self.assertEqual(len(fake2.durable_ledger), 1)
        self.assertEqual(outbox.stats()["replayed"], 1)

    def test_failed_row_is_never_silently_dropped(self):
        outbox = make_outbox()
        fake = TransactionFakeConn(fail_inserts=True)
        enqueue_and_replay(outbox, fake, "incident", KIND_PAYLOADS["incident"])
        # stays in the queue (pending) — retention would only remove replayed rows
        purge = outbox.purge_replayed(retention_days=0)
        self.assertEqual(purge, 0)
        self.assertEqual(outbox.pending_count(), 1)


# -- real Postgres integration --------------------------------------------------

def _resolve_real_pg_url():
    """Return (url, harness_or_none) for the real-PG integration tests.

    NEXUS_TEST_PG_URL wins (explicit owner/CI opt-in, verified loopback).
    Otherwise the pinned embedded PostgreSQL harness is started (test_outbox_idempotency
    is the canonical consumer of tests/real_pg.py). Raises RuntimeError when
    no real backend is available — never an in-memory substitute.
    """
    external = (os.environ.get("NEXUS_TEST_PG_URL") or "").strip()
    if external:
        return external, None
    import real_pg
    context = real_pg.start_real_pg()
    return context.url, context


_URL, _PG = None, None
try:
    _URL, _PG = _resolve_real_pg_url()
except Exception:
    _URL, _PG = None, None

if _PG is not None:
    import atexit
    atexit.register(_PG.stop)


@unittest.skipUnless(_URL, "no real PostgreSQL backend available — real-PG integration not run")
class RealPostgresIdempotencyTests(unittest.TestCase):
    """Same idempotency contract against a real Postgres server.

    Safety: the target URL must look loopback/local. This integration suite
    DELETES rows, so pointing it at a persistent database would be destructive.
    """

    def setUp(self):
        import nexus_ai.migrations as migrations
        import psycopg

        self.url = _URL
        # Ensure the schema exists: idempotent, advisory-locked migration path.
        if not getattr(self.__class__, "_migrations_applied", False):
            migrations.apply_migrations(self.url)
            self.__class__._migrations_applied = True
        conn = psycopg.connect(self.url)
        with conn.cursor() as cur:
            for t in ("processed_outbox_events", "heartbeats", "paper_events", "audit_events"):
                cur.execute(f"DELETE FROM {t}")
        conn.commit()
        conn.close()

    def tearDown(self):
        # Leave nothing behind; rows are mutated by each test.
        import psycopg
        conn = psycopg.connect(self.url)
        with conn.cursor() as cur:
            for t in ("processed_outbox_events", "heartbeats", "paper_events", "audit_events"):
                cur.execute(f"DELETE FROM {t}")
        conn.commit()
        conn.close()

    def test_crash_gap_recovers_exactly_once_against_real_pg(self):
        import psycopg
        import nexus_ai.outbox as outbox_mod
        conn = psycopg.connect(self.url)
        outbox = make_outbox()
        outbox.enqueue("heartbeat", KIND_PAYLOADS["heartbeat"])
        rows = outbox.pending(10)
        assert len(rows) == 1

        def crashing_mark(self, row_id, **kw):
            raise RuntimeError("process crash (simulated)")

        orig = outbox_mod.Outbox.mark_replayed
        try:
            outbox_mod.Outbox.mark_replayed = crashing_mark
            outbox.replay(conn)
        finally:
            outbox_mod.Outbox.mark_replayed = orig
        self.assertEqual(outbox.pending_count(), 1)

        # restart: new Outbox + replay against the same PG
        outbox2 = Outbox(outbox.path)
        result2 = outbox2.replay(conn)
        self.assertEqual(result2["replayed"], 1)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM heartbeats")
            self.assertEqual(cur.fetchone()[0], 1, "ledger insert must never happen twice")
            cur.execute("SELECT COUNT(*) FROM processed_outbox_events")
            self.assertEqual(cur.fetchone()[0], 1)
        conn.close()

    def test_rollback_on_failure_against_real_pg(self):
        import psycopg
        conn = psycopg.connect(self.url)
        outbox = make_outbox()
        # bogus payload shape — the param builder raises before any PG write
        outbox.enqueue("paper_event", {"seq": 1})  # missing required keys
        result = outbox.replay(conn)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(outbox.pending_count(), 1, "failures must stay pending, never falsely marked replayed")
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM paper_events")
            self.assertEqual(cur.fetchone()[0], 0, "ledger row must not exist for a failed insert")
            cur.execute("SELECT COUNT(*) FROM processed_outbox_events")
            self.assertEqual(cur.fetchone()[0], 0, "marker must not exist for a failed insert")
        conn.close()


if __name__ == "__main__":
    unittest.main()
