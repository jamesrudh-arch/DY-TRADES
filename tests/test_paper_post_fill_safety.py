"""Post-fill safety tests use synthetic quotes, never external observations."""
import threading
import unittest
from datetime import datetime, timezone
from nexus_ai.market_data import Quote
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
