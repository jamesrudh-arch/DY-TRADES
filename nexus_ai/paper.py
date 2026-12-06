"""Internal real-time paper-trading engine (blueprint §7) — core subsystem.

Virtual accounts per cohort, simulated fills with spread / slippage /
commission / partial fills, idempotency, order state machine:
CREATED -> RISK_APPROVED -> SUBMITTED -> ACKNOWLEDGED -> FILLED /
PARTIALLY_FILLED / CANCELLED / REJECTED.

Honesty limits of this slice (also in every report):
- Fills use the latest replay quote, not a matching engine / queue position.
- Bar-close signal -> paper-quote fill is an assumption, not tick-exact.
- Partial fills use a volume-participation assumption (20% of bar volume).
- Futures rolls, funding, borrow, options exercise are NOT simulated.
Paper fills will not equal live fills.
"""
from __future__ import annotations

import uuid
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import instruments as inst_mod
from .market_data import Quote
from .risk import OrderIntent

COHORTS = ("candidate", "challenger", "champion", "benchmark", "retired")
PARTICIPATION = 0.20          # max share of assumed bar volume per fill
SLIPPAGE_BPS = 3.0            # adverse slippage allowance on market orders


@dataclass
class Position:
    instrument_id: str
    qty: float = 0.0                 # signed: + long, - short
    avg_cost: float = 0.0
    realised_pnl: float = 0.0

    def to_dict(self):
        return {"instrument_id": self.instrument_id, "qty": self.qty,
                "avg_cost": self.avg_cost, "realised_pnl": round(self.realised_pnl, 4)}


@dataclass
class Fill:
    fill_id: str
    client_order_id: str
    instrument_id: str
    side: str
    qty: float
    price: float
    fee: float
    ts: str

    def to_dict(self):
        return dict(vars(self))


@dataclass
class Order:
    client_order_id: str
    account_id: str
    instrument_id: str
    side: str
    qty: float
    order_type: str
    limit_price: Optional[float]
    state: str = "CREATED"
    fills: List[Fill] = field(default_factory=list)
    filled_qty: float = 0.0
    reason: str = ""
    stop_price: Optional[float] = None
    triggered: bool = False

    @property
    def remaining(self):
        return round(self.qty - self.filled_qty, 10)

    def to_dict(self):
        d = dict(vars(self))
        d["fills"] = [f.to_dict() for f in self.fills]
        d["remaining"] = self.remaining
        return d


@dataclass
class VirtualAccount:
    account_id: str
    cohort: str                    # candidate|challenger|champion|benchmark|retired
    strategy_id: str
    model_version: str
    cash: float
    quote_currency: str = "USD"
    positions: Dict[str, Position] = field(default_factory=dict)
    fees_paid: float = 0.0

    def position(self, instrument_id: str) -> Position:
        if instrument_id not in self.positions:
            self.positions[instrument_id] = Position(instrument_id)
        return self.positions[instrument_id]

    def equity(self, marks: Dict[str, float]) -> float:
        # Spot: cash + market value. Futures: cash already has margin
        # deducted (see _apply_fill), so equity includes reserved margin and unrealised P&L.
        eq = self.cash
        for iid, pos in self.positions.items():
            if pos.qty != 0 and iid in marks:
                inst = inst_mod.get(iid)
                if iid.endswith(".FUT"):
                    # Cash excludes posted initial margin; it remains account equity.
                    eq += abs(pos.qty) * pos.avg_cost * inst.contract_multiplier * inst.margin_fraction
                    eq += pos.qty * (marks[iid] - pos.avg_cost) * inst.contract_multiplier
                else:
                    eq += pos.qty * marks[iid] * inst.contract_multiplier
        return eq

    def unrealised_pnl(self, marks: Dict[str, float]) -> float:
        total = 0.0
        for iid, pos in self.positions.items():
            if pos.qty != 0 and iid in marks:
                inst = inst_mod.get(iid)
                total += pos.qty * (marks[iid] - pos.avg_cost) * inst.contract_multiplier
        return total

    def to_dict(self, marks=None):
        marks = marks or {}
        return {"account_id": self.account_id, "cohort": self.cohort,
                "strategy_id": self.strategy_id, "model_version": self.model_version,
                "cash": round(self.cash, 4), "fees_paid": round(self.fees_paid, 4),
                "equity_marked": round(self.equity(marks), 4),
                "unrealised_pnl": round(self.unrealised_pnl(marks), 4),
                "positions": [p.to_dict() for p in self.positions.values() if p.qty != 0]}


class PaperEngine:
    def __init__(self, latency_ticks: int = 0):
        self.accounts: Dict[str, VirtualAccount] = {}
        self.orders: Dict[str, Order] = {}   # client_order_id -> Order (idempotency)
        self.latency_ticks = max(0, latency_ticks)
        self._pending: list = []             # (order, ticks_left, assumed_volume)

    def create_account(self, account_id, cohort, strategy_id, model_version,
                       cash=100_000.0, quote_currency="USD") -> VirtualAccount:
        if cohort not in COHORTS:
            raise ValueError(f"cohort must be one of {COHORTS}")
        acct = VirtualAccount(account_id, cohort, strategy_id, model_version,
                              float(cash), quote_currency)
        self.accounts[account_id] = acct
        return acct

    def get_account(self, account_id) -> VirtualAccount:
        return self.accounts[account_id]

    # -- order entry ------------------------------------------------------
    def submit(self, intent: OrderIntent, quote: Quote,
               assumed_volume: float = 10_000.0) -> Order:
        """Submit a RISK-APPROVED intent. Idempotent on client_order_id."""
        if intent.client_order_id in self.orders:
            return self.orders[intent.client_order_id]  # no duplicate fill
        acct = self.get_account(intent.account_id)
        inst = inst_mod.get(intent.instrument_id)
        qty = inst.round_down_to_lot(intent.qty)
        order = Order(intent.client_order_id, intent.account_id,
                      intent.instrument_id, intent.side, qty,
                      intent.order_type, intent.limit_price,
                      state="RISK_APPROVED", stop_price=intent.stop_price)
        self.orders[intent.client_order_id] = order
        if qty <= 0:
            order.state, order.reason = "REJECTED", "QTY_ROUNDS_TO_ZERO_LOT"
            return order
        order.state = "ACKNOWLEDGED"
        if intent.order_type in ("STOP", "STOP_LIMIT"):
            order.state = "WORKING"  # rests until trigger (see on_quote)
            self._check_trigger(order, acct, quote, assumed_volume)
            return order
        if self.latency_ticks > 0 and intent.order_type == "MARKET":
            order.state = "SUBMITTED"  # in flight; fills after latency ticks
            self._pending.append([order, self.latency_ticks, assumed_volume])
            return order
        self._attempt_fill(order, acct, quote, assumed_volume)
        return order

    def on_quote(self, quote: Quote, assumed_volume: float = 10_000.0):
        """Advance resting/pending orders with a new quote (stop triggers,
        stop-limit conversion, latency countdown). Returns touched orders."""
        touched = []
        for order in list(self.orders.values()):
            if order.state == "WORKING" and order.order_type in ("STOP", "STOP_LIMIT") \
                    and order.instrument_id == quote.instrument_id:
                acct = self.get_account(order.account_id)
                if self._check_trigger(order, acct, quote, assumed_volume):
                    touched.append(order)
        still = []
        for entry in self._pending:
            order, ticks_left, vol = entry
            if order.instrument_id != quote.instrument_id:
                still.append(entry); continue
            ticks_left -= 1
            if ticks_left <= 0:
                acct = self.get_account(order.account_id)
                order.state = "ACKNOWLEDGED"
                self._attempt_fill(order, acct, quote, vol)
                touched.append(order)
            else:
                entry[1] = ticks_left; still.append(entry)
        self._pending = still
        return touched

    def _check_trigger(self, order: Order, acct: VirtualAccount,
                       quote: Quote, assumed_volume: float) -> bool:
        if order.stop_price is None:
            return False
        triggered = (order.side == "BUY" and quote.ask >= order.stop_price) or \
                    (order.side == "SELL" and quote.bid <= order.stop_price)
        if not triggered:
            return False
        order.triggered = True
        if order.order_type == "STOP_LIMIT":
            # becomes a limit order at the limit price
            self._attempt_fill(order, acct, quote, assumed_volume)
        else:
            order.order_type = "MARKET"
            self._attempt_fill(order, acct, quote, assumed_volume)
        return True

    def _attempt_fill(self, order: Order, acct: VirtualAccount,
                      quote: Quote, assumed_volume: float):
        inst = inst_mod.get(order.instrument_id)
        if not math.isfinite(assumed_volume) or assumed_volume <= 0:
            order.state = "REJECTED"; order.reason = "NO_LIQUIDITY_ASSUMPTION"
            return
        if order.order_type in ("LIMIT", "STOP_LIMIT"):  # triggered stop-limit acts as limit
            marketable = (order.side == "BUY" and quote.ask <= order.limit_price) or \
                         (order.side == "SELL" and quote.bid >= order.limit_price)
            if not marketable:
                order.state = "WORKING"  # rests; not cancelled by slice
                return
            ref_price = min(quote.ask, order.limit_price) if order.side == "BUY" \
                else max(quote.bid, order.limit_price)
        else:  # MARKET (incl. triggered STOP)
            base = quote.ask if order.side == "BUY" else quote.bid
            # Market impact (modelled): slippage grows with participation.
            participation = min(order.remaining / assumed_volume, 1.0) if assumed_volume else 0.0
            impact_bps = SLIPPAGE_BPS + 100.0 * participation
            slip = impact_bps / 10_000.0
            ref_price = base * (1 + slip) if order.side == "BUY" else base * (1 - slip)

        # participation-limited partial fill (documented assumption)
        max_fill = assumed_volume * PARTICIPATION
        fill_qty = inst.round_down_to_lot(min(order.remaining, max_fill))
        if fill_qty <= 0:
            order.state = "REJECTED"; order.reason = "NO_LIQUIDITY_ASSUMPTION"
            return
        notional = fill_qty * ref_price * inst.contract_multiplier
        fee = max(inst.min_fee, notional * inst.commission_bps / 10_000.0)
        signed = fill_qty if order.side == "BUY" else -fill_qty
        self._apply_fill(acct, order.instrument_id, signed, ref_price, fee)
        order.fills.append(Fill(f"fill-{uuid.uuid4().hex[:10]}", order.client_order_id,
                                order.instrument_id, order.side, fill_qty,
                                round(ref_price, 8), round(fee, 4), quote.ts.isoformat()))
        order.filled_qty = round(order.filled_qty + fill_qty, 10)
        order.state = "FILLED" if order.remaining <= 0 else "PARTIALLY_FILLED"

    def _apply_fill(self, acct: VirtualAccount, instrument_id: str,
                    signed_qty: float, price: float, fee: float):
        inst = inst_mod.get(instrument_id)
        pos = acct.position(instrument_id)
        if instrument_id.endswith(".FUT"):
            # Margin model (disclosed assumption): opening/increasing a
            # futures position deducts margin_fraction x notional; closing
            # refunds it. Realised P&L is settled below on closes.
            increasing = (pos.qty == 0 or (pos.qty > 0) == (signed_qty > 0))
            closing_qty = 0.0 if increasing else min(abs(pos.qty), abs(signed_qty))
            opening_qty = abs(signed_qty) - closing_qty
            acct.cash -= opening_qty * price * inst.contract_multiplier * inst.margin_fraction
            acct.cash += closing_qty * pos.avg_cost * inst.contract_multiplier * inst.margin_fraction
        else:
            trade_value = signed_qty * price * inst.contract_multiplier
            acct.cash -= trade_value
        acct.cash -= fee
        acct.fees_paid += fee
        if pos.qty == 0 or (pos.qty > 0) == (signed_qty > 0):
            new_qty = pos.qty + signed_qty
            if new_qty != 0:
                pos.avg_cost = (abs(pos.qty) * pos.avg_cost + abs(signed_qty) * price) / abs(new_qty) \
                    if (pos.qty != 0 and (pos.qty > 0) == (signed_qty > 0)) else price
            pos.qty = new_qty
        else:
            closing = min(abs(pos.qty), abs(signed_qty))
            direction = 1 if pos.qty > 0 else -1
            realised = direction * closing * (price - pos.avg_cost) * inst.contract_multiplier
            pos.realised_pnl += realised
            if instrument_id.endswith(".FUT"):
                acct.cash += realised  # variation margin settlement (spot settles via trade_value above)
            old_qty = pos.qty
            new_qty = old_qty + signed_qty
            if new_qty == 0:
                pos.avg_cost = 0.0
            elif (new_qty > 0) != (old_qty > 0):
                pos.avg_cost = price
            pos.qty = new_qty

    def cancel(self, client_order_id: str) -> Order:
        order = self.orders[client_order_id]
        if order.state in ("WORKING", "PARTIALLY_FILLED", "SUBMITTED"):
            order.state = "CANCELLED"
            self._pending = [e for e in self._pending if e[0] is not order]
        return order

    # -- carry costs & contract lifecycle --------------------------------
    def accrue_funding(self, account_id: str, marks: Dict[str, float],
                       funding_rate_bps: float, periods: int = 1) -> dict:
        """Perp funding: longs pay when rate>0, shorts receive (signed qty).
        Only instruments with funding_applies are charged."""
        acct = self.get_account(account_id)
        total = 0.0; charged = []
        for iid, pos in acct.positions.items():
            inst = inst_mod.get(iid)
            if not inst.funding_applies or pos.qty == 0 or iid not in marks:
                continue
            amount = -pos.qty * marks[iid] * inst.contract_multiplier * funding_rate_bps / 10_000.0 * periods
            acct.cash += amount; total += amount
            charged.append({"instrument_id": iid, "qty": pos.qty, "funding_cash": round(amount, 4)})
        return {"total_funding_cash": round(total, 4), "periods": periods,
                "funding_rate_bps": funding_rate_bps, "charged": charged}

    def accrue_financing(self, account_id: str, marks: Dict[str, float],
                         annual_rate_pct: float = 5.0, borrow_rate_pct: float = 7.0,
                         days: int = 1) -> dict:
        """Margin financing on long spot value + borrow fee on shorts (simple model)."""
        acct = self.get_account(account_id)
        total = 0.0
        for iid, pos in acct.positions.items():
            inst = inst_mod.get(iid)
            if iid.endswith(".FUT") or pos.qty == 0 or iid not in marks:
                continue
            value = abs(pos.qty) * marks[iid] * inst.contract_multiplier
            rate = (annual_rate_pct if pos.qty > 0 else borrow_rate_pct) / 100.0
            cost = value * rate * days / 365.0
            acct.cash -= cost; total -= cost
        return {"total_financing_cash": round(total, 4), "days": days}

    def check_expiry(self, account_id: str, quote: Quote) -> List[dict]:
        """Force-close expired futures at the quote mid (documented policy:
        no auto-roll in paper engine — operator/strategy must roll explicitly)."""
        acct = self.get_account(account_id)
        inst = inst_mod.get(quote.instrument_id)
        actions = []
        if not inst.expiry:
            return actions
        if quote.ts.date().isoformat() > inst.expiry:
            pos = acct.position(quote.instrument_id)
            if pos.qty != 0:
                side = "SELL" if pos.qty > 0 else "BUY"
                qty = abs(pos.qty)
                self._apply_fill(acct, quote.instrument_id,
                                 -qty if side == "SELL" else qty,
                                 quote.mid, 0.0)
                actions.append({"action": "EXPIRED_CONTRACT_CLOSED",
                                "instrument_id": quote.instrument_id,
                                "qty_closed": qty, "price": quote.mid,
                                "note": "no auto-roll; re-establish in front contract deliberately"})
        return actions
