"""Portfolio intelligence (Phase 2): correlation, concentration, exposures,
stress testing and position sizing. A good trade can still be rejected
here because the portfolio cannot responsibly accommodate it.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

from . import instruments as inst_mod
from .market_data import Bar


def _notional(pos, mark):
    inst = inst_mod.get(pos["instrument_id"])
    return abs(pos["qty"]) * mark * inst.contract_multiplier


def exposures(positions: List[dict], marks: Dict[str, float]) -> dict:
    """positions: [{instrument_id, qty}] (signed)."""
    by_asset, by_sector, by_currency = {}, {}, {}
    gross = 0.0
    for p in positions:
        inst = inst_mod.get(p["instrument_id"])
        mark = marks.get(p["instrument_id"], inst.start_price)
        n = _notional(p, mark) * (1 if p["qty"] >= 0 else 1)  # gross uses abs
        gross += n
        by_asset[inst.asset_class] = by_asset.get(inst.asset_class, 0.0) + n
        by_sector[inst.sector] = by_sector.get(inst.sector, 0.0) + n
        ccy = inst.quote_currency
        by_currency[ccy] = by_currency.get(ccy, 0.0) + n * (1 if p["qty"] >= 0 else -1)
    def shares(d):
        return {k: round(v / gross, 4) if gross else 0.0 for k, v in sorted(d.items())}
    hhi = sum((v / gross) ** 2 for v in by_asset.values()) if gross else 0.0
    return {"gross_exposure": round(gross, 2),
            "by_asset_class": shares(by_asset), "by_sector": shares(by_sector),
            "net_by_currency": {k: round(v, 2) for k, v in sorted(by_currency.items())},
            "concentration_hhi_by_asset": round(hhi, 4),
            "concentration_note": "HHI>0.25 = highly concentrated by asset class"}


def correlations(bars_by_instrument: Dict[str, List[Bar]]) -> dict:
    def rets(bl):
        c = [b.close for b in bl]
        return [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    ids = sorted(bars_by_instrument)
    matrix = {}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ra, rb = rets(bars_by_instrument[a]), rets(bars_by_instrument[b])
            n = min(len(ra), len(rb))
            if n < 20:
                continue
            x, y = ra[-n:], rb[-n:]
            mx, my = sum(x) / n, sum(y) / n
            num = sum((x[k] - mx) * (y[k] - my) for k in range(n))
            den = (sum((v - mx) ** 2 for v in x) * sum((v - my) ** 2 for v in y)) ** 0.5
            matrix[f"{a}|{b}"] = round(num / den, 3) if den else 0.0
    return {"pairwise_correlations": matrix, "n_pairs": len(matrix)}


# adverse price shocks by asset class for stress tests (assumptions, disclosed)
SHOCKS = {"FX": -0.02, "EQUITY": -0.10, "ETF": -0.10, "INDEX": -0.10,
          "CRYPTO": -0.25, "FUTURES": -0.08, "METAL": -0.08, "ENERGY": -0.15,
          "AGRI": -0.10, "FIXED_INCOME": -0.03, "OPTION": -0.30}


def stress_test(positions: List[dict], marks: Dict[str, float],
                shocks: Optional[dict] = None) -> dict:
    shocks = shocks or SHOCKS
    total_loss = 0.0
    per_position = []
    for p in positions:
        inst = inst_mod.get(p["instrument_id"])
        mark = marks.get(p["instrument_id"], inst.start_price)
        shock = shocks.get(inst.asset_class, -0.10)
        # long loses when price falls; short gains. Options use shock x leverage-ish via notional.
        pnl = p["qty"] * mark * shock * inst.contract_multiplier
        total_loss += pnl
        per_position.append({"instrument_id": p["instrument_id"], "qty": p["qty"],
                             "shock_pct": shock * 100, "stress_pnl": round(pnl, 2)})
    return {"stress_pnl_total": round(total_loss, 2),
            "assumptions": "asset-class adverse shocks (see SHOCKS); correlated selloff scenario",
            "per_position": per_position}


def margin_utilisation(cash: float, positions: List[dict], marks: Dict[str, float]) -> dict:
    used = 0.0
    for p in positions:
        inst = inst_mod.get(p["instrument_id"])
        mark = marks.get(p["instrument_id"], inst.start_price)
        used += abs(p["qty"]) * mark * inst.contract_multiplier * inst.margin_fraction
    return {"margin_used": round(used, 2), "cash": round(cash, 2),
            "utilisation_pct_of_cash": round(used / cash * 100, 2) if cash > 0 else None}


def correlation_clusters(bars_by_instrument: Dict[str, List[Bar]],
                         threshold: float = 0.7) -> dict:
    """Connected components of instruments with |corr| >= threshold."""
    corr = correlations(bars_by_instrument)["pairwise_correlations"]
    ids = sorted(bars_by_instrument)
    parent = {i: i for i in ids}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for pair, c in corr.items():
        if abs(c) >= threshold:
            a, b = pair.split("|")
            parent[find(a)] = find(b)
    clusters: Dict[str, List[str]] = {}
    for i in ids:
        clusters.setdefault(find(i), []).append(i)
    return {"threshold": threshold,
            "clusters": [sorted(v) for v in clusters.values() if len(v) > 1],
            "singletons": [v[0] for v in clusters.values() if len(v) == 1],
            "note": "Cluster members fall together — diversification inside a cluster is illusory."}


def _portfolio_returns(positions, bars_by_instrument, marks):
    """Historical portfolio return series (equal-weight by current notional)."""
    series = []
    weights = {}
    total = 0.0
    for p in positions:
        inst = inst_mod.get(p["instrument_id"])
        n = abs(p["qty"]) * marks.get(p["instrument_id"], inst.start_price) * inst.contract_multiplier
        weights[p["instrument_id"]] = (1 if p["qty"] >= 0 else -1) * n
        total += n
    if total == 0:
        return [], weights
    rets_by = {}
    for iid, bl in bars_by_instrument.items():
        c = [b.close for b in bl]
        rets_by[iid] = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    n = min((len(r) for r in rets_by.values()), default=0)
    for t in range(n):
        r = sum(weights[iid] / total * rets_by[iid][-n + t] for iid in weights if iid in rets_by)
        series.append(r)
    return series, weights


def tail_risk(positions: List[dict], bars_by_instrument: Dict[str, List[Bar]],
              marks: Dict[str, float], confidence: float = 0.95) -> dict:
    """Historical VaR / Expected Shortfall on the current book (labelled data)."""
    gross = exposures(positions, marks)["gross_exposure"]
    series, _ = _portfolio_returns(positions, bars_by_instrument, marks)
    if len(series) < 20 or gross == 0:
        return {"var_pct": None, "expected_shortfall_pct": None, "var_currency": None,
                "es_currency": None, "n_observations": len(series),
                "reason": "insufficient history or empty book"}
    s = sorted(series)
    var_idx = max(0, int((1 - confidence) * len(s)) - 1)
    var = s[var_idx]
    tail = s[: var_idx + 1] or s[:1]
    es = sum(tail) / len(tail)
    return {"var_pct": round(var * 100, 3), "expected_shortfall_pct": round(es * 100, 3),
            "var_currency": round(var * gross, 2), "es_currency": round(es * gross, 2),
            "confidence": confidence, "n_observations": len(s),
            "note": "Historical simulation on labelled bars; fat tails/regime breaks not captured."}


def liquidity_stress(positions: List[dict], bars_by_instrument: Dict[str, List[Bar]],
                     participation: float = 0.20) -> dict:
    """Days-to-liquidate at 20% of average daily volume per instrument."""
    out = []
    for p in positions:
        bl = bars_by_instrument.get(p["instrument_id"], [])
        if not bl:
            out.append({"instrument_id": p["instrument_id"], "days_to_liquidate": None,
                        "reason": "no volume history"})
            continue
        adv = sum(b.volume for b in bl[-20:]) / min(20, len(bl))
        daily = adv * participation
        days = abs(p["qty"]) / daily if daily > 0 else None
        out.append({"instrument_id": p["instrument_id"], "qty": abs(p["qty"]),
                    "adv20": round(adv, 2), "days_to_liquidate_at_20pct": round(days, 2) if days else None})
    worst = max((o["days_to_liquidate_at_20pct"] or 0) for o in out) if out else 0
    return {"per_position": out, "worst_days_to_liquidate": round(worst, 2),
            "note": "Assumes constant participation; real liquidity vanishes in stress."}


def margin_stress(positions: List[dict], marks: Dict[str, float], cash: float,
                  adverse_move_pct: float = -10.0) -> dict:
    """Margin-call proximity: loss at adverse move vs cash buffer."""
    total_loss = 0.0
    for p in positions:
        inst = inst_mod.get(p["instrument_id"])
        mark = marks.get(p["instrument_id"], inst.start_price)
        move = adverse_move_pct / 100.0 if p["qty"] >= 0 else -adverse_move_pct / 100.0
        total_loss += p["qty"] * mark * move * inst.contract_multiplier
    loss = abs(total_loss) if total_loss < 0 else 0.0
    return {"adverse_move_pct": adverse_move_pct, "stress_loss": round(loss, 2),
            "cash": round(cash, 2),
            "breaches_cash": loss > cash,
            "note": "Uniform adverse move scenario; gaps/slippage would worsen it."}


def risk_attribution(positions: List[dict], bars_by_instrument: Dict[str, List[Bar]],
                     marks: Dict[str, float]) -> dict:
    """Per-position contribution to portfolio volatility (marginal approx)."""
    series, weights = _portfolio_returns(positions, bars_by_instrument, marks)
    gross = sum(abs(w) for w in weights.values()) or 1.0
    contrib = {}
    for iid, w in weights.items():
        bl = bars_by_instrument.get(iid, [])
        c = [b.close for b in bl]
        r = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
        if len(r) < 10 or len(series) < 10:
            contrib[iid] = None; continue
        n = min(len(r), len(series))
        # covariance of instrument returns with portfolio returns × weight share
        a, b = r[-n:], series[-n:]
        ma, mb = sum(a) / n, sum(b) / n
        cov = sum((a[i] - ma) * (b[i] - mb) for i in range(n)) / n
        contrib[iid] = round(cov * (w / gross), 8)
    return {"variance_contributions": contrib,
            "note": "Euler-style marginal contributions (approx); negatives = hedging benefit."}


def advanced_portfolio_report(positions: List[dict], bars_by_instrument: Dict[str, List[Bar]],
                              marks: Dict[str, float], cash: float) -> dict:
    return {"exposures": exposures(positions, marks),
            "clusters": correlation_clusters(bars_by_instrument),
            "tail_risk": tail_risk(positions, bars_by_instrument, marks),
            "liquidity": liquidity_stress(positions, bars_by_instrument),
            "margin_stress": margin_stress(positions, marks, cash),
            "risk_attribution": risk_attribution(positions, bars_by_instrument, marks),
            "stress": stress_test(positions, marks),
            "note": "Computed on labelled (possibly synthetic replay) bars — methodology, not live risk truth."}


CRISIS_SCENARIOS = {
    # Hypothetical shock vectors by asset class (labelled hypothetical).
    "COVID_2020_STYLE": {"EQUITY": -0.30, "ETF": -0.30, "INDEX": -0.30, "CRYPTO": -0.45,
                         "FUTURES": -0.20, "METAL": +0.05, "ENERGY": -0.40, "AGRI": -0.10,
                         "FX": -0.03, "FIXED_INCOME": +0.08, "OPTION": -0.60},
    "RATE_SHOCK_2022_STYLE": {"EQUITY": -0.20, "ETF": -0.18, "INDEX": -0.20, "CRYPTO": -0.35,
                              "FUTURES": -0.12, "METAL": -0.10, "ENERGY": +0.10, "AGRI": +0.05,
                              "FX": -0.02, "FIXED_INCOME": -0.15, "OPTION": -0.40},
    "LIQUIDITY_CRUNCH": {"EQUITY": -0.15, "ETF": -0.15, "INDEX": -0.15, "CRYPTO": -0.50,
                        "FUTURES": -0.10, "METAL": -0.20, "ENERGY": -0.25, "AGRI": -0.15,
                        "FX": -0.05, "FIXED_INCOME": -0.05, "OPTION": -0.70},
}


def crisis_simulations(positions: List[dict], marks: Dict[str, float],
                       scenarios: Optional[dict] = None) -> dict:
    scenarios = scenarios or CRISIS_SCENARIOS
    results = {}
    for name, shocks in scenarios.items():
        total = 0.0
        for p in positions:
            inst = inst_mod.get(p["instrument_id"])
            mark = marks.get(p["instrument_id"], inst.start_price)
            shock = shocks.get(inst.asset_class, -0.15)
            total += p["qty"] * mark * shock * inst.contract_multiplier
        results[name] = {"pnl": round(total, 2),
                         "kind": "HYPOTHETICAL_SCENARIO (not observed data)"}
    return {"scenarios": results,
            "note": "Shock vectors are stylised hypotheticals inspired by historical episodes — "
                    "not replays of actual crisis data. Compare magnitudes, not predictions."}


def gap_risk(positions: List[dict], bars_by_instrument: Dict[str, List[Bar]],
             marks: Dict[str, float]) -> dict:
    """Gap risk from each instrument's own historical overnight/largest-move distribution."""
    out = []
    for p in positions:
        bl = bars_by_instrument.get(p["instrument_id"], [])
        if len(bl) < 20:
            out.append({"instrument_id": p["instrument_id"], "gap_risk": None})
            continue
        c = [b.close for b in bl]
        rets = sorted(abs(c[i] / c[i - 1] - 1) for i in range(1, len(c)))
        p99 = rets[int(0.99 * (len(rets) - 1))]
        inst = inst_mod.get(p["instrument_id"])
        mark = marks.get(p["instrument_id"], inst.start_price)
        worst = abs(p["qty"]) * mark * p99 * inst.contract_multiplier
        out.append({"instrument_id": p["instrument_id"],
                    "hist_1pct_abs_move_pct": round(p99 * 100, 2),
                    "gap_loss_at_1pct_move": round(worst, 2)})
    return {"per_position": out,
            "total_gap_loss_1pct": round(sum(o.get("gap_loss_at_1pct_move") or 0 for o in out), 2),
            "note": "1-in-100 historical absolute move per instrument, applied adversely to direction."}


def funding_stress(positions: List[dict], marks: Dict[str, float],
                   stressed_rate_bps_per_period: float = 50.0, periods: int = 9) -> dict:
    """Cost if perp funding spikes to stressed rate for `periods` (longs pay)."""
    total = 0.0; rows = []
    for p in positions:
        inst = inst_mod.get(p["instrument_id"])
        if not inst.funding_applies:
            continue
        mark = marks.get(p["instrument_id"], inst.start_price)
        cost = -p["qty"] * mark * inst.contract_multiplier * stressed_rate_bps_per_period / 10_000.0 * periods
        total += cost
        rows.append({"instrument_id": p["instrument_id"], "funding_cash_stressed": round(cost, 2)})
    return {"per_position": rows, "total_funding_cash": round(total, 2),
            "assumption": f"{stressed_rate_bps_per_period} bps × {periods} periods (3 days at 8h)",
            "note": "Only funding_applies instruments (crypto perps) are charged."}


def portfolio_fit_check(candidate_instrument: str, side: str, proposed_notional: float,
                        positions: List[dict], marks: Dict[str, float],
                        max_position_notional: float = 500_000.0,
                        max_gross_exposure: float = 2_000_000.0,
                        max_hhi: float = 0.35) -> dict:
    """Gate-10 check: would this trade breach concentration/gross limits?"""
    reasons = []
    # Never use an instrument's static start price as a risk mark. Missing,
    # non-finite, or non-positive marks make portfolio fit indeterminate.
    def finite_number(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        try:
            return math.isfinite(value)
        except OverflowError:
            return False
    if not finite_number(proposed_notional) or proposed_notional < 0:
        reasons.append("INVALID_PROPOSED_NOTIONAL")
    if side not in ("BUY", "SELL"):
        reasons.append("INVALID_SIDE")
    if not isinstance(candidate_instrument, str) or candidate_instrument not in inst_mod.INSTRUMENTS:
        reasons.append("INVALID_CANDIDATE_INSTRUMENT")
    if (not finite_number(max_position_notional) or max_position_notional <= 0 or
        not finite_number(max_gross_exposure) or max_gross_exposure <= 0 or
        not finite_number(max_hhi) or not 0 <= max_hhi <= 1):
        reasons.append("INVALID_PORTFOLIO_LIMITS")
    active_positions = []
    for p in positions:
        if not isinstance(p, dict):
            reasons.append("INVALID_POSITION")
            continue
        qty = p.get("qty")
        if not finite_number(qty):
            reasons.append("INVALID_POSITION_QUANTITY")
            continue
        if qty == 0:
            continue
        iid = p.get("instrument_id")
        if not isinstance(iid, str) or iid not in inst_mod.INSTRUMENTS:
            reasons.append("INVALID_POSITION_INSTRUMENT")
            continue
        mark = marks.get(iid)
        if not finite_number(mark) or mark <= 0:
            reasons.append("PORTFOLIO_MARK_UNAVAILABLE:" + iid)
        else:
            try:
                if not math.isfinite(_notional(p, mark)):
                    reasons.append("INVALID_POSITION_NOTIONAL")
                else:
                    active_positions.append(p)
            except OverflowError:
                reasons.append("INVALID_POSITION_NOTIONAL")
    if reasons:
        return {"pass": False, "reasons": reasons,
                "pro_forma_hhi": None, "gross_exposure_now": None}
    positions = active_positions
    try:
        total = sum(_notional(p, marks[p['instrument_id']]) for p in positions)
        if not math.isfinite(total + proposed_notional):
            raise OverflowError
    except OverflowError:
        return {"pass": False, "reasons": ["INVALID_PORTFOLIO_NOTIONAL"],
                "pro_forma_hhi": None, "gross_exposure_now": None}
    exp = exposures(positions, marks)
    inst = inst_mod.get(candidate_instrument)
    same = sum(_notional(p, marks.get(p["instrument_id"], inst_mod.get(p["instrument_id"]).start_price))
               for p in positions if p["instrument_id"] == candidate_instrument)
    if same + proposed_notional > max_position_notional:
        reasons.append(f"POSITION_LIMIT: {same + proposed_notional:.0f} > {max_position_notional:.0f}")
    if exp["gross_exposure"] + proposed_notional > max_gross_exposure:
        reasons.append(f"GROSS_LIMIT: {exp['gross_exposure'] + proposed_notional:.0f} > {max_gross_exposure:.0f}")
    # pro-forma HHI by asset class
    by_asset = {}
    for p in positions:
        pi = inst_mod.get(p["instrument_id"])
        by_asset[pi.asset_class] = by_asset.get(pi.asset_class, 0.0) + \
            _notional(p, marks.get(p["instrument_id"], pi.start_price))
    by_asset[inst.asset_class] = by_asset.get(inst.asset_class, 0.0) + proposed_notional
    gross = sum(by_asset.values()) or 1.0
    hhi = sum((v / gross) ** 2 for v in by_asset.values())
    if hhi > max_hhi and gross > proposed_notional:  # only meaningful with existing book
        reasons.append(f"CONCENTRATION: pro-forma HHI {hhi:.2f} > {max_hhi}")
    return {"pass": not reasons, "reasons": reasons,
            "pro_forma_hhi": round(hhi, 4), "gross_exposure_now": exp["gross_exposure"]}
