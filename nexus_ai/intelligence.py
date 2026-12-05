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
            evidence: dict | None = None, stance: str = "NEUTRAL",
            confidence: float = 0.5, limitations: List[str] | None = None) -> dict:
    """stance: SUPPORT_BUY | SUPPORT_SELL | NEUTRAL | AGAINST_BOTH | INSUFFICIENT.
    Phase 3: every discipline also reports confidence (0..1, self-assessed
    evidence strength — NOT a calibrated probability) and limitations."""
    if status == "INSUFFICIENT_EVIDENCE":
        confidence = 0.0
    return {"discipline": discipline, "status": status, "stance": stance,
            "findings": findings, "evidence": evidence or {},
            "confidence": round(max(0.0, min(1.0, confidence)), 3),
            "limitations": limitations or ["see findings"]}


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
    # Phase 3: swing support/resistance + breakout confirmation
    highs = [b.high for b in bars[-60:]]; lows = [b.low for b in bars[-60:]]
    resistance = max(highs[-21:-1]) if len(highs) > 21 else max(highs)
    support = min(lows[-21:-1]) if len(lows) > 21 else min(lows)
    breakout = c[-1] > resistance or c[-1] < support
    if breakout:
        findings.append(f"BREAKOUT: close {c[-1]:.4g} beyond 20-bar range [{support:.4g}, {resistance:.4g}] (needs volume follow-through — see microstructure)")
    else:
        findings.append(f"NO_BREAKOUT: inside [{support:.4g}, {resistance:.4g}] support/resistance band")
    dist_to_res_bps = (resistance / c[-1] - 1) * 10_000 if c[-1] else 0
    dist_to_sup_bps = (c[-1] / support - 1) * 10_000 if support else 0
    stance = "SUPPORT_BUY" if votes["BUY"] > votes["SELL"] else \
             "SUPPORT_SELL" if votes["SELL"] > votes["BUY"] else "NEUTRAL"
    conf = 0.35 + 0.15 * abs(votes["BUY"] - votes["SELL"])
    return _report("TECHNICAL", "OK", findings,
                   {"sma5": sma5, "sma20": sma20, "sma60": sma60, "rsi14": rsi,
                    "pos_in_20_range": round(pos_in_range, 3), "votes": votes,
                    "support_20": support, "resistance_20": resistance,
                    "breakout": breakout, "dist_to_resistance_bps": round(dist_to_res_bps, 1),
                    "dist_to_support_bps": round(dist_to_sup_bps, 1),
                    "multi_timeframe": {"mom20_bps": mom20, "mom60_bps": mom60}},
                   stance, confidence=conf,
                   limitations=["SMA/RSI are lagging transforms of the same closes — not independent evidence",
                                "breakout without volume confirmation is ambiguous"])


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
    # Phase 3: EWMA volatility forecast (RiskMetrics-style, lambda=0.94)
    ewma_var = sd ** 2
    for r in rets[-60:]:
        ewma_var = 0.94 * ewma_var + 0.06 * (r - m) ** 2
    ewma_vol_bps = math.sqrt(ewma_var) * 10_000
    findings.append(f"EWMA_VOL_FORECAST {ewma_vol_bps:.0f} bps (λ=0.94) vs realised {sd*10_000:.0f} bps")
    # anomaly: latest return z-score + volume z-score (needs volumes via bars closes proxy: use rets)
    z_last = (rets[-1] - m) / sd if sd else 0.0
    anomaly = abs(z_last) >= 3.0
    if anomaly:
        findings.append(f"ANOMALY: latest return z={z_last:+.1f} (≥3σ — verify data/news before trusting)")
    # conditional probability (IN-SAMPLE, labelled): P(next up | momentum sign matches)
    cond_hits = cond_n = 0
    for i in range(20, len(c) - 1):
        mom_i = c[i] / c[i - 20] - 1
        if abs(mom_i) * 10_000 < 30:
            continue
        cond_n += 1
        if (mom_i > 0) == (c[i + 1] > c[i]):
            cond_hits += 1
    cond_p = (cond_hits / cond_n) if cond_n else None
    if cond_p is not None:
        findings.append(f"CONDITIONAL_P(next follows momentum | in-sample) {cond_p:.2f} on n={cond_n} (NOT out-of-sample)")
    # two-sided p-value approx for t-stat (normal approx, labelled)
    p_value = math.erfc(abs(t_stat) / math.sqrt(2)) if abs(t_stat) < 10 else 0.0
    findings.append(f"TSTAT_PVALUE_NORMAL_APPROX {p_value:.3f} (ignores autocorrelation/multiple testing)")
    conf = min(0.85, 0.3 + abs(t_stat) / 8) if cond_n >= 30 else 0.3
    if anomaly:
        conf *= 0.5
    return _report("QUANTITATIVE", "OK", findings,
                   {"t_stat": round(t_stat, 3), "autocorr1": round(ac1, 3),
                    "skew": round(skew, 2), "vol_bps": round(sd * 10_000, 1),
                    "ewma_vol_forecast_bps": round(ewma_vol_bps, 1),
                    "latest_return_z": round(z_last, 2), "anomaly": anomaly,
                    "conditional_p_in_sample": (round(cond_p, 3) if cond_p is not None else None),
                    "conditional_n": cond_n, "p_value_normal_approx": round(p_value, 4),
                    "p_up_uncalibrated": round(p_up, 3),
                    "note": "p_up is an uncalibrated transform of t-stat, NOT a calibrated probability"},
                   stance, confidence=conf,
                   limitations=["in-sample conditional probabilities overstate edge (selection + no costs)",
                                "normal p-value ignores fat tails and multiple testing"])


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
    # Phase 3 valuation set (only from supplied inputs — never invented)
    price = fundamentals.get("price")
    eps = fundamentals.get("eps_ttm")
    if price and eps:
        ey = eps / price * 100
        findings.append(f"EARNINGS_YIELD {ey:.2f}% (EPS/price)")
        if ey > 6 and stance == "NEUTRAL":
            stance = "SUPPORT_BUY"; findings.append("VALUATION: earnings yield >6% (heuristic, sector-blind)")
    fcf = fundamentals.get("free_cashflow")
    mcap = fundamentals.get("market_cap")
    if fcf is not None and mcap:
        findings.append(f"FCF_YIELD {fcf/mcap*100:.2f}% (FCF/market cap)")
    debt = fundamentals.get("debt_to_equity")
    if debt is not None:
        findings.append(f"DEBT/EQUITY {debt}" + (" — leveraged balance sheet, demand margin of safety" if debt > 2 else ""))
        if debt > 2 and stance == "SUPPORT_BUY":
            stance = "NEUTRAL"; findings.append("VALUATION_SUPPORT_WITHDRAWN: leverage too high")
    conf = 0.55 if len(findings) >= 3 else 0.35
    return _report("FUNDAMENTAL", "OK", findings, {"input_keys": sorted(fundamentals)}, stance,
                   confidence=conf,
                   limitations=["ratios are only as point-in-time-correct as supplied fundamentals",
                                "sector-relative valuation not computed without peer set"])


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
        # Phase 3 transmission channels (qualitative, labelled)
        if real > 1:
            findings.append("TRANSMISSION: restrictive real rates → discount-rate headwind for equities, support for currency")
        elif real < -1:
            findings.append("TRANSMISSION: negative real rates → asset-price support, currency headwind")
        else:
            findings.append("TRANSMISSION: near-neutral real rates — weak directional channel")
    if context.get("yield_10y_pct") is not None and context.get("policy_rate_pct") is not None:
        curve = context["yield_10y_pct"] - context["policy_rate_pct"]
        findings.append(f"CURVE_10Y_MINUS_POLICY {curve:+.2f}pp" + (" (inverted)" if curve < 0 else ""))
    if context.get("unemployment_pct") is not None:
        findings.append(f"UNEMPLOYMENT {context['unemployment_pct']}% (labour channel; direction depends on cycle stage)")
    conf = 0.5 if len(findings) >= 3 else 0.35
    return _report("MACROECONOMIC", "OK", findings, {"keys": sorted(context)}, stance,
                   confidence=conf,
                   limitations=["transmission is qualitative and lagged; vintage (ALFRED) data required for backtests",
                                "macro stance is instrument-dependent — verification applies it per instrument"])


# ---------------------------------------------------------------- news
def news(items: Optional[List[dict]] = None, now=None) -> dict:
    if not items:
        return _report("NEWS", "INSUFFICIENT_EVIDENCE",
                       ["no news items supplied (wire a licensed news feed)"], stance="INSUFFICIENT")
    findings, stale = [], 0
    # Phase 3 keyword event classification (transparent, auditable heuristics)
    CLASSES = {
        "CENTRAL_BANK": ("fed", "ecb", "bank of england", "rate hike", "rate cut", "qe", "quantitative"),
        "EARNINGS": ("earnings", "eps", "guidance", "revenue", "profit", "dividend"),
        "GEOPOLITICAL": ("sanctions", "tariff", "invasion", "ceasefire", "oil embargo", "export ban"),
        "REGULATORY": ("sec charges", "antitrust", "ban", "fine", "investigation"),
        "MACRO_DATA": ("cpi", "inflation", "jobs report", "payrolls", "gdp"),
    }
    classified = []
    for it in items[:10]:
        rel = it.get("reliability", 0.5)
        text = (it.get("headline", "") + " " + it.get("summary", "")).lower()
        hits = [cls for cls, kws in CLASSES.items() if any(k in text for k in kws)]
        classified.extend(hits)
        findings.append(f"[{it.get('source','?')} rel={rel} class={','.join(hits) or 'UNCLASSIFIED'}] {it.get('headline','')[:90]}")
        if now and it.get("published_utc") and it["published_utc"] > now:
            stale += 1
    if stale:
        findings.append(f"TIMESTAMP_ANOMALIES: {stale} items timestamped in the future — discounted")
    avg_rel = sum(it.get("reliability", 0.5) for it in items) / len(items)
    findings.append(f"AVG_SOURCE_RELIABILITY {avg_rel:.2f} over {len(items)} items")
    if classified:
        from collections import Counter
        findings.append(f"EVENT_CLASSES: {dict(Counter(classified))}")
    significance = min(1.0, avg_rel * (0.5 + 0.1 * len(set(classified))))
    return _report("NEWS", "OK", findings,
                   {"n_items": len(items), "avg_reliability": round(avg_rel, 2),
                    "event_classes": sorted(set(classified)), "significance_proxy": round(significance, 2)},
                   confidence=round(avg_rel * 0.8, 3),
                   limitations=["keyword classification is crude — human/LLM review required for material events",
                                "reliability scores must come from source track record, not assumed"])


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
                       ["no positioning/sentiment data supplied"], stance="INSUFFICIENT",
                       limitations=["sentiment without positioning data is speculation"])
    # Phase 3 reliability assessment
    reliability = 0.5
    if context:
        if "sample_size" in context:
            findings.append(f"SAMPLE_SIZE {context['sample_size']} (small samples overstate extremes)")
            reliability = 0.7 if context["sample_size"] >= 1000 else 0.35
        if "source_agreement" in context:
            findings.append(f"SOURCE_AGREEMENT {context['source_agreement']} (low agreement = unreliable extreme)")
            if context["source_agreement"] < 0.5:
                reliability = min(reliability, 0.3)
                findings.append("RELIABILITY_LOW: sources disagree — discount the sentiment extreme")
        if context.get("stale"):
            findings.append("STALE_SENTIMENT: data older than its positioning window — discounted")
            reliability = min(reliability, 0.25)
    return _report("SENTIMENT", "OK", findings, {"assessed_reliability": reliability}, stance,
                   confidence=reliability,
                   limitations=["survey/positioning sentiment is reflexive and often contrarian at extremes"])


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
    # Phase 3 correlation breakdown: recent 20 vs prior window
    breakdowns = {}
    for iid, bl in basket.items():
        r1 = rets(bl)
        n = min(len(r0), len(r1))
        if n < 60:
            continue
        def _corr(a, b):
            m = len(a); ma, mb = sum(a) / m, sum(b) / m
            num = sum((a[i] - ma) * (b[i] - mb) for i in range(m))
            den = (sum((x - ma) ** 2 for x in a) * sum((x - mb) ** 2 for x in b)) ** 0.5
            return num / den if den else 0.0
        recent = _corr(r0[-20:], r1[-20:])
        prior = _corr(r0[-60:-20], r1[-60:-20])
        shift = recent - prior
        breakdowns[iid] = {"recent20": round(recent, 2), "prior40": round(prior, 2), "shift": round(shift, 2)}
        if abs(shift) >= 0.5:
            findings.append(f"CORRELATION_BREAKDOWN vs {iid}: {prior:+.2f} → {recent:+.2f} (hedges based on old corr are unsafe)")
    return _report("CROSS_ASSET", "OK", findings,
                   {"correlations": corrs, "breakdowns": breakdowns},
                   confidence=0.55 if breakdowns else 0.4,
                   limitations=["correlations are unstable by regime — breakdown flags must widen risk haircuts"])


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
                   {"spread_bps": round(spread, 2)}, stance,
                   confidence=0.8 if spread <= instrument.max_spread_bps else 0.3,
                   limitations=["L1 quote only in slice — no queue/depth truth without a licensed book feed"])


def liquidity_and_activity(bars: List[Bar]) -> dict:
    """Phase 3: Amihud illiquidity, volume anomaly, abnormal-activity flags."""
    if len(bars) < 20:
        return _report("MICROSTRUCTURE_LIQUIDITY", "INSUFFICIENT_EVIDENCE",
                       [f"need ≥20 bars, have {len(bars)}"], stance="INSUFFICIENT")
    c = _closes(bars)
    amihud = []
    for i in range(1, len(bars)):
        if bars[i].volume > 0 and c[i - 1]:
            amihud.append(abs(c[i] / c[i - 1] - 1) / bars[i].volume)
    illiq = (sum(amihud[-20:]) / len(amihud[-20:])) if amihud else None
    vols = [b.volume for b in bars]
    mv, sv = sum(vols[-20:]) / 20, 0.0
    sv = (sum((v - mv) ** 2 for v in vols[-20:]) / 20) ** 0.5
    vol_z = (vols[-1] - mv) / sv if sv else 0.0
    findings = [f"AMIHUD_ILLIQUIDITY_20 {illiq:.2e}" if illiq is not None else "AMIHUD n/a",
                f"VOLUME_Z {vol_z:+.1f} (last vs 20-bar)"]
    flags = []
    ret_last = (c[-1] / c[-2] - 1) if len(c) >= 2 else 0.0
    if vol_z >= 3 and abs(ret_last) * 10_000 >= 100:
        flags.append("ABNORMAL_ACTIVITY: volume + price spike together — verify news/data before trusting")
        findings.append(flags[-1])
    if vol_z >= 4:
        flags.append("VOLUME_SPIKE_GT_4SD")
        findings.append(flags[-1])
    stance = "AGAINST_BOTH" if flags and vol_z >= 4 else "NEUTRAL"
    return _report("MICROSTRUCTURE_LIQUIDITY", "OK", findings,
                   {"amihud_20": illiq, "volume_z": round(vol_z, 2), "flags": flags},
                   stance, confidence=0.6,
                   limitations=["flags are heuristics for review, not proof of manipulation"])


def regime_transition(bars: List[Bar]) -> dict:
    """Phase 3: regime now vs 20 bars ago (transition detection)."""
    from .verification import classify_regime
    if len(bars) < 80:
        return {"transition": "INSUFFICIENT_DATA", "n_bars": len(bars)}
    now_r = classify_regime(bars)["regime"]
    prev_r = classify_regime(bars[:-20])["regime"]
    return {"current": now_r, "previous_20b_ago": prev_r,
            "transition": "CHANGED" if now_r != prev_r else "STABLE",
            "note": "regime change invalidates strategy evidence calibrated to the old regime"}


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
    for r in reports:
        if r["discipline"] == "MICROSTRUCTURE_LIQUIDITY" and r.get("evidence", {}).get("flags"):
            counter.append("ABNORMAL_ACTIVITY: " + "; ".join(r["evidence"]["flags"]))
            material = True
        if r["discipline"] == "QUANTITATIVE" and r.get("evidence", {}).get("anomaly"):
            counter.append("STATISTICAL_ANOMALY: latest return ≥3σ — treat signal as suspect until verified")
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
        liquidity_and_activity(bars),
    ]
    return reports
