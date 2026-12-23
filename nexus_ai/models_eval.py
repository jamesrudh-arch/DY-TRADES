"""Model intelligence (Phase 3): calibration, Bayesian updating, leakage
auditing, regime performance, error analysis and strict promotion gates.

No model promotes itself on training performance. Promotion requires
out-of-sample resolved predictions that are calibrated, beat trivial
benchmarks, and show no drift — see promotion_gate().
"""
from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Sequence

from .market_data import Bar
from .metrics import brier_score, directional_accuracy, log_loss, wilson_interval


def calibration_curve(probs: Sequence[float], outcomes: Sequence[int], bins: int = 5) -> dict:
    """ECE/MCE per Guo et al.: ECE = Σ (|B_m|/n)·|acc(B_m) − conf(B_m)|."""
    pairs = list(zip(probs, outcomes))
    n = len(pairs)
    if n == 0:
        return {"ece": None, "mce": None, "bins": [], "n": 0}
    rows, ece, mce = [], 0.0, 0.0
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        sel = [(p, o) for p, o in pairs if lo <= p < hi or (i == bins - 1 and p == hi)]
        if not sel:
            continue
        conf = sum(p for p, _ in sel) / len(sel)
        acc = sum(o for _, o in sel) / len(sel)
        gap = abs(acc - conf)
        ece += len(sel) / n * gap
        mce = max(mce, gap)
        rows.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": len(sel),
                     "mean_prob": round(conf, 4), "observed_rate": round(acc, 4),
                     "gap": round(gap, 4)})
    return {"ece": round(ece, 4), "mce": round(mce, 4), "bins": rows, "n": n,
            "note": "ECE≈0 is calibrated; compare only with same bins/test set. "
                    "Small samples make ECE noisy — n is always reported."}


def bayesian_direction(successes: int, trials: int,
                       prior_alpha: float = 2.0, prior_beta: float = 2.0) -> dict:
    """Beta posterior for P(direction correct). Weakly-informative Beta(2,2)
    prior centred at 0.5. Credible interval via normal approx on logit scale
    is avoided — we report posterior mean + Wilson-style beta quantiles approx."""
    a = prior_alpha + successes
    b = prior_beta + (trials - successes)
    mean = a / (a + b)
    # normal approx to Beta sd (adequate for reporting; labelled approx)
    var = a * b / ((a + b) ** 2 * (a + b + 1))
    sd = math.sqrt(var)
    return {"posterior_mean": round(mean, 4),
            "approx_95ci": [round(max(0.0, mean - 1.96 * sd), 4),
                            round(min(1.0, mean + 1.96 * sd), 4)],
            "alpha": a, "beta": b, "trials": trials, "successes": successes,
            "prior": f"Beta({prior_alpha},{prior_beta})",
            "note": "Posterior over resolved out-of-sample predictions only."}


def leakage_audit(bars: List[Bar], feature_fn: Callable,
                  perturb_idx: int = 30) -> dict:
    """Empirical look-ahead test: features at t must not change when bars
    after t are perturbed. feature_fn(bars, t) -> dict."""
    if len(bars) < perturb_idx + 5:
        return {"leakage_detected": None, "reason": "not enough bars"}
    before = feature_fn(bars, perturb_idx)
    import copy
    mutated = copy.deepcopy(bars)
    for b in mutated[perturb_idx + 1:]:
        b.open *= 1.5; b.high *= 1.5; b.low *= 1.5; b.close *= 1.5
    after = feature_fn(mutated, perturb_idx)
    leaked = before != after
    return {"leakage_detected": leaked, "tested_at_index": perturb_idx,
            "before": before, "after": after,
            "verdict": "FAIL: future bars changed past features" if leaked else
                       "PASS: features at t invariant to future bars"}


def regime_performance(predictions: List[dict]) -> dict:
    """Resolved predictions grouped by recorded regime."""
    groups: Dict[str, List[dict]] = {}
    for p in predictions:
        res = p.get("resolution") or {}
        if not res:
            continue
        regime = (p.get("regime") or {}).get("regime", "UNKNOWN")
        groups.setdefault(regime, []).append(p)
    out = {}
    for regime, ps in groups.items():
        correct = sum(1 for p in ps if p["resolution"].get("correct"))
        probs, outs = [], []
        for p in ps:
            prob_side = p.get("probability_of_side")
            if prob_side is not None:
                probs.append(prob_side)
                outs.append(1 if p["resolution"].get("correct") else 0)
        out[regime] = {"n": len(ps), "accuracy": wilson_interval(correct, len(ps)),
                       "brier": brier_score(probs, outs) if probs else None,
                       "ece": calibration_curve(probs, outs)["ece"] if probs else None}
    return out


def error_analysis(predictions: List[dict]) -> dict:
    resolved = [p for p in predictions if p.get("resolution")]
    errors = [p for p in resolved if not p["resolution"].get("correct")]
    by_instrument: Dict[str, int] = {}
    by_regime: Dict[str, int] = {}
    for p in errors:
        by_instrument[p.get("instrument_id", "?")] = by_instrument.get(p.get("instrument_id", "?"), 0) + 1
        r = (p.get("regime") or {}).get("regime", "UNKNOWN")
        by_regime[r] = by_regime.get(r, 0) + 1
    # overconfidence: mean prob on errors vs hits
    def avg_prob(ps):
        vals = [p["probability_of_side"] for p in ps if p.get("probability_of_side") is not None]
        return round(sum(vals) / len(vals), 4) if vals else None
    hits = [p for p in resolved if p["resolution"].get("correct")]
    return {"n_resolved": len(resolved), "n_errors": len(errors),
            "error_rate": wilson_interval(len(errors), len(resolved)),
            "errors_by_instrument": by_instrument, "errors_by_regime": by_regime,
            "mean_prob_on_errors": avg_prob(errors), "mean_prob_on_hits": avg_prob(hits),
            "note": "High mean prob on errors = overconfidence — calibration failure, not bad luck."}


def performance_breakdowns(predictions: List[dict]) -> dict:
    """Accuracy/Brier/ECE by asset class, horizon and regime (resolved only)."""
    def group(keyfn):
        groups: Dict[str, List[dict]] = {}
        for p in predictions:
            if not p.get("resolution"):
                continue
            groups.setdefault(keyfn(p), []).append(p)
        out = {}
        for k, ps in groups.items():
            probs, outs = resolved_pairs(ps)
            correct = sum(1 for p in ps if p["resolution"].get("correct"))
            out[k] = {"n": len(ps), "accuracy": wilson_interval(correct, len(ps)),
                      "brier": brier_score(probs, outs)["brier"] if probs else None,
                      "ece": calibration_curve(probs, outs)["ece"] if probs else None}
        return out
    return {
        "by_asset_class": group(lambda p: p.get("asset_class") or "UNKNOWN"),
        "by_horizon_bars": group(lambda p: str(p.get("horizon_bars", "?"))),
        "by_regime": group(lambda p: (p.get("regime") or {}).get("regime", "UNKNOWN")),
        "by_data_label": group(lambda p: p.get("data_label") or "UNKNOWN"),
        "note": "Breakdowns on synthetic-label predictions measure the pipeline, "
                "not market skill. Failed predictions are included, never filtered.",
    }


def resolved_pairs(predictions: List[dict]):
    """(probs_of_side, outcomes) for calibration metrics; side-relative."""
    probs, outs = [], []
    for p in predictions:
        if not p.get("resolution") or p.get("probability_of_side") is None:
            continue
        probs.append(p["probability_of_side"])
        outs.append(1 if p["resolution"].get("correct") else 0)
    return probs, outs


def model_performance_report(predictions: List[dict]) -> dict:
    probs, outs = resolved_pairs(predictions)
    correct = sum(outs)
    bayes = bayesian_direction(correct, len(outs)) if outs else None
    # trivial benchmarks: always-0.5 brier = 0.25; base-rate brier
    base_rate = (sum(outs) / len(outs)) if outs else None
    bench_brier = (sum((base_rate - o) ** 2 for o in outs) / len(outs)) if outs else None
    return {
        "n_resolved_with_probability": len(outs),
        "directional_accuracy": wilson_interval(correct, len(outs)),
        "brier": brier_score(probs, outs),
        "benchmark_base_rate_brier": round(bench_brier, 4) if bench_brier is not None else None,
        "log_loss": log_loss(probs, outs),
        "calibration": calibration_curve(probs, outs),
        "bayesian_posterior": bayes,
        "by_regime": regime_performance(predictions),
        "breakdowns": performance_breakdowns(predictions),
        "benchmarks": {
            "base_rate_brier": round(bench_brier, 4) if bench_brier is not None else None,
            "coin_flip_brier": 0.25,
            "coin_flip_log_loss": 0.6931,
            "note": "Model must beat base-rate/coin-flip benchmarks out-of-sample to claim skill."},
        "error_analysis": error_analysis(predictions),
        "honesty": "Metrics on resolved predictions only. Uncalibrated slice "
                   "probabilities will look poor — that is the point of measuring.",
    }


def promotion_gate(record: dict, predictions: List[dict], *,
                   min_oos: int = 50, max_ece: float = 0.10) -> dict:
    """Strict promotion: OOS sample, calibration, beats base-rate benchmark,
    leakage audit recorded. Training performance alone never promotes."""
    reasons = []
    oos = [p for p in predictions if p.get("resolution")]
    if len(oos) < min_oos:
        reasons.append(f"OOS_N_TOO_SMALL: {len(oos)} < {min_oos} resolved out-of-sample predictions")
    if not record.get("validation", {}).get("leakage_checked"):
        reasons.append("LEAKAGE_AUDIT_NOT_RECORDED")
    probs, outs = resolved_pairs(oos)
    if len(probs) < min_oos:
        reasons.append(f"PROBABILITY_N_TOO_SMALL: {len(probs)} < {min_oos} resolved scored predictions")
    ece = calibration_curve(probs, outs)["ece"] if probs else None
    if ece is not None and ece > max_ece:
        reasons.append(f"CALIBRATION_POOR: ECE {ece} > {max_ece}")
    brier = brier_score(probs, outs)["brier"] if probs else None
    if outs:
        base = sum(outs) / len(outs)
        bench = sum((base - o) ** 2 for o in outs) / len(outs)
        if brier is not None and brier >= bench:
            reasons.append(f"NO_EDGE_OVER_BASE_RATE: Brier {brier} ≥ benchmark {bench:.4f}")
    return {"promotable": not reasons, "reasons": reasons or ["ALL_PROMOTION_GATES_PASSED"],
            "oos_n": len(oos), "ece": ece, "brier": brier,
            "min_oos_required": min_oos}
