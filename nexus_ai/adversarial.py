"""Adversarial market review (Phase 4 §5): ten explicit challenges.

Each question returns a finding; material findings veto qualification even
when every research discipline supports the trade. Disagreements preserved.
"""
from __future__ import annotations

from typing import List, Optional

from .market_data import Bar, Quote


def adversarial_checklist(packet: dict, bars: List[Bar], quote: Quote,
                          discipline_reports: List[dict],
                          data_issues: List[str],
                          regime_transition: Optional[dict] = None,
                          overfit_flag: Optional[bool] = None) -> dict:
    checks = []
    def add(q, finding, material):
        checks.append({"question": q, "finding": finding, "material": bool(material)})

    f = packet.get("features", {})
    # 1 invalidation
    inv = packet.get("invalidation_conditions") or []
    add("What could invalidate the thesis?",
        f"invalidation conditions recorded: {inv}" if inv else "NONE RECORDED — thesis not falsifiable",
        not inv)
    # 2 contradictions
    stances = {r["stance"] for r in discipline_reports if r["stance"] in ("SUPPORT_BUY", "SUPPORT_SELL")}
    add("What evidence contradicts it?",
        "disciplines support OPPOSITE directions" if len(stances) > 1 else "no directional discipline conflict",
        len(stances) > 1)
    # 3 bad data?
    quant = next((r for r in discipline_reports if r["discipline"] == "QUANTITATIVE"), {})
    anomaly = bool(quant.get("evidence", {}).get("anomaly"))
    add("Is the opportunity caused by bad data?",
        ("data issues: " + ", ".join(data_issues)) if data_issues else
        ("latest return is a ≥3σ anomaly — verify source data" if anomaly else "no data-quality flags"),
        bool(data_issues) or anomaly)
    # 4 priced in?
    rsi = None
    tech = next((r for r in discipline_reports if r["discipline"] == "TECHNICAL"), {})
    rsi = tech.get("evidence", {}).get("rsi14")
    pos = tech.get("evidence", {}).get("pos_in_20_range")
    priced = (rsi is not None and ((packet.get("side") == "BUY" and rsi >= 75) or
                                   (packet.get("side") == "SELL" and rsi <= 25)))
    add("Is the market already pricing in the information?",
        f"RSI {rsi} + range position {pos} suggest move is extended" if priced else "no exhaustion signature",
        priced)
    # 5 overfitted?
    tstat = quant.get("evidence", {}).get("t_stat", 0) or 0
    add("Is the strategy overfitted?",
        "discovery overfitting flag raised" if overfit_flag else
        (f"quant t-stat only {tstat:+.2f} — evidence weak/possibly tuned" if abs(tstat) < 1.0 else "t-stat adequate (not proof)"),
        bool(overfit_flag) or abs(tstat) < 1.0)
    # 6 costs
    edge, costs = packet.get("expected_edge_bps", 0), packet.get("estimated_costs_bps", 1e18)
    add("Are transaction costs eliminating the edge?",
        f"edge {edge:.1f} bps vs est costs {costs:.1f} bps (need >1.5×)",
        not (edge > costs * 1.5))
    # 7 liquidity
    micro = next((r for r in discipline_reports if r["discipline"] == "MICROSTRUCTURE"), {})
    add("Is liquidity insufficient?",
        "; ".join(micro.get("findings", [])[:1]) or "spread acceptable",
        micro.get("stance") == "AGAINST_BOTH")
    # 8 regime changing
    changed = bool(regime_transition and regime_transition.get("transition") == "CHANGED")
    add("Is the market regime changing?",
        f"regime transition detected: {regime_transition}" if changed else "regime stable over lookback",
        changed)
    # 9 risk disproportionate
    vol = f.get("volatility_20_bps") or 0
    ratio = (edge / vol) if vol else 0
    add("Is risk disproportionate to expected return?",
        f"edge/vol ratio {ratio:.2f} (edge {edge:.0f}bps vs vol {vol:.0f}bps)",
        ratio < 0.5)
    # 10 unreliable prediction dependence
    thin = sum(1 for r in discipline_reports if r["status"] == "INSUFFICIENT_EVIDENCE")
    add("Is the opportunity dependent on an unreliable prediction?",
        f"{thin} disciplines have insufficient evidence; quant probability is uncalibrated" if thin >= 2 else "evidence base adequate",
        thin >= 4)

    material = [c for c in checks if c["material"]]
    return {"checks": checks, "material_count": len(material),
            "material_contradiction": bool(material),
            "verdict": "REJECT — adversarial findings are material" if material else "NO_MATERIAL_CONTRADICTION",
            "counter_evidence": [f"{c['question']} → {c['finding']}" for c in material]}
