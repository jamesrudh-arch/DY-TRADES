"""Historical market-intelligence datasets (Phase 4 §2).

Point-in-time correct builders over canonical bars:
- as_of slicing (never include bars after the decision time)
- multi-timeframe resampling (correct OHLCV aggregation)
- session filtering (exchange-hours aware, using instrument master)
- corporate-action split adjustment (back-adjustment from action list)
- futures roll back-adjustment (ratio method on roll dates)
- funding history accrual series for perps
- regime history (point-in-time regime per bar)
Point-in-time builds require a declared bar interval; action metadata must be
known by the cutoff. This module does not address universe survivorship bias.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from . import instruments as inst_mod
from .market_data import Bar
from .real_data import lineage_hash


def as_of(bars: List[Bar], ts: datetime) -> List[Bar]:
    """Bars with bar-ts <= ts (point-in-time cutoff)."""
    return [b for b in bars if b.ts <= ts]


def resample(bars: List[Bar], factor: int) -> List[Bar]:
    """Aggregate every `factor` consecutive bars into one (OHLCV correct)."""
    if factor < 1:
        raise ValueError("factor must be >= 1")
    out = []
    for i in range(0, len(bars) - factor + 1, factor):
        chunk = bars[i:i + factor]
        out.append(Bar(instrument_id=chunk[0].instrument_id, ts=chunk[-1].ts,
                       open=chunk[0].open, high=max(b.high for b in chunk),
                       low=min(b.low for b in chunk), close=chunk[-1].close,
                       volume=sum(b.volume for b in chunk), seq=chunk[0].seq,
                       source=chunk[0].source))
    return out


def session_filter(bars: List[Bar], instrument_id: str) -> List[Bar]:
    inst = inst_mod.get(instrument_id)
    return [b for b in bars if inst.is_open_at(b.ts)]


def adjust_splits(bars: List[Bar], actions: List[dict]) -> List[Bar]:
    """Back-adjust prices for splits: actions=[{date:'YYYY-MM-DD', ratio:2.0}]
    meaning 2-for-1. Bars before the ex-date are divided by the cumulative
    product of ratios on/after their date. Volumes scale inversely."""
    if not actions:
        return list(bars)
    out = []
    for b in bars:
        factor = 1.0
        for a in actions:
            ex = datetime.fromisoformat(a["date"]).replace(tzinfo=timezone.utc)
            if b.ts < ex:
                factor *= float(a["ratio"])
        out.append(Bar(b.instrument_id, b.ts, b.open / factor, b.high / factor,
                       b.low / factor, b.close / factor, b.volume * factor,
                       b.seq, b.source))
    return out


def roll_adjust(bars: List[Bar], rolls: List[dict]) -> List[Bar]:
    """Futures ratio back-adjustment: rolls=[{date, old_close, new_close}].
    Historical bars before each roll are scaled by new/old so the series is
    continuous; the adjustment is documented, never hidden."""
    if not rolls:
        return list(bars)
    out = []
    for b in bars:
        factor = 1.0
        for r in rolls:
            rd = datetime.fromisoformat(r["date"]).replace(tzinfo=timezone.utc)
            if b.ts < rd and r["old_close"]:
                factor *= float(r["new_close"]) / float(r["old_close"])
        out.append(Bar(b.instrument_id, b.ts, b.open * factor, b.high * factor,
                       b.low * factor, b.close * factor, b.volume, b.seq, b.source))
    return out


def funding_history(bars: List[Bar], qty: float, funding_rates_bps: List[float],
                    bars_per_funding: int = 8) -> List[dict]:
    """Accrue a funding series: every `bars_per_funding` bars, longs pay
    qty*close*rate (sign-aware). Returns per-period records + cumulative."""
    inst = inst_mod.get(bars[0].instrument_id) if bars else None
    records, cum = [], 0.0
    for i, rate in enumerate(funding_rates_bps):
        idx = (i + 1) * bars_per_funding - 1
        if idx >= len(bars) or inst is None:
            break
        amt = -qty * bars[idx].close * inst.contract_multiplier * rate / 10_000.0
        cum += amt
        records.append({"period": i, "ts": bars[idx].ts.isoformat(),
                        "funding_rate_bps": rate, "cash_flow": round(amt, 4),
                        "cumulative": round(cum, 4)})
    return records


def regime_history(bars: List[Bar]) -> List[dict]:
    """Point-in-time regime label per bar (uses only bars up to that bar)."""
    from .verification import classify_regime
    out = []
    for t in range(len(bars)):
        if t < 60:
            regime = "UNKNOWN"
        else:
            regime = classify_regime(bars[: t + 1])["regime"]
        out.append({"idx": t, "ts": bars[t].ts.isoformat(), "regime": regime})
    return out


class HistoricalDataset:
    """A reproducible, point-in-time dataset view with lineage."""

    def __init__(self, instrument_id: str, bars: List[Bar], label: str):
        self.instrument_id = instrument_id
        self.bars = bars
        self.label = label
        self.lineage = lineage_hash(bars)

    @classmethod
    def build(cls, instrument_id: str, bars: List[Bar], *, as_of_ts: Optional[datetime] = None,
              resample_factor: int = 1, session_only: bool = False,
              splits: Optional[List[dict]] = None, rolls: Optional[List[dict]] = None,
              bar_interval_seconds: int = 3600) -> "HistoricalDataset":
        data = list(bars)
        if as_of_ts is not None:
            if as_of_ts.tzinfo is None or bar_interval_seconds <= 0:
                raise ValueError("as_of must be timezone-aware and bar interval positive")
            data = as_of(data, as_of_ts - timedelta(seconds=bar_interval_seconds))
            # Never use a future action or one whose availability is unknown.
            def available(action):
                if not action.get("known_at"):
                    return False
                known = datetime.fromisoformat(action["known_at"])
                if known.tzinfo is None:
                    raise ValueError("known_at must be timezone-aware")
                ex = datetime.fromisoformat(action["date"]).replace(tzinfo=timezone.utc)
                return known <= as_of_ts and ex <= as_of_ts
            splits = [a for a in (splits or []) if available(a)]
            rolls = [a for a in (rolls or []) if available(a)]
        if splits:
            data = adjust_splits(data, splits)
        if rolls:
            data = roll_adjust(data, rolls)
        if session_only:
            data = session_filter(data, instrument_id)
        if resample_factor > 1:
            data = resample(data, resample_factor)
        label = bars[0].source if bars else "UNKNOWN"
        return cls(instrument_id, data, label)

    def summary(self) -> dict:
        return {"instrument_id": self.instrument_id, "label": self.label,
                "n_bars": len(self.bars), "lineage": self.lineage,
                "first_ts": self.bars[0].ts.isoformat() if self.bars else None,
                "last_ts": self.bars[-1].ts.isoformat() if self.bars else None,
                "timeframe_bars": len(self.bars)}
