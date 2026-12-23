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


def scan_unusual_behaviour(bars_by_instrument: Dict[str, List[Bar]]) -> List[dict]:
    """Autonomous scanner: flag unusual behaviour as research leads (not trades)."""
    leads = []
    for iid, bars in bars_by_instrument.items():
        if len(bars) < 60:
            continue
        c = [b.close for b in bars]
        rets = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
        m = sum(rets) / len(rets)
        sd = (sum((r - m) ** 2 for r in rets) / max(len(rets) - 1, 1)) ** 0.5 or 1e-12
        z_last = (rets[-1] - m) / sd
        vols = [b.volume for b in bars]
        mv = sum(vols[-20:]) / 20
        sv = (sum((v - mv) ** 2 for v in vols[-20:]) / 20) ** 0.5 or 1e-12
        vol_z = (vols[-1] - mv) / sv
        if abs(z_last) >= 2.5:
            leads.append({"instrument_id": iid, "lead": "UNUSUAL_RETURN",
                          "detail": f"latest return z={z_last:+.1f}",
                          "hypothesis": "investigate cause: news/event vs data error vs positioning unwind",
                          "test": "check news timestamps + cross-asset co-movement that day"})
        if vol_z >= 3:
            leads.append({"instrument_id": iid, "lead": "UNUSUAL_VOLUME",
                          "detail": f"volume z={vol_z:+.1f} vs 20-bar mean",
                          "hypothesis": "information event or abnormal activity — verify before interpreting price",
                          "test": "compare volume spike timing with news/event calendar"})
        # volatility expansion
        vol_recent = (sum((r - m) ** 2 for r in rets[-10:]) / 10) ** 0.5
        vol_prior = (sum((r - m) ** 2 for r in rets[-60:-10]) / 50) ** 0.5 or 1e-12
        if vol_recent / vol_prior >= 2.0:
            leads.append({"instrument_id": iid, "lead": "VOLATILITY_EXPANSION",
                          "detail": f"10-bar vol {vol_recent/vol_prior:.1f}x prior 50-bar vol",
                          "hypothesis": "regime shift underway — prior strategy evidence may be stale",
                          "test": "regime transition + strategy performance split by regime"})
    return leads


def competing_explanations(instrument_id: str, bars: List[Bar]) -> dict:
    """For the latest move, list competing explanations with supporting data
    checks. No explanation is selected without independent evidence."""
    if len(bars) < 60:
        return {"instrument_id": instrument_id, "explanations": [],
                "note": "insufficient bars"}
    c = [b.close for b in bars]
    mom20 = (c[-1] / c[-21] - 1) * 10_000
    mom5 = (c[-1] / c[-6] - 1) * 10_000
    sma20 = sum(c[-20:]) / 20
    vols = [b.volume for b in bars]
    vol_ratio = vols[-1] / (sum(vols[-20:]) / 20) if sum(vols[-20:]) > 0 else 0.0
    exps = [
        {"explanation": "TREND_CONTINUATION",
         "for": f"20-bar momentum {mom20:+.0f} bps aligns with 5-bar {mom5:+.0f} bps" if (mom20 > 0) == (mom5 > 0) else "horizons disagree",
         "against": "momentum is descriptive, not causal"},
        {"explanation": "MEAN_REVERSION",
         "for": f"deviation from SMA20 {(c[-1]/sma20-1)*10_000:+.0f} bps",
         "against": "extended moves can extend further"},
        {"explanation": "EVENT_DRIVEN",
         "for": f"volume ratio {vol_ratio:.1f}x 20-bar average" if vol_ratio > 1.5 else "no volume confirmation",
         "against": "requires timestamped news verification (not supplied here)"},
        {"explanation": "DATA_ARTEFACT",
         "for": "check quality report + cross-provider reconciliation",
         "against": "no artefact flags in latest bars" if vol_ratio <= 3 else "volume spike needs verification"},
    ]
    return {"instrument_id": instrument_id, "latest_momentum_20_bps": round(mom20, 1),
            "explanations": exps,
            "verdict": "UNRESOLVED — competing explanations preserved; verification pipeline must weigh evidence",
            "note": "Never auto-convert an explanation into a trade. Each needs independent historical validation."}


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
