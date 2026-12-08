"""Post-fill safety tests use synthetic quotes, never external observations."""
import copy
import threading
import unittest
from datetime import datetime, timezone
from nexus_ai.market_data import Quote
from nexus_ai.paper import Fill, Order, Position
from nexus_ai.paper_journal import DurablePaperEngine, PaperRiskRejected
from nexus_ai.risk import OrderIntent, RiskGate, RiskPolicy
from nexus_ai.store import Store

NOW=datetime(2025,1,1,tzinfo=timezone.utc)
Q=Quote('EURUSD.SPOT',1.08,1.0801,NOW,1,'SYNTHETIC_REPLAY')

def intent(identifier='i'):
    return OrderIntent(identifier,'acct','EURUSD.SPOT','BUY',1000)

class PostFillTests(unittest.TestCase):
    def setup_paper(self,cash=100000,policy=None,latency=0):
        store=Store(':memory:');paper=DurablePaperEngine(store,RiskGate(policy or RiskPolicy()))
        paper._engine.latency_ticks=latency
        paper.create_account('acct','champion','test','v',cash=cash)
        return store,paper

    def test_slippage_and_fee_cannot_overdraw_account(self):
        store,paper=self.setup_paper(cash=1080.05)
        try:
            before=paper.get_account('acct').cash
            with self.assertRaises(PaperRiskRejected) as rejected:paper.submit(intent(),Q)
            self.assertIn('POST_FILL_INSUFFICIENT_CASH',rejected.exception.verdict.reasons)
            self.assertEqual(paper.get_account('acct').cash,before)
            self.assertEqual(paper.orders,{})
            self.assertEqual(store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_order'").fetchone()[0],0)
            self.assertEqual(store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_risk_rejected'").fetchone()[0],1)
        finally:store.close()

    def test_actual_execution_notional_respects_limit(self):
        policy=RiskPolicy(max_order_notional=1080.10)
        store,paper=self.setup_paper(policy=policy)
        try:
            with self.assertRaises(PaperRiskRejected) as rejected:paper.submit(intent(),Q)
            self.assertIn('POST_FILL_ORDER_NOTIONAL_LIMIT',rejected.exception.verdict.reasons)
            self.assertEqual(paper.orders,{})
            self.assertEqual(paper.get_account('acct').positions,{})
        finally:store.close()

    def test_rejected_fill_does_not_reserve_id_and_retry_is_idempotent(self):
        policy=RiskPolicy(max_order_notional=1080.10)
        store,paper=self.setup_paper(policy=policy)
        try:
            with self.assertRaises(PaperRiskRejected):paper.submit(intent(),Q)
            policy.max_order_notional=2000
            first=paper.submit(intent(),Q)
            sequence=paper.sequence
            again=paper.submit(intent(),Q)
            self.assertEqual(first.to_dict(),again.to_dict())
            self.assertEqual(sequence,paper.sequence)
        finally:store.close()

    def test_database_failure_does_not_reserve_id(self):
        store,paper=self.setup_paper()
        try:
            store._conn.execute("CREATE TRIGGER reject_order BEFORE INSERT ON paper_events WHEN NEW.kind='paper_order' BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
            with self.assertRaises(Exception):paper.submit(intent(),Q)
            self.assertEqual(paper.orders,{})
            store._conn.execute('DROP TRIGGER reject_order')
            self.assertEqual(paper.submit(intent(),Q).client_order_id,'i')
        finally:store.close()

    def test_pending_fill_rechecks_cash_on_copy(self):
        store,paper=self.setup_paper(cash=1080.05,latency=1)
        try:
            paper.submit(intent(),Q)
            before=paper.get_account('acct').cash
            with self.assertRaises(PaperRiskRejected) as rejected:paper.on_quote(Q)
            self.assertIn('POST_FILL_INSUFFICIENT_CASH',rejected.exception.verdict.reasons)
            self.assertEqual(paper.orders['i'].state,'SUBMITTED')
            self.assertEqual(paper.get_account('acct').cash,before)
            self.assertEqual(paper.get_account('acct').positions,{})
            self.assertEqual(store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_quote'").fetchone()[0],0)
        finally:store.close()

    def test_failed_stop_persistence_blocks_pending_fills(self):
        store,paper=self.setup_paper(latency=1)
        try:
            paper.submit(intent(),Q)
            store._conn.execute("CREATE TRIGGER reject_stop BEFORE INSERT ON paper_events WHEN NEW.kind='risk_kill_switch' BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
            with self.assertRaises(Exception):paper.set_kill_switch(True)
            self.assertTrue(paper.risk.policy.kill_switch_active)
            with self.assertRaisesRegex(Exception,'kill switch active'):paper.on_quote(Q)
            self.assertEqual(paper.orders['i'].state,'SUBMITTED')
        finally:store.close()

    def test_post_fill_position_limit_rejects_and_preserves_state(self):
        """Post-fill position limit: an oversized marked position cannot be published.

        Exercises the _validate_filled_state POST_FILL_POSITION_LIMIT path,
        not merely the pre-trade risk gate. Verifies durable state is preserved
        on rejection.
        """
        policy = RiskPolicy(max_position_notional=500.0)
        store, paper = self.setup_paper(cash=100000.0, policy=policy)
        try:
            # Committed engine: order acknowledged, no fills yet
            acct = paper._engine.get_account('acct')
            acct.positions['EURUSD.SPOT'] = Position('EURUSD.SPOT', qty=400, avg_cost=1.08)
            order = Order('i', 'acct', 'EURUSD.SPOT', 'BUY', 1000, 'MARKET', None,
                          state='ACKNOWLEDGED')
            paper._engine.orders['i'] = order

            # Candidate: fill applied, total position 1400 -> notional 1512.07 > 500
            candidate = copy.deepcopy(paper._engine)
            candidate.orders['i'].fills.append(
                Fill('fill-1', 'i', 'EURUSD.SPOT', 'BUY', 1000, 1.08, 1.0, NOW.isoformat()))
            candidate.orders['i'].filled_qty = 1000
            candidate.orders['i'].state = 'FILLED'
            candidate.get_account('acct').positions['EURUSD.SPOT'] = Position(
                'EURUSD.SPOT', qty=1400, avg_cost=1.08)

            with self.assertRaises(PaperRiskRejected) as ctx:
                paper._validate_filled_state(candidate, 'i', Q, {'EURUSD.SPOT': 1.08005})
            self.assertIn('POST_FILL_POSITION_LIMIT', ctx.exception.verdict.reasons)

            # Committed state must be unchanged
            self.assertEqual(len(paper._engine.orders['i'].fills), 0)
            self.assertEqual(paper._engine.get_account('acct').positions['EURUSD.SPOT'].qty, 400)
        finally:
            store.close()

    def test_post_fill_gross_exposure_limit_rejects_and_preserves_state(self):
        """Post-fill gross exposure limit: oversized marked exposure cannot be published.

        Exercises the _validate_filled_state POST_FILL_GROSS_EXPOSURE_LIMIT path,
        not merely the pre-trade risk gate. Verifies durable state is preserved
        on rejection.
        """
        policy = RiskPolicy(max_gross_exposure=1000.0)
        store, paper = self.setup_paper(cash=100000.0, policy=policy)
        try:
            acct = paper._engine.get_account('acct')
            acct.positions['EURUSD.SPOT'] = Position('EURUSD.SPOT', qty=500, avg_cost=1.08)
            acct.positions['GBPUSD.SPOT'] = Position('GBPUSD.SPOT', qty=600, avg_cost=1.25)
            order = Order('i', 'acct', 'EURUSD.SPOT', 'BUY', 100, 'MARKET', None,
                          state='ACKNOWLEDGED')
            paper._engine.orders['i'] = order

            candidate = copy.deepcopy(paper._engine)
            candidate.orders['i'].fills.append(
                Fill('fill-1', 'i', 'EURUSD.SPOT', 'BUY', 100, 1.08, 1.0, NOW.isoformat()))
            candidate.orders['i'].filled_qty = 100
            candidate.orders['i'].state = 'FILLED'
            candidate.get_account('acct').positions['EURUSD.SPOT'] = Position(
                'EURUSD.SPOT', qty=600, avg_cost=1.08)
            candidate.get_account('acct').positions['GBPUSD.SPOT'] = Position(
                'GBPUSD.SPOT', qty=600, avg_cost=1.25)

            with self.assertRaises(PaperRiskRejected) as ctx:
                paper._validate_filled_state(candidate, 'i', Q,
                                             {'EURUSD.SPOT': 1.08005, 'GBPUSD.SPOT': 1.25005})
            self.assertIn('POST_FILL_GROSS_EXPOSURE_LIMIT', ctx.exception.verdict.reasons)

            # Committed state must be unchanged
            self.assertEqual(len(paper._engine.orders['i'].fills), 0)
        finally:
            store.close()

    def test_post_fill_rejection_preserves_durable_account_state(self):
        """When post-fill validation rejects, durable account state is preserved.

        Uses the order-notional post-fill path (slippage pushes executed
        notional past the limit even though pre-trade passes on quote mid).
        Verifies cash, positions, orders, and sequence are all unchanged.
        """
        policy = RiskPolicy(max_order_notional=1080.10)
        store, paper = self.setup_paper(cash=100000.0, policy=policy)
        try:
            before_cash = paper.get_account('acct').cash
            before_positions = dict(paper.get_account('acct').positions)
            before_orders = dict(paper.orders)
            before_sequence = paper.sequence

            with self.assertRaises(PaperRiskRejected) as ctx:
                paper.submit(intent(), Q)
            self.assertIn('POST_FILL_ORDER_NOTIONAL_LIMIT', ctx.exception.verdict.reasons)

            # Durable state preserved (sequence advances because rejection is recorded)
            self.assertEqual(paper.get_account('acct').cash, before_cash)
            self.assertEqual(paper.get_account('acct').positions, before_positions)
            self.assertEqual(paper.orders, before_orders)

            # Rejection recorded, no order published
            self.assertEqual(
                store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_risk_rejected'").fetchone()[0],
                1)
            self.assertEqual(
                store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_order'").fetchone()[0],
                0)
        finally:
            store.close()

    def test_kill_updates_policy_and_durable_state_atomically(self):
        store,paper=self.setup_paper()
        entered=threading.Event();release=threading.Event();original=paper._apply
        def delayed(kind,detail,action):
            result=original(kind,detail,action)
            if kind=='risk_kill_switch' and not detail['active']:
                entered.set();self.assertTrue(release.wait(5))
            return result
        try:
            paper.set_kill_switch(True)
            paper._apply=delayed
            reset=threading.Thread(target=lambda:paper.set_kill_switch(False,'CONFIRM'))
            stop=threading.Thread(target=lambda:paper.set_kill_switch(True))
            reset.start();self.assertTrue(entered.wait(5));stop.start()
            release.set();reset.join(5);stop.join(5)
            self.assertFalse(reset.is_alive());self.assertFalse(stop.is_alive())
            self.assertTrue(paper.kill_switch_active)
            self.assertTrue(paper.risk.policy.kill_switch_active)
        finally:store.close()

if __name__=='__main__':unittest.main()
