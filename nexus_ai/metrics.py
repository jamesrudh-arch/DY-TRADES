"""Separate, honestly-reported metrics (blueprint §1/§8).

Prediction accuracy, calibration, coverage, execution correctness and
profitability are DIFFERENT quantities and are never conflated into one
score. Every rate carries its sample size and a Wilson interval.
"""
from __future__ import annotations

import math
from typing import List, Sequence


def wilson_interval(successes: int, n: int, z: float = 1.96):
    if n == 0:
        return {"rate": None, "ci_low": None, "ci_high": None, "n": 0, "successes": 0}
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return {"rate": round(p, 4), "ci_low": round(max(0.0, centre - half), 4),
            "ci_high": round(min(1.0, centre + half), 4), "n": n, "successes": successes}


def directional_accuracy(predictions: Sequence[dict]) -> dict:
    """predictions: {side: BUY/SELL, outcome_side: BUY/SELL} resolved only."""
    resolved = [p for p in predictions if p.get("outcome_side") in ("BUY", "SELL")]
    correct = sum(1 for p in resolved if p["side"] == p["outcome_side"])
    out = wilson_interval(correct, len(resolved))
    out["metric"] = "directional_accuracy"
    return out


def brier_score(probs: Sequence[float], outcomes: Sequence[int]) -> dict:
    pairs = list(zip(probs, outcomes))
    if not pairs:
        return {"brier": None, "n": 0, "metric": "brier_score (lower is better; 0.25 = coin-flip at p=0.5)"}
    b = sum((p - o) ** 2 for p, o in pairs) / len(pairs)
    return {"brier": round(b, 4), "n": len(pairs),
            "metric": "brier_score (lower is better; 0.25 = coin-flip at p=0.5)"}


def calibration_bins(probs: Sequence[float], outcomes: Sequence[int], bins=5) -> List[dict]:
    out = []
    pairs = list(zip(probs, outcomes))
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        sel = [(p, o) for p, o in pairs if lo <= p < hi or (i == bins - 1 and p == hi)]
        if sel:
            out.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": len(sel),
                        "mean_prob": round(sum(p for p, _ in sel) / len(sel), 4),
                        "observed_rate": round(sum(o for _, o in sel) / len(sel), 4)})
    return out


def coverage_report(candidates: int, qualified: int, rejected: int,
                    insufficient: int, paper_traded: int) -> dict:
    return {
        "candidates": candidates, "qualified_for_paper": qualified,
        "rejected_no_trade": rejected, "insufficient_evidence": insufficient,
        "paper_traded": paper_traded,
        "qualification_rate": wilson_interval(qualified, candidates),
        "note": "Zero-trade periods are reported, not hidden. High precision "
                "with tiny coverage is shown alongside coverage, never alone.",
    }


def pnl_summary(pnls: Sequence[float]) -> dict:
    pnls = list(pnls)
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win = sum(wins); gross_loss = abs(sum(losses))
    return {
        "n_closed_trades": len(pnls),
        "net_pnl": round(sum(pnls), 4),
        "expectancy_per_trade": round(sum(pnls) / len(pnls), 4) if pnls else None,
        "win_rate": wilson_interval(len(wins), len(pnls)),
        "profit_factor": round(gross_win / gross_loss, 4) if gross_loss > 0 else None,
        "note": "Win rate alone does not prove profitability; net PnL is after modelled fees.",
    }


def log_loss(probs: Sequence[float], outcomes: Sequence[int], eps: float = 1e-15) -> dict:
    pairs = list(zip(probs, outcomes))
    if not pairs:
        return {"log_loss": None, "n": 0, "metric": "log_loss (lower better; coin-flip = 0.693)"}
    total = 0.0
    for p, o in pairs:
        p = min(max(p, eps), 1 - eps)
        total += -(o * math.log(p) + (1 - o) * math.log(1 - p))
    return {"log_loss": round(total / len(pairs), 4), "n": len(pairs),
            "metric": "log_loss (lower better; coin-flip = 0.693)"}


def selection_rates(predictions: Sequence[dict]) -> dict:
    """Opportunity-selection precision/recall from resolved predictions.

    predictions: {taken: bool, outcome_good: bool} — taken = system traded
    it, outcome_good = the move actually happened in predicted direction.
    """
    tp = sum(1 for p in predictions if p.get("taken") and p.get("outcome_good"))
    fp = sum(1 for p in predictions if p.get("taken") and p.get("outcome_good") is False)
    fn = sum(1 for p in predictions if not p.get("taken") and p.get("outcome_good"))
    tn = sum(1 for p in predictions if not p.get("taken") and p.get("outcome_good") is False)
    precision = wilson_interval(tp, tp + fp)
    recall = wilson_interval(tp, tp + fn)
    return {"precision": precision, "recall_coverage_of_good_moves": recall,
            "false_positive_rate": wilson_interval(fp, fp + tn),
            "false_negative_rate": wilson_interval(fn, fn + tp),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": len(list(predictions)),
            "note": "Precision without coverage is meaningless — report both."}


def max_drawdown(equity_curve: Sequence[float]) -> dict:
    if not equity_curve:
        return {"max_drawdown": None, "n": 0}
    peak = equity_curve[0]; mdd = 0.0
    for v in equity_curve:
        peak = max(peak, v)
        mdd = max(mdd, peak - v)
    return {"max_drawdown": round(mdd, 4), "n": len(equity_curve),
            "start_equity": equity_curve[0], "end_equity": equity_curve[-1]}
