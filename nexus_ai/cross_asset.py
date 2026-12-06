"""Cross-asset intelligence (Phase 4 §4).

Named, economically-motivated relationships evaluated for:
- full-sample correlation with Fisher-z confidence interval + t-stat
- stability (first/second half sign & magnitude)
- lead-lag (1-bar) correlation
- verdict: MEANINGFUL_CANDIDATE | WEAK | UNSTABLE | INSUFFICIENT
No relationship is assumed stable. Contagion = clustered extreme moves.
"""
from __future__ import annotations

import math
from typing import Dict, List

from .market_data import Bar

# (instrument_a, instrument_b, economic rationale) — hypotheses, not facts.
RELATIONSHIPS = [
    ("GC.FUT", "EURUSD.SPOT", "gold (USD-priced safe haven) vs dollar strength"),
    ("ES.FUT", "AGG.US", "risk-on equities vs bond ETF (flight-to-quality tension)"),
    ("BTCUSDT.SPOT", "SPY.US", "crypto beta vs equity risk appetite"),
    ("CL.FUT", "UST10Y.YIELD", "energy/inflation pressure vs long yields"),
    ("EURUSD.SPOT", "GBPUSD.SPOT", "shared USD leg in major FX pairs"),
    ("ES.FUT", "SPY.US", "future vs underlying ETF (basis/consistency check)"),
    ("GC.FUT", "CL.FUT", "commodity complex co-movement"),
    ("BTCUSDT.SPOT", "ETHUSDT.SPOT", "crypto complex co-movement"),
]


def _rets(bars):
    # Returns are keyed by both interval endpoints, not by list position.
    out = {}
    for prev, curr in zip(bars, bars[1:]):
        if curr.ts <= prev.ts or prev.close <= 0 or curr.close <= 0:
            continue
        out[(prev.ts, curr.ts)] = curr.close / prev.close - 1
    return out


def _aligned(a, b):
    ra, rb = _rets(a), _rets(b)
    keys = sorted(ra.keys() & rb.keys())
    return [ra[k] for k in keys], [rb[k] for k in keys]

def _corr(a, b):
    n = min(len(a), len(b))
    if n < 20:
        return None, n
    x, y = a[-n:], b[-n:]
    mx, my = sum(x) / n, sum(y) / n
    num = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    den = (sum((v - mx) ** 2 for v in x) * sum((v - my) ** 2 for v in y)) ** 0.5
    return (max(-1.0, min(1.0, num / den)) if den else None), n


def _fisher_ci(r, n):
    if r is None or n < 10 or abs(r) >= 1:
        return [None, None]
    z = math.atanh(r)
    se = 1 / math.sqrt(n - 3)
    return [round(math.tanh(z - 1.96 * se), 3), round(math.tanh(z + 1.96 * se), 3)]


def _tstat(r, n):
    if r is None or n < 3 or abs(r) >= 1:
        return None
    return round(r * math.sqrt((n - 2) / (1 - r * r)), 2)


def evaluate_relationships(bars_by_instrument: Dict[str, List[Bar]],
                           relationships=RELATIONSHIPS) -> List[dict]:
    out = []
    for a, b, why in relationships:
        if a not in bars_by_instrument or b not in bars_by_instrument:
            out.append({"pair": [a, b], "rationale": why, "verdict": "INSUFFICIENT_EVIDENCE",
                        "reason": "missing bars for one leg"})
            continue
        ra, rb = _aligned(bars_by_instrument[a], bars_by_instrument[b])
        r, n = _corr(ra, rb)
        if r is None:
            out.append({"pair": [a, b], "rationale": why, "verdict": "INSUFFICIENT_EVIDENCE",
                        "reason": f"only n={n} overlapping returns"})
            continue
        half = n // 2
        r1, _ = _corr(ra[-n:-half], rb[-n:-half]) if half >= 20 else (None, 0)
        r2, _ = _corr(ra[-half:], rb[-half:]) if half >= 20 else (None, 0)
        # Alignment has gaps and different calendars; lead-lag is not inferred.
        lag = None
        t = _tstat(r, n)
        stable = (r1 is not None and r2 is not None and (r1 > 0) == (r2 > 0)
                  and abs(r1) > 0.1 and abs(r2) > 0.1)
        if abs(r) < 0.2:
            verdict = "WEAK"
        elif not stable:
            verdict = "UNSTABLE"
        elif t is not None and abs(t) >= 2.0:
            verdict = "MEANINGFUL_CANDIDATE"
        else:
            verdict = "WEAK"
        out.append({"pair": [a, b], "rationale": why, "correlation": round(r, 3),
                    "fisher_95ci": _fisher_ci(r, n), "t_stat": t, "n": n,
                    "corr_first_half": round(r1, 3) if r1 is not None else None,
                    "corr_second_half": round(r2, 3) if r2 is not None else None,
                    "lag1_corr_a_leads_b": round(lag, 3) if lag is not None else None,
                    "stable": bool(stable), "verdict": verdict,
                    "note": "Candidate = statistically notable + stable in-sample. "
                            "Requires OOS repeatability + economic mechanism before any use; IID intervals ignore autocorrelation and multiple testing."})
    return out


def contagion_scan(bars_by_instrument: Dict[str, List[Bar]], z_thresh: float = 2.0) -> dict:
    """Count bars where ≥3 assets simultaneously move beyond z_thresh σ."""
    rets_by = {}
    for iid, bl in bars_by_instrument.items():
        r = _rets(bl)
        if len(r) >= 20:
            rets_by[iid] = r
    if not rets_by:
        return {"contagion_events": [], "note": "insufficient data"}
    common = sorted(set.intersection(*(set(r) for r in rets_by.values())))
    n = len(common)
    if n < 20:
        return {"contagion_events": [], "n_events": 0, "note": "insufficient timestamp-aligned returns"}
    stats = {}
    for iid, r in rets_by.items():
        x = [r[k] for k in common]
        m = sum(x) / n
        sd = (sum((v - m) ** 2 for v in x) / n) ** 0.5 or 1e-12
        stats[iid] = (m, sd, x)
    events = []
    for t in range(n):
        movers = [iid for iid, (m, sd, x) in stats.items() if abs((x[t] - m) / sd) >= z_thresh]
        if len(movers) >= 3:
            events.append({"idx_from_end": n - 1 - t, "interval_end": common[t][1].isoformat(), "assets": sorted(movers),
                           "same_direction": len({1 if stats[i][2][t] > stats[i][0] else -1 for i in movers}) == 1})
    return {"contagion_events": events[:20], "n_events": len(events),
            "note": "Coincident extreme moves may indicate systemic stress or a common data artefact — investigate, don't assume."}


def cross_asset_report(bars_by_instrument: Dict[str, List[Bar]]) -> dict:
    return {"relationships": evaluate_relationships(bars_by_instrument),
            "contagion": contagion_scan(bars_by_instrument),
            "source_note": "Computed on supplied bars (labelled by caller). "
                           "Relationships are hypotheses with uncertainty, not constants."}
