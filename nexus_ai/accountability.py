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
from datetime import datetime, timedelta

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
                    if datetime.fromisoformat(row[5]) > cutoff or datetime.fromisoformat(row[4]) + timedelta(seconds=row[3]) > cutoff:
                        raise HistoryError("information not available at prediction time")
                    found.append((oid, row))
                entry = next(r for oid, r in found if oid == entry_observation_id)
                if entry[0] != instrument_id:
                    raise HistoryError("entry instrument mismatch")
                if at >= datetime.fromisoformat(entry[4]) + timedelta(seconds=2 * entry[3]):
                    raise HistoryError("entry bar is too old for this fixed-interval evaluator")
                if entry[2] != "SYNTHETIC_REPLAY" and any(r[2] == "SYNTHETIC_REPLAY" for _, r in found):
                    raise HistoryError("synthetic evidence cannot be mixed into market forecast")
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

    def get(self, prediction_id: str) -> dict:
        with self.history._lock:
            conn = self.history._conn
            p = conn.execute("SELECT payload FROM archived_predictions WHERE prediction_id=?", (prediction_id,)).fetchone()
            r = conn.execute("SELECT payload FROM archived_prediction_resolutions WHERE prediction_id=?", (prediction_id,)).fetchone()
        if not p:
            raise KeyError(prediction_id)
        return {"prediction": json.loads(p[0]), "resolution": json.loads(r[0]) if r else None}

    def list(self, limit: int = 1000) -> list:
        if not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit must be 1..10000")
        with self.history._lock:
            rows = self.history._conn.execute("""SELECT p.payload,r.payload FROM archived_predictions p
                LEFT JOIN archived_prediction_resolutions r ON p.prediction_id=r.prediction_id
                ORDER BY p.prediction_ts DESC, p.prediction_id DESC LIMIT ?""", (limit,)).fetchall()
        return [{"prediction": json.loads(p), "resolution": json.loads(r) if r else None} for p, r in rows]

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
                    conn.commit()
                    return {"status": "ALREADY_RESOLVED", "resolution": json.loads(existing[0])}
                forecast_ts = datetime.fromisoformat(p["prediction_ts"])
                entry_ts = datetime.fromisoformat(p["entry_open_ts"])
                interval, horizon = p["interval_seconds"], p["horizon_bars"]
                # Evaluate only bars whose open is at or after the forecast;
                # a forecast issued after the next bar opens cannot use it.
                first_offset = max(1, math.ceil((forecast_ts - entry_ts).total_seconds() / interval))
                final_close = entry_ts + timedelta(seconds=interval * (first_offset + horizon))
                if now < forecast_ts or now < final_close:
                    conn.commit()
                    return {"status": "UNRESOLVED", "reason": "HORIZON_INCOMPLETE"}
                future = []
                for i in range(first_offset, first_offset + horizon):
                    ts = entry_ts + timedelta(seconds=interval * i)
                    row = conn.execute("""SELECT observation_id,classification,received_ts,close FROM historical_bars
                        WHERE instrument_id=? AND source=? AND interval_seconds=? AND open_ts=?""",
                        (p["instrument_id"], p["source"], interval, _iso(ts))).fetchone()
                    if (row is None or row[1] != p["classification"] or
                        datetime.fromisoformat(row[2]) < forecast_ts or datetime.fromisoformat(row[2]) > now):
                        conn.commit()
                        return {"status": "UNRESOLVED", "reason": "MISSING_OR_UNAVAILABLE_OUTCOME_BAR", "required_open_ts": _iso(ts)}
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
