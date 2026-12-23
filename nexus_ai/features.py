"""Point-in-time features. Features at index t use ONLY bars[0..t].

This is the leakage firewall: appending future bars must never change a
past feature value (asserted in tests).
"""
from __future__ import annotations

import math
from typing import List, Sequence

from .market_data import Bar


def _sma(values: Sequence[float], n: int):
    if len(values) < n:
        return None
    return sum(values[-n:]) / n


def _stdev(values: Sequence[float]):
    if len(values) < 2:
        return None
    m = sum(values) / len(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def features_at(bars: List[Bar], t: int) -> dict:
    """Features computed strictly from bars[:t+1]."""
    window = bars[: t + 1]
    closes = [b.close for b in window]
    rets = [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes))]
    sma_fast = _sma(closes, 5)
    sma_slow = _sma(closes, 20)
    mom_5 = (closes[-1] / closes[-6] - 1.0) if len(closes) >= 6 else None
    mom_20 = (closes[-1] / closes[-21] - 1.0) if len(closes) >= 21 else None
    vol = _stdev(rets[-20:]) if len(rets) >= 2 else None
    return {
        "as_of": window[-1].ts.isoformat(),
        "bar_index": t,
        "n_bars": len(window),
        "close": closes[-1],
        "sma_fast_5": sma_fast,
        "sma_slow_20": sma_slow,
        "momentum_5_bps": (mom_5 * 10_000 if mom_5 is not None else None),
        "momentum_20_bps": (mom_20 * 10_000 if mom_20 is not None else None),
        "volatility_20_bps": (vol * 10_000 if vol is not None else None),
        "volume_last": window[-1].volume,
    }
