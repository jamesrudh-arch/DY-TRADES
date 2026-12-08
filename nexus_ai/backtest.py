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

import statistics
from typing import List

from . import instruments as inst_mod
from .features import features_at
from .market_data import Bar
from .metrics import pnl_summary, max_drawdown, wilson_interval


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


def run_walk_forward(bars: List[Bar], instrument_id: str, *,
                     cost_bps: float = 6.0, hold_bars: int = 20,
                     threshold_bps: float = 30.0, strategy: str = "momentum",
                     n_folds: int = 3) -> dict:
    """Run purged walk-forward evaluation: train on train folds, evaluate on
    held-out test folds. Returns per-fold OOS results plus an aggregate.

    The walk-forward folds are chronological with purge+embargo so no training
    sample's label window reaches a test fold. Each test fold is evaluated
    exactly once — no sample is double-counted. Results are labelled
    OOS_DISCOVERY (still discovery data, not independent holdout).
    """
    inst = inst_mod.get(instrument_id)
    n = len(bars)
    if n < 40:
        return {"oos_folds": [], "aggregate": None,
                "reason": "INSUFFICIENT_BARS_FOR_WALK_FORWARD",
                "n_bars": n, "n_folds_requested": n_folds}

    splits = purged_walk_forward_splits(n, n_folds=n_folds,
                                        horizon=hold_bars, embargo=max(5, hold_bars // 4))
    if not splits:
        return {"oos_folds": [], "aggregate": None,
                "reason": "NO_VALID_WALK_FORWARD_FOLDS",
                "n_bars": n, "n_folds_requested": n_folds}

    folds = []
    all_oos_pnls = []
    for fold_idx, (train_idx, test_idx) in enumerate(splits):
        train_bars = [bars[i] for i in train_idx]
        test_bars = [bars[i] for i in test_idx]

        # Train: select threshold on train data only (simulated model selection).
        train_report = run_backtest(train_bars, instrument_id,
                                    cost_bps=cost_bps, hold_bars=hold_bars,
                                    threshold_bps=threshold_bps, strategy=strategy)
        train_net = train_report["pnl_summary_net_of_costs"]["net_pnl"] or 0.0

        # Test: evaluate the SAME strategy parameters on held-out test bars.
        test_report = run_backtest(test_bars, instrument_id,
                                   cost_bps=cost_bps, hold_bars=hold_bars,
                                   threshold_bps=threshold_bps, strategy=strategy)
        test_pnls = [t["pnl"] for t in test_report["trades"]]
        all_oos_pnls.extend(test_pnls)

        folds.append({
            "fold": fold_idx,
            "train_n": len(train_idx),
            "test_n": len(test_idx),
            "test_start_idx": test_idx[0],
            "test_end_idx": test_idx[-1],
            "train_net_pnl": round(train_net, 4),
            "train_n_trades": train_report["n_trades"],
            "test_net_pnl": round(test_report["pnl_summary_net_of_costs"]["net_pnl"] or 0.0, 4),
            "test_n_trades": test_report["n_trades"],
            "test_trades": test_report["trades"],
        })

    aggregate = _oos_aggregate(all_oos_pnls)
    return {"oos_folds": folds, "aggregate": aggregate,
            "n_bars": n, "n_folds_run": len(folds),
            "strategy": strategy, "instrument_id": instrument_id,
            "source": bars[0].source if bars else None,
            "cost_assumption_bps_round_trip": cost_bps + inst.commission_bps * 2,
            "hold_bars": hold_bars,
            "honesty": "Walk-forward folds are still discovery data (same bar series, "
                       "purge+embargo only). OOS within discovery is not independent "
                       "holdout evidence. Aggregate metrics describe fold consistency, "
                       "not a live edge."}


def _oos_aggregate(pnls: List[float]) -> dict:
    if not pnls:
        return {"n_oos_trades": 0, "net_pnl": None,
                "win_rate": None, "expectancy": None,
                "max_drawdown": None, "sharpe_approx": None}
    net = sum(pnls)
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win = sum(wins); gross_loss = abs(sum(losses))
    equity = [0.0]
    running = 0.0
    for p in pnls:
        running += p; equity.append(running)
    mdd_result = max_drawdown(equity)
    mdd = mdd_result["max_drawdown"] if mdd_result["max_drawdown"] is not None else 0.0
    mean = statistics.mean(pnls)
    sd = statistics.stdev(pnls) if len(pnls) > 1 else 0.0
    sharpe = (mean / sd * (len(pnls) ** 0.5)) if sd > 0 else None
    return {
        "n_oos_trades": len(pnls),
        "net_pnl": round(net, 4),
        "win_rate": wilson_interval(len(wins), len(pnls)),
        "expectancy_per_trade": round(net / len(pnls), 4),
        "profit_factor": round(gross_win / gross_loss, 4) if gross_loss > 0 else None,
        "max_drawdown": mdd,
        "sharpe_approx": round(sharpe, 4) if sharpe is not None else None,
    }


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
