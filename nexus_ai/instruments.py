"""Instrument master.

Canonical instrument identity lives here — never guessed from a symbol
string. Each instrument carries the mechanics the paper engine and risk
gate need: tick/lot size, contract multiplier, session, fee schedule and
spread tolerance. See docs/02_technical_specification.md §3.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional


@dataclass(frozen=True)
class Instrument:
    instrument_id: str          # canonical id, e.g. "EURUSD.SPOT"
    symbol: str
    asset_class: str            # FX | EQUITY | ETF | CRYPTO | FUTURES | FIXED_INCOME
    venue: str
    quote_currency: str
    tick_size: float
    lot_step: float             # minimum quantity increment
    contract_multiplier: float  # P&L multiplier per 1.0 price unit per unit qty
    commission_bps: float       # per-side commission assumption (paper)
    margin_fraction: float = 1.0  # futures: initial-margin fraction of notional (assumption)
    min_fee: float = 0.0
    max_spread_bps: float = 25.0
    session: str = "24/7"       # human-readable; replay feed ignores calendars (disclosed)
    expiry: Optional[str] = None
    start_price: float = 1.0    # synthetic-replay starting mid price (NOT a live price)
    volatility_bps: float = 8.0  # synthetic-replay per-bar volatility assumption
    notes: str = ""

    def to_dict(self):
        return asdict(self)

    def round_down_to_lot(self, qty: float) -> float:
        if qty <= 0:
            return 0.0
        steps = int(qty / self.lot_step)
        return round(steps * self.lot_step, 10)

    def round_to_tick(self, price: float) -> float:
        ticks = round(price / self.tick_size)
        return round(ticks * self.tick_size, 10)


# Deliberately spans materially different mechanics (blueprint §14 minimum
# first technical proof): FX spot, a listed equity/ETF, crypto spot and an
# index future with a contract multiplier — plus a bond ETF for fixed income.
INSTRUMENTS = {
    "EURUSD.SPOT": Instrument(
        instrument_id="EURUSD.SPOT", symbol="EURUSD", asset_class="FX",
        venue="REPLAY_FX", quote_currency="USD", tick_size=0.00001,
        lot_step=1000.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=8.0, session="Sun-Fri FX hours (replay: continuous)",
        start_price=1.0850, volatility_bps=4.0,
        notes="Spot FX. Rollover/swap not modelled in slice — disclosed limitation."),
    "SPY.US": Instrument(
        instrument_id="SPY.US", symbol="SPY", asset_class="ETF",
        venue="REPLAY_US", quote_currency="USD", tick_size=0.01,
        lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0, min_fee=0.0,
        max_spread_bps=10.0, session="NYSE hours (replay: continuous)",
        start_price=540.0, volatility_bps=12.0,
        notes="US-listed ETF proxy for equities/indices. Corporate actions not modelled."),
    "BTCUSDT.SPOT": Instrument(
        instrument_id="BTCUSDT.SPOT", symbol="BTCUSDT", asset_class="CRYPTO",
        venue="REPLAY_CRYPTO", quote_currency="USDT", tick_size=0.1,
        lot_step=0.001, contract_multiplier=1.0, commission_bps=10.0,
        max_spread_bps=30.0, session="24/7",
        start_price=97000.0, volatility_bps=35.0,
        notes="Crypto spot. Funding applies to perps only — not modelled here."),
    "ES.FUT": Instrument(
        instrument_id="ES.FUT", symbol="ES", asset_class="FUTURES",
        venue="REPLAY_CME", quote_currency="USD", tick_size=0.25,
        lot_step=1.0, contract_multiplier=50.0, commission_bps=2.0, margin_fraction=0.12,
        max_spread_bps=6.0, session="CME Globex (replay: continuous)",
        expiry="2026-09-18", start_price=5900.0, volatility_bps=10.0,
        notes="E-mini S&P 500 future. Multiplier=50. Rolls/expiry mechanics are "
              "represented, not auto-rolled, in this slice."),
    "AGG.US": Instrument(
        instrument_id="AGG.US", symbol="AGG", asset_class="FIXED_INCOME",
        venue="REPLAY_US", quote_currency="USD", tick_size=0.01,
        lot_step=1.0, contract_multiplier=1.0, commission_bps=1.0,
        max_spread_bps=12.0, session="NYSE hours (replay: continuous)",
        start_price=98.0, volatility_bps=3.0,
        notes="Bond ETF proxy for fixed income. Yield/duration analytics not in slice."),
}


def get(instrument_id: str) -> Instrument:
    try:
        return INSTRUMENTS[instrument_id]
    except KeyError:
        raise KeyError(f"unknown instrument_id: {instrument_id!r} "
                       f"(known: {sorted(INSTRUMENTS)})")
