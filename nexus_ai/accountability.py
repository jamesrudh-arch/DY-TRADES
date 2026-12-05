"""Archive-linked, append-only prediction evaluation foundation.

Separate from the legacy prediction ledger; this does not automatically create
forecasts, establish independent model validation, or prove provider identity.
A forecast references the immutable observations available at its decision
time. Resolution uses subsequently received, same-source closed bars already
in the historical archive. Missing/ambiguous calendar periods remain open.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone

from . import instruments
from .history_store import HistoryStore, HistoryError, _iso, _utc

SCHEMA = """
CREATE TABLE IF NOT EXISTS archived_predictions (
 prediction_id TEXT PRIMARY KEY,
 prediction_ts TEXT NOT NULL,
 instrument_id TEXT NOT NULL,
 entry_observation_id TEXT NOT NULL,
 payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS archived_prediction_resolutions (
 prediction_id TEXT PRIMARY KEY,
 resolved_ts TEXT NOT NULL,
 payload TEXT NOT NULL,
 FOREIGN KEY (prediction_id) REFERENCES archived_predictions(prediction_id)
);
CREATE TABLE IF NOT EXISTS archived_resolution_attempts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, prediction_id TEXT NOT NULL,
 attempted_ts TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS resolution_attempts_no_update BEFORE UPDATE ON archived_resolution_attempts
BEGIN SELECT RAISE(ABORT, 'resolution attempts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS resolution_attempts_no_delete BEFORE DELETE ON archived_resolution_attempts
BEGIN SELECT RAISE(ABORT, 'resolution attempts are append-only'); END;
CREATE TABLE IF NOT EXISTS archived_prediction_reevaluations (
 reevaluation_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL,
 reviewed_ts TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS reevaluations_no_update BEFORE UPDATE ON archived_prediction_reevaluations
BEGIN SELECT RAISE(ABORT, 'reevaluations are append-only'); END;
CREATE TRIGGER IF NOT EXISTS reevaluations_no_delete BEFORE DELETE ON archived_prediction_reevaluations
BEGIN SELECT RAISE(ABORT, 'reevaluations are append-only'); END;
CREATE TRIGGER IF NOT EXISTS archived_predictions_no_update BEFORE UPDATE ON archived_predictions
BEGIN SELECT RAISE(ABORT, 'predictions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS archived_predictions_no_delete BEFORE DELETE ON archived_predictions
BEGIN SELECT RAISE(ABORT, 'predictions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS archived_resolutions_no_update BEFORE UPDATE ON archived_prediction_resolutions
BEGIN SELECT RAISE(ABORT, 'resolutions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS archived_resolutions_no_delete BEFORE DELETE ON archived_prediction_resolutions
BEGIN SELECT RAISE(ABORT, 'resolutions are append-only'); END;
"""


class PredictionLedger:
    def __init__(self, history: HistoryStore):
        self.history = history
        with history._lock:
            history._conn.executescript(SCHEMA)
            history._conn.commit()

    def create(self, *, prediction_id: str, prediction_ts: datetime,
               instrument_id: str, entry_observation_id: str,
               observation_ids: list, horizon_bars: int, direction: str,
               probability: float, expected_movement_bps: float, model_version: str,
               evidence: list, contradictory_evidence: list, regime: str,
               observation_cutoff: datetime = None, strategy_id: str = "UNSPECIFIED",
               confidence=None, uncertainty=None, market_conditions=None) -> dict:
        at = _utc(prediction_ts)
        cutoff = _utc(observation_cutoff or prediction_ts)
        if cutoff > at:
            raise HistoryError("observation cutoff exceeds prediction time")
        if not prediction_id or not model_version or not isinstance(regime, str) or not regime:
            raise HistoryError("prediction id, model version and regime required")
        if direction not in ("BUY", "SELL") or isinstance(horizon_bars, bool) or not isinstance(horizon_bars, int) or not 1 <= horizon_bars <= 10000:
            raise HistoryError("invalid direction or horizon")
        if (not isinstance(probability, (int, float)) or not math.isfinite(probability) or not 0 <= probability <= 1 or
            not isinstance(expected_movement_bps, (int, float)) or not math.isfinite(expected_movement_bps)):
            raise HistoryError("invalid probability or expected movement")
        if not isinstance(evidence, list) or not isinstance(contradictory_evidence, list):
            raise HistoryError("evidence and contradictory evidence must be lists")
        if not isinstance(observation_ids, list) or not observation_ids or len(set(observation_ids)) != len(observation_ids) or entry_observation_id not in observation_ids:
            raise HistoryError("unique information-set IDs including entry required")
        try:
            asset_class = instruments.get(instrument_id).asset_class
        except KeyError as exc:
            raise HistoryError("unknown instrument") from exc
        h = self.history
        with h._lock:
            try:
                h._conn.execute("BEGIN IMMEDIATE")
                found = []
                for oid in observation_ids:
                    row = h._conn.execute("SELECT instrument_id,source,classification,interval_seconds,open_ts,received_ts,close FROM historical_bars WHERE observation_id=?", (oid,)).fetchone()
                    if not row:
                        raise HistoryError("unknown information-set observation")
                    conflict = h._conn.execute("SELECT 1 FROM historical_conflicts WHERE original_observation_id=? AND observed_ts<=? LIMIT 1", (oid, _iso(cutoff))).fetchone()
                    if conflict:
                        raise HistoryError("information-set observation has a recorded conflict")
                    if datetime.fromisoformat(row[5]) > cutoff or datetime.fromisoformat(row[4]) + timedelta(seconds=row[3]) > cutoff:
                        raise HistoryError("information not available at prediction time")
                    found.append((oid, row))
                entry = next(r for oid, r in found if oid == entry_observation_id)
                if entry[0] != instrument_id:
                    raise HistoryError("entry instrument mismatch")
                if at >= datetime.fromisoformat(entry[4]) + timedelta(seconds=2 * entry[3]):
                    raise HistoryError("entry bar is too old for this fixed-interval evaluator")
                if any(r[0:4] != entry[0:4] for _, r in found):
                    raise HistoryError("information set must use one instrument, source, classification and interval")
                if any(r[4] > entry[4] for _, r in found):
                    raise HistoryError("entry must be the latest information-set observation")
                payload = {"prediction_id": prediction_id, "prediction_ts": _iso(at),
                           "instrument_id": instrument_id, "asset_class": asset_class,
                           "observation_cutoff": _iso(cutoff), "strategy_id": strategy_id,
                           "confidence": confidence, "uncertainty": uncertainty,
                           "market_conditions": market_conditions, "initial_status": "OPEN",
                           "entry_observation_id": entry_observation_id, "observation_ids": list(observation_ids),
                           "entry_open_ts": entry[4], "entry_close": entry[6],
                           "source": entry[1], "classification": entry[2], "interval_seconds": entry[3],
                           "horizon_bars": horizon_bars, "direction": direction, "probability_of_direction": probability,
                           "expected_movement_bps": expected_movement_bps, "model_version": model_version,
                           "evidence": evidence, "contradictory_evidence": contradictory_evidence, "regime": regime}
                raw = json.dumps(payload, sort_keys=True, allow_nan=False, separators=(",", ":"))
                h._conn.execute("INSERT INTO archived_predictions VALUES(?,?,?,?,?)",
                               (prediction_id, _iso(at), instrument_id, entry_observation_id, raw))
                h._conn.commit()
                return payload
            except Exception:
                h._conn.rollback()
                raise

    def _view(self, p: dict, r: dict | None, *, now: datetime = None) -> dict:
        ids = set(p.get("observation_ids") or []) | set((r or {}).get("outcome_observation_ids") or [])
        conflicts = []
        cutoff = _iso(now or datetime.now(timezone.utc))
        values = sorted(ids)
        for start in range(0, len(values), 900):
            batch = values[start:start+900]
            placeholders = ','.join('?' for _ in batch)
            rows = self.history._conn.execute("""SELECT original_observation_id, conflicting_observation_id,
                open_ts, observed_ts FROM historical_conflicts WHERE original_observation_id IN (""" + placeholders + ") AND observed_ts<=?",
                (*batch, cutoff)).fetchall()
            conflicts.extend(dict(zip(("original_observation_id", "conflicting_observation_id", "open_ts", "observed_ts"), row)) for row in rows)
        return {"prediction": p, "resolution": r, "status": "DISPUTED" if conflicts else "RESOLVED" if r else "OPEN",
                "conflicts": conflicts}

    def get(self, prediction_id: str) -> dict:
        with self.history._lock:
            conn = self.history._conn
            p = conn.execute("SELECT payload FROM archived_predictions WHERE prediction_id=?", (prediction_id,)).fetchone()
            r = conn.execute("SELECT payload FROM archived_prediction_resolutions WHERE prediction_id=?", (prediction_id,)).fetchone()
            if not p:
                raise KeyError(prediction_id)
            return self._view(json.loads(p[0]), json.loads(r[0]) if r else None)

    def list(self, limit: int = 1000) -> list:
        if not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit must be 1..10000")
        with self.history._lock:
            rows = self.history._conn.execute("""SELECT p.payload,r.payload FROM archived_predictions p
                LEFT JOIN archived_prediction_resolutions r ON p.prediction_id=r.prediction_id
                ORDER BY p.prediction_ts DESC, p.prediction_id DESC LIMIT ?""", (limit,)).fetchall()
            return [self._view(json.loads(p), json.loads(r) if r else None) for p, r in rows]

    def resolve(self, prediction_id: str, *, now: datetime) -> dict:
        """Resolve once from closed matching bars received after the forecast.

        This strict continuous-interval policy does not interpret exchange
        calendars, halts or delistings: any gap stays unresolved. Returns IDs
        and methodology so a synthetic outcome cannot be mistaken for live.
        """
        now = _utc(now)
        h = self.history
        with h._lock:
            try:
                h._conn.execute("BEGIN IMMEDIATE")
                conn = h._conn
                row = conn.execute("SELECT payload FROM archived_predictions WHERE prediction_id=?", (prediction_id,)).fetchone()
                if not row:
                    raise KeyError(prediction_id)
                p = json.loads(row[0])
                existing = conn.execute("SELECT payload FROM archived_prediction_resolutions WHERE prediction_id=?", (prediction_id,)).fetchone()
                if existing:
                    previous = json.loads(existing[0])
                    view = self._view(p, previous, now=now)
                    conn.commit()
                    if view["status"] == "DISPUTED":
                        return {"status": "DISPUTED", "resolution": previous, "conflicts": view["conflicts"]}
                    return {"status": "ALREADY_RESOLVED", "resolution": previous}
                forecast_ts = datetime.fromisoformat(p["prediction_ts"])
                entry_ts = datetime.fromisoformat(p["entry_open_ts"])
                interval, horizon = p["interval_seconds"], p["horizon_bars"]
                if p["instrument_id"] not in ("BTCUSDT.SPOT", "ETHUSDT.SPOT") or interval != 3600:
                    conn.commit()
                    return {"status": "UNRESOLVED", "reason": "UNSUPPORTED_MARKET_CALENDAR"}
                # Evaluate only bars whose open is at or after the forecast;
                # a forecast issued after the next bar opens cannot use it.
                first_offset = max(1, math.ceil((forecast_ts - entry_ts).total_seconds() / interval))
                final_close = entry_ts + timedelta(seconds=interval * (first_offset + horizon))
                if now < forecast_ts or now < final_close:
                    conn.commit()
                    return {"status": "UNRESOLVED", "reason": "HORIZON_INCOMPLETE"}
                for oid in p["observation_ids"]:
                    if conn.execute("SELECT 1 FROM historical_conflicts WHERE original_observation_id=? AND observed_ts<=? LIMIT 1", (oid, _iso(now))).fetchone():
                        conn.commit()
                        return {"status": "UNRESOLVED", "reason": "CONFLICTING_INFORMATION_SET", "observation_id": oid}
                future = []
                for i in range(first_offset, first_offset + horizon):
                    ts = entry_ts + timedelta(seconds=interval * i)
                    row = conn.execute("""SELECT observation_id,classification,received_ts,close,volume FROM historical_bars
                        WHERE instrument_id=? AND source=? AND interval_seconds=? AND open_ts=?""",
                        (p["instrument_id"], p["source"], interval, _iso(ts))).fetchone()
                    if row and conn.execute("SELECT 1 FROM historical_conflicts WHERE original_observation_id=? AND observed_ts<=? LIMIT 1", (row[0], _iso(now))).fetchone():
                        conn.commit()
                        return {"status": "UNRESOLVED", "reason": "CONFLICTING_OUTCOME_OBSERVATION", "required_open_ts": _iso(ts)}
                    if (row is None or row[1] != p["classification"] or
                        datetime.fromisoformat(row[2]) < forecast_ts or datetime.fromisoformat(row[2]) > now):
                        conn.commit()
                        return {"status": "UNRESOLVED", "reason": "MISSING_OR_UNAVAILABLE_OUTCOME_BAR", "required_open_ts": _iso(ts)}
                    if row[4] <= 0:
                        conn.commit()
                        return {"status": "UNRESOLVED", "reason": "ZERO_VOLUME_OR_UNVERIFIED_HALT", "required_open_ts": _iso(ts)}
                    future.append(row)
                exit_price = future[-1][3]
                if exit_price == p["entry_close"]:
                    conn.commit()
                    return {"status": "UNRESOLVED", "reason": "FLAT_OUTCOME"}
                observed_direction = "BUY" if exit_price > p["entry_close"] else "SELL"
                resolution = {"outcome_direction": observed_direction, "correct": observed_direction == p["direction"],
                              "exit_close": exit_price, "resolved_ts": _iso(now), "source": p["source"],
                              "classification": p["classification"], "outcome_observation_ids": [r[0] for r in future],
                              "outcome_open_timestamps": [_iso(entry_ts + timedelta(seconds=interval*i)) for i in range(first_offset, first_offset+horizon)],
                              "outcome_received_timestamps": [r[2] for r in future],
                              "data_completeness": "CONTIGUOUS_FIXED_INTERVAL",
                              "validation": "SOURCE_INSTRUMENT_TIMESTAMP_CLASSIFICATION_CHECKED",
                              "resolver_version": "archive-fixed-interval@1",
                              "methodology": "exit close versus recorded entry close; sequential same-source bars opened and received no earlier than forecast"}
                conn.execute("INSERT INTO archived_prediction_resolutions VALUES(?,?,?)", (prediction_id, _iso(now), json.dumps(resolution, sort_keys=True)))
                conn.commit()
                return {"status": "RESOLVED", "resolution": resolution}
            except Exception:
                h._conn.rollback()
                raise

    def reevaluate_manual(self, prediction_id: str, correction_ids: list, *,
                          reviewer: str, reason: str, now: datetime) -> dict:
        """Append a manual, non-scoring re-evaluation without rewriting outcome.

        Direct trusted operator invocation only; no network/API exposure. It
        does not attest source identity and never changes primary performance.
        """
        import hashlib
        now = _utc(now)
        if not reviewer or not reason or not correction_ids or len(set(correction_ids)) != len(correction_ids):
            raise HistoryError("reviewer, reason and unique corrections required")
        h = self.history
        with h._lock:
            try:
                h._conn.execute("BEGIN IMMEDIATE")
                pred = h._conn.execute("SELECT payload FROM archived_predictions WHERE prediction_id=?", (prediction_id,)).fetchone()
                outcome = h._conn.execute("SELECT payload FROM archived_prediction_resolutions WHERE prediction_id=?", (prediction_id,)).fetchone()
                if not pred or not outcome:
                    raise HistoryError("an original resolved forecast is required")
                p, r = json.loads(pred[0]), json.loads(outcome[0])
                if now < datetime.fromisoformat(r['resolved_ts']):
                    raise HistoryError("review precedes original resolution")
                corrections = []
                for cid in correction_ids:
                    row = h._conn.execute("SELECT original_observation_id,recorded_ts,payload FROM historical_manual_corrections WHERE correction_id=?", (cid,)).fetchone()
                    if not row or row[0] not in r['outcome_observation_ids'] or datetime.fromisoformat(row[1]) > now:
                        raise HistoryError("invalid or unavailable outcome correction")
                    corrections.append((cid,row[0],json.loads(row[2])))
                if len({row[1] for row in corrections}) != len(corrections):
                    raise HistoryError("multiple corrections for same observation")
                result = self._view(p, r, now=now)
                corrected_originals = {row[1] for row in corrections}
                # Do not imply that a corrected outcome fixes disputed inputs.
                if any(c['original_observation_id'] not in corrected_originals for c in result['conflicts']):
                    raise HistoryError("other conflicts remain unreviewed")
                exit_close = r['exit_close']
                for _, oid, data in corrections:
                    if oid == r['outcome_observation_ids'][-1]:
                        exit_close = data['close']
                side = None if exit_close == p['entry_close'] else ('BUY' if exit_close > p['entry_close'] else 'SELL')
                rid = hashlib.sha256((prediction_id + '|' + '|'.join(sorted(correction_ids))).encode()).hexdigest()
                payload = {"reevaluation_id": rid, "prediction_id": prediction_id,
                           "classification": "MANUAL_REVIEW_ONLY", "correction_ids": sorted(correction_ids),
                           "reviewer": reviewer, "reason": reason, "reviewed_ts": _iso(now),
                           "exit_close": exit_close, "outcome_direction": side,
                           "correct": (side == p['direction']) if side else None,
                           "note": "Diagnostic only: original resolution retained and primary metrics unchanged."}
                h._conn.execute("INSERT OR IGNORE INTO archived_prediction_reevaluations VALUES(?,?,?,?)",
                               (rid, prediction_id, _iso(now), json.dumps(payload, sort_keys=True)))
                stored = h._conn.execute("SELECT payload FROM archived_prediction_reevaluations WHERE reevaluation_id=?", (rid,)).fetchone()
                h._conn.commit()
                return json.loads(stored[0])
            except Exception:
                h._conn.rollback()
                raise

    def resolve_pending(self, *, now: datetime, limit: int = 1000, after_rowid: int = 0) -> dict:
        """Bounded, resumable scan of open forecasts. Does not accept bars."""
        now = _utc(now)
        if not isinstance(limit, int) or not 1 <= limit <= 10000 or not isinstance(after_rowid, int) or after_rowid < 0:
            raise ValueError("invalid resolution scan bounds")
        h = self.history
        with h._lock:
            rows = h._conn.execute("""SELECT p.rowid,p.prediction_id FROM archived_predictions p
                LEFT JOIN archived_prediction_resolutions r ON p.prediction_id=r.prediction_id
                WHERE r.prediction_id IS NULL AND p.rowid>? ORDER BY p.rowid LIMIT ?""",
                (after_rowid, limit+1)).fetchall()
        more = len(rows) > limit
        rows = rows[:limit]
        results = []
        for _, pred_id in rows:
            try:
                result = self.resolve(pred_id, now=now)
            except Exception as exc:
                result = {"status": "ERROR", "reason": type(exc).__name__}
            with h._lock, h._conn:
                h._conn.execute("INSERT INTO archived_resolution_attempts(prediction_id,attempted_ts,status,reason) VALUES(?,?,?,?)",
                    (pred_id, _iso(now), result['status'], result.get('reason', '')))
            results.append({"prediction_id": pred_id, **result})
        return {"results": results, "scanned": len(rows), "has_more": more,
                "next_rowid": rows[-1][0] if more and rows else 0,
                "note": "Only archived bars are used; incomplete or unsupported windows stay open."}
