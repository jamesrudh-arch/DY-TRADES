"""Local paper journal regressions; no genuine provider data or off-host recovery."""
import json
import os
import sqlite3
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

def q():return Quote('EURUSD.SPOT',1.08,1.0801,NOW,1,'SYNTHETIC_REPLAY')
def order(**kw):
    d=dict(client_order_id='id-1',account_id='paper-champion-momentum',instrument_id='EURUSD.SPOT',side='BUY',qty=1000)
    d.update(kw);return OrderIntent(**d)

class JournalTests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'ledger.db'
    def tearDown(self):self.temp.cleanup()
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
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM orders').fetchone()[0],1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_order'").fetchone()[0],1)

    def test_transaction_failure_leaves_no_account_or_order_change(self):
        store=Store(self.path);engine=NexusEngine(store);before=engine.paper.get_account('paper-champion-momentum').to_dict();seq=engine.paper.sequence
        try:
            store._conn.execute("CREATE TRIGGER fail_order BEFORE INSERT ON orders BEGIN SELECT RAISE(ABORT,'fixture interruption'); END")
            store._conn.commit()
            with self.assertRaises(sqlite3.IntegrityError):engine.paper.submit(order(),q())
            self.assertEqual(engine.paper.sequence,seq);self.assertEqual(engine.paper.get_account('paper-champion-momentum').to_dict(),before)
            self.assertEqual(store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_order'").fetchone()[0],0)
            store._conn.execute('DROP TRIGGER fail_order');store._conn.commit()
            # The uncertain client ID is not reused until journal state is reopened.
            engine=NexusEngine(store)
            engine.paper.submit(order(),q())
        finally:store.close()
        store=Store(self.path)
        try:self.assertEqual(NexusEngine(store).paper.orders['id-1'].state,'FILLED')
        finally:store.close()

    def test_crash_during_uncommitted_event_and_online_backup_restore(self):
        store=Store(self.path);engine=NexusEngine(store);engine.paper.submit(order(),q());before=engine.paper.sequence
        snapshot=Path(self.temp.name)/'snapshot.db'
        with sqlite3.connect(snapshot) as target:
            with store._lock: store._conn.backup(target)
        store.close()
        script="import sqlite3,os,sys;c=sqlite3.connect(sys.argv[1]);c.execute('BEGIN IMMEDIATE');c.execute(\"INSERT INTO paper_events VALUES(?,?,?,?,?,?,?)\",(999,'t','uncommitted','{}','{}','','bad'));os._exit(23)"
        crash=subprocess.run([sys.executable,'-c',script,str(self.path)],timeout=10)
        self.assertEqual(crash.returncode,23)
        for path in (self.path,snapshot):
            reopened=Store(path)
            try:
                recovered=NexusEngine(reopened)
                self.assertEqual(recovered.paper.sequence,before)
                self.assertEqual(recovered.paper.orders['id-1'].state,'FILLED')
                self.assertEqual(reopened._conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            finally:reopened.close()

    def test_stale_writer_fails_and_conflicting_order_id_rejected(self):
        a=Store(self.path); eng=NexusEngine(a); b=Store(self.path);other=NexusEngine(b)
        try:
            eng.paper.submit(order(),q())
            with self.assertRaises(PaperJournalError):other.paper.submit(order(client_order_id='id-2'),q())
            with self.assertRaises(PaperJournalError):eng.paper.submit(order(qty=2000),q())
        finally:a.close();b.close()

    def test_tamper_legacy_and_mode_fail_closed(self):
        store=Store(self.path); eng=NexusEngine(store)
        with self.assertRaises(PaperJournalError):eng.paper.submit(order(mode='LIVE'),q())
        with self.assertRaises(sqlite3.IntegrityError):store._conn.execute("UPDATE paper_events SET kind='other'")
        store._conn.rollback();store._conn.execute('DROP TRIGGER paper_events_no_update')
        store._conn.execute("UPDATE paper_events SET detail='{}' WHERE seq=1");store._conn.commit();store.close()
        store=Store(self.path)
        try:
            with self.assertRaises(PaperJournalError):NexusEngine(store)
        finally:store.close()
        other=Path(self.temp.name)/'legacy.db'; store=Store(other)
        store.save_order({'client_order_id':'old','account_id':'a','instrument_id':'EURUSD.SPOT','state':'FILLED'})
        try:
            with self.assertRaises(PaperJournalError):NexusEngine(store)
        finally:store.close()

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
        try:self.assertFalse(NexusEngine(store).risk.policy.kill_switch_active)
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
            self.assertEqual(store._conn.execute("SELECT COUNT(*) FROM paper_events WHERE kind='paper_risk_rejected'").fetchone()[0],1)
            engine.paper.submit(order(),q())
            data=store._conn.execute("SELECT detail FROM paper_events WHERE kind='paper_order'").fetchone()[0]
            self.assertTrue(json.loads(data)['risk_verdict']['approved'])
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
