"""Persistent ledgers — two modes.

- Supabase mode (SUPABASE_DB_URL set): writes go through the SQLite outbox
  (the ONLY role SQLite plays) and are replayed into Supabase Postgres — the
  durable system of record. Reads come from Postgres.
- Outbox-local mode (no SUPABASE_DB_URL): writes queue in the SQLite outbox
  and reads come from it. Used in dev and tests; reported honestly as
  outbox-local — pending writes are NOT durable until Supabase is configured.

All writes (log, save_candidate, save_decision, save_order, save_prediction,
save_experiment, save_regime, save_incident, save_portfolio_snapshot,
save_observation, resolve_prediction, update_prediction_payload,
append_paper_event, save_order_for_paper, heartbeat) enqueue through the
outbox. Keep the public read API: list_predictions, recent_*, counts, etc.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone

from . import pg as pgmod
from .outbox import Outbox


def _now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path: str = ":memory:", *, outbox: Outbox | None = None, pg=None,
                 allow_replay: bool = True):
        # The outbox is the ONLY SQLite role. `path` is the outbox file (or
        # ":memory:" in tests). Supabase connectivity is resolved lazily.
        self._path = str(path)
        self._outbox = outbox or Outbox(self._path)
        self._pg_connector = pg  # injectable; None → resolve via pg.py
        self._allow_replay = allow_replay
        self._lock = threading.RLock()
        self.ledger_mode = "supabase" if self._resolve_pg() else "outbox-local"

    # ------------------------------------------------------------- utils

    def _resolve_pg(self):
        """Return a connection factory (URL-assuming), or None in local mode."""
        if self._pg_connector is not None:
            return self._pg_connector
        return pgmod.connect if pgmod.configured() else None

    def pg_mode(self) -> bool:
        return self._resolve_pg() is not None

    def _now(self):
        return _now()

    def _pg(self):
        factory = self._resolve_pg()
        if factory is None:
            return None
        return factory()

    # ------------------------------------------------------------ writes

    def _enqueue_replay(self, kind: str, payload: dict):
        with self._lock:
            outbox_id = self._outbox.enqueue(kind, payload)
            if self.pg_mode():
                conn = self._pg()
                try:
                    self._outbox.replay(conn)
                finally:
                    conn.close()
                # Fail closed: a just-written event that is still pending means
                # the durable backend is unreachable. The outbox (SQLite file)
                # retains it, but the caller must not treat the write as done.
                row = self._outbox._conn.execute(
                    "SELECT status FROM outbox WHERE id = ?", (outbox_id,)
                ).fetchone()
                if row is not None and row[0] != "replayed":
                    raise pgmod.PgUnavailable(
                        "ledger write could not be replayed to Supabase; "
                        "pending event retained in the SQLite outbox"
                    )

    # ------------------------------------------------------------ methods

    def log(self, kind: str, payload: dict):
        with self._lock:
            self._enqueue_replay("audit_event", {"ts": self._now(), "kind": kind, "payload": payload})

    def save_candidate(self, packet: dict):
        with self._lock:
            self._enqueue_replay(
                "candidate",
                {
                    "candidate_id": packet["candidate_id"],
                    "ts": self._now(),
                    "instrument_id": packet.get("instrument_id"),
                    "payload": dict(packet),
                },
            )
        self.log("candidate", {"candidate_id": packet["candidate_id"],
                               "instrument_id": packet.get("instrument_id")})

    def save_decision(self, decision: dict):
        with self._lock:
            self._enqueue_replay(
                "decision",
                {
                    "ts": self._now(),
                    "candidate_id": decision["candidate_id"],
                    "state": decision["state"],
                    "payload": dict(decision),
                },
            )
        self.log("decision", {"candidate_id": decision["candidate_id"], "state": decision["state"],
                              "reasons": decision.get("reasons")})

    def save_order(self, order: dict):
        with self._lock:
            self._enqueue_replay(
                "order",
                {
                    "client_order_id": order["client_order_id"],
                    "ts": self._now(),
                    "account_id": order.get("account_id"),
                    "instrument_id": order.get("instrument_id"),
                    "state": order.get("state"),
                    "payload": dict(order),
                },
            )
        self.log("order", {"client_order_id": order["client_order_id"], "state": order.get("state")})

    def save_prediction(self, candidate_id: str, payload: dict):
        with self._lock:
            self._enqueue_replay(
                "prediction",
                {"ts": self._now(), "candidate_id": candidate_id, "payload": dict(payload)},
            )

    def save_experiment(self, name: str, payload: dict):
        with self._lock:
            self._enqueue_replay(
                "experiment",
                {"ts": self._now(), "name": name, "payload": dict(payload)},
            )
        self.log("experiment", {"name": name})

    def save_regime(self, instrument_id: str, payload: dict):
        with self._lock:
            self._enqueue_replay(
                "regime",
                {"ts": self._now(), "instrument_id": instrument_id, "payload": dict(payload)},
            )

    def save_incident(self, kind: str, payload: dict):
        with self._lock:
            self._enqueue_replay(
                "incident",
                {"ts": self._now(), "kind": kind, "payload": dict(payload)},
            )
        self.log("incident", {"kind": kind, **{k: payload.get(k) for k in list(payload)[:3]}})

    def save_portfolio_snapshot(self, payload: dict):
        with self._lock:
            self._enqueue_replay(
                "portfolio_snapshot",
                {"ts": self._now(), "payload": dict(payload)},
            )

    def save_observation(self, obs: dict):
        with self._lock:
            self._enqueue_replay(
                "observation",
                {
                    "ts": self._now(),
                    "instrument_id": obs.get("instrument_id"),
                    "source": obs.get("source"),
                    "label": obs.get("label"),
                    "payload": dict(obs),
                },
            )

    # ---------------------------------------------------------------- reads

    def _local_rows(self, kind: str, limit: int = 1000):
        """Local (outbox-local) reads: full events from the outbox, newest first."""
        with self._lock:
            rows = self._outbox._conn.execute(
                "SELECT id, payload FROM outbox WHERE kind = ? ORDER BY id DESC LIMIT ?",
                (kind, limit),
            ).fetchall()
        return [(r[0], json.loads(r[1])) for r in rows]

    def _pg_query(self, sql: str, args=()):
        conn = self._pg()
        if conn is None:
            return None
        try:
            with conn.cursor() as cur:
                cur.execute(sql, args)
                return cur.fetchall()
        finally:
            conn.close()

    def _recent(self, kind: str, sql: str, local_identity=None, limit=20, payload_key="payload"):
        if self.pg_mode():
            rows = self._pg_query(sql, (limit,))
            return [{"ts": r[0], "payload": json.loads(r[1])} for r in rows]
        out = []
        seen = set()
        for row_id, p in self._local_rows(kind, limit * 3):
            identity = local_identity(p) if local_identity else ("id", row_id)
            if local_identity and identity in seen:
                continue
            if local_identity:
                seen.add(identity)
            ts = p.get("ts")
            orig = p.get(payload_key)
            if isinstance(orig, str):
                orig = json.loads(orig)
            out.append({"ts": ts, "payload": orig})
            if len(out) >= limit:
                break
        return out

    def recent_decisions(self, limit=20):
        return self._recent("decision", "SELECT ts, payload FROM decisions ORDER BY id DESC LIMIT %s",
                            payload_key="payload", limit=limit)

    def recent_candidates(self, limit=20):
        return self._recent("candidate", "SELECT ts, payload FROM candidates ORDER BY ts DESC LIMIT %s",
                            local_identity=lambda p: ("candidate", p.get("candidate_id")), limit=limit)

    def recent_orders(self, limit=20):
        return self._recent("order", "SELECT ts, payload FROM orders ORDER BY ts DESC LIMIT %s",
                            local_identity=lambda p: ("order", p.get("client_order_id")), limit=limit)

    def recent_audit(self, limit=30):
        return self._recent("audit_event",
                            "SELECT ts, payload FROM audit_events ORDER BY id DESC LIMIT %s",
                            limit=limit)

    def recent_incidents(self, limit=20):
        return self._recent("incident", "SELECT ts, payload FROM incidents ORDER BY id DESC LIMIT %s",
                            limit=limit)

    def recent_regimes(self, limit=20):
        return self._recent("regime", "SELECT ts, payload FROM regimes ORDER BY id DESC LIMIT %s",
                            limit=limit)

    def recent_observations(self, limit=50):
        return self._recent("observation", "SELECT ts, payload FROM observations ORDER BY id DESC LIMIT %s",
                            limit=limit)

    # -------------------------------------------------------- predictions

    def list_predictions(self, limit=50):
        if self.pg_mode():
            rows = self._pg_query(
                "SELECT id, ts, candidate_id, payload FROM predictions ORDER BY id DESC LIMIT %s",
                (limit,),
            )
            return [
                {"id": r[0], "ts": r[1], "candidate_id": r[2], "payload": json.loads(r[3])}
                for r in rows
            ]
        # Local mode: newest event per prediction id wins (updates REPLACE).
        with self._lock:
            rows = self._outbox._conn.execute(
                "SELECT id, kind, payload FROM outbox WHERE kind IN ('prediction', 'prediction_update') ORDER BY id DESC"
            ).fetchall()
        out = []
        seen = set()
        for row_id, kind, raw in rows:
            p = json.loads(raw)
            if kind == "prediction_update":
                prediction_id = p.get("id")
                orig = p.get("payload")
                if isinstance(orig, str):
                    orig = json.loads(orig)
                ts = p.get("ts")
                candidate_id = p.get("candidate_id")
            else:
                prediction_id = row_id
                orig = p.get("payload")
                ts = p.get("ts")
                candidate_id = p.get("candidate_id")
                if not isinstance(orig, dict):
                    orig = {}
            if prediction_id is None or prediction_id in seen:
                continue
            seen.add(prediction_id)
            out.append({"id": prediction_id, "ts": ts, "candidate_id": candidate_id,
                        "payload": orig if isinstance(orig, dict) else {}})
            if len(out) >= limit:
                break
        return out

    def update_prediction_payload(self, prediction_row_id: int, new_payload: dict):
        """Atomically replace a prediction's payload (resolution writes only)."""
        has = False
        if self.pg_mode():
            with self._lock:
                rows = self._pg_query("SELECT candidate_id FROM predictions WHERE id = %s",
                                       (prediction_row_id,))
                has = bool(rows)
        else:
            with self._lock:
                events = self._local_rows("prediction", 10_000)
                has = any(r[0] == prediction_row_id or (r[1].get("id") == prediction_row_id) for r in events)
        if not has:
            return False
        self._enqueue_replay(
            "prediction_update",
            {
                "ts": self._now(),
                "id": prediction_row_id,
                "payload": json.dumps(new_payload, default=str),
            },
        )
        return True

    def resolve_prediction(self, prediction_row_id: int, outcome: dict):
        with self._lock:
            if self.pg_mode():
                rows = self._pg_query("SELECT payload FROM predictions WHERE id = %s",
                                       (prediction_row_id,))
                if not rows:
                    return False
                payload = json.loads(rows[0][0])
                payload["resolution"] = outcome
                return self.update_prediction_payload(prediction_row_id, payload)
            events = self._local_rows("prediction", 10_000)
            target_row_id = None
            target_payload = None
            for row_id, p in events:
                if row_id == prediction_row_id or p.get("id") == prediction_row_id:
                    target_row_id = prediction_row_id
                    target_payload = p.get("payload")
                    break
            if target_payload is None:
                return False
            if isinstance(target_payload, str):
                target_payload = json.loads(target_payload)
            target_payload["resolution"] = outcome
            return self.update_prediction_payload(prediction_row_id, target_payload)

    def predictions_all(self):
        return [r["payload"] for r in self.list_predictions(limit=10_000)]

    # --------------------------------------------------------- paper journal

    def paper_events(self):
        """Journal rows in seq order.

        Supabase mode: read the durable journal from Postgres.
        Outbox-local mode: read the outbox working set.
        """
        if self.pg_mode():
            rows = self._pg_query(
                "SELECT seq, ts, kind, detail, snapshot, previous_hash, event_hash FROM paper_events ORDER BY seq"
            )
            return [{"seq": r[0], "ts": r[1], "kind": r[2], "detail": r[3], "snapshot": r[4],
                     "previous_hash": r[5], "event_hash": r[6]} for r in rows]
        with self._lock:
            rows = self._outbox._conn.execute(
                "SELECT payload FROM outbox WHERE kind = 'paper_event' ORDER BY id"
            ).fetchall()
        out = [json.loads(r[0]) for r in rows]
        return sorted(out, key=lambda r: r.get("seq", 0))

    def paper_events_latest(self):
        if self.pg_mode():
            rows = self._pg_query(
                "SELECT seq, event_hash FROM paper_events ORDER BY seq DESC LIMIT 1"
            )
            return tuple(rows[0]) if rows else None
        with self._lock:
            row = self._outbox._conn.execute(
                "SELECT payload FROM outbox WHERE kind = 'paper_event' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            p = json.loads(row[0])
            return (p["seq"], p["event_hash"])

    def orders_rows(self):
        """All order rows as (client_order_id, payload) pairs (newest wins)."""
        if self.pg_mode():
            rows = self._pg_query("SELECT client_order_id, payload FROM orders")
            return [(r[0], r[1]) for r in rows]
        with self._lock:
            rows = self._outbox._conn.execute(
                "SELECT payload FROM outbox WHERE kind = 'order' ORDER BY id DESC"
            ).fetchall()
        seen = set()
        out = []
        for (raw,) in rows:
            p = json.loads(raw)
            cid = p["client_order_id"]
            if cid in seen:
                continue
            seen.add(cid)
            payload = p.get("payload")
            if isinstance(payload, str):
                payload_s = payload
            else:
                payload_s = json.dumps(payload, default=str)
            out.append((cid, payload_s))
        return out

    def append_paper_event(self, seq, ts, kind, detail, snapshot, previous_hash, event_hash):
        with self._lock:
            self._enqueue_replay(
                "paper_event",
                {
                    "seq": seq,
                    "ts": ts,
                    "kind": kind,
                    "detail": detail,
                    "snapshot": snapshot,
                    "previous_hash": previous_hash,
                    "event_hash": event_hash,
                },
            )

    def save_order_for_paper(self, order):
        """Upsert an order's ledger row (paper-journal write path)."""
        with self._lock:
            self._enqueue_replay(
                "order",
                {
                    "client_order_id": order["client_order_id"],
                    "ts": self._now(),
                    "account_id": order.get("account_id"),
                    "instrument_id": order.get("instrument_id"),
                    "state": order.get("state"),
                    "payload": dict(order),
                },
            )

    def heartbeat_latest(self):
        if self.pg_mode():
            rows = self._pg_query(
                "SELECT ts, worker, status FROM heartbeats ORDER BY id DESC LIMIT 1"
            )
            return tuple(rows[0]) if rows else None
        with self._lock:
            row = self._outbox._conn.execute(
                "SELECT payload FROM outbox WHERE kind = 'heartbeat' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            p = json.loads(row[0])
            return (p.get("ts"), p.get("worker"), p.get("status"))

    # ------------------------------------------------------------ counts

    # Table names that count()/counts() are permitted to read. Callers pass
    # these literals; validation here keeps the f-string query in the pg path
    # free of any caller-controlled value (no user input reaches this string).
    _COUNTABLE_TABLES = (
        "audit_events", "candidates", "decisions", "orders", "predictions",
        "experiments", "regimes", "incidents", "portfolio_snapshots",
        "observations", "paper_events", "heartbeats",
    )

    def count(self, table: str) -> int:
        if table not in self._COUNTABLE_TABLES:
            raise ValueError(f"unsupported count table: {table!r}")
        if self.pg_mode():
            # table is validated against _COUNTABLE_TABLES above; only literal, non-user-controlled
            # names reach the query. (B608 is flagged on the f-string pattern; this one is allowlisted.)
            rows = self._pg_query(
                "SELECT COUNT(*) FROM " + table  # nosec B608
            )
            return int(rows[0][0]) if rows else 0
        kind_map = {
            "audit_events": "audit_event",
            "candidates": "candidate",
            "decisions": "decision",
            "orders": "order",
            "predictions": "prediction",
            "experiments": "experiment",
            "regimes": "regime",
            "incidents": "incident",
            "portfolio_snapshots": "portfolio_snapshot",
            "observations": "observation",
            "paper_events": "paper_event",
            "heartbeats": "heartbeat",
        }
        kind = kind_map.get(table)
        if kind is None:
            return 0
        with self._lock:
            if kind == "order":
                rows = self._outbox._conn.execute(
                    "SELECT payload FROM outbox WHERE kind = 'order' ORDER BY id DESC"
                ).fetchall()
                seen = set()
                for (raw,) in rows:
                    seen.add(json.loads(raw)["client_order_id"])
                return len(seen)
            if kind == "candidate":
                rows = self._outbox._conn.execute(
                    "SELECT payload FROM outbox WHERE kind = 'candidate' ORDER BY id DESC"
                ).fetchall()
                seen = set()
                for (raw,) in rows:
                    seen.add(json.loads(raw).get("candidate_id"))
                return len(seen)
            if kind == "prediction":
                rows = self._outbox._conn.execute(
                    "SELECT id, kind, payload FROM outbox WHERE kind IN ('prediction', 'prediction_update') ORDER BY id DESC"
                ).fetchall()
                seen = set()
                for row_id, k, raw in rows:
                    p = json.loads(raw)
                    pred_id = p.get("id") if k == "prediction_update" else row_id
                    seen.add(pred_id)
                return len(seen)
            return self._outbox._conn.execute(
                "SELECT COUNT(*) FROM outbox WHERE kind = ?", (kind,)
            ).fetchone()[0]

    def counts(self):
        names = ("candidates", "decisions", "orders", "predictions", "experiments", "audit_events",
                 "regimes", "incidents", "portfolio_snapshots")
        if self.pg_mode():
            rows = self._pg_query(
                "SELECT (SELECT COUNT(*) FROM candidates), (SELECT COUNT(*) FROM decisions), "
                "(SELECT COUNT(*) FROM orders), (SELECT COUNT(*) FROM predictions), "
                "(SELECT COUNT(*) FROM experiments), (SELECT COUNT(*) FROM audit_events), "
                "(SELECT COUNT(*) FROM regimes), (SELECT COUNT(*) FROM incidents), "
                "(SELECT COUNT(*) FROM portfolio_snapshots)"
            )
            counts = dict(zip(names, rows[0]))
            rows = self._pg_query("SELECT state, COUNT(*) FROM decisions GROUP BY state")
            counts["decisions_by_state"] = dict(rows)
        else:
            counts = {name: self.count(name) for name in names}
            with self._lock:
                rows = self._outbox._conn.execute(
                    "SELECT payload FROM outbox WHERE kind = 'decision'"
                ).fetchall()
            by_state: dict = {}
            for (raw,) in rows:
                state = json.loads(raw).get("state") or "unknown"
                by_state[state] = by_state.get(state, 0) + 1
            counts["decisions_by_state"] = by_state
        counts["experiments_run"] = counts["experiments"]
        return counts

    # ------------------------------------------------------------ outbox

    def count_audit_kind(self, kind):
        if self.pg_mode():
            rows = self._pg_query("SELECT COUNT(*) FROM audit_events WHERE kind = %s", (kind,))
            return int(rows[0][0]) if rows else 0
        with self._lock:
            rows = self._outbox._conn.execute(
                "SELECT payload FROM outbox WHERE kind = 'audit_event'"
            ).fetchall()
            return sum(1 for (raw,) in rows if json.loads(raw).get("kind") == kind)

    def count_paper_events(self, kind=None):
        if self.pg_mode():
            sql = "SELECT COUNT(*) FROM paper_events"
            args = ()
            if kind is not None:
                sql += " WHERE kind = %s"
                args = (kind,)
            rows = self._pg_query(sql, args)
            return int(rows[0][0]) if rows else 0
        with self._lock:
            rows = self._outbox._conn.execute(
                "SELECT payload FROM outbox WHERE kind = 'paper_event'"
            ).fetchall()
            if kind is None:
                return len(rows)
            return sum(1 for (raw,) in rows if json.loads(raw).get("kind") == kind)

    def outbox_stats(self):
        return self._outbox.stats()

    def outbox_pending(self):
        return self._outbox.pending_count()

    def heartbeat(self, worker="outbox"):
        # Enqueue + replay through the standard write path so the heartbeat
        # lands in the durable backend (fail-closed in pg mode).
        with self._lock:
            return self._enqueue_replay(
                "heartbeat",
                {"ts": self._now(), "worker": worker, "status": "alive"},
            )

    def purge_outbox(self, retention_days=7):
        with self._lock:
            return self._outbox.purge_replayed(retention_days)

    def replay_outbox(self, limit=500):
        """Attempt to replay pending events to Supabase.

        Outbox-local: honest no-op. Supabase mode: drain the pending queue.
        Never raises — connection/replay errors are returned as `note` or
        `failed` counts (writes through enqueue fail closed; the restore path
        tolerates and reports honestly).
        """
        if not self._allow_replay:
            return {"replayed": 0, "failed": 0, "skipped": 0, "note": "replay disabled"}
        if not self.pg_mode():
            return {"replayed": 0, "failed": 0, "skipped": 0,
                    "note": "outbox-local mode; no durable backend configured"}
        try:
            conn = self._pg()
        except Exception as exc:
            return {"replayed": 0, "failed": 0, "skipped": 0,
                    "note": f"replay unavailable: {type(exc).__name__}"}
        try:
            return self._outbox.replay(conn, limit=limit)
        except Exception as exc:
            return {"replayed": 0, "failed": 0, "skipped": 0,
                    "note": f"replay unavailable: {type(exc).__name__}"}
        finally:
            conn.close()

    # ------------------------------------------------------------- misc

    def close(self):
        self._outbox.close()
