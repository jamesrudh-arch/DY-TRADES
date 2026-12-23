"""Untrusted numeric and order inputs must fail closed at the risk boundary."""
import unittest
from datetime import datetime, timezone
from nexus_ai.market_data import Quote, validate_quote
from nexus_ai.risk import OrderIntent, RiskGate

NOW=datetime(2025,1,1,tzinfo=timezone.utc)

def quote(**kwargs):
    values=dict(instrument_id='EURUSD.SPOT',bid=1.08,ask=1.0801,ts=NOW,seq=1)
    values.update(kwargs); return Quote(**values)

def intent(**kwargs):
    values=dict(client_order_id='safety-1',account_id='paper',instrument_id='EURUSD.SPOT',side='BUY',qty=100)
    values.update(kwargs); return OrderIntent(**values)

class RiskInputTests(unittest.TestCase):
    def evaluate(self, order=None, q=None, **kwargs):
        values=dict(account_cash=10000,position_notional=0,gross_exposure=0,quote=q or quote(),now=NOW)
        values.update(kwargs)
        return RiskGate().evaluate(order or intent(),**values)

    def test_nonfinite_quote_and_naive_timestamp_rejected(self):
        for q in (quote(bid=float('nan')),quote(ask=float('inf')),quote(bid=True),
                  quote(bid=10**1000),quote(bid=10**308,ask=10**308),
                  quote(bid=1e308,ask=1e308),quote(ts=NOW.replace(tzinfo=None))):
            with self.subTest(quote=q):
                self.assertTrue(validate_quote(q,now=NOW))
                self.assertFalse(self.evaluate(q=q).approved)

    def test_invalid_cash_or_exposure_cannot_bypass_risk(self):
        for field in ('account_cash','position_notional','gross_exposure'):
            for value in (float('nan'),float('inf'),float('-inf'),True):
                with self.subTest(field=field,value=value):
                    result=self.evaluate(**{field:value})
                    self.assertFalse(result.approved); self.assertTrue(any(field.upper() in x for x in result.reasons))
        for field in ('position_notional','gross_exposure'):
            self.assertFalse(self.evaluate(**{field:-1}).approved)

    def test_inconsistent_instrument_invalid_mode_and_bad_order_fields(self):
        invalid=[intent(mode='INVALID'),intent(side='INVALID'),intent(qty=float('nan')),
                 intent(qty=10**1000),intent(order_type='LIMIT'),intent(order_type='STOP',stop_price=float('nan')),
                 intent(order_type='STOP_LIMIT',limit_price=1.08),intent(client_order_id='')]
        for order in invalid:
            with self.subTest(order=order):self.assertFalse(self.evaluate(order).approved)
        self.assertFalse(self.evaluate(q=quote(instrument_id='BTCUSDT.SPOT')).approved)
        self.assertTrue(self.evaluate().approved)

    def test_invalid_rejection_does_not_consume_client_order_id(self):
        gate=RiskGate(); order=intent()
        args=dict(account_cash=10000,position_notional=0,gross_exposure=0,quote=quote(),now=NOW)
        self.assertFalse(gate.evaluate(order,**{**args,'account_cash':float('nan')}).approved)
        self.assertTrue(gate.evaluate(order,**args).approved)

if __name__=='__main__':unittest.main()
