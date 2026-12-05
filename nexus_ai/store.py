"""Persistent ledgers (SQLite, stdlib). Append-only audit trail.

Tables: audit_events, candidates, decisions, orders, predictions,
experiments, accounts. One DB file per environment (dev/paper/live must
be separate files in production — see docs/02 §10).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS candidates(
  candidate_id TEXT PRIMARY KEY, ts TEXT NOT NULL, instrument_id TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, candidate_id TEXT, state TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders(
  client_order_id TEXT PRIMARY KEY, ts TEXT NOT NULL, account_id TEXT, instrument_id TEXT,
  state TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS predictions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, candidate_id TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS experiments(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, name TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS regimes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, instrument_id TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS incidents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, kind TEXT, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS portfolio_snapshots(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, instrument_id TEXT,
  source TEXT, label TEXT, payload TEXT NOT NULL);
"""


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def log(self, kind: str, payload: dict):
        with self._lock:
            self._conn.execute("INSERT INTO audit_events(ts,kind,payload) VALUES(?,?,?)",
                               (self._now(), kind, json.dumps(payload, default=str)))
            self._conn.commit()

    def save_candidate(self, packet: dict):
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO candidates VALUES(?,?,?,?)",
                               (packet["candidate_id"], self._now(),
                                packet.get("instrument_id"), json.dumps(packet, default=str)))
            self._conn.commit()
        self.log("candidate", {"candidate_id": packet["candidate_id"],
                               "instrument_id": packet.get("instrument_id")})

    def save_decision(self, decision: dict):
        with self._lock:
            self._conn.execute("INSERT INTO decisions(ts,candidate_id,state,payload) VALUES(?,?,?,?)",
                               (self._now(), decision["candidate_id"], decision["state"],
                                json.dumps(decision, default=str)))
            self._conn.commit()
        self.log("decision", {"candidate_id": decision["candidate_id"], "state": decision["state"],
                              "reasons": decision.get("reasons")})

    def save_order(self, order: dict):
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO orders VALUES(?,?,?,?,?,?)",
                               (order["client_order_id"], self._now(), order.get("account_id"),
                                order.get("instrument_id"), order.get("state"),
                                json.dumps(order, default=str)))
            self._conn.commit()
        self.log("order", {"client_order_id": order["client_order_id"], "state": order.get("state")})

    def save_prediction(self, candidate_id: str, payload: dict):
        with self._lock:
            self._conn.execute("INSERT INTO predictions(ts,candidate_id,payload) VALUES(?,?,?)",
                               (self._now(), candidate_id, json.dumps(payload, default=str)))
            self._conn.commit()

    def save_experiment(self, name: str, payload: dict):
        with self._lock:
            self._conn.execute("INSERT INTO experiments(ts,name,payload) VALUES(?,?,?)",
                               (self._now(), name, json.dumps(payload, default=str)))
            self._conn.commit()
        self.log("experiment", {"name": name})

    def save_regime(self, instrument_id: str, payload: dict):
        with self._lock:
            self._conn.execute("INSERT INTO regimes(ts,instrument_id,payload) VALUES(?,?,?)",
                               (self._now(), instrument_id, json.dumps(payload, default=str)))
            self._conn.commit()

    def save_incident(self, kind: str, payload: dict):
        with self._lock:
            self._conn.execute("INSERT INTO incidents(ts,kind,payload) VALUES(?,?,?)",
                               (self._now(), kind, json.dumps(payload, default=str)))
            self._conn.commit()
        self.log("incident", {"kind": kind, **{k: payload.get(k) for k in list(payload)[:3]}})

    def save_portfolio_snapshot(self, payload: dict):
        with self._lock:
            self._conn.execute("INSERT INTO portfolio_snapshots(ts,payload) VALUES(?,?)",
                               (self._now(), json.dumps(payload, default=str)))
            self._conn.commit()

    def list_predictions(self, limit=50):
        return self._rows("SELECT ts,payload FROM predictions ORDER BY id DESC LIMIT ?", (limit,))

    def resolve_prediction(self, prediction_row_id: int, outcome: dict):
        """Attach outcome to a prediction payload (resolution is evaluation,
        never a rewrite of the original forecast fields)."""
        with self._lock:
            row = self._conn.execute("SELECT payload FROM predictions WHERE id=?",
                                     (prediction_row_id,)).fetchone()
            if not row:
                raise KeyError(f"prediction {prediction_row_id} not found")
            payload = json.loads(row[0])
            payload["resolution"] = outcome
            self._conn.execute("UPDATE predictions SET payload=? WHERE id=?",
                               (json.dumps(payload, default=str), prediction_row_id))
            self._conn.commit()
        self.log("prediction_resolved", {"prediction_id": prediction_row_id})

    def save_observation(self, obs: dict):
        with self._lock:
            self._conn.execute(
                "INSERT INTO observations(ts,instrument_id,source,label,payload) VALUES(?,?,?,?,?)",
                (self._now(), obs.get("instrument_id"), obs.get("source"),
                 obs.get("label"), json.dumps(obs, default=str)))
            self._conn.commit()

    def recent_observations(self, limit=50):
        return self._rows("SELECT ts,payload FROM observations ORDER BY id DESC LIMIT ?", (limit,))

    def recent_regimes(self, limit=20):
        return self._rows("SELECT ts,payload FROM regimes ORDER BY id DESC LIMIT ?", (limit,))

    def recent_incidents(self, limit=20):
        return self._rows("SELECT ts,payload FROM incidents ORDER BY id DESC LIMIT ?", (limit,))

    # -- reads --------------------------------------------------------------
    def _rows(self, sql, args=()):
        with self._lock:
            cur = self._conn.execute(sql, args)
            return [{"ts": r[0], "payload": json.loads(r[1])} for r in cur.fetchall()]

    def recent_decisions(self, limit=20):
        return self._rows("SELECT ts,payload FROM decisions ORDER BY id DESC LIMIT ?", (limit,))

    def recent_candidates(self, limit=20):
        return self._rows("SELECT ts,payload FROM candidates ORDER BY ts DESC LIMIT ?", (limit,))

    def recent_orders(self, limit=20):
        return self._rows("SELECT ts,payload FROM orders ORDER BY ts DESC LIMIT ?", (limit,))

    def recent_audit(self, limit=30):
        return self._rows("SELECT ts,payload FROM audit_events ORDER BY id DESC LIMIT ?", (limit,))

    def counts(self):
        with self._lock:
            names = ("candidates", "decisions", "orders", "predictions", "experiments", "audit_events",
                     "regimes", "incidents", "portfolio_snapshots")
            counts = self._conn.execute("""SELECT (SELECT COUNT(*) FROM candidates),
                (SELECT COUNT(*) FROM decisions), (SELECT COUNT(*) FROM orders),
                (SELECT COUNT(*) FROM predictions), (SELECT COUNT(*) FROM experiments),
                (SELECT COUNT(*) FROM audit_events), (SELECT COUNT(*) FROM regimes),
                (SELECT COUNT(*) FROM incidents), (SELECT COUNT(*) FROM portfolio_snapshots)""").fetchone()
            out = dict(zip(names, counts))
            rows = self._conn.execute(
                "SELECT state, COUNT(*) FROM decisions GROUP BY state").fetchall()
            out["decisions_by_state"] = dict(rows)
            out["experiments_run"] = out["experiments"]  # multiple-testing counter
            return out
