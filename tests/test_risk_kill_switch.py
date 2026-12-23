"""Risk gate kill-switch and limit breach tests.

Tests emergency_stop, kill_switch_active, reset_kill_switch with confirm,
order notional/position/gross exposure breaches, live trading disabled,
and duplicate client order IDs. Synthetic paper environment only.
"""
import unittest
from datetime import datetime, timezone

from nexus_ai.risk import OrderIntent, RiskGate, RiskPolicy
from nexus_ai.market_data import Quote

NOW = datetime(2025, 1, 1, tzinfo=timezone.utc)


def q(**kwargs):
    values = dict(instrument_id="EURUSD.SPOT", bid=1.08, ask=1.0801,
                  ts=NOW, seq=1)
    values.update(kwargs)
    return Quote(**values)


def intent(**kwargs):
    values = dict(client_order_id="c1", account_id="paper",
                  instrument_id="EURUSD.SPOT", side="BUY", qty=1000)
    values.update(kwargs)
    return OrderIntent(**values)


class KillSwitchTests(unittest.TestCase):
    def test_emergency_stop_blocks_new_orders(self):
        gate = RiskGate()
        gate.emergency_stop()
        self.assertTrue(gate.policy.kill_switch_active)
        result = gate.evaluate(intent(), account_cash=100000,
                               position_notional=0, gross_exposure=0,
                               quote=q(), now=NOW)
        self.assertFalse(result.approved)
        self.assertIn("KILL_SWITCH_ACTIVE", result.reasons)

    def test_reset_requires_confirm(self):
        gate = RiskGate()
        gate.emergency_stop()
        with self.assertRaises(ValueError):
            gate.reset_kill_switch("nope")
        self.assertTrue(gate.policy.kill_switch_active)
        gate.reset_kill_switch("CONFIRM")
        self.assertFalse(gate.policy.kill_switch_active)

    def test_kill_switch_default_off(self):
        gate = RiskGate()
        self.assertFalse(gate.policy.kill_switch_active)


class LimitBreachTests(unittest.TestCase):
    def test_order_notional_exceeds_max(self):
        gate = RiskGate()
        # 1000 lots of EURUSD at ~1.08 = 108000 notional, under default 500000
        result = gate.evaluate(intent(client_order_id="notional-1", qty=1000),
                               account_cash=100000, position_notional=0,
                               gross_exposure=0, quote=q(), now=NOW)
        self.assertTrue(result.approved)
        # Huge qty should breach order notional max (unique client_order_id)
        result = gate.evaluate(intent(client_order_id="notional-2", qty=1000000),
                               account_cash=10000000, position_notional=0,
                               gross_exposure=0, quote=q(), now=NOW)
        self.assertFalse(result.approved)
        self.assertIn("ORDER_NOTIONAL", result.reasons[0])

    def test_position_notional_exceeds_max(self):
        gate = RiskGate()
        result = gate.evaluate(intent(qty=1000), account_cash=100000,
                               position_notional=600000, gross_exposure=0,
                               quote=q(), now=NOW)
        self.assertFalse(result.approved)
        self.assertIn("POSITION_NOTIONAL", result.reasons[0])

    def test_gross_exposure_exceeds_max(self):
        gate = RiskGate()
        result = gate.evaluate(intent(qty=1000), account_cash=100000,
                               position_notional=0, gross_exposure=2500000,
                               quote=q(), now=NOW)
        self.assertFalse(result.approved)
        self.assertIn("GROSS_EXPOSURE", result.reasons[0])

    def test_insufficient_cash_or_margin(self):
        gate = RiskGate()
        result = gate.evaluate(intent(qty=1000), account_cash=0,
                               position_notional=0, gross_exposure=0,
                               quote=q(), now=NOW)
        self.assertFalse(result.approved)
        self.assertIn("INSUFFICIENT_CASH", result.reasons[0])

    def test_duplicate_client_order_id_rejected(self):
        gate = RiskGate()
        order = intent()
        args = dict(account_cash=100000, position_notional=0,
                    gross_exposure=0, quote=q(), now=NOW)
        self.assertTrue(gate.evaluate(order, **args).approved)
        # Same client_order_id again must be rejected
        self.assertFalse(gate.evaluate(order, **args).approved)
        self.assertIn("DUPLICATE_CLIENT_ORDER_ID", gate.evaluate(order, **args).reasons)


class LiveTradingTests(unittest.TestCase):
    def test_live_disabled_by_default(self):
        gate = RiskGate()
        self.assertFalse(gate.policy.live_trading_enabled)
        result = gate.evaluate(intent(mode="LIVE"), account_cash=100000,
                               position_notional=0, gross_exposure=0,
                               quote=q(), now=NOW)
        self.assertFalse(result.approved)
        self.assertIn("LIVE_NOT_ARMED", result.reasons[0])

    def test_paper_always_allowed_when_not_killed(self):
        gate = RiskGate()
        result = gate.evaluate(intent(mode="PAPER"), account_cash=100000,
                               position_notional=0, gross_exposure=0,
                               quote=q(), now=NOW)
        self.assertTrue(result.approved)


if __name__ == "__main__":
    unittest.main()
