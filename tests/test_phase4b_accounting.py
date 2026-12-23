"""Accounting invariants on deterministic inputs; not performance evidence."""
import unittest
from nexus_ai.backtest import run_backtest
from nexus_ai.market_data import ReplayFeed, Quote, utcnow
from nexus_ai.risk import OrderIntent
from nexus_ai.paper import PaperEngine

class PaperAccountingTests(unittest.TestCase):
    def setUp(self):
        self.engine=PaperEngine(); self.acct=self.engine.create_account('a','champion','s','v1',100000)
    def test_futures_margin_is_still_equity_for_index_and_commodity(self):
        for iid, price in [('ES.FUT', 100), ('GC.FUT', 100), ('CL.FUT', 100), ('ZC.FUT', 100)]:
            with self.subTest(iid=iid):
                eng=PaperEngine(); a=eng.create_account('a','champion','s','v1',1000000)
                eng._apply_fill(a,iid,1,price,2)
                self.assertLess(a.cash,999998)
                self.assertAlmostEqual(a.equity({iid:price}),999998)
                inst=__import__('nexus_ai.instruments',fromlist=['get']).get(iid)
                self.assertAlmostEqual(a.equity({iid:price+1}),999998+inst.contract_multiplier)
                eng._apply_fill(a,iid,-1,price+1,2)
                self.assertAlmostEqual(a.cash,999996+inst.contract_multiplier)
                self.assertAlmostEqual(a.equity({iid:price+1}),a.cash)
    def test_reversal_sets_new_cost_basis_and_realises_once(self):
        a=self.acct; e=self.engine
        e._apply_fill(a,'ES.FUT',1,100,0)
        e._apply_fill(a,'ES.FUT',-2,110,0)
        p=a.position('ES.FUT')
        self.assertEqual((p.qty,p.avg_cost,p.realised_pnl),(-1,110,500))
        self.assertAlmostEqual(a.equity({'ES.FUT':110}),100500)
        e._apply_fill(a,'ES.FUT',1,100,0)
        self.assertAlmostEqual(a.cash,101000)
        self.assertEqual(p.realised_pnl,1000)
    def test_zero_or_sub_lot_liquidity_never_creates_fill(self):
        for n, volume in enumerate((0, 0.01, float('nan'))):
            q=Quote('SPY.US',100,101,utcnow(),1)
            intent=OrderIntent(f'bad-{n}','a','SPY.US','BUY',1)
            order=self.engine.submit(intent,q,assumed_volume=volume)
            self.assertEqual(order.state,'REJECTED')
            self.assertEqual(order.fills,[])
        self.assertEqual(self.acct.cash,100000)
    def test_short_future_margin_remains_equity_and_released_on_close(self):
        e=self.engine; a=self.acct
        e._apply_fill(a,'ES.FUT',-1,100,0)
        self.assertAlmostEqual(a.equity({'ES.FUT':100}),100000)
        self.assertAlmostEqual(a.equity({'ES.FUT':90}),100500)
        e._apply_fill(a,'ES.FUT',1,90,0)
        self.assertAlmostEqual(a.cash,100500)

    def test_spot_reversal_cost_basis(self):
        e=self.engine; a=self.acct
        e._apply_fill(a,'SPY.US',2,100,0); e._apply_fill(a,'SPY.US',-3,110,0)
        p=a.position('SPY.US')
        self.assertEqual((p.qty,p.avg_cost,p.realised_pnl),(-1,110,20))
        self.assertEqual(a.equity({'SPY.US':110}),100020)

class BacktestAccountingTests(unittest.TestCase):
    def test_pnl_uses_notional_not_contract_multiplier_twice(self):
        bars=ReplayFeed(seed=7).bars('GC.FUT',n=120)
        result=run_backtest(bars,'GC.FUT',threshold_bps=0)
        self.assertTrue(result['trades'])
        t=result['trades'][0]
        exact=(t['exit']/t['entry']-1)*10000*(1 if t['side']=='BUY' else -1)-result['cost_assumption_bps_round_trip']
        self.assertAlmostEqual(t['pnl'],10000*exact/10000,places=3)
        self.assertIn('not fold OOS',result['walk_forward_note'])

if __name__ == '__main__': unittest.main()
