"""Missing or malformed portfolio marks cannot satisfy trading risk gates."""
import math
import unittest
from unittest.mock import patch
from nexus_ai import decision
from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import Quote, utcnow
from nexus_ai.portfolio import portfolio_fit_check
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store

class PortfolioMarkSafetyTests(unittest.TestCase):
    def test_unpriced_open_position_fails_portfolio_fit(self):
        positions=[{'instrument_id':'SPY.US','qty':2}]
        for marks in ({}, {'SPY.US':0}, {'SPY.US':float('nan')}, {'SPY.US':float('inf')}, {'SPY.US':True}):
            with self.subTest(marks=marks):
                result=portfolio_fit_check('BTCUSDT.SPOT','BUY',100,positions,marks)
                self.assertFalse(result['pass'])
                self.assertIn('PORTFOLIO_MARK_UNAVAILABLE:SPY.US',result['reasons'])
                self.assertIsNone(result['gross_exposure_now'])
        self.assertTrue(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,positions,{'SPY.US':500},max_hhi=1)['pass'])
        self.assertTrue(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,[{'instrument_id':'SPY.US','qty':0}],{})['pass'])

    def test_nonfinite_quantities_notional_and_limits_fail_closed(self):
        for qty in (float('nan'),float('inf'),True):
            self.assertFalse(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,[{'instrument_id':'SPY.US','qty':qty}],{'SPY.US':500})['pass'])
        self.assertFalse(portfolio_fit_check('BTCUSDT.SPOT','BUY',float('nan'),[],{})['pass'])
        self.assertFalse(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,[],{},max_hhi=float('nan'))['pass'])
        self.assertFalse(portfolio_fit_check('MISSING','BUY',100,[],{})['pass'])
        self.assertFalse(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,[None],{})['pass'])
        self.assertTrue(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,[{'qty':0}],{})['pass'])
        self.assertFalse(portfolio_fit_check('BTCUSDT.SPOT','BUY',100,[{'instrument_id':'SPY.US','qty':1e308}],{'SPY.US':1e308})['pass'])

    def test_full_cycle_rejects_missing_mark_in_other_asset(self):
        store=Store(':memory:'); engine=NexusEngine(store)
        try:
            # Fixture-only fill creates a cross-asset position; no genuine data involved.
            q=Quote('SPY.US',500,500.01,utcnow(),1,'SYNTHETIC_REPLAY')
            engine.paper.submit(OrderIntent('fixture','paper-champion-momentum','SPY.US','BUY',1),q,assumed_volume=10000)
            with patch('nexus_ai.engine.dec.evaluate', side_effect=lambda packet,*args: decision.Decision(packet['candidate_id'],decision.QUALIFIED_FOR_PAPER)):
                result=engine.run_cycle('BTCUSDT.SPOT')
            self.assertEqual(result['state'],decision.SUSPENDED)
            self.assertIsNone(result['paper_order'])
            self.assertIn('INVALID_GROSS_EXPOSURE',result['risk_verdict']['reasons'])
            self.assertEqual(len(engine.paper.orders),1)
            self.assertTrue(math.isinf(engine._gross_exposure(engine.paper.get_account('paper-champion-momentum'),{})))
        finally:store.close()

if __name__=='__main__':unittest.main()
