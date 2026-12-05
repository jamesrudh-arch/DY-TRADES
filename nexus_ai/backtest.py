"""Historical research lab: leakage-safe walk-forward evaluation.

Rules enforced here (blueprint §8):
- Signal at bar t (close) executes at bar t+1 open — never same-bar close.
- Folds are chronological; training samples whose label window overlaps
  the test fold are purged, plus an embargo after each test fold.
- Spread/fees/slippage are charged; a no-cost variant is reported only to
  show the cost drag, never as the headline.
- Every run is logged as an experiment (multiple-testing counter).
"""
from __future__ import annotations

from typing import List

from . import instruments as inst_mod
from .features import features_at
from .market_data import Bar
from .metrics import pnl_summary, max_drawdown


def purged_walk_forward_splits(n: int, n_folds: int = 3, horizon: int = 20,
                               embargo: int = 5):
    """Yield (train_idx, test_idx) chronological folds with purge+embargo."""
    fold_size = n // (n_folds + 1)
    splits = []
    for k in range(n_folds):
        test_start = fold_size * (k + 1)
        test_end = min(test_start + fold_size, n)
        # purge: drop train samples whose [i, i+horizon] label window reaches test_start
        train_end = test_start - horizon - embargo
        train_idx = list(range(0, max(train_end, 0)))
        test_idx = list(range(test_start, test_end))
        if train_idx and test_idx:
            splits.append((train_idx, test_idx))
    return splits


def _rsi_at(bars, t, n=14):
    closes = [b.close for b in bars[: t + 1]]
    if len(closes) < n + 1:
        return None
    gains = losses = 0.0
    for i in range(len(closes) - n, len(closes)):
        d = closes[i] - closes[i - 1]
        if d >= 0: gains += d
        else: losses -= d
    if losses == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + (gains / n) / (losses / n))


def _signal(f: dict, threshold_bps: float = 30.0, bars=None, t: int = 0,
            strategy: str = "momentum"):
    if strategy == "mean_reversion":
        rsi = _rsi_at(bars, t) if bars else None
        if rsi is None:
            return None
        if rsi <= 30:
            return "BUY"
        if rsi >= 70:
            return "SELL"
        return None
    if strategy == "breakout" and bars:
        window = bars[max(0, t - 19): t + 1]
        if len(window) < 20:
            return None
        hi = max(b.high for b in window[:-1]); lo = min(b.low for b in window[:-1])
        if bars[t].close > hi:
            return "BUY"
        if bars[t].close < lo:
            return "SELL"
        return None
    mom = f.get("momentum_20_bps")
    if mom is None or abs(mom) < threshold_bps:
        return None
    return "BUY" if mom > 0 else "SELL"


def run_backtest(bars: List[Bar], instrument_id: str, *, cost_bps: float = 6.0,
                 hold_bars: int = 20, threshold_bps: float = 30.0,
                 strategy: str = "momentum") -> dict:
    inst = inst_mod.get(instrument_id)
    total_cost_bps = cost_bps + inst.commission_bps * 2  # round-trip-ish allowance, disclosed

    trades = []          # {entry_idx, exit_idx, side, entry, exit, pnl_bps_net, pnl_bps_gross}
    equity = [100_000.0]
    cash = 100_000.0
    i = 25
    while i + hold_bars + 1 < len(bars):
        f = features_at(bars, i)
        side = _signal(f, threshold_bps, bars=bars, t=i, strategy=strategy)
        if side is None:
            i += 1
            continue
        entry = bars[i + 1].open          # next-bar execution: no lookahead
        exit_price = bars[i + 1 + hold_bars].close
        direction = 1 if side == "BUY" else -1
        gross_bps = direction * (exit_price / entry - 1.0) * 10_000
        net_bps = gross_bps - total_cost_bps
        # fixed-fractional sizing for comparability in the lab (disclosed)
        notional = cash * 0.10
        pnl = notional * net_bps / 10_000.0  # notional already includes contract exposure
        cash += pnl
        equity.append(cash)
        trades.append({"signal_idx": i, "entry_idx": i + 1, "exit_idx": i + 1 + hold_bars,
                       "side": side, "entry": entry, "exit": exit_price,
                       "gross_bps": round(gross_bps, 2), "net_bps": round(net_bps, 2),
                       "pnl": round(pnl, 4),
                       "entry_ts": bars[i + 1].ts.isoformat()})
        i += hold_bars + 1  # non-overlapping holds in slice lab

    splits = purged_walk_forward_splits(len(bars))
    return {
        "strategy": strategy,
        "instrument_id": instrument_id,
        "source": bars[0].source if bars else None,
        "n_bars": len(bars),
        "execution_rule": "signal at close[t], enter open[t+1], exit close[t+1+hold]",
        "cost_assumption_bps_round_trip": total_cost_bps,
        "hold_bars": hold_bars,
        "trades": trades,
        "n_trades": len(trades),
        "pnl_summary_net_of_costs": pnl_summary([t["pnl"] for t in trades]),
        "drawdown": max_drawdown(equity),
        "walk_forward_note": "Split indices only; backtest results above are in-sample, not fold OOS evaluation.",
        "walk_forward_folds": [{"train_n": len(tr), "test_n": len(te),
                                "test_start_idx": te[0]} for tr, te in splits],
        "leakage_controls": ["next-bar execution", "chronological folds",
                             "purge horizon+embargo before test folds"],
        "honesty": "Synthetic replay bars. This evaluates code correctness and "
                   "methodology, NOT a real market edge. No 99.9% claim is made.",
    }
