"""Persistent closed-bar observation store for Phase 4B.

Bar timestamps are UTC open times. Data are immutable per
(instrument, source, interval, open time): conflicting revisions are rejected,
not silently overwritten. A recorded-at timestamp is local receipt time, not
proof of the provider's original publication time or licensing rights.
This module does not authenticate a provider or create market evidence.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from .market_data import Bar


SCHEMA = """
CREATE TABLE IF NOT EXISTS historical_bars (
  observation_id TEXT PRIMARY KEY,
  instrument_id TEXT NOT NULL,
  source TEXT NOT NULL,
  classification TEXT NOT NULL,
  interval_seconds INTEGER NOT NULL,
  open_ts TEXT NOT NULL,
  received_ts TEXT NOT NULL,
  open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL,
  close REAL NOT NULL, volume REAL NOT NULL,
  UNIQUE(instrument_id, source, interval_seconds, open_ts)
);
CREATE TRIGGER IF NOT EXISTS historical_bars_no_update BEFORE UPDATE ON historical_bars
BEGIN SELECT RAISE(ABORT, 'historical observations are append-only'); END;
CREATE TRIGGER IF NOT EXISTS historical_bars_no_delete BEFORE DELETE ON historical_bars
BEGIN SELECT RAISE(ABORT, 'historical observations are append-only'); END;
CREATE INDEX IF NOT EXISTS history_lookup ON historical_bars
 (instrument_id, source, interval_seconds, open_ts, received_ts);
CREATE TABLE IF NOT EXISTS acquisition_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, attempted_ts TEXT NOT NULL,
  instrument_id TEXT NOT NULL, source TEXT NOT NULL, interval_seconds INTEGER NOT NULL,
  status TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS acquisition_attempts_no_update BEFORE UPDATE ON acquisition_attempts
BEGIN SELECT RAISE(ABORT, 'acquisition attempts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS acquisition_attempts_no_delete BEFORE DELETE ON acquisition_attempts
BEGIN SELECT RAISE(ABORT, 'acquisition attempts are append-only'); END;
CREATE TABLE IF NOT EXISTS historical_conflicts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, instrument_id TEXT NOT NULL, source TEXT NOT NULL,
 interval_seconds INTEGER NOT NULL, open_ts TEXT NOT NULL, observed_ts TEXT NOT NULL,
 original_observation_id TEXT NOT NULL, conflicting_observation_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS history_conflict_lookup ON historical_conflicts(original_observation_id, observed_ts);
CREATE TRIGGER IF NOT EXISTS historical_conflicts_no_update BEFORE UPDATE ON historical_conflicts
BEGIN SELECT RAISE(ABORT, 'conflicts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS historical_conflicts_no_delete BEFORE DELETE ON historical_conflicts
BEGIN SELECT RAISE(ABORT, 'conflicts are append-only'); END;
CREATE TABLE IF NOT EXISTS historical_manual_corrections (
 correction_id TEXT PRIMARY KEY, original_observation_id TEXT NOT NULL,
 corrected_observation_id TEXT NOT NULL, recorded_ts TEXT NOT NULL,
 reviewer TEXT NOT NULL, reason TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS manual_corrections_no_update BEFORE UPDATE ON historical_manual_corrections
BEGIN SELECT RAISE(ABORT, 'corrections are append-only'); END;
CREATE TRIGGER IF NOT EXISTS manual_corrections_no_delete BEFORE DELETE ON historical_manual_corrections
BEGIN SELECT RAISE(ABORT, 'corrections are append-only'); END;
CREATE TABLE IF NOT EXISTS acquisition_checkpoints (
  instrument_id TEXT NOT NULL, source TEXT NOT NULL, interval_seconds INTEGER NOT NULL,
  newest_open_ts TEXT NOT NULL, updated_ts TEXT NOT NULL,
  PRIMARY KEY(instrument_id, source, interval_seconds)
);
"""


class HistoryError(ValueError):
    """Observation rejected; no partial batch is committed."""


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise HistoryError("timestamp must be timezone-aware")
    return value.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return _utc(value).isoformat(timespec="microseconds")


def _validate(b: Bar, instrument: str, source: str, interval: int,
              received_at: datetime, classification: str) -> tuple:
    if not isinstance(b, Bar) or b.instrument_id != instrument or b.source != source:
        raise HistoryError("instrument or source mismatch")
    ts = _utc(b.ts)
    if ts + timedelta(seconds=interval) > received_at:
        raise HistoryError("bar has not closed at receipt")
    vals = (b.open, b.high, b.low, b.close, b.volume)
    try:
        vals = tuple(float(v) for v in vals)
    except (TypeError, ValueError, OverflowError) as e:
        raise HistoryError("non-numeric OHLCV") from e
    o, h, l, c, v = vals
    if (not all(math.isfinite(x) for x in vals) or min(o, h, l, c) <= 0 or v < 0
            or h < max(o, l, c) or l > min(o, h, c)):
        raise HistoryError("invalid OHLCV")
    payload = [instrument, source, classification, interval, _iso(ts), *vals]
    digest = hashlib.sha256(json.dumps(payload, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return (digest, instrument, source, classification, interval, _iso(ts), _iso(received_at), *vals)


class HistoryStore:
    """Thread-safe, transactional SQLite bar archive; one writer per batch."""

    def __init__(self, path: str | Path, *, readonly: bool = False):
        self.path = str(path)
        self._lock = threading.RLock()
        if readonly:
            if self.path == ':memory:' or not Path(path).is_file():
                raise ValueError('existing archive required for read-only access')
            self._conn = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True,
                                         timeout=10, check_same_thread=False)
        else:
            self._conn = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA busy_timeout=10000")
        self._conn.execute("PRAGMA recursive_triggers=ON")
        if not readonly:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    def record_attempt(self, instrument: str, source: str, interval: int,
                       status: str, detail: str, *, at: Optional[datetime] = None):
        if status not in ("OK", "FAILED"):
            raise ValueError("invalid attempt status")
        with self._lock, self._conn:
            self._conn.execute("INSERT INTO acquisition_attempts(attempted_ts,instrument_id,source,interval_seconds,status,detail) VALUES(?,?,?,?,?,?)",
                               (_iso(at or datetime.now(timezone.utc)), instrument, source, interval, status, detail[:1000]))

    def append_bars(self, instrument: str, source: str, interval: int,
                    bars: List[Bar], *, classification: str,
                    received_at: Optional[datetime] = None, _after_append=None) -> dict:
        """Atomically validate/store closed bars and record attempt/checkpoint.

        Exact duplicates are idempotent; differing values or classification at
        an existing key reject the entire batch. Checkpoint denotes newest
        *observed* bar, not continuous coverage. No automatic gap filling.
        """
        if not instrument or not source or isinstance(interval, bool) or not isinstance(interval, int) or interval <= 0:
            raise HistoryError("instrument, source and positive integer interval required")
        if classification not in ("HISTORICAL", "SYNTHETIC_REPLAY"):
            raise HistoryError("closed bars must be HISTORICAL or SYNTHETIC_REPLAY")
        if ("SYNTHETIC" in source.upper()) != (classification == "SYNTHETIC_REPLAY"):
            raise HistoryError("source/classification mismatch")
        if not bars:
            raise HistoryError("empty batch")
        receipt = _utc(received_at or datetime.now(timezone.utc))
        # A caller may inject a clock for reproducible tests. In production use
        # the default time; receipt is never inferred from bar/event time.
        rows = [_validate(b, instrument, source, interval, receipt, classification) for b in bars]
        opens = [r[5] for r in rows]
        if len(opens) != len(set(opens)) or opens != sorted(opens):
            raise HistoryError("duplicate or out-of-order bar timestamps in batch")
        added = duplicates = 0
        conflict = None
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                for row in rows:
                    existing = self._conn.execute(
                        "SELECT observation_id FROM historical_bars WHERE instrument_id=? AND source=? AND interval_seconds=? AND open_ts=?",
                        (instrument, source, interval, row[5])).fetchone()
                    if existing:
                        if existing[0] != row[0]:
                            conflict = (instrument, source, interval, row[5], _iso(receipt), existing[0], row[0])
                            raise HistoryError("conflicting revision: original preserved")
                        duplicates += 1
                        continue
                    self._conn.execute("INSERT INTO historical_bars VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", row)
                    added += 1
                self._conn.execute("""INSERT INTO acquisition_checkpoints VALUES(?,?,?,?,?)
                    ON CONFLICT(instrument_id,source,interval_seconds) DO UPDATE SET
                    newest_open_ts=MAX(newest_open_ts,excluded.newest_open_ts), updated_ts=excluded.updated_ts""",
                    (instrument, source, interval, opens[-1], _iso(receipt)))
                self._conn.execute("INSERT INTO acquisition_attempts(attempted_ts,instrument_id,source,interval_seconds,status,detail) VALUES(?,?,?,?,?,?)",
                    (_iso(receipt), instrument, source, interval, "OK", json.dumps({"added": added, "duplicates": duplicates})))
                if _after_append is not None:
                    _after_append(self._conn, [r[0] for r in rows])
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                if conflict:
                    with self._conn:
                        self._conn.execute("""INSERT INTO historical_conflicts(instrument_id,source,
                            interval_seconds,open_ts,observed_ts,original_observation_id,conflicting_observation_id)
                            VALUES(?,?,?,?,?,?,?)""", conflict)
                raise
        return {"added": added, "duplicates": duplicates, "observation_ids": [r[0] for r in rows],
                "newest_open_ts": opens[-1]}

    def record_manual_correction(self, original_id: str, bar: Bar, *, reviewer: str,
                                 reason: str, at: Optional[datetime] = None) -> dict:
        """Record a previously detected conflicting bar for manual review only.

        No source record is replaced, and this does not verify a provider or
        authorise rewriting an original resolution. File access is trusted.
        """
        if not isinstance(reviewer, str) or not reviewer.strip() or not isinstance(reason, str) or not reason.strip():
            raise HistoryError("reviewer and reason required")
        at = _utc(at or datetime.now(timezone.utc))
        with self._lock:
            row = self._conn.execute("""SELECT instrument_id,source,classification,interval_seconds,
                open_ts,received_ts FROM historical_bars WHERE observation_id=?""", (original_id,)).fetchone()
            if not row:
                raise HistoryError("unknown original observation")
            if at < datetime.fromisoformat(row[5]):
                raise HistoryError("correction precedes original receipt")
            corrected = _validate(bar, row[0], row[1], row[3], at, row[2])
            if corrected[5] != row[4] or corrected[0] == original_id:
                raise HistoryError("correction must change the same bar")
            observed = self._conn.execute("""SELECT 1 FROM historical_conflicts WHERE original_observation_id=?
                AND conflicting_observation_id=? AND observed_ts<=? LIMIT 1""", (original_id, corrected[0], _iso(at))).fetchone()
            if not observed:
                raise HistoryError("correction was not previously recorded as a conflict")
            correction_id = hashlib.sha256((original_id + ':' + corrected[0]).encode()).hexdigest()
            payload = {"open": corrected[7], "high": corrected[8], "low": corrected[9],
                       "close": corrected[10], "volume": corrected[11], "classification": "MANUAL_REVIEW_ONLY"}
            with self._conn:
                self._conn.execute("INSERT OR IGNORE INTO historical_manual_corrections VALUES(?,?,?,?,?,?,?)",
                    (correction_id, original_id, corrected[0], _iso(at), reviewer, reason, json.dumps(payload, allow_nan=False)))
            return {"correction_id": correction_id, "original_observation_id": original_id,
                    "corrected_observation_id": corrected[0], "classification": "MANUAL_REVIEW_ONLY"}

    def query(self, instrument: str, source: str, interval: int, *,
              start: datetime, end: datetime, as_of: datetime) -> list:
        """Return [start,end) observations available by as_of, ordered by open time."""
        start, end, cutoff = _utc(start), _utc(end), _utc(as_of)
        if end <= start or interval <= 0:
            raise HistoryError("invalid range or interval")
        with self._lock:
            rows = self._conn.execute("""SELECT observation_id,instrument_id,source,classification,
                interval_seconds,open_ts,received_ts,open,high,low,close,volume FROM historical_bars
                WHERE instrument_id=? AND source=? AND interval_seconds=? AND open_ts>=? AND open_ts<?
                  AND received_ts<=? ORDER BY open_ts""",
                (instrument, source, interval, _iso(start), _iso(end), _iso(cutoff))).fetchall()
        keys = ("observation_id", "instrument_id", "source", "classification", "interval_seconds",
                "open_ts", "received_ts", "open", "high", "low", "close", "volume")
        return [dict(zip(keys, row)) for row in rows
                if datetime.fromisoformat(row[5]) + timedelta(seconds=interval) <= cutoff]

    def coverage(self, instrument: str, source: str, interval: int, *,
                 start: datetime, end: datetime, as_of: datetime) -> dict:
        """Report internal gaps only, without assuming calendar closure rules."""
        rows = self.query(instrument, source, interval, start=start, end=end, as_of=as_of)
        times = [datetime.fromisoformat(r["open_ts"]) for r in rows]
        gaps = []
        for a, b in zip(times, times[1:]):
            seconds = (b - a).total_seconds()
            if seconds != interval:
                gaps.append({"previous": _iso(a), "next": _iso(b),
                             "elapsed_seconds": seconds,
                             "missing_intervals_estimate": max(0, math.ceil(seconds / interval) - 1),
                             "calendar_status": "UNKNOWN"})
        return {"instrument_id": instrument, "source": source, "interval_seconds": interval,
                "count": len(rows), "first_open_ts": rows[0]["open_ts"] if rows else None,
                "last_open_ts": rows[-1]["open_ts"] if rows else None, "internal_gaps": gaps,
                "note": "Gaps require calendar review; boundary coverage and market closures are not inferred."}

    def checkpoint(self, instrument: str, source: str, interval: int):
        with self._lock:
            row = self._conn.execute("SELECT newest_open_ts,updated_ts FROM acquisition_checkpoints WHERE instrument_id=? AND source=? AND interval_seconds=?", (instrument, source, interval)).fetchone()
        return {"newest_open_ts": row[0], "updated_ts": row[1]} if row else None

    def recent_attempts(self, limit: int = 50) -> list:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be 1..1000")
        with self._lock:
            rows = self._conn.execute("SELECT id,attempted_ts,instrument_id,source,interval_seconds,status,detail FROM acquisition_attempts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        keys = ("id", "attempted_ts", "instrument_id", "source", "interval_seconds", "status", "detail")
        return [dict(zip(keys, row)) for row in rows]

    def backup(self, destination: str | Path):
        """SQLite online backup API: consistent snapshot, not raw file copy."""
        dest = str(destination)
        if dest == ":memory:" or (self.path != ":memory:" and Path(dest).resolve() == Path(self.path).resolve()):
            raise ValueError("backup requires a different file path")
        with self._lock:
            target = sqlite3.connect(dest)
            try:
                self._conn.backup(target)
                if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("backup integrity check failed")
            finally:
                target.close()
