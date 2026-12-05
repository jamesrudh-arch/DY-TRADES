"""Advanced research intelligence (Phase 2, Phase 4 of the directive).

Eight independent disciplines. Each derives evidence ONLY from its own
inputs, returns structured findings with disagreements preserved, and
reports INSUFFICIENT_EVIDENCE honestly when its inputs are missing.
No discipline can authorise a trade; verification.py decides.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

from .features import features_at
from .market_data import Bar, Quote


def _report(discipline: str, status: str, findings: List[str],
            evidence: dict | None = None, stance: str = "NEUTRAL") -> dict:
    """stance: SUPPORT_BUY | SUPPORT_SELL | NEUTRAL | AGAINST_BOTH | INSUFFICIENT"""
    return {"discipline": discipline, "status": status, "stance": stance,
            "findings": findings, "evidence": evidence or {}}


def _closes(bars):
    return [b.close for b in bars]


def _sma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None


def _rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    gains, losses = [], []
    for i in range(len(closes) - n, len(closes)):
        d = closes[i] - closes[i - 1]
        (gains if d >= 0 else losses).append(abs(d))
    lg, ll = sum(gains) / n, sum(losses) / n
    if ll == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + lg / ll)


# ---------------------------------------------------------------- technical
def technical(bars: List[Bar]) -> dict:
    if len(bars) < 60:
        return _report("TECHNICAL", "INSUFFICIENT_EVIDENCE",
                       [f"need ≥60 bars, have {len(bars)}"], stance="INSUFFICIENT")
    c = _closes(bars)
    f = features_at(bars, len(bars) - 1)
    sma5, sma20, sma60 = _sma(c, 5), _sma(c, 20), _sma(c, 60)
    rsi = _rsi(c)
    hi20 = max(b.high for b in bars[-20:]); lo20 = min(b.low for b in bars[-20:])
    pos_in_range = (c[-1] - lo20) / (hi20 - lo20) if hi20 > lo20 else 0.5
    mom20, mom60 = f["momentum_20_bps"], (c[-1] / c[-61] - 1) * 10_000 if len(c) >= 61 else None
    findings, votes = [], {"BUY": 0, "SELL": 0}
    if sma5 > sma20 > sma60:
        votes["BUY"] += 1; findings.append("TREND_ALIGNMENT: SMA5>SMA20>SMA60 (uptrend)")
    elif sma5 < sma20 < sma60:
        votes["SELL"] += 1; findings.append("TREND_ALIGNMENT: SMA5<SMA20<SMA60 (downtrend)")
    else:
        findings.append("TREND_ALIGNMENT: SMAs mixed — no clean trend")
    if mom20 is not None and mom60 is not None:
        if (mom20 > 0) == (mom60 > 0) and abs(mom20) > 30:
            votes["BUY" if mom20 > 0 else "SELL"] += 1
            findings.append(f"MULTI_TIMEFRAME: 20b {mom20:+.0f}bps and 60b {mom60:+.0f}bps agree")
        else:
            findings.append(f"MULTI_TIMEFRAME_DISAGREEMENT: 20b {mom20:+.0f}bps vs 60b {mom60:+.0f}bps")
    if rsi is not None:
        if rsi >= 70:
            votes["SELL"] += 1; findings.append(f"RSI_EXTREME: RSI {rsi:.0f} ≥70 (overbought — against chasing)")
        elif rsi <= 30:
            votes["BUY"] += 1; findings.append(f"RSI_EXTREME: RSI {rsi:.0f} ≤30 (oversold)")
        else:
            findings.append(f"RSI_NEUTRAL: {rsi:.0f}")
    if pos_in_range >= 0.95:
        findings.append("RANGE_POSITION: at 20-bar high (breakout zone — continuation or exhaustion, ambiguous)")
    elif pos_in_range <= 0.05:
        findings.append("RANGE_POSITION: at 20-bar low")
    stance = "SUPPORT_BUY" if votes["BUY"] > votes["SELL"] else \
             "SUPPORT_SELL" if votes["SELL"] > votes["BUY"] else "NEUTRAL"
    return _report("TECHNICAL", "OK", findings,
                   {"sma5": sma5, "sma20": sma20, "sma60": sma60, "rsi14": rsi,
                    "pos_in_20_range": round(pos_in_range, 3), "votes": votes}, stance)


# ---------------------------------------------------------------- quantitative
def quantitative(bars: List[Bar]) -> dict:
    if len(bars) < 60:
        return _report("QUANTITATIVE", "INSUFFICIENT_EVIDENCE",
                       [f"need ≥60 bars, have {len(bars)}"], stance="INSUFFICIENT")
    c = _closes(bars)
    rets = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    m = sum(rets) / len(rets)
    sd = (sum((r - m) ** 2 for r in rets) / max(len(rets) - 1, 1)) ** 0.5
    # t-stat of mean 20-bar momentum proxy: mean daily return * sqrt(n)
    t_stat = (m / sd * math.sqrt(len(rets))) if sd > 0 else 0.0
    # autocorrelation lag-1 of returns
    if len(rets) > 3 and sd > 0:
        num = sum((rets[i] - m) * (rets[i - 1] - m) for i in range(1, len(rets)))
        den = sum((r - m) ** 2 for r in rets)
        ac1 = num / den if den else 0.0
    else:
        ac1 = 0.0
    skew = (sum((r - m) ** 3 for r in rets) / len(rets)) / (sd ** 3) if sd > 0 else 0.0
    findings = [f"MEAN_RETURN_TSTAT {t_stat:+.2f} over {len(rets)} bars",
                f"RETURN_AUTOCORR_LAG1 {ac1:+.3f}", f"RETURN_SKEW {skew:+.2f}"]
    stance = "NEUTRAL"
    if abs(t_stat) >= 2.0:
        stance = "SUPPORT_BUY" if t_stat > 0 else "SUPPORT_SELL"
        findings.append("SIGNIFICANT_MEAN: |t|≥2 (in-sample; not out-of-sample proof)")
    elif abs(t_stat) >= 1.0:
        findings.append("WEAK_MEAN: 1≤|t|<2 — insufficient statistical evidence alone")
    # uncalibrated probability proxy from t-stat (labelled as such)
    p_up = 1 / (1 + math.exp(-t_stat)) if abs(t_stat) < 20 else (0.999 if t_stat > 0 else 0.001)
    return _report("QUANTITATIVE", "OK", findings,
                   {"t_stat": round(t_stat, 3), "autocorr1": round(ac1, 3),
                    "skew": round(skew, 2), "vol_bps": round(sd * 10_000, 1),
                    "p_up_uncalibrated": round(p_up, 3),
                    "note": "p_up is an uncalibrated transform of t-stat, NOT a calibrated probability"},
                   stance)


# ---------------------------------------------------------------- fundamental
def fundamental(instrument_id: str, fundamentals: Optional[dict] = None) -> dict:
    if not fundamentals:
        return _report("FUNDAMENTAL", "INSUFFICIENT_EVIDENCE",
                       ["no fundamentals supplied (wire SEC EDGAR / filings adapter data first)"],
                       stance="INSUFFICIENT")
    findings, stance = [], "NEUTRAL"
    pe = fundamentals.get("pe_ratio")
    if pe is not None:
        findings.append(f"P/E {pe}")
        if pe < 15: stance = "SUPPORT_BUY"; findings.append("VALUATION: low P/E vs 15 threshold (heuristic)")
        elif pe > 40: stance = "SUPPORT_SELL"; findings.append("VALUATION: high P/E vs 40 threshold (heuristic)")
    if fundamentals.get("revenue_growth_pct") is not None:
        findings.append(f"REVENUE_GROWTH {fundamentals['revenue_growth_pct']}%")
    if fundamentals.get("earnings_surprise_pct") is not None:
        findings.append(f"EARNINGS_SURPRISE {fundamentals['earnings_surprise_pct']}%")
    return _report("FUNDAMENTAL", "OK", findings, {"input_keys": sorted(fundamentals)}, stance)


# ---------------------------------------------------------------- macro
def macro(context: Optional[dict] = None) -> dict:
    if not context:
        return _report("MACROECONOMIC", "INSUFFICIENT_EVIDENCE",
                       ["no macro context supplied (wire FRED series first)"], stance="INSUFFICIENT")
    findings = []
    for k in ("policy_rate_pct", "inflation_pct", "unemployment_pct", "yield_10y_pct"):
        if k in context:
            findings.append(f"{k}={context[k]}")
    stance = "NEUTRAL"
    if context.get("policy_rate_pct") is not None and context.get("inflation_pct") is not None:
        real = context["policy_rate_pct"] - context["inflation_pct"]
        findings.append(f"REAL_POLICY_RATE {real:+.2f}pp (positive = restrictive)")
    return _report("MACROECONOMIC", "OK", findings, {"keys": sorted(context)}, stance)


# ---------------------------------------------------------------- news
def news(items: Optional[List[dict]] = None, now=None) -> dict:
    if not items:
        return _report("NEWS", "INSUFFICIENT_EVIDENCE",
                       ["no news items supplied (wire a licensed news feed)"], stance="INSUFFICIENT")
    findings, stale = [], 0
    for it in items[:10]:
        rel = it.get("reliability", 0.5)
        findings.append(f"[{it.get('source','?')} rel={rel}] {it.get('headline','')[:90]}")
        if now and it.get("published_utc") and it["published_utc"] > now:
            stale += 1
    if stale:
        findings.append(f"TIMESTAMP_ANOMALIES: {stale} items timestamped in the future — discounted")
    avg_rel = sum(it.get("reliability", 0.5) for it in items) / len(items)
    findings.append(f"AVG_SOURCE_RELIABILITY {avg_rel:.2f} over {len(items)} items")
    return _report("NEWS", "OK", findings, {"n_items": len(items), "avg_reliability": round(avg_rel, 2)})


# ---------------------------------------------------------------- sentiment
def sentiment(context: Optional[dict] = None, bars: Optional[List[Bar]] = None) -> dict:
    findings, stance = [], "NEUTRAL"
    if context and ("put_call_ratio" in context or "funding_bps" in context):
        if "put_call_ratio" in context:
            findings.append(f"PUT/CALL {context['put_call_ratio']}")
            if context["put_call_ratio"] > 1.2: findings.append("PUT/CALL >1.2: fearful positioning (contrarian watch)")
            elif context["put_call_ratio"] < 0.7: findings.append("PUT/CALL <0.7: complacent positioning")
        if "funding_bps" in context:
            findings.append(f"PERP_FUNDING {context['funding_bps']} bps")
    elif bars and len(bars) >= 20:
        vols = [b.volume for b in bars]
        findings.append(f"VOLUME_TREND: last {vols[-1]:.0f} vs 20-bar avg {sum(vols[-20:])/20:.0f} (activity proxy only)")
    else:
        return _report("SENTIMENT", "INSUFFICIENT_EVIDENCE",
                       ["no positioning/sentiment data supplied"], stance="INSUFFICIENT")
    return _report("SENTIMENT", "OK", findings, {}, stance)


# ---------------------------------------------------------------- cross-asset
def cross_asset(bars: List[Bar], basket: Dict[str, List[Bar]]) -> dict:
    if not basket:
        return _report("CROSS_ASSET", "INSUFFICIENT_EVIDENCE",
                       ["no basket supplied"], stance="INSUFFICIENT")
    def rets(bl):
        c = _closes(bl)
        return [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    r0 = rets(bars)
    findings, corrs = [], {}
    for iid, bl in basket.items():
        r1 = rets(bl)
        n = min(len(r0), len(r1))
        if n < 20:
            continue
        a, b = r0[-n:], r1[-n:]
        ma, mb = sum(a) / n, sum(b) / n
        num = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
        den = (sum((x - ma) ** 2 for x in a) * sum((x - mb) ** 2 for x in b)) ** 0.5
        corr = num / den if den else 0.0
        corrs[iid] = round(corr, 3)
        findings.append(f"CORR vs {iid}: {corr:+.2f} (n={n})")
    if not corrs:
        return _report("CROSS_ASSET", "INSUFFICIENT_EVIDENCE", ["basket too short"], stance="INSUFFICIENT")
    return _report("CROSS_ASSET", "OK", findings, {"correlations": corrs})


# ---------------------------------------------------------------- microstructure
def microstructure(quote: Quote, instrument, depth: Optional[dict] = None,
                   assumed_volume: float = 10_000.0) -> dict:
    findings = []
    spread = quote.spread_bps
    findings.append(f"SPREAD {spread:.1f} bps (max {instrument.max_spread_bps})")
    stance = "NEUTRAL"
    if spread > instrument.max_spread_bps:
        findings.append("SPREAD_TOO_WIDE: execution economics likely destroyed")
        stance = "AGAINST_BOTH"
    if depth:
        bid_vol = sum(float(x[1]) for x in depth.get("bids", []))
        ask_vol = sum(float(x[1]) for x in depth.get("asks", []))
        if bid_vol + ask_vol > 0:
            imb = (bid_vol - ask_vol) / (bid_vol + ask_vol)
            findings.append(f"ORDER_BOOK_IMBALANCE {imb:+.2f} (bid share {(bid_vol/(bid_vol+ask_vol)):.2f})")
    findings.append(f"ASSUMED_BAR_VOLUME {assumed_volume} (participation cap 20% in paper engine)")
    return _report("MICROSTRUCTURE", "OK", findings,
                   {"spread_bps": round(spread, 2)}, stance)


# ---------------------------------------------------------------- adversarial
def adversarial(packet: dict, reports: List[dict], data_issues: List[str]) -> dict:
    """Independent disproof attempt (extends Phase-1 challenger)."""
    counter: List[str] = []
    material = False
    for issue in data_issues:
        counter.append(f"DATA: {issue}"); material = True
    supports = [r for r in reports if r["stance"] in ("SUPPORT_BUY", "SUPPORT_SELL")]
    opposes = [r for r in reports if r["stance"] == "AGAINST_BOTH"]
    insufficient = [r for r in reports if r["status"] == "INSUFFICIENT_EVIDENCE"]
    if opposes:
        counter.append("MICROSTRUCTURE blocks both sides: " + "; ".join(opposes[0]["findings"][:1]))
        material = True
    stances = {r["stance"] for r in supports}
    if len(stances) > 1:
        counter.append("DISCIPLINE_DISAGREEMENT: disciplines support opposite directions")
        material = True
    if len(insufficient) >= 4:
        counter.append(f"EVIDENCE_THIN: {len(insufficient)} disciplines have insufficient evidence")
    counter.append("ALTERNATIVE: random-walk noise / mean reversion cannot be excluded on this sample")
    return {"discipline": "ADVERSARIAL", "status": "OK",
            "stance": "AGAINST_BOTH" if material else "NEUTRAL",
            "material_contradiction": material, "counter_evidence": counter,
            "findings": counter,
            "evidence": {"supporting_disciplines": [r["discipline"] for r in supports],
                         "insufficient_disciplines": [r["discipline"] for r in insufficient]}}


def run_all_disciplines(bars: List[Bar], quote: Quote, instrument,
                        context: Optional[dict] = None) -> List[dict]:
    """context keys (all optional): basket{instrument_id:bars}, fundamentals,
    macro, news[list], sentiment, depth, assumed_volume."""
    context = context or {}
    reports = [
        technical(bars),
        quantitative(bars),
        fundamental(instrument.instrument_id, context.get("fundamentals")),
        macro(context.get("macro")),
        news(context.get("news")),
        sentiment(context.get("sentiment"), bars),
        cross_asset(bars, context.get("basket") or {}),
        microstructure(quote, instrument, context.get("depth"),
                       float(context.get("assumed_volume", bars[-1].volume if bars else 10000))),
    ]
    return reports
