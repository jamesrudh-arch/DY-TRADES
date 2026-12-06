"""Independent opportunity verification (Phase 2, directive Phase 5).

11 gates in order. A trade can be rejected even if every research
discipline supports it — adversarial review, net economics, liquidity,
portfolio fit and the deterministic risk gate each hold a veto.
No single score authorises anything.
"""
from __future__ import annotations

from typing import List, Optional

from . import decision as dec
from . import instruments as inst_mod
from .features import features_at
from .intelligence import adversarial, run_all_disciplines
from .market_data import Bar, Quote, validate_quote


def classify_regime(bars: List[Bar]) -> dict:
    if len(bars) < 60:
        return {"regime": "UNKNOWN", "reason": "need ≥60 bars"}
    f = features_at(bars, len(bars) - 1)
    vol = f["volatility_20_bps"] or 0
    mom20 = f["momentum_20_bps"] or 0
    sma5, sma60 = f["sma_fast_5"], None
    c = [b.close for b in bars]
    sma60v = sum(c[-60:]) / 60
    if vol >= 150:
        regime = "HIGH_VOLATILITY"
    elif abs(mom20) >= 100 and sma5 and sma5 > sma60v:
        regime = "TRENDING_UP"
    elif abs(mom20) >= 100 and sma5 and sma5 < sma60v:
        regime = "TRENDING_DOWN"
    elif vol <= 40:
        regime = "LOW_VOLATILITY_RANGE"
    else:
        regime = "RANGING"
    return {"regime": regime, "volatility_20_bps": round(vol, 1),
            "momentum_20_bps": round(mom20, 1)}


def verify(packet: dict, bars: List[Bar], quote: Quote, *,
           context: Optional[dict] = None, portfolio_check: Optional[dict] = None,
           data_issues: Optional[List[str]] = None) -> dict:
    """Run all 11 gates; return VerificationReport with explicit state."""
    context = context or {}
    inst = inst_mod.get(packet["instrument_id"])
    if data_issues is None:
        from datetime import timedelta as _td
        eval_now = max(quote.ts, bars[-1].ts + _td(seconds=60)) if bars else quote.ts
        issues = validate_quote(quote, now=eval_now)
    else:
        issues = data_issues
    gates: dict = {}
    reasons: List[str] = []

    # 1 instrument eligibility
    # A quote label must not make unrelated or mixed-source bars eligible.
    bar_sources = {b.source.split("(")[0].strip() for b in bars}
    quote_source = quote.source.split("(")[0].strip()
    matched = bool(bars) and len(bar_sources) == 1 and all(
        b.instrument_id == inst.instrument_id for b in bars) and quote.instrument_id == inst.instrument_id
    if matched:
        bar_source = next(iter(bar_sources))
        matched = quote_source in (bar_source, "DERIVED_FROM_" + bar_source)
    elig = inst_mod.eligibility(inst, bar_sources if matched else set())
    gates["1_instrument_eligibility"] = {"pass": matched and elig["research_eligible"], "detail": elig}
    if not gates["1_instrument_eligibility"]["pass"]:
        reasons.append("NO_ELIGIBLE_DATA_SOURCE")
    # 2 data integrity
    gates["2_data_integrity"] = {"pass": not issues, "issues": issues}
    if issues:
        reasons.append(f"DATA_INTEGRITY: {','.join(issues)}")
    # 3 regime
    regime = classify_regime(bars)
    gates["3_market_regime"] = {"pass": regime["regime"] != "UNKNOWN", "detail": regime}
    if regime["regime"] == "UNKNOWN":
        reasons.append("REGIME_UNKNOWN: insufficient bars")
    # 4 disciplines (multi-timeframe inside technical, fundamentals/macro context)
    reports = run_all_disciplines(bars, quote, inst, context)
    adv = adversarial(packet, reports, issues)
    gates["4_discipline_evidence"] = {
        "pass": any(r["status"] == "OK" for r in reports),
        "reports": reports}
    # 5 checks that both assessments actually ran. An explicit insufficient
    # status is disclosed and handled by adversarial review, not misrepresented
    # as sufficient evidence; missing, duplicate or malformed reports fail.
    fm = [r for r in reports if r["discipline"] in ("FUNDAMENTAL", "MACROECONOMIC")]
    fm_assessed = (len(fm) == 2 and {r['discipline'] for r in fm} == {'FUNDAMENTAL', 'MACROECONOMIC'}
                   and all(r.get('status') in ('OK', 'INSUFFICIENT_EVIDENCE') for r in fm))
    gates["5_fundamental_macro_context"] = {
        "pass": fm_assessed,
        "detail": [{"discipline": r["discipline"], "status": r.get("status")} for r in fm]}
    if not fm_assessed:
        reasons.append("FUNDAMENTAL_MACRO_NOT_ASSESSED")
    # 6 quantitative validity
    quant = next(r for r in reports if r["discipline"] == "QUANTITATIVE")
    gates["6_quantitative_validity"] = {"pass": quant["status"] == "OK", "detail": quant["evidence"]}
    # 7 expected return vs costs
    edge, costs = packet.get("expected_edge_bps", 0.0), packet.get("estimated_costs_bps", 1e18)
    gates["7_net_economics"] = {"pass": edge > costs * 1.5,
                                "expected_edge_bps": edge, "estimated_costs_bps": costs}
    if not gates["7_net_economics"]["pass"]:
        reasons.append(f"WEAK_NET_EDGE: {edge:.1f} vs {costs:.1f} bps (need >1.5x)")
    # 8 liquidity / execution feasibility
    micro = next(r for r in reports if r["discipline"] == "MICROSTRUCTURE")
    gates["8_liquidity_execution"] = {"pass": micro["stance"] != "AGAINST_BOTH", "detail": micro["findings"]}
    if micro["stance"] == "AGAINST_BOTH":
        reasons.append("EXECUTION_INFEASIBLE: spread too wide")
    # 9 adversarial review (veto) — Phase-4 10-question checklist layered on
    from .adversarial import adversarial_checklist
    from .intelligence import regime_transition as _rt
    checklist = adversarial_checklist(packet, bars, quote, reports, issues,
                                      regime_transition=_rt(bars),
                                      overfit_flag=(context or {}).get("overfit_flag"))
    adv_material = adv["material_contradiction"] or checklist["material_contradiction"]
    gates["9_adversarial_review"] = {"pass": not adv_material,
                                     "counter_evidence": adv["counter_evidence"] + checklist["counter_evidence"],
                                     "checklist": checklist}
    if adv_material:
        reasons.append("ADVERSARIAL_MATERIAL_CONTRADICTION")
    # A missing or malformed portfolio assessment cannot qualify for paper.
    if not isinstance(portfolio_check, dict):
        gates["10_portfolio_fit"] = {"pass": False, "detail": "not assessed (missing or malformed portfolio context)"}
        reasons.append("PORTFOLIO_FIT_UNASSESSED")
    else:
        portfolio_pass = portfolio_check.get("pass") is True
        gates["10_portfolio_fit"] = {"pass": portfolio_pass, "detail": portfolio_check}
        if not portfolio_pass:
            reasons.append("PORTFOLIO_FIT_FAIL: " + "; ".join(portfolio_check.get("reasons", [])))
    # 11 deterministic risk approval happens in engine after verification;
    # verification itself never approves execution.
    gates["11_deterministic_risk_gate"] = {"pass": None,
                                           "detail": "evaluated by RiskGate in engine after QUALIFIED_FOR_PAPER"}

    hard_fail = any(g.get("pass") is False for g in gates.values())
    if len(bars) < dec.MIN_BARS:
        state = dec.INSUFFICIENT_EVIDENCE
        reasons.append(f"INSUFFICIENT_BARS: {len(bars)} < {dec.MIN_BARS}")
    elif hard_fail:
        state = dec.REJECTED
    else:
        state = dec.QUALIFIED_FOR_PAPER
    if state == dec.QUALIFIED_FOR_PAPER:
        reasons = ["RESEARCH_GATES_PASSED_RISK_PENDING"]
    return {
        "candidate_id": packet["candidate_id"],
        "instrument_id": packet["instrument_id"],
        "state": state,
        "is_no_trade": state in (dec.REJECTED, dec.INSUFFICIENT_EVIDENCE),
        "reasons": reasons,
        "regime": regime,
        "gates": gates,
        "discipline_reports": reports,
        "adversarial": adv,
        "transitions": [dec.OBSERVING, dec.RESEARCHING, dec.CHALLENGING, state],
    }
