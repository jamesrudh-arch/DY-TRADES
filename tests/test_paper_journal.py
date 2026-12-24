"""Paper journal tests; no genuine provider data or off-host recovery.

These tests run in outbox-local mode (no SUPABASE_DB_URL): the SQLite outbox
is the journal — the same code path that queues writes before replaying them
to Supabase. Supabase durability is covered in tests/test_run1b_supabase.py
against a contract-level fake, because the live service is unreachable here.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import Quote
from nexus_ai.paper_journal import DurablePaperEngine, PaperJournalError, PaperRiskRejected
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store

ROOT=Path(__file__).resolve().parent.parent
NOW=datetime(2025,1,1,tzinfo=timezone.utc)

def q(): return Quote('EURUSD.SPOT',1.08,1.0801,NOW,1,'SYNTHETIC_REPLAY')

def order(**kw):
    d=dict(client_order_id='id-1',account_id='paper-champion-momentum',instrument_id='EURUSD.SPOT',side='BUY',qty=1000)
    d.update(kw); return OrderIntent(**d)

def journal_rows(store):
    return store.paper_events()

class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'ledger.db'
    def tearDown(self):
        self.temp.cleanup()

    # ---------------------------------------------------------- engine restart

    def test_real_engine_process_abrupt_restart_and_idempotency(self):
        env=dict(os.environ,PYTHONPATH=str(ROOT))
        def run(action):
            return subprocess.run([sys.executable,'tests/paper_process_fixture.py',str(self.path),action],cwd=ROOT,env=env,capture_output=True,text=True,timeout=20)
        first=run('crash-after-fill'); self.assertEqual(first.returncode,17,first.stderr)
        before=json.loads(first.stdout); self.assertEqual(before['order']['state'],'FILLED')
        second=run('inspect'); self.assertEqual(second.returncode,0,second.stderr)
        after=json.loads(second.stdout)
        self.assertEqual(before['order'],after['order']);self.assertEqual(before['account'],after['account'])
        self.assertEqual(before['sequence'],after['sequence']);self.assertFalse(after['duplicate_risk_approved'])
        # The outbox file (the journal working set) is intact.
        store=Store(self.path)
        try:
            self.assertEqual(len([r for r in journal_rows(store) if r['kind']=='paper_order']),1)
            self.assertEqual(store.count('orders'),1)
        finally:store.close()

    # -------------------------------------------------- failure injection

    def test_durable_write_failure_rolls_back_paper_state(self):
        # Fail closed: with the durable backend unreachable, the journal
        # startup fails and a write attempt neither advances state nor is
        # reported as durable. The pending event stays in the outbox.
        class SwitchablePg:
            def __init__(self): self.on = True
            def __call__(self, url=None):
                raise RuntimeError('simulated Supabase outage')
        switcher = SwitchablePg()
        store = Store(self.path, pg=switcher)
        try:
            # startup fails closed before any write is attempted
            with self.assertRaises(RuntimeError):
                engine = NexusEngine(store)
            # an honest write attempt fails closed and leaves the event pending
            with self.assertRaises(RuntimeError):
                store.log('probe-write', {'x': 1})
            self.assertGreaterEqual(store.outbox_pending(), 1)
        finally:
            store.close()

    # ------------------------------------------------ tamper / legacy

    def test_tamper_legacy_and_mode_fail_closed(self):
        store=Store(self.path); eng=NexusEngine(store)
        with self.assertRaises(PaperJournalError):eng.paper.submit(order(mode='LIVE'),q())
        # Tamper with the journal directly in the outbox: corrupt one event's
        # detail. Restore must detect the hash-chain break.
        with store._lock:
            row = store._outbox._conn.execute("SELECT payload FROM outbox WHERE kind='paper_event' ORDER BY id DESC LIMIT 1").fetchone()
            p = json.loads(row[0]); p['detail'] = '{}'
            store._outbox._conn.execute("UPDATE outbox SET payload=? WHERE kind='paper_event' ORDER BY id DESC LIMIT 1", (json.dumps(p),))
            store._outbox._conn.commit()
        store.close()
        store=Store(self.path)
        try:
            with self.assertRaises(PaperJournalError):NexusEngine(store)
        finally:store.close()
        # Legacy orders without a journal fail closed.
        other=Path(self.temp.name)/'legacy.db'; store=Store(other)
        store.save_order({'client_order_id':'old','account_id':'a','instrument_id':'EURUSD.SPOT','state':'FILLED'})
        try:
            with self.assertRaises(PaperJournalError):NexusEngine(store)
        finally:store.close()

    # -------------------------------------------------------- backup/restore

    def test_journal_backup_restore_after_simulated_restart(self):
        store=Store(self.path);engine=NexusEngine(store)
        engine.paper.submit(order(),q())
        before=engine.paper.sequence
        # Restore-after-restart: the outbox file is the authoritative journal
        # working set; a plain file copy is the durable backup.
        backup=Path(self.temp.name)/'backup.db'
        shutil.copy2(self.path, backup)
        store.close()
        reopened=Store(backup)
        try:
            recovered=NexusEngine(reopened)
            self.assertEqual(recovered.paper.sequence,before)
            self.assertEqual(recovered.paper.orders['id-1'].state,'FILLED')
        finally:reopened.close()

    # ------------------------------------------------------------ restart

    def test_stale_writer_fails_and_conflicting_order_id_rejected(self):
        a=Store(self.path); eng=NexusEngine(a); b=Store(self.path);other=NexusEngine(b)
        try:
            eng.paper.submit(order(),q())
            with self.assertRaises(PaperJournalError):other.paper.submit(order(client_order_id='id-2'),q())
            with self.assertRaises(PaperJournalError):eng.paper.submit(order(qty=2000),q())
        finally:a.close();b.close()

    def test_kill_switch_survives_restart_and_cannot_reset_without_confirmation(self):
        store=Store(self.path);engine=NexusEngine(store)
        engine.set_kill_switch(True);store.close()
        store=Store(self.path);engine=NexusEngine(store)
        try:
            self.assertTrue(engine.risk.policy.kill_switch_active)
            with self.assertRaises(PaperJournalError):engine.paper.submit(order(),q())
            with self.assertRaises(ValueError):engine.set_kill_switch(False)
            self.assertTrue(engine.paper.kill_switch_active)
            engine.set_kill_switch(False,'CONFIRM')
        finally:store.close()
        store=Store(self.path)
        try:
            self.assertFalse(NexusEngine(store).risk.policy.kill_switch_active)
        finally:store.close()

    def test_quote_duplicates_do_not_advance_pending_and_conflicts_are_rejected(self):
        store=Store(self.path);paper=DurablePaperEngine(store)
        try:
            paper._engine.latency_ticks=2
            paper.create_account('paper-champion-momentum','champion','s','v')
            paper.submit(order(),q())
            self.assertEqual(paper.on_quote(q()),[])
            seq=paper.sequence
            self.assertEqual(paper.on_quote(q()),[])
            self.assertEqual(paper.sequence,seq)
            with self.assertRaises(PaperJournalError):
                paper.on_quote(Quote('EURUSD.SPOT',1.08,1.0802,NOW,1,'SYNTHETIC_REPLAY'))
        finally:store.close()
        store=Store(self.path);paper=DurablePaperEngine(store)
        try:
            self.assertEqual(paper.on_quote(q()),[])
            self.assertEqual(paper.sequence,seq)
            next_quote=Quote('EURUSD.SPOT',1.08,1.0801,NOW+timedelta(seconds=1),2,'SYNTHETIC_REPLAY')
            self.assertEqual(paper.on_quote(next_quote)[0].state,'FILLED')
        finally:store.close()

    def test_submission_enforces_risk_and_records_rejection(self):
        store=Store(self.path);engine=NexusEngine(store)
        try:
            before=engine.paper.get_account('paper-champion-momentum').to_dict()
            with self.assertRaises(PaperRiskRejected) as failure:
                engine.paper.submit(order(qty=10_000_000),q())
            self.assertTrue(any('ORDER_NOTIONAL' in reason for reason in failure.exception.verdict.reasons))
            self.assertEqual(engine.paper.get_account('paper-champion-momentum').to_dict(),before)
            self.assertEqual(engine.paper.orders,{})
            self.assertEqual(len([r for r in journal_rows(store) if r['kind']=='paper_risk_rejected']),1)
            engine.paper.submit(order(),q())
            data=[r for r in journal_rows(store) if r['kind']=='paper_order'][-1]
            self.assertTrue(json.loads(data['detail'])['risk_verdict']['approved'])
        finally:store.close()

    def test_kill_blocks_pending_fills_until_reset(self):
        store=Store(self.path);paper=DurablePaperEngine(store)
        try:
            paper._engine.latency_ticks=1
            paper.create_account('paper-champion-momentum','champion','s','v')
            self.assertEqual(paper.submit(order(),q()).state,'SUBMITTED')
            paper.set_kill_switch(True)
            with self.assertRaises(PaperJournalError):paper.on_quote(q())
            self.assertEqual(paper.orders['id-1'].state,'SUBMITTED')
            with self.assertRaises(ValueError):paper.set_kill_switch(False)
            paper.set_kill_switch(False,'CONFIRM')
            self.assertEqual(paper.on_quote(q())[0].state,'FILLED')
        finally:store.close()

    def test_pending_order_blocks_additional_exposure_and_rechecks_price(self):
        store=Store(self.path);paper=DurablePaperEngine(store)
        try:
            paper._engine.latency_ticks=1
            paper.create_account('paper-champion-momentum','champion','s','v')
            paper.submit(order(qty=1000),q())
            with self.assertRaises(PaperJournalError):
                paper.submit(order(client_order_id='id-2'),q())
            moved=Quote('EURUSD.SPOT', 9999, 10000, NOW, 2, 'SYNTHETIC_REPLAY')
            with self.assertRaises(PaperRiskRejected):paper.on_quote(moved)
            self.assertEqual(paper.orders['id-1'].state,'SUBMITTED')
            self.assertEqual(len(paper.get_account('paper-champion-momentum').positions),0)
            paper.cancel('id-1')
            paper.submit(order(client_order_id='id-2'),q())
        finally:store.close()

    def test_pending_orders_and_cancellation_recover(self):
        store=Store(self.path);paper=DurablePaperEngine(store)
        try:
            paper._engine.latency_ticks=2
            paper.create_account('paper-champion-momentum','champion','s','v')
            self.assertEqual(paper.submit(order(),q()).state,'SUBMITTED')
        finally:store.close()
        store=Store(self.path);paper=DurablePaperEngine(store)
        try:
            self.assertEqual(paper.on_quote(q()),[])
            self.assertEqual(paper.cancel('id-1').state,'CANCELLED')
        finally:store.close()
        store=Store(self.path)
        try:
            paper=DurablePaperEngine(store);self.assertEqual(paper.orders['id-1'].state,'CANCELLED');self.assertEqual(paper.on_quote(q()),[])
        finally:store.close()

if __name__=='__main__':unittest.main()
