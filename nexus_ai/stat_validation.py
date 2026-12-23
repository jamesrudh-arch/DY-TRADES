"""Reproducible statistical diagnostics, not autonomous strategy selection.

Inputs are period-aligned, net-of-cost returns, with a caller-supplied immutable
*discovery* dataset identifier. CSCV reuses those observations and is NOT an
independent chronological holdout. Its estimates, DSR and bootstrap intervals
have assumptions described in each result. No diagnostic authorises promotion.
"""
from __future__ import annotations

import itertools
import math
import random
import statistics
from statistics import NormalDist


def _series(values, minimum=2):
    if len(values) < minimum or any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in values):
        raise ValueError("insufficient or non-finite observations")
    return [float(x) for x in values]


def _sharpe(values):
    values = _series(values)
    sd = statistics.stdev(values)
    if sd == 0:
        raise ValueError("Sharpe undefined for zero variance")
    return statistics.mean(values) / sd


def cscv_pbo(strategies: dict, *, n_blocks: int, dataset_id: str) -> dict:
    """CSCV/PBO rank diagnostic over aligned discovery returns.

    Select maximum in-sample per-period Sharpe for each combination of half
    the contiguous blocks. PBO is the fraction whose selected strategy has
    relative out-of-sample rank below 0.5 (ascending midrank/(N+1)).
    The block split is combinatorial, not a chronological deployment simulation.
    """
    if not dataset_id or not isinstance(n_blocks, int) or isinstance(n_blocks, bool) or n_blocks < 4 or n_blocks > 12 or n_blocks % 2:
        raise ValueError("dataset ID and even block count between 4 and 12 required")
    if not isinstance(strategies, dict) or len(strategies) < 2 or any(not isinstance(k, str) or not k for k in strategies):
        raise ValueError("at least two named strategies required")
    names = sorted(strategies)
    data = {name: _series(strategies[name], n_blocks * 2) for name in names}
    n = len(data[names[0]])
    if any(len(v) != n for v in data.values()) or n % n_blocks:
        raise ValueError("aligned returns must divide equally into blocks")
    block_size = n // n_blocks
    all_blocks = set(range(n_blocks))
    folds = []
    def sample(name, blocks):
        return [v for block in sorted(blocks) for v in data[name][block*block_size:(block+1)*block_size]]
    for training in itertools.combinations(range(n_blocks), n_blocks // 2):
        test = all_blocks - set(training)
        train_scores = {name: _sharpe(sample(name, training)) for name in names}
        test_scores = {name: _sharpe(sample(name, test)) for name in names}
        # Deterministic lexical tie-break on the training side; test-side ties
        # receive the mean rank and do not manufacture separation.
        winner = min(names, key=lambda name: (-train_scores[name], name))
        score = test_scores[winner]
        less = sum(v < score for v in test_scores.values())
        tied = sum(v == score for v in test_scores.values())
        rank = (less + (tied + 1) / 2) / (len(names) + 1)
        folds.append({"train_blocks": list(training), "test_blocks": sorted(test),
                      "selected": winner, "oos_relative_rank": rank,
                      "logit_rank": math.log(rank / (1-rank))})
    pbo = sum(f["logit_rank"] < 0 for f in folds) / len(folds)
    return {"dataset_id": dataset_id, "dataset_role": "DISCOVERY_DIAGNOSTIC_ONLY",
            "n_periods": n, "n_strategies": len(names), "n_blocks": n_blocks,
            "n_partitions": len(folds), "pbo": pbo, "partitions": folds,
            "limitations": "CSCV reuses discovery data and may train on future blocks; it is not a chronological or independent holdout. Returns must be aligned and cost-adjusted. Strategy universe and blocks must be declared before inspection."}


def deflated_sharpe(returns, *, effective_trials: int, trial_sharpe_std: float,
                    dataset_id: str) -> dict:
    """Deflated Sharpe probability using per-period Sharpe and normal moments.

    trial_sharpe_std is the pre-estimated dispersion of *per-period* Sharpe
    estimates across effectively independent trials; dependence makes raw
    search count inappropriate. This approximation assumes IID observations.
    """
    data = _series(returns, 30)
    if (not dataset_id or isinstance(effective_trials, bool) or not isinstance(effective_trials, int)
            or effective_trials < 1 or not math.isfinite(trial_sharpe_std) or trial_sharpe_std < 0
            or (effective_trials > 1 and trial_sharpe_std == 0)):
        raise ValueError("dataset ID, effective trials and positive trial dispersion required")
    n = len(data); sr = _sharpe(data)
    mean = statistics.mean(data)
    m2 = sum((x-mean)**2 for x in data)/n
    skew = sum((x-mean)**3 for x in data)/n / m2**1.5
    kurtosis = sum((x-mean)**4 for x in data)/n / m2**2  # Pearson, normal=3
    if effective_trials == 1:
        benchmark = 0.0
    else:
        norm = NormalDist(); gamma = 0.5772156649015329
        benchmark = trial_sharpe_std * ((1-gamma)*norm.inv_cdf(1-1/effective_trials) +
                                       gamma*norm.inv_cdf(1-1/(effective_trials*math.e)))
    variance_term = 1 - skew*sr + (kurtosis-1)*sr*sr/4
    if variance_term <= 0 or not math.isfinite(variance_term):
        raise ValueError("DSR variance approximation invalid")
    z = (sr-benchmark)*math.sqrt(n-1)/math.sqrt(variance_term)
    return {"dataset_id": dataset_id, "n_periods": n, "sharpe_per_period": sr,
            "expected_max_sharpe": benchmark, "effective_trials": effective_trials,
            "trial_sharpe_std": trial_sharpe_std, "skewness": skew, "pearson_kurtosis": kurtosis,
            "deflated_sharpe_probability": NormalDist().cdf(z),
            "limitations": "Approximate IID per-period Sharpe inference; estimated moments and effective trial count can be unreliable. Does not prove independent OOS skill."}


def block_bootstrap_mean(values, *, dataset_id: str, block_size: int,
                         samples: int = 2000, seed: int = 0, confidence: float = .95) -> dict:
    """Circular moving-block percentile interval for the mean; seeded."""
    data = _series(values, 10)
    if (not dataset_id or isinstance(block_size, bool) or not isinstance(block_size, int) or not 1 <= block_size <= len(data)
            or isinstance(samples, bool) or not isinstance(samples, int) or not 100 <= samples <= 100000 or not 0 < confidence < 1):
        raise ValueError("invalid dataset ID, block size, samples or confidence")
    rng = random.Random(seed); n = len(data); means = []
    for _ in range(samples):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(data[(start+i) % n] for i in range(block_size))
        means.append(statistics.mean(sample[:n]))
    means.sort(); alpha = (1-confidence)/2
    lo = means[int(alpha*(samples-1))]; hi = means[int((1-alpha)*(samples-1))]
    return {"dataset_id": dataset_id, "n": n, "mean": statistics.mean(data), "confidence": confidence,
            "interval": [lo, hi], "block_size": block_size, "samples": samples, "seed": seed,
            "limitations": "Circular block bootstrap assumes approximate stationarity; block length, multiple testing and selection affect coverage."}


def adjust_pvalues(pvalues: dict, *, method: str = "holm") -> dict:
    """Holm family-wise or Benjamini-Hochberg FDR adjusted p-values."""
    if method not in ("holm", "bh") or not pvalues:
        raise ValueError("nonempty p-values and holm or bh required")
    if any(not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1 for p in pvalues.values()):
        raise ValueError("p-values must be finite and in [0,1]")
    ordered = sorted(pvalues.items(), key=lambda item: item[1]); n = len(ordered)
    out = {}
    if method == "holm":
        running = 0.0
        for i, (name, p) in enumerate(ordered):
            running = max(running, min(1.0, (n-i)*p)); out[name] = running
    else:
        running = 1.0
        for i in range(n-1, -1, -1):
            name, p = ordered[i]; running = min(running, p*n/(i+1)); out[name] = running
    return {"method": method, "adjusted_pvalues": out, "n_tests": n,
            "limitations": "Valid input p-values and declared test family required; BH requires independence or suitable positive dependence."}
