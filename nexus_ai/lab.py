"""Strategy laboratory (Phase 2): parameter sensitivity, regime splits,
stress tests, benchmark comparison and drift detection.

Every lab run is an experiment: callers log it via Store.save_experiment so
the multiple-testing counter grows with every trial — reporting only the
best run is structurally discouraged.
"""
from __future__ import annotations

import math
from typing import List

from .backtest import run_backtest
from .market_data import Bar


def parameter_sensitivity(bars: List[Bar], instrument_id: str,
                          thresholds=(15.0, 30.0, 60.0, 120.0),
                          hold_bars_list=(5, 20)) -> dict:
    results = []
    for th in thresholds:
        for hb in hold_bars_list:
            r = run_backtest(bars, instrument_id, threshold_bps=th, hold_bars=hb)
            results.append({"threshold_bps": th, "hold_bars": hb,
                            "n_trades": r["n_trades"],
                            "net_pnl": r["pnl_summary_net_of_costs"]["net_pnl"],
                            "expectancy": r["pnl_summary_net_of_costs"]["expectancy_per_trade"]})
    pnls = [r["net_pnl"] for r in results if r["net_pnl"] is not None]
    return {"results": results, "n_trials": len(results),
            "best_net_pnl": max(pnls) if pnls else None,
            "warning": "Best-of-N is biased upward by selection. Report the full "
                       "grid (as here) and require out-of-sample confirmation.",
            "multiple_testing_trials_added": len(results)}


def regime_split(bars: List[Bar], instrument_id: str) -> dict:
    """Performance by volatility tercile of signal bars (lab trades only)."""
    from .features import features_at
    from .verification import classify_regime
    r = run_backtest(bars, instrument_id)
    buckets = {}
    for t in r["trades"]:
        f = features_at(bars, t["signal_idx"])
        vol = f["volatility_20_bps"] or 0
        regime = classify_regime(bars[: t["signal_idx"] + 1])["regime"]
        b = buckets.setdefault(regime, {"n": 0, "net_pnl": 0.0})
        b["n"] += 1; b["net_pnl"] = round(b["net_pnl"] + t["pnl"], 4)
    return {"by_regime": buckets, "total_trades": r["n_trades"],
            "note": "Regime at signal time only (point-in-time)."}


def stress_backtest(bars: List[Bar], instrument_id: str) -> dict:
    base = run_backtest(bars, instrument_id, cost_bps=6.0)
    stressed = run_backtest(bars, instrument_id, cost_bps=30.0)  # 5x costs
    return {
        "base_costs": {"cost_bps": 6.0, "net_pnl": base["pnl_summary_net_of_costs"]["net_pnl"],
                       "n_trades": base["n_trades"]},
        "stress_5x_costs": {"cost_bps": 30.0,
                            "net_pnl": stressed["pnl_summary_net_of_costs"]["net_pnl"],
                            "n_trades": stressed["n_trades"]},
        "cost_drag": round((base["pnl_summary_net_of_costs"]["net_pnl"] or 0) -
                           (stressed["pnl_summary_net_of_costs"]["net_pnl"] or 0), 4),
        "note": "Cost-stress only. Gap/outage stresses belong in paper-engine failure tests."}


def benchmark_buy_hold(bars: List[Bar]) -> dict:
    if len(bars) < 2:
        return {"n_bars": len(bars)}
    ret = bars[-1].close / bars[0].close - 1.0
    return {"buy_hold_return_pct": round(ret * 100, 4), "n_bars": len(bars),
            "note": "Passive benchmark over the same window; strategy must beat it net of costs to add value."}


def drift_check(bars: List[Bar], baseline_n: int = 60) -> dict:
    """Compare recent-window return/vol distribution vs baseline (mean-shift z)."""
    if len(bars) < baseline_n + 20:
        return {"drift": "INSUFFICIENT_DATA", "n_bars": len(bars)}
    c = [b.close for b in bars]
    rets = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    base, recent = rets[:baseline_n], rets[-20:]
    def stats(x):
        m = sum(x) / len(x)
        sd = (sum((v - m) ** 2 for v in x) / max(len(x) - 1, 1)) ** 0.5
        return m, sd
    mb, sb = stats(base); mr, sr = stats(recent)
    pooled = math.sqrt((sb ** 2 + sr ** 2) / 2) or 1e-12
    z_mean = abs(mr - mb) / (pooled / math.sqrt(len(recent)))
    vol_ratio = (sr / sb) if sb else 1.0
    drifted = z_mean > 2.5 or vol_ratio > 2.0 or vol_ratio < 0.5
    return {"drift": "DETECTED" if drifted else "NONE",
            "mean_shift_z": round(z_mean, 2), "vol_ratio_recent_vs_base": round(vol_ratio, 2),
            "baseline_mean_bps": round(mb * 10_000, 1), "recent_mean_bps": round(mr * 10_000, 1),
            "action_if_detected": "suspend champion promotion; re-validate out-of-sample before trusting"}
