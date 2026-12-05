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


def portfolio_fit_check(candidate_instrument: str, side: str, proposed_notional: float,
                        positions: List[dict], marks: Dict[str, float],
                        max_position_notional: float = 500_000.0,
                        max_gross_exposure: float = 2_000_000.0,
                        max_hhi: float = 0.35) -> dict:
    """Gate-10 check: would this trade breach concentration/gross limits?"""
    reasons = []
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
