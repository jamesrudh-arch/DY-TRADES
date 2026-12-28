"""Contract tests: Supabase pg mode against an in-memory contract-fake.

The live Postgres service is unreachable from this sandbox (no network); this
fake stands in at the boundary the way the migration contract tests do. It
emulates the exact SQL shapes the Store uses against the core schema — it is
NOT a pretend Postgres and does not prove the live service works.
"""
import json
import re
import unittest
from datetime import datetime, timezone

from nexus_ai.store import Store


class ContractConn:
    """In-memory fake of the psycopg connection used by Store."""

    def __init__(self):
        self.tables = {}

    # -- connection-level protocol -------------------------------------------

    def close(self): pass

    def commit(self): pass

    def rollback(self): pass

    def cursor(self):
        return ContractCursor(self)

    # -- DDL/DML emulation -----------------------------------------------------

    def _table(self, name):
        return self.tables.setdefault(name, [])

    def create_table(self, name):
        self.tables.setdefault(name, [])

    def execute_ddl(self, sql):
        m = re.match(r"^CREATE TABLE IF NOT EXISTS ([a-z_0-9]+)", sql, re.I)
        if m:
            self.create_table(m.group(1).lower())
            return 0
        # CREATE INDEX IF NOT EXISTS ... — no-op
        return 0

    def execute_select(self, sql, params):
        sql = sql.strip()
        upper = sql.upper()
        # count(*) on one table, optionally with WHERE kind = %s
        m = re.match(r"SELECT COUNT\(\*\) FROM ([a-z_0-9]+)(?:\s+WHERE\s+kind\s*=\s*%s)?", sql, re.I)
        if m:
            table = m.group(1).lower()
            rows = self.tables.get(table, [])
            if "WHERE" in upper:
                kind = params[0]
                return len([r for r in rows if r.get("kind") == kind])
            return len(rows)
        if upper.startswith("SELECT COUNT(*) FROM"):
            table = sql.split()[2].split(" ")[0].strip("()").lower()
            return len(self.tables.get(table, []))
        # migrations registry
        if upper.startswith("SELECT _MIGRATIONS"):
            return [(r["name"],) for r in self.tables.get("_migrations", [])]
        if upper.startswith("SELECT NAME FROM _MIGRATIONS"):
            return [(r["name"],) for r in self.tables.get("_migrations", [])]
        # list predictions
        if upper.startswith("SELECT ID, TS, CANDIDATE_ID, PAYLOAD FROM PREDICTIONS"):
            limit = params[0] if params else 50
            rows = self.tables.get("predictions", [])
            rows = sorted(rows, key=lambda r: r["id"], reverse=True)[:limit]
            return [(r["id"], r["ts"], r["candidate_id"], r["payload"]) for r in rows]
        # prediction lookup
        if upper.startswith("SELECT PAYLOAD FROM PREDICTIONS WHERE ID"):
            rid = params[0]
            for r in self.tables.get("predictions", []):
                if r["id"] == rid:
                    return [(r["payload"],)]
            return []
        if upper.startswith("SELECT CANDIDATE_ID FROM PREDICTIONS WHERE ID"):
            rid = params[0]
            for r in self.tables.get("predictions", []):
                if r["id"] == rid:
                    return [(r["candidate_id"],)]
            return []
        if upper.startswith("SELECT STATE, COUNT(*) FROM DECISIONS"):
            by_state = {}
            for r in self.tables.get("decisions", []):
                by_state[r["state"]] = by_state.get(r["state"], 0) + 1
            return list(by_state.items())
        if upper.startswith("SELECT (SELECT COUNT(*) FROM"):
            names = re.findall(r"SELECT COUNT\(\*\) FROM ([a-z_0-9]+)", upper)
            return [tuple(len(self.tables.get(n.lower(), [])) for n in names)]
        # orders_rows
        if upper.startswith("SELECT CLIENT_ORDER_ID, PAYLOAD FROM ORDERS"):
            rows = self.tables.get("orders", [])
            return [(r["client_order_id"], r["payload"]) for r in rows]
        # paper events
        if upper.startswith("SELECT SEQ, TS, KIND, DETAIL, SNAPSHOT, PREVIOUS_HASH, EVENT_HASH FROM PAPER_EVENTS"):
            rows = sorted(self.tables.get("paper_events", []), key=lambda r: r["seq"])
            return [(r["seq"], r["ts"], r["kind"], r["detail"], r["snapshot"], r["previous_hash"], r["event_hash"]) for r in rows]
        if upper.startswith("SELECT SEQ, EVENT_HASH FROM PAPER_EVENTS"):
            rows = self.tables.get("paper_events", [])
            rows = sorted(rows, key=lambda r: r["seq"], reverse=True)
            return [(rows[0]["seq"], rows[0]["event_hash"])] if rows else []
        # heartbeats
        if upper.startswith("SELECT TS, WORKER, STATUS FROM HEARTBEATS"):
            rows = self.tables.get("heartbeats", [])
            rows = sorted(rows, key=lambda r: r["id"], reverse=True)
            return [(rows[0]["ts"], rows[0]["worker"], rows[0]["status"])] if rows else []
        # audit kinds
        if upper.startswith("SELECT COUNT(*) FROM AUDIT_EVENTS WHERE KIND"):
            kind = params[0]
            return len([r for r in self.tables.get("audit_events", []) if r.get("kind") == kind])
        raise AssertionError(f"unsupported SELECT: {sql}")

    def execute_dml(self, sql, params):
        sql = sql.strip()
        upper = sql.upper()
        # outbox dedupe marker: ON CONFLICT (event_id) DO NOTHING
        if upper.startswith("INSERT INTO PROCESSED_OUTBOX_EVENTS"):
            event_id, kind, processed_at = params
            rows = self.tables.setdefault("processed_outbox_events", [])
            if any(r["event_id"] == event_id for r in rows):
                self._pending_rowcount = 0
                return 0
            rows.append({"event_id": event_id, "kind": kind, "processed_at": processed_at})
            return 1
        # migrations apply
        if upper.startswith("INSERT INTO _MIGRATIONS"):
            name = params[0]
            self.tables["_migrations"] = [r for r in self.tables.get("_migrations", []) if r["name"] != name]
            self.tables.get("_migrations", []).append({"name": name, "applied_at": params[1]})
            return 1
        if upper.startswith("INSERT INTO AUDIT_EVENTS"):
            ts, kind, payload = params
            self.tables.setdefault("audit_events", []).append(
                {"id": len(self.tables.get("audit_events", [])) + 1, "ts": ts, "kind": kind, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO CANDIDATES", upper)
        if m:
            cid, ts, instrument_id, payload = params
            rows = self.tables.setdefault("candidates", [])
            rows[:] = [r for r in rows if r["candidate_id"] != cid]
            rows.append({"candidate_id": cid, "ts": ts, "instrument_id": instrument_id, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO DECISIONS", upper)
        if m:
            ts, candidate_id, state, payload = params
            rows = self.tables.setdefault("decisions", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "candidate_id": candidate_id, "state": state, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO ORDERS", upper)
        if m:
            cid, ts, account_id, instrument_id, state, payload = params
            rows = self.tables.setdefault("orders", [])
            rows[:] = [r for r in rows if r["client_order_id"] != cid]
            rows.append({"client_order_id": cid, "ts": ts, "account_id": account_id,
                         "instrument_id": instrument_id, "state": state, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO PREDICTIONS", upper)
        if m:
            ts, candidate_id, payload = params
            rows = self.tables.setdefault("predictions", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "candidate_id": candidate_id, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO EXPERIMENTS", upper)
        if m:
            ts, name, payload = params
            rows = self.tables.setdefault("experiments", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "name": name, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO REGIMES", upper)
        if m:
            ts, instrument_id, payload = params
            rows = self.tables.setdefault("regimes", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "instrument_id": instrument_id, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO INCIDENTS", upper)
        if m:
            ts, kind, payload = params
            rows = self.tables.setdefault("incidents", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "kind": kind, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO PORTFOLIO_SNAPSHOTS", upper)
        if m:
            ts, payload = params
            rows = self.tables.setdefault("portfolio_snapshots", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO OBSERVATIONS", upper)
        if m:
            ts, instrument_id, source, label, payload = params
            rows = self.tables.setdefault("observations", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "instrument_id": instrument_id,
                         "source": source, "label": label, "payload": payload})
            return 1
        m = re.match(r"^INSERT INTO PAPER_EVENTS", upper)
        if m:
            seq, ts, kind, detail, snapshot, previous_hash, event_hash = params
            self.tables.setdefault("paper_events", []).append(
                {"seq": seq, "ts": ts, "kind": kind, "detail": detail, "snapshot": snapshot,
                 "previous_hash": previous_hash, "event_hash": event_hash})
            return 1
        m = re.match(r"^INSERT INTO HEARTBEATS", upper)
        if m:
            ts, worker, status = params
            rows = self.tables.setdefault("heartbeats", [])
            rows.append({"id": len(rows) + 1, "ts": ts, "worker": worker, "status": status})
            return 1
        m = re.match(r"^UPDATE PREDICTIONS SET PAYLOAD", upper)
        if m:
            payload_raw, rid = params
            for r in self.tables.get("predictions", []):
                if r["id"] == rid:
                    r["payload"] = payload_raw if isinstance(payload_raw, str) else json.dumps(payload_raw, default=str)
            return 1
        raise AssertionError(f"unsupported DML: {sql}")


class ContractCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows = []
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        params = params or ()
        upper = sql.strip().upper()
        if upper.startswith("SELECT"):
            result = self.conn.execute_select(sql, params)
            if isinstance(result, list):
                self._rows = result
            else:
                self._rows = [(result,)] if result is not None else []
            self.rowcount = len(self._rows)
            return
        if upper.startswith("CREATE TABLE"):
            self.conn.execute_ddl(sql)
            self.rowcount = 0
            return
        if upper.startswith("CREATE INDEX"):
            self.rowcount = 0
            return
        self.rowcount = self.conn.execute_dml(sql, params) or 0

    def fetchall(self):
        return self._rows


def fake_pg_factory(conn):
    def _connect(url=None):
        return conn
    return _connect


def make_store(conn=None):
    conn = conn or ContractConn()
    store = Store(":memory:", pg=fake_pg_factory(conn))
    store._last_pg_conn = conn
    return store


def store_pg_conn(store):
    return getattr(store, "_last_pg_conn", None)


class PgModeContractTests(unittest.TestCase):
    def test_migrations_apply_and_are_idempotent(self):
        from nexus_ai.migrations import apply_migrations, migrations_applied
        conn = ContractConn()
        result = apply_migrations("postgres://contract-fake", connect=fake_pg_factory(conn))
        self.assertEqual(result["applied"], ["001_core.sql", "002_sessions.sql", "003_outbox_processed.sql"])
        sql = " ".join(str(v) for v in conn.tables.keys()).upper()
        self.assertIn("PAPER_EVENTS", sql)
        result2 = apply_migrations("postgres://contract-fake", connect=fake_pg_factory(conn))
        self.assertEqual(result2["applied"], [])
        self.assertIn("001_core.sql", result2["skipped"])
        self.assertIn("002_sessions.sql", result2["skipped"])
        health = migrations_applied("postgres://contract-fake", connect=fake_pg_factory(conn))
        self.assertEqual(health["pending"], [])
        self.assertTrue(health["ok"])

    def test_writes_replay_and_read_back(self):
        store = make_store()
        store.log("cycle", {"k": "v"})
        store.save_candidate({"candidate_id": "c1", "instrument_id": "EURUSD.SPOT", "side": "BUY"})
        store.save_decision({"candidate_id": "c1", "state": "RESEARCHING", "decision_id": "d1"})
        store.save_order({"client_order_id": "o1", "account_id": "acct",
                          "instrument_id": "EURUSD.SPOT", "state": "FILLED"})
        store.save_prediction("c1", {"side": "BUY", "outcome_side": None})
        store.save_experiment("exp1", {"a": 1})
        store.save_regime("EURUSD.SPOT", {"regime": "RANGING"})
        store.save_incident("data", {"detail": "x"})
        store.save_portfolio_snapshot({"equity": 1.0})
        store.save_observation({"instrument_id": "EURUSD.SPOT", "source": "test",
                                "label": "obs", "payload": {"a": 1}})
        # outbox drained: writes replayed to the fake durable backend
        stats = store.outbox_stats()
        self.assertEqual(stats["pending"], 0)
        # each successful save logs an audit event (candidate, decision, order,
        # experiment, incident) plus the manual log
        self.assertGreaterEqual(store.count("audit_events"), 5)
        self.assertEqual(store.count("candidates"), 1)
        self.assertEqual(store.count("decisions"), 1)
        self.assertEqual(store.count("orders"), 1)
        self.assertEqual(store.count("predictions"), 1)
        self.assertEqual(store.count("experiments"), 1)
        self.assertEqual(store.count("regimes"), 1)
        self.assertEqual(store.count("incidents"), 1)
        self.assertEqual(store.count("portfolio_snapshots"), 1)
        self.assertEqual(store.count("observations"), 1)

    def test_prediction_update_replay(self):
        store = make_store()
        store.save_prediction("c1", {"side": "BUY", "outcome_side": None})
        preds = store.list_predictions(limit=5)
        self.assertEqual(len(preds), 1)
        pid = preds[0]["id"]
        store.update_prediction_payload(pid, {"side": "BUY", "outcome_side": "BUY",
                                              "resolution": {"correct": True}})
        preds = store.list_predictions(limit=5)
        self.assertEqual(len(preds), 1)
        self.assertEqual(preds[0]["payload"]["outcome_side"], "BUY")
        self.assertEqual(preds[0]["payload"]["resolution"]["correct"], True)

    def test_heartbeat_replays_to_heartbeats(self):
        store = make_store()
        store.heartbeat("contract-worker")
        latest = store.heartbeat_latest()
        self.assertIsNotNone(latest)
        self.assertEqual(latest[1], "contract-worker")


if __name__ == "__main__":
    unittest.main()


class JournalPgContractTests(unittest.TestCase):
    """The paper journal's pg-mode write path, same contract-fake."""

    def test_journal_roundtrip_in_pg_mode(self):
        import nexus_ai.paper_journal as jp
        from nexus_ai.engine import NexusEngine
        from nexus_ai.market_data import Quote
        from nexus_ai.risk import OrderIntent
        import datetime as dt
        store = make_store()
        before_pending = store.outbox_stats()["pending"]
        engine = NexusEngine(store)
        quote = Quote("EURUSD.SPOT", 1.08, 1.0801, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), 1, "SYNTHETIC_REPLAY")
        intent = OrderIntent("pg-test-order", "paper-champion-momentum", "EURUSD.SPOT", "BUY", 1000)
        engine.paper.submit(intent, quote)
        # pending queue drained at write time — the replay must have succeeded
        self.assertEqual(store.outbox_pending(), 0)
        self.assertEqual(store.count_paper_events("paper_order"), 1)
        self.assertEqual(store.count("orders"), 1)
        latest = store.paper_events_latest()
        self.assertIsNotNone(latest)
        # replay is what proves durability: the journal restores from the reads
        fresh = Store(":memory:", pg=fake_pg_factory(store_pg_conn(store)))
        from nexus_ai.paper_journal import DurablePaperEngine
        paper2 = DurablePaperEngine(fresh)
        self.assertEqual(paper2.sequence, engine.paper.sequence)
        self.assertIn("pg-test-order", paper2.orders)
