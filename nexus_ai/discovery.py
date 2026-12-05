"""Strategy discovery (Phase 3): generate testable hypotheses from data,
evaluate strategy families, and detect overfitting. Failed hypotheses are
first-class results and are recorded like successes.
"""
from __future__ import annotations

from typing import Dict, List

from .backtest import run_backtest
from .market_data import Bar

STRATEGIES = ("momentum", "mean_reversion", "breakout")


def _rets(bars):
    c = [b.close for b in bars]
    return [c[i] / c[i - 1] - 1 for i in range(1, len(c))]


def _corr(a, b):
    n = min(len(a), len(b))
    if n < 20:
        return None
    x, y = a[-n:], b[-n:]
    mx, my = sum(x) / n, sum(y) / n
    num = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    den = (sum((v - mx) ** 2 for v in x) * sum((v - my) ** 2 for v in y)) ** 0.5
    return num / den if den else 0.0


def discover_hypotheses(bars_by_instrument: Dict[str, List[Bar]]) -> List[dict]:
    """Generate hypotheses from observable relationships (no peeking at outcomes
    beyond the evaluation windows the backtest itself defines)."""
    hyps = []
    for iid, bars in bars_by_instrument.items():
        if len(bars) < 120:
            continue
        for strat in STRATEGIES:
            hyps.append({
                "hypothesis_id": f"H-{iid}-{strat}",
                "statement": f"{strat} on {iid} predicts next-20-bar direction net of costs",
                "instrument_id": iid, "strategy": strat,
                "test": "walk-forward lab: next-bar execution, purge+embargo, costs charged",
                "falsified_if": "out-of-sample net expectancy ≤ 0 or worse than buy-and-hold benchmark",
            })
    # cross-asset lead-lag hypotheses
    ids = sorted(bars_by_instrument)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ra, rb = _rets(bars_by_instrument[a]), _rets(bars_by_instrument[b])
            lag_corr = _corr(ra[:-1], rb[1:]) if len(ra) > 21 else None
            if lag_corr is not None and abs(lag_corr) >= 0.25:
                hyps.append({
                    "hypothesis_id": f"H-LAG-{a}->{b}",
                    "statement": f"{a} returns lead {b} by 1 bar (lagged corr {lag_corr:+.2f})",
                    "instrument_id": b, "strategy": "lead_lag", "leader": a,
                    "test": "lagged-correlation stability across halves of sample",
                    "falsified_if": "correlation sign flips between sample halves",
                })
    return hyps


def evaluate_hypotheses(bars_by_instrument: Dict[str, List[Bar]],
                        hypotheses: List[dict] | None = None) -> List[dict]:
    hyps = hypotheses if hypotheses is not None else discover_hypotheses(bars_by_instrument)
    results = []
    for h in hyps:
        if h["strategy"] == "lead_lag":
            a, b = h["leader"], h["instrument_id"]
            ra, rb = _rets(bars_by_instrument[a]), _rets(bars_by_instrument[b])
            n = min(len(ra), len(rb))
            first = _corr(ra[-n:-n // 2], rb[-n + 1:-n // 2 + 1]) if n >= 40 else None
            second = _corr(ra[-n // 2:-1], rb[-n // 2 + 1:]) if n >= 40 else None
            stable = (first is not None and second is not None and
                      (first > 0) == (second > 0) and abs(first) > 0.15 and abs(second) > 0.15)
            results.append({**h, "verdict": "SUPPORTED_IN_SAMPLE" if stable else "REJECTED",
                            "evidence": {"corr_first_half": first, "corr_second_half": second},
                            "note": "In-sample stability only — paper validation still required."})
            continue
        bars = bars_by_instrument[h["instrument_id"]]
        bt = run_backtest(bars, h["instrument_id"], strategy=h["strategy"])
        bench_ret = bars[-1].close / bars[0].close - 1 if bars else 0
        net = bt["pnl_summary_net_of_costs"]["net_pnl"] or 0
        verdict = "SUPPORTED_IN_SAMPLE" if (bt["n_trades"] >= 10 and net > 0) else "REJECTED"
        results.append({**h, "verdict": verdict,
                        "evidence": {"n_trades": bt["n_trades"], "net_pnl": net,
                                     "win_rate": bt["pnl_summary_net_of_costs"]["win_rate"],
                                     "benchmark_return_pct": round(bench_ret * 100, 3)},
                        "note": "Lab result on labelled bars. Rejected hypotheses are kept, not deleted."})
    return results


def overfitting_report(sensitivity_results: List[dict]) -> dict:
    """Best-of-grid vs neighbourhood stability — isolated spikes = overfit."""
    pnls = [(r.get("net_pnl") or 0) for r in sensitivity_results]
    if len(pnls) < 3:
        return {"overfit_suspected": None, "reason": "need ≥3 parameter trials"}
    best = max(pnls)
    med = sorted(pnls)[len(pnls) // 2]
    # neighbourhood of the best trial: trials sharing threshold or hold
    bi = pnls.index(best)
    best_row = sensitivity_results[bi]
    neigh = [r.get("net_pnl") or 0 for r in sensitivity_results
             if r is not best_row and (r.get("threshold_bps") == best_row.get("threshold_bps")
                                       or r.get("hold_bars") == best_row.get("hold_bars"))]
    neigh_med = sorted(neigh)[len(neigh) // 2] if neigh else med
    isolated = best > 0 and neigh_med <= 0
    return {"best_net_pnl": best, "median_net_pnl": med,
            "best_trial": best_row, "neighbourhood_median": neigh_med,
            "overfit_suspected": bool(isolated),
            "warning": ("Best parameters are an isolated spike — classic overfitting signature. "
                        "Require broad plateau + out-of-sample confirmation."
                        if isolated else
                        "Best trial sits in a stable neighbourhood (still needs OOS confirmation)."),
            "n_trials": len(pnls)}
