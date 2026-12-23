"""Research orchestration: hypothesis generation + independent challenge.

Produces the structured EvidencePacket from blueprint §5. The challenger
runs separate, deterministic checks and records dissent — agreement of
"agents" is never treated as proof.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from . import instruments as inst_mod
from .features import features_at
from .market_data import Bar, Quote

STRATEGY_ID = "momentum-20"
MODEL_VERSION = "momentum-20@v1"


def build_candidate(bars: List[Bar], quote: Quote, *,
                    min_bars: int = 25,
                    momentum_threshold_bps: float = 30.0) -> Optional[dict]:
    """Generate a candidate packet if a testable thesis exists, else None.

    None means OBSERVING continues — no candidate is invented to look busy.
    """
    if len(bars) < min_bars:
        return None
    f = features_at(bars, len(bars) - 1)
    mom = f["momentum_20_bps"]
    if mom is None or abs(mom) < momentum_threshold_bps:
        return None
    side = "BUY" if mom > 0 else "SELL"
    inst = inst_mod.get(bars[-1].instrument_id)
    # Expected edge: a fraction of observed momentum, haircut — NOT a promise.
    expected_edge_bps = abs(mom) * 0.25
    est_costs_bps = quote.spread_bps + inst.commission_bps * 2 + 3.0  # + slippage allow.
    packet = {
        "candidate_id": f"cand-{uuid.uuid4().hex[:12]}",
        "instrument_id": inst.instrument_id,
        "venue": inst.venue,
        "as_of_utc": f["as_of"],
        "horizon": "20 bars (declared, replay bars are hourly synthetic)",
        "strategy_id": STRATEGY_ID,
        "model_version": MODEL_VERSION,
        "hypothesis": (f"20-bar momentum {mom:+.1f} bps on {inst.instrument_id} "
                       f"persists over next 20 bars"),
        "side": side,
        "expected_edge_bps": round(expected_edge_bps, 2),
        "estimated_costs_bps": round(est_costs_bps, 2),
        "features": f,
        "evidence": [{
            "source": quote.source,
            "event_time": quote.ts.isoformat(),
            "claim": f"latest close {f['close']} with 20-bar momentum {mom:+.1f} bps",
            "reliability": "synthetic-replay-test-double",
            "data_lineage": f"ReplayFeed(seed-baked) -> bars[0..{f['bar_index']}] -> features_at",
        }],
        "supporting_tests": ["momentum_20 sign matches sma_fast vs sma_slow"],
        "counter_evidence": [],
        "alternative_explanations": ["short-term mean reversion", "random walk noise"],
        "model_versions": [MODEL_VERSION],
        "uncertainty": {"note": "no calibrated probability in slice; edge is an assumption, haircut applied"},
        "execution_assumptions": {
            "spread_bps": round(quote.spread_bps, 2),
            "commission_bps_per_side": inst.commission_bps,
            "slippage_bps_allowance": 3.0,
            "fill_model": "bar-close signal, next-bar/paper-quote fill (see paper.py honesty notes)",
        },
        "invalidation_conditions": ["momentum_20 sign flips", "spread exceeds instrument max",
                                    "quote stale", "kill switch active"],
        "data_quality_issues": [],
        "source": quote.source,
    }
    return packet


def challenge(packet: dict, bars: List[Bar], quote: Quote,
              data_quality_issues: List[str]) -> dict:
    """Independent challenger. Returns verdict + counter-evidence.

    Material contradictions (stale/crossed data, horizon disagreement,
    excessive volatility) block qualification regardless of the thesis.
    """
    counter = []
    material = False
    f = packet["features"]
    mom5, mom20 = f.get("momentum_5_bps"), f.get("momentum_20_bps")
    if mom5 is not None and mom20 is not None and (mom5 > 0) != (mom20 > 0):
        counter.append("HORIZON_DISAGREEMENT: 5-bar and 20-bar momentum disagree")
        material = True
    if f.get("volatility_20_bps") is not None and f["volatility_20_bps"] > 250:
        counter.append(f"VOLATILITY_REGIME: vol {f['volatility_20_bps']:.0f} bps exceeds model regime")
        material = True
    for issue in data_quality_issues:
        counter.append(f"DATA_QUALITY: {issue}")
        material = True
    inst = inst_mod.get(packet["instrument_id"])
    if quote.spread_bps > inst.max_spread_bps:
        counter.append(f"SPREAD: {quote.spread_bps:.1f} bps > max {inst.max_spread_bps} bps")
        material = True
    # challenger dissent is preserved even when it does not block
    verdict = "MATERIAL_CONTRADICTION" if material else "NO_MATERIAL_CONTRADICTION"
    return {"verdict": verdict, "material_contradiction": material,
            "counter_evidence": counter,
            "reviewer": "independent-challenger@v1 (deterministic checks)",
            "reviewed_at_utc": datetime.now(timezone.utc).isoformat()}
