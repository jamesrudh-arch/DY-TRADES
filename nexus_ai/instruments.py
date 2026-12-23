"""Instrument master + discovery/eligibility (Phase 2).

Canonical instrument identity lives here — never guessed from a symbol
string. Each instrument carries asset-specific mechanics: tick/lot size,
contract multiplier, margin, session/calendar, settlement, liquidity tier,
sector and data-source hints. Markets are NOT treated identically:
crypto trades 24/7, equities have exchange hours, futures expire and
require margin, bonds settle T+1, etc.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import List, Optional, Set


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    symbol: str
    asset_class: str            # FX|EQUITY|ETF|INDEX|CRYPTO|FUTURES|METAL|ENERGY|AGRI|FIXED_INCOME|OPTION
    venue: str
    quote_currency: str
    tick_size: float
    lot_step: float
    contract_multiplier: float
    commission_bps: float
    margin_fraction: float = 1.0
    min_fee: float = 0.0
    max_spread_bps: float = 25.0
    session: str = "24/7"
    session_open_hour_utc: Optional[int] = None    # None = 24/7
    session_close_hour_utc: Optional[int] = None
    expiry: Optional[str] = None
    start_price: float = 1.0    # synthetic-replay start (NOT a live price)
    volatility_bps: float = 8.0
    base_currency: str = ""
    sector: str = "UNSPECIFIED"
    settlement: str = "T+0/T+1 per venue"
    liquidity_tier: str = "MEDIUM"     # HIGH|MEDIUM|LOW
    data_sources: tuple = ("SYNTHETIC_REPLAY",)
    broker_route: str = "NONE"         # MT5|MT4|EXCHANGE|NONE (availability, not a connection claim)
    funding_applies: bool = False      # crypto perps
    notes: str = ""

    def to_dict(self):
        d = asdict(self)
        d["data_sources"] = list(self.data_sources)
        return d

    def round_down_to_lot(self, qty: float) -> float:
        if qty <= 0:
            return 0.0
        return round(int(qty / self.lot_step) * self.lot_step, 10)

    def round_to_tick(self, price: float) -> float:
        return round(round(price / self.tick_size) * self.tick_size, 10)

    def is_open_at(self, ts: datetime) -> bool:
        """Session check (UTC hours; DST/exchange holidays not modelled — disclosed)."""
        if self.session_open_hour_utc is None:
            return True
        h = ts.hour
        o, c = self.session_open_hour_utc, self.session_close_hour_utc
        if o <= c:
            return o <= h < c
        return h >= o or h < c  # overnight session wraps midnight


def _i(**kw):
    return Instrument(**kw)


INSTRUMENTS = {
    # ---- FX ----
    "EURUSD.SPOT": _i(instrument_id="EURUSD.SPOT", symbol="EURUSD", asset_class="FX",
        venue="FX_SPOT", quote_currency="USD", base_currency="EUR", sector="FX_MAJOR",
        tick_size=0.00001, lot_step=1000.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=8.0, session="Sun 22:00–Fri 22:00 UTC approx", session_open_hour_utc=22, session_close_hour_utc=22,
        start_price=1.0850, volatility_bps=4.0, liquidity_tier="HIGH",
        data_sources=("BINANCE_PUBLIC", "STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5",
        notes="Spot FX. Rollover/swap financing modelled only via accrue_financing."),
    "GBPUSD.SPOT": _i(instrument_id="GBPUSD.SPOT", symbol="GBPUSD", asset_class="FX",
        venue="FX_SPOT", quote_currency="USD", base_currency="GBP", sector="FX_MAJOR",
        tick_size=0.00001, lot_step=1000.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=10.0, session="Sun-Fri", session_open_hour_utc=22, session_close_hour_utc=22,
        start_price=1.2700, volatility_bps=5.0, liquidity_tier="HIGH",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5"),
    "USDJPY.SPOT": _i(instrument_id="USDJPY.SPOT", symbol="USDJPY", asset_class="FX",
        venue="FX_SPOT", quote_currency="JPY", base_currency="USD", sector="FX_MAJOR",
        tick_size=0.001, lot_step=1000.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=12.0, session="Sun-Fri", session_open_hour_utc=22, session_close_hour_utc=22,
        start_price=155.0, volatility_bps=5.0, liquidity_tier="HIGH",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5"),

    # ---- Equities / ETFs / indices ----
    "SPY.US": _i(instrument_id="SPY.US", symbol="SPY", asset_class="ETF",
        venue="NYSE_ARCA", quote_currency="USD", sector="US_EQUITY_INDEX",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=10.0, session="NYSE 14:30–21:00 UTC approx (DST varies)",
        session_open_hour_utc=14, session_close_hour_utc=21,
        start_price=540.0, volatility_bps=12.0, liquidity_tier="HIGH", settlement="T+1",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5",
        notes="ETF proxy. Corporate actions not modelled."),
    "AAPL.US": _i(instrument_id="AAPL.US", symbol="AAPL", asset_class="EQUITY",
        venue="NASDAQ", quote_currency="USD", sector="TECHNOLOGY",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=15.0, session="NASDAQ hours UTC approx",
        session_open_hour_utc=14, session_close_hour_utc=21,
        start_price=220.0, volatility_bps=16.0, liquidity_tier="HIGH", settlement="T+1",
        data_sources=("STOOQ", "SEC_EDGAR", "SYNTHETIC_REPLAY"), broker_route="MT5"),
    "MSFT.US": _i(instrument_id="MSFT.US", symbol="MSFT", asset_class="EQUITY",
        venue="NASDAQ", quote_currency="USD", sector="TECHNOLOGY",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=15.0, session="NASDAQ hours UTC approx",
        session_open_hour_utc=14, session_close_hour_utc=21,
        start_price=420.0, volatility_bps=14.0, liquidity_tier="HIGH", settlement="T+1",
        data_sources=("STOOQ", "SEC_EDGAR", "SYNTHETIC_REPLAY"), broker_route="MT5"),
    "SPX500.IDX": _i(instrument_id="SPX500.IDX", symbol="SPX500", asset_class="INDEX",
        venue="INDEX", quote_currency="USD", sector="US_EQUITY_INDEX",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=0.0,
        max_spread_bps=20.0, session="Index hours UTC approx",
        session_open_hour_utc=14, session_close_hour_utc=21,
        start_price=5900.0, volatility_bps=10.0, liquidity_tier="HIGH",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5",
        notes="Cash index is a data series, not directly tradable — trade via ETF/future."),

    # ---- Crypto ----
    "BTCUSDT.SPOT": _i(instrument_id="BTCUSDT.SPOT", symbol="BTCUSDT", asset_class="CRYPTO",
        venue="CRYPTO_EXCHANGE", quote_currency="USDT", sector="CRYPTO",
        tick_size=0.1, lot_step=0.001, contract_multiplier=1.0, commission_bps=10.0,
        max_spread_bps=30.0, session="24/7", start_price=97000.0, volatility_bps=35.0,
        liquidity_tier="HIGH", settlement="T+0 instant",
        data_sources=("BINANCE_PUBLIC", "SYNTHETIC_REPLAY"), broker_route="MT5"),
    "ETHUSDT.SPOT": _i(instrument_id="ETHUSDT.SPOT", symbol="ETHUSDT", asset_class="CRYPTO",
        venue="CRYPTO_EXCHANGE", quote_currency="USDT", sector="CRYPTO",
        tick_size=0.01, lot_step=0.01, contract_multiplier=1.0, commission_bps=10.0,
        max_spread_bps=35.0, session="24/7", start_price=3400.0, volatility_bps=42.0,
        liquidity_tier="HIGH", settlement="T+0 instant",
        data_sources=("BINANCE_PUBLIC", "SYNTHETIC_REPLAY"), broker_route="MT5"),
    "BTCUSDT.PERP": _i(instrument_id="BTCUSDT.PERP", symbol="BTCUSDT", asset_class="CRYPTO",
        venue="CRYPTO_EXCHANGE", quote_currency="USDT", sector="CRYPTO_PERP",
        tick_size=0.1, lot_step=0.001, contract_multiplier=1.0, commission_bps=6.0,
        margin_fraction=0.05, max_spread_bps=30.0, session="24/7",
        start_price=97000.0, volatility_bps=35.0, liquidity_tier="HIGH",
        funding_applies=True, settlement="T+0, funding every 8h (modelled)",
        data_sources=("BINANCE_PUBLIC", "SYNTHETIC_REPLAY"), broker_route="EXCHANGE",
        notes="Perpetual future: funding accrual applies; no expiry."),

    # ---- Futures: indices, metals, energy, agri ----
    "ES.FUT": _i(instrument_id="ES.FUT", symbol="ES", asset_class="FUTURES",
        venue="CME", quote_currency="USD", sector="US_EQUITY_INDEX",
        tick_size=0.25, lot_step=1.0, contract_multiplier=50.0, commission_bps=2.0,
        margin_fraction=0.12, max_spread_bps=6.0, session="CME Globex approx 23:00–22:00 UTC",
        session_open_hour_utc=23, session_close_hour_utc=22,
        expiry="2026-09-18", start_price=5900.0, volatility_bps=10.0,
        liquidity_tier="HIGH", settlement="Daily variation margin",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5",
        notes="E-mini S&P 500. Expiry forces close/roll decision in paper engine."),
    "GC.FUT": _i(instrument_id="GC.FUT", symbol="GC", asset_class="METAL",
        venue="COMEX", quote_currency="USD", sector="PRECIOUS_METAL",
        tick_size=0.1, lot_step=1.0, contract_multiplier=100.0, commission_bps=2.0,
        margin_fraction=0.10, max_spread_bps=10.0, session="COMEX approx",
        session_open_hour_utc=23, session_close_hour_utc=22,
        expiry="2026-12-28", start_price=2650.0, volatility_bps=9.0,
        liquidity_tier="HIGH", settlement="Daily variation margin",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5", notes="Gold future, ×100 oz."),
    "SI.FUT": _i(instrument_id="SI.FUT", symbol="SI", asset_class="METAL",
        venue="COMEX", quote_currency="USD", sector="INDUSTRIAL_METAL",
        tick_size=0.005, lot_step=1.0, contract_multiplier=5000.0, commission_bps=2.0,
        margin_fraction=0.12, max_spread_bps=15.0, session="COMEX approx",
        session_open_hour_utc=23, session_close_hour_utc=22,
        expiry="2026-12-28", start_price=31.0, volatility_bps=18.0,
        liquidity_tier="MEDIUM", settlement="Daily variation margin",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5", notes="Silver future, ×5000 oz."),
    "CL.FUT": _i(instrument_id="CL.FUT", symbol="CL", asset_class="ENERGY",
        venue="NYMEX", quote_currency="USD", sector="ENERGY_OIL",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1000.0, commission_bps=2.0,
        margin_fraction=0.12, max_spread_bps=12.0, session="NYMEX approx",
        session_open_hour_utc=23, session_close_hour_utc=22,
        expiry="2026-11-20", start_price=72.0, volatility_bps=20.0,
        liquidity_tier="HIGH", settlement="Daily variation margin; physical delivery rules apply to holders",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5", notes="WTI crude future, ×1000 bbl."),
    "NG.FUT": _i(instrument_id="NG.FUT", symbol="NG", asset_class="ENERGY",
        venue="NYMEX", quote_currency="USD", sector="ENERGY_GAS",
        tick_size=0.001, lot_step=1.0, contract_multiplier=10000.0, commission_bps=2.0,
        margin_fraction=0.15, max_spread_bps=20.0, session="NYMEX approx",
        session_open_hour_utc=23, session_close_hour_utc=22,
        expiry="2026-10-27", start_price=3.10, volatility_bps=30.0,
        liquidity_tier="MEDIUM", settlement="Daily variation margin",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5", notes="Natural gas future."),
    "ZC.FUT": _i(instrument_id="ZC.FUT", symbol="ZC", asset_class="AGRI",
        venue="CBOT", quote_currency="USD", sector="AGRICULTURE",
        tick_size=0.25, lot_step=1.0, contract_multiplier=5000.0, commission_bps=2.0,
        margin_fraction=0.08, max_spread_bps=15.0, session="CBOT approx",
        session_open_hour_utc=14, session_close_hour_utc=20,
        expiry="2026-12-14", start_price=440.0, volatility_bps=14.0,
        liquidity_tier="MEDIUM", settlement="Daily variation margin",
        data_sources=("STOOQ", "SYNTHETIC_REPLAY"), broker_route="MT5", notes="Corn future (cents/bu contract)."),

    # ---- Fixed income ----
    "AGG.US": _i(instrument_id="AGG.US", symbol="AGG", asset_class="FIXED_INCOME",
        venue="NYSE_ARCA", quote_currency="USD", sector="US_BONDS",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=12.0, session="NYSE hours UTC approx",
        session_open_hour_utc=14, session_close_hour_utc=21,
        start_price=98.0, volatility_bps=3.0, liquidity_tier="HIGH", settlement="T+1",
        data_sources=("STOOQ", "FRED", "SYNTHETIC_REPLAY"), broker_route="MT5",
        notes="Bond ETF proxy. Duration/convexity analytics are research inputs, not in instrument."),
    "TLT.US": _i(instrument_id="TLT.US", symbol="TLT", asset_class="FIXED_INCOME",
        venue="NASDAQ", quote_currency="USD", sector="US_TREASURY_LONG",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=12.0, session="NASDAQ hours UTC approx",
        session_open_hour_utc=14, session_close_hour_utc=21,
        start_price=92.0, volatility_bps=7.0, liquidity_tier="HIGH", settlement="T+1",
        data_sources=("STOOQ", "FRED", "SYNTHETIC_REPLAY"), broker_route="MT5"),
    "UST10Y.YIELD": _i(instrument_id="UST10Y.YIELD", symbol="DGS10", asset_class="FIXED_INCOME",
        venue="FRED", quote_currency="USD", sector="US_RATES",
        tick_size=0.01, lot_step=1.0, contract_multiplier=1.0, commission_bps=0.0,
        max_spread_bps=5.0, session="Series publication schedule", start_price=4.30,
        volatility_bps=2.0, liquidity_tier="HIGH",
        data_sources=("FRED", "SYNTHETIC_REPLAY"), broker_route="NONE",
        notes="10Y Treasury yield (%) from FRED — a research/macro series, not tradable directly."),

    # ---- Options (represented; chains via Cboe delayed adapter) ----
    "SPY-CALL.OPT": _i(instrument_id="SPY-CALL.OPT", symbol="SPY", asset_class="OPTION",
        venue="CBOE", quote_currency="USD", sector="US_EQUITY_INDEX",
        tick_size=0.01, lot_step=1.0, contract_multiplier=100.0, commission_bps=5.0,
        margin_fraction=0.20, max_spread_bps=50.0, session="Cboe hours UTC approx",
        session_open_hour_utc=14, session_close_hour_utc=21,
        expiry="2026-12-18", start_price=12.0, volatility_bps=60.0,
        liquidity_tier="MEDIUM", settlement="T+1; exercise/assignment possible",
        data_sources=("CBOE_DELAYED", "SYNTHETIC_REPLAY"), broker_route="MT5",
        notes="Representative SPY call contract (strike/expiry fixed in master). Greeks via Cboe delayed rows when available."),
}


def get(instrument_id: str) -> Instrument:
    try:
        return INSTRUMENTS[instrument_id]
    except KeyError:
        raise KeyError(f"unknown instrument_id: {instrument_id!r} "
                       f"(known: {sorted(INSTRUMENTS)})")


def all_instruments() -> List[Instrument]:
    return list(INSTRUMENTS.values())


def by_asset_class(asset_class: str) -> List[Instrument]:
    return [i for i in INSTRUMENTS.values() if i.asset_class == asset_class.upper()]


def asset_classes() -> List[str]:
    return sorted({i.asset_class for i in INSTRUMENTS.values()})


def eligibility(inst: Instrument, available_sources: Set[str], *,
                allow_synthetic: bool = True) -> dict:
    """Discovery/eligibility: can this instrument be researched now?

    research_eligible: a data source for it is available (real preferred).
    live_route_available: a broker/exchange route exists in principle
    (a connection is still required — see execution.LiveSession).
    """
    srcs = set(inst.data_sources)
    real = (srcs & set(available_sources)) - {"SYNTHETIC_REPLAY"}
    synth = "SYNTHETIC_REPLAY" in srcs and allow_synthetic and "SYNTHETIC_REPLAY" in available_sources
    reasons = []
    if not real and not synth:
        reasons.append(f"NO_DATA_SOURCE: available={sorted(available_sources)} wanted={sorted(srcs)}")
    return {
        "instrument_id": inst.instrument_id,
        "asset_class": inst.asset_class,
        "research_eligible": bool(real or synth),
        "data_quality_label": "REAL_SOURCE_AVAILABLE" if real else ("SYNTHETIC_ONLY" if synth else "NONE"),
        "available_real_sources": sorted(real),
        "live_route_available": inst.broker_route != "NONE",
        "broker_route": inst.broker_route,
        "reasons": reasons,
    }
