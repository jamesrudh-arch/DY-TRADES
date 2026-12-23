"""Independent deterministic risk gate (blueprint §9).

No LLM/AI component can override this module. It approves or rejects order
intent based only on versioned policy + account/quote state.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import List, Set

from . import instruments as inst_mod
from .market_data import Quote, validate_quote


@dataclass
class RiskPolicy:
    version: str = "risk-policy@v1"
    max_order_notional: float = 500_000.0        # quote-currency notional
    max_position_notional: float = 500_000.0     # per instrument, post-trade
    max_gross_exposure: float = 2_000_000.0
    max_spread_bps_factor: float = 1.0           # x instrument max_spread_bps
    max_price_deviation_bps: float = 500.0       # collar vs quote mid
    live_trading_enabled: bool = False           # HARD DEFAULT: disabled
    kill_switch_active: bool = False

    def to_dict(self):
        return {k: v for k, v in vars(self).items()}


@dataclass
class OrderIntent:
    client_order_id: str
    account_id: str
    instrument_id: str
    side: str                 # BUY | SELL
    qty: float
    order_type: str = "MARKET"
    limit_price: float | None = None
    mode: str = "PAPER"       # PAPER | LIVE
    stop_price: float | None = None   # STOP / STOP_LIMIT trigger price

    @property
    def notional(self, price: float) -> float:
        inst = inst_mod.get(self.instrument_id)
        return abs(self.qty) * price * inst.contract_multiplier


@dataclass
class RiskVerdict:
    approved: bool
    reasons: List[str] = field(default_factory=list)
    checks: dict = field(default_factory=dict)

    def to_dict(self):
        return {"approved": self.approved, "reasons": self.reasons, "checks": self.checks}


class RiskGate:
    def __init__(self, policy: RiskPolicy | None = None):
        self.policy = policy or RiskPolicy()
        self._seen_client_ids: Set[str] = set()

    # -- emergency stop -------------------------------------------------
    def emergency_stop(self):
        """Block all NEW orders. Existing positions are NOT auto-closed —
        policy for open positions during a fault must be explicit (see
        docs/02 §8). Default: leave positions, block new exposure."""
        self.policy.kill_switch_active = True

    def reset_kill_switch(self, confirm: str):
        if confirm != "CONFIRM":
            raise ValueError("kill-switch reset requires confirm='CONFIRM'")
        self.policy.kill_switch_active = False

    # -- pre-trade checks ------------------------------------------------
    def evaluate(self, intent: OrderIntent, *, account_cash: float,
                 position_notional: float, gross_exposure: float,
                 quote: Quote, now=None, reserve_id=True) -> RiskVerdict:
        # `now` = evaluation clock: wall-clock UTC for live feeds; the
        # replay quote's own ts for labelled replay (determinism).
        p = self.policy
        checks, reasons = {}, []

        # Boundary validation must precede arithmetic: NaN can make ordinary
        # comparisons false in both directions, allowing an invalid cash or
        # order field to evade a rejection. Never reserve an ID on rejection.
        def finite_number(value):
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                return False
            try:
                return math.isfinite(value)
            except OverflowError:
                return False
        if not isinstance(intent.client_order_id, str) or not intent.client_order_id.strip():
            reasons.append("INVALID_CLIENT_ORDER_ID")
        if not isinstance(intent.account_id, str) or not intent.account_id.strip():
            reasons.append("INVALID_ACCOUNT_ID")
        if not isinstance(intent.instrument_id, str) or intent.instrument_id not in inst_mod.INSTRUMENTS:
            reasons.append("INVALID_INSTRUMENT")
        if quote.instrument_id != intent.instrument_id:
            reasons.append("QUOTE_INSTRUMENT_MISMATCH")
        if intent.side not in ("BUY", "SELL") or intent.mode not in ("PAPER", "LIVE"):
            reasons.append("INVALID_SIDE_OR_MODE")
        if intent.order_type not in ("MARKET", "LIMIT", "STOP", "STOP_LIMIT"):
            reasons.append("INVALID_ORDER_TYPE")
        if not finite_number(intent.qty) or intent.qty <= 0:
            reasons.append("INVALID_QTY")
        for name, value in (("account_cash", account_cash), ("position_notional", position_notional),
                            ("gross_exposure", gross_exposure)):
            if not finite_number(value) or (name != "account_cash" and value < 0):
                reasons.append("INVALID_" + name.upper())
        for name, value, required in (("limit_price", intent.limit_price, intent.order_type in ("LIMIT", "STOP_LIMIT")),
                                      ("stop_price", intent.stop_price, intent.order_type in ("STOP", "STOP_LIMIT"))):
            if (value is None and required) or (value is not None and (not finite_number(value) or value <= 0)):
                reasons.append("INVALID_" + name.upper())
        issues = validate_quote(quote, now=now)
        if issues:
            reasons.append("QUOTE_INVALID: " + ",".join(issues))
        if reasons:
            return RiskVerdict(False, reasons, {"input_validation": False})
        checks["input_validation"] = True

        checks["kill_switch_off"] = not p.kill_switch_active
        if p.kill_switch_active:
            reasons.append("KILL_SWITCH_ACTIVE")

        checks["live_disabled_unless_authorised"] = (
            intent.mode == "PAPER" or p.live_trading_enabled)
        if intent.mode == "LIVE" and not p.live_trading_enabled:
            reasons.append("LIVE_NOT_ARMED: connect a platform (MT4/MT5) and authorise a mandate first")

        checks["not_duplicate"] = intent.client_order_id not in self._seen_client_ids
        if not checks["not_duplicate"]:
            reasons.append("DUPLICATE_CLIENT_ORDER_ID")

        checks["quote_valid"] = True  # boundary validation above already succeeded

        inst = inst_mod.get(intent.instrument_id)
        price = quote.mid
        notional = abs(intent.qty) * price * inst.contract_multiplier
        checks["order_notional_within_max"] = notional <= p.max_order_notional
        if not checks["order_notional_within_max"]:
            reasons.append(f"ORDER_NOTIONAL {notional:.2f} > MAX {p.max_order_notional}")

        post_position = position_notional + notional
        checks["position_within_max"] = post_position <= p.max_position_notional
        if not checks["position_within_max"]:
            reasons.append(f"POSITION_NOTIONAL {post_position:.2f} > MAX {p.max_position_notional}")

        checks["gross_exposure_within_max"] = (gross_exposure + notional) <= p.max_gross_exposure
        if not checks["gross_exposure_within_max"]:
            reasons.append("GROSS_EXPOSURE_WOULD_EXCEED_MAX")

        checks["qty_positive"] = intent.qty > 0
        if not checks["qty_positive"]:
            reasons.append("QTY_NOT_POSITIVE")

        if intent.limit_price is not None and price > 0:
            dev_bps = abs(intent.limit_price / price - 1.0) * 10_000
            checks["price_collar"] = dev_bps <= p.max_price_deviation_bps
            if not checks["price_collar"]:
                reasons.append(f"PRICE_COLLAR: limit deviates {dev_bps:.0f} bps from mid")
        else:
            checks["price_collar"] = True

        # Cash/margin: spot buys need full notional (no leverage modelled);
        # futures need margin_fraction x notional. Sells that close risk do
        # not consume new cash in this slice check.
        margin_required = notional * inst.margin_fraction
        checks["cash_or_margin_sufficient"] = margin_required <= account_cash
        checks["margin_required"] = round(margin_required, 2)
        if margin_required > account_cash:
            reasons.append(f"INSUFFICIENT_CASH_OR_MARGIN: needs {margin_required:.2f} > cash {account_cash:.2f}")

        verdict = RiskVerdict(approved=not reasons, reasons=reasons, checks=checks)
        if verdict.approved and reserve_id:
            self._seen_client_ids.add(intent.client_order_id)
        return verdict

    def register_seen(self, client_order_id: str):
        self._seen_client_ids.add(client_order_id)
