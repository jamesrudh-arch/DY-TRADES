"""SQLite outbox — the only role SQLite plays in the runtime ledger.

Writers enqueue events here first; a replay loop drains pending rows into
Supabase Postgres (durable, the system of record). Retention purges replayed
rows older than the retention window so the outbox stays a queue, never a
ledger. A periodic heartbeat event proves the pipeline is alive.

Outbox rows pending until replayed are never purged — retention only removes
rows already replayed into Postgres.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  payload TEXT NOT NULL,
  created_at TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  replayed_at TEXT,
  last_error TEXT,
  status TEXT NOT NULL DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS outbox_status ON outbox(status, created_at);
"""

# Maximum attempts a poisoned row tolerates before it is marked failed.
MAX_ATTEMPTS = 5


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Outbox:
    def __init__(self, path: str = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            parent = Path(self.path).parent
            if not parent.as_posix() in (".", ""):
                parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    # -- writes --------------------------------------------------------------

    def enqueue(self, kind: str, payload: dict, *, created_at: str | None = None) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO outbox(kind, payload, created_at) VALUES (?, ?, ?)",
                (kind, json.dumps(payload, default=str), created_at or _now_iso()),
            )
            self._conn.commit()
            return cur.lastrowid

    def heartbeat(self, *, worker: str = "outbox", status: str = "alive") -> int:
        """Enqueue a heartbeat event; on replay it lands in Postgres heartbeats."""
        return self.enqueue("heartbeat", {"ts": _now_iso(), "worker": worker, "status": status})

    # -- reads ---------------------------------------------------------------

    def pending(self, limit: int = 500) -> list[dict]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT id, kind, payload, created_at, attempts, status FROM outbox "
                "WHERE status = 'pending' ORDER BY id LIMIT ?",
                (limit,),
            )
            return [
                {
                    "id": r[0],
                    "kind": r[1],
                    "payload": json.loads(r[2]),
                    "created_at": r[3],
                    "attempts": r[4],
                    "status": r[5],
                }
                for r in cur.fetchall()
            ]

    def pending_count(self) -> int:
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM outbox WHERE status = 'pending'"
            ).fetchone()[0]

    def failed_count(self) -> int:
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM outbox WHERE status = 'failed'"
            ).fetchone()[0]

    def replayed_count(self) -> int:
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM outbox WHERE status = 'replayed'"
            ).fetchone()[0]

    def oldest_pending_age_seconds(self, now: datetime | None = None) -> float | None:
        now = now or datetime.now(timezone.utc)
        with self._lock:
            row = self._conn.execute(
                "SELECT created_at FROM outbox WHERE status = 'pending' ORDER BY id LIMIT 1"
            ).fetchone()
        if not row:
            return None
        try:
            created = datetime.fromisoformat(row[0])
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            return max(0.0, (now - created).total_seconds())
        except ValueError:
            return None

    def mark_replayed(self, row_id: int, *, replayed_at: str | None = None):
        with self._lock:
            self._conn.execute(
                "UPDATE outbox SET status = 'replayed', replayed_at = ?, attempts = attempts + 1 WHERE id = ?",
                (replayed_at or _now_iso(), row_id),
            )
            self._conn.commit()

    def mark_failed_attempt(self, row_id: int, error: str):
        with self._lock:
            row = self._conn.execute(
                "SELECT attempts FROM outbox WHERE id = ?", (row_id,)
            ).fetchone()
            if not row:
                return
            attempts = row[0] + 1
            status = "failed" if attempts >= MAX_ATTEMPTS else "pending"
            self._conn.execute(
                "UPDATE outbox SET attempts = ?, last_error = ?, status = ? WHERE id = ?",
                (attempts, str(error)[:500], status, row_id),
            )
            self._conn.commit()

    # -- retention ------------------------------------------------------------

    def purge_replayed(self, retention_days: int = 7, *, now: datetime | None = None) -> int:
        """Delete replayed rows older than the retention window.

        Pending rows are never deleted here — they are outstanding work.
        """
        if retention_days <= 0:
            return 0
        now = now or datetime.now(timezone.utc)
        cutoff = (now - timedelta(days=retention_days)).isoformat()
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM outbox WHERE status = 'replayed' AND created_at < ?", (cutoff,)
            )
            self._conn.commit()
            return cur.rowcount

    # -- replay ----------------------------------------------------------------

    def replay(self, conn, *, limit: int = 500, now: datetime | None = None, log=None) -> dict:
        """Drain pending rows into Supabase Postgres.

        Each event is mapped to its Postgres ledger table by kind; the row is
        marked replayed after a successful insert. Failures keep the row
        pending (attempts are tracked) and are never silently dropped.
        """
        replayed = failed = skipped = 0
        for row in self.pending(limit):
            kind = row["kind"]
            mapper = _REPLAY_MAP.get(kind)
            if mapper is None:
                # Unknown event kind — do not drop it, do not pretend.
                self.mark_failed_attempt(row["id"], f"unknown event kind: {kind}")
                skipped += 1
                continue
            sql, param_builder = mapper
            try:
                params = param_builder(row["payload"])
                with conn.cursor() as cur:
                    cur.execute(sql, params)
                conn.commit()
                self.mark_replayed(row["id"])
                replayed += 1
            except Exception as exc:
                try:
                    conn.rollback()
                except Exception:
                    pass
                self.mark_failed_attempt(row["id"], f"{type(exc).__name__}: {exc}")
                failed += 1
                if log:
                    log(f"outbox replay failed ({kind}): {type(exc).__name__}")
        return {"replayed": replayed, "failed": failed, "skipped": skipped}

    def stats(self) -> dict:
        return {
            "pending": self.pending_count(),
            "replayed": self.replayed_count(),
            "failed": self.failed_count(),
            "oldest_pending_age_seconds": self.oldest_pending_age_seconds(),
        }


def _audit_params(p: dict) -> tuple:
    return (p["ts"], p["kind"], json.dumps(p["payload"], default=str))


def _candidate_params(p: dict) -> tuple:
    return (p["candidate_id"], p["ts"], p.get("instrument_id"), json.dumps(p["payload"], default=str))


def _decision_params(p: dict) -> tuple:
    return (p["ts"], p.get("candidate_id"), p.get("state"), json.dumps(p["payload"], default=str))


def _order_params(p: dict) -> tuple:
    return (
        p["client_order_id"],
        p["ts"],
        p.get("account_id"),
        p.get("instrument_id"),
        p.get("state"),
        json.dumps(p["payload"], default=str),
    )


def _prediction_params(p: dict) -> tuple:
    return (p["ts"], p.get("candidate_id"), json.dumps(p["payload"], default=str))


def _experiment_params(p: dict) -> tuple:
    return (p["ts"], p.get("name"), json.dumps(p["payload"], default=str))


def _regime_params(p: dict) -> tuple:
    return (p["ts"], p.get("instrument_id"), json.dumps(p["payload"], default=str))


def _incident_params(p: dict) -> tuple:
    return (p["ts"], p.get("kind"), json.dumps(p["payload"], default=str))


def _snapshot_params(p: dict) -> tuple:
    return (p["ts"], json.dumps(p["payload"], default=str))


def _observation_params(p: dict) -> tuple:
    return (
        p["ts"],
        p.get("instrument_id"),
        p.get("source"),
        p.get("label"),
        json.dumps(p["payload"], default=str),
    )


def _paper_event_params(p: dict) -> tuple:
    return (
        p["seq"],
        p["ts"],
        p["kind"],
        p["detail"],
        p["snapshot"],
        p["previous_hash"],
        p["event_hash"],
    )


def _heartbeat_params(p: dict) -> tuple:
    return (p["ts"], p.get("worker"), p.get("status"))


_REPLAY_MAP = {
    "audit_event": (
        "INSERT INTO audit_events(ts, kind, payload) VALUES (%s, %s, %s)",
        _audit_params,
    ),
    "candidate": (
        "INSERT INTO candidates(candidate_id, ts, instrument_id, payload) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT (candidate_id) DO UPDATE SET ts=EXCLUDED.ts, instrument_id=EXCLUDED.instrument_id, "
        "payload=EXCLUDED.payload",
        _candidate_params,
    ),
    "decision": (
        "INSERT INTO decisions(ts, candidate_id, state, payload) VALUES (%s, %s, %s, %s)",
        _decision_params,
    ),
    "order": (
        "INSERT INTO orders(client_order_id, ts, account_id, instrument_id, state, payload) "
        "VALUES (%s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (client_order_id) DO UPDATE SET ts=EXCLUDED.ts, account_id=EXCLUDED.account_id, "
        "instrument_id=EXCLUDED.instrument_id, state=EXCLUDED.state, payload=EXCLUDED.payload",
        _order_params,
    ),
    "prediction": (
        "INSERT INTO predictions(ts, candidate_id, payload) VALUES (%s, %s, %s)",
        _prediction_params,
    ),
    "prediction_update": (
        "UPDATE predictions SET payload = %s WHERE id = %s",
        lambda p: (json.dumps(p["payload"], default=str) if not isinstance(p["payload"], str) else p["payload"], p["id"]),
    ),
    "experiment": (
        "INSERT INTO experiments(ts, name, payload) VALUES (%s, %s, %s)",
        _experiment_params,
    ),
    "regime": (
        "INSERT INTO regimes(ts, instrument_id, payload) VALUES (%s, %s, %s)",
        _regime_params,
    ),
    "incident": (
        "INSERT INTO incidents(ts, kind, payload) VALUES (%s, %s, %s)",
        _incident_params,
    ),
    "portfolio_snapshot": (
        "INSERT INTO portfolio_snapshots(ts, payload) VALUES (%s, %s)",
        _snapshot_params,
    ),
    "observation": (
        "INSERT INTO observations(ts, instrument_id, source, label, payload) VALUES (%s, %s, %s, %s, %s)",
        _observation_params,
    ),
    "paper_event": (
        "INSERT INTO paper_events(seq, ts, kind, detail, snapshot, previous_hash, event_hash) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        _paper_event_params,
    ),
    "heartbeat": (
        "INSERT INTO heartbeats(ts, worker, status) VALUES (%s, %s, %s)",
        _heartbeat_params,
    ),
}
