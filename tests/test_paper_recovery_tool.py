"""Paper snapshot/recovery tests use private local files; not off-host evidence."""
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import Quote
from nexus_ai.paper_journal import PaperJournalError
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store
from scripts.paper_recovery import snapshot, restore

class PaperRecoveryToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.root.chmod(0o700)
        self.db=self.root/'live.db';self.store=Store(self.db);self.db.chmod(0o600)
        self.engine=NexusEngine(self.store)
        self.quote=Quote('EURUSD.SPOT',1.08,1.0801,datetime(2025,1,1,tzinfo=timezone.utc),1,'SYNTHETIC_REPLAY')
        self.intent=OrderIntent('recovery-id','paper-champion-momentum','EURUSD.SPOT','BUY',1000)
        self.engine.paper.submit(self.intent,self.quote)
        self.engine.set_kill_switch(True)
        self.env=patch.dict(os.environ,{'NEXUS_ENV':'staging'});self.env.start()
    def tearDown(self):self.env.stop();self.store.close();self.tmp.cleanup()

    def test_snapshot_restore_reopen_stop_and_duplicate(self):
        snap=self.root/'snap.db';restored=self.root/'restore.db'
        info=snapshot(self.db,snap);self.assertTrue(info['kill_switch_active']);self.assertEqual(info['orders'],1)
        result=restore(snap,restored,info['sha256']);self.assertEqual(info['last_event_hash'],result['last_event_hash'])
        store=Store(restored)
        try:
            engine=NexusEngine(store)
            self.assertTrue(engine.paper.kill_switch_active)
            self.assertEqual(engine.paper.get_account(self.intent.account_id).to_dict(),self.engine.paper.get_account(self.intent.account_id).to_dict())
            engine.set_kill_switch(False,'CONFIRM')
            duplicate=engine.paper.submit(self.intent,self.quote)
            self.assertEqual(duplicate.client_order_id,'recovery-id')
            self.assertEqual(len(engine.paper.orders),1)
        finally:store.close()
        with self.assertRaises(FileExistsError):restore(snap,restored,info['sha256'])

    def test_wrong_digest_corruption_and_interrupted_restore(self):
        snap=self.root/'snap.db';target=self.root/'restore.db';info=snapshot(self.db,snap)
        with self.assertRaises(ValueError):restore(snap,target,'0'*64)
        self.assertFalse(target.exists())
        with patch('scripts.paper_recovery.verify',side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError):restore(snap,target,info['sha256'])
        self.assertFalse(target.exists());self.assertEqual(list(self.root.glob('.paper-restore-*')),[])
        import json
        with sqlite3.connect(snap) as conn:
            row = conn.execute("SELECT payload FROM outbox WHERE kind='paper_event' ORDER BY id DESC LIMIT 1").fetchone()
            p = json.loads(row[0])
            p['detail'] = 'tampered'
            conn.execute("UPDATE outbox SET payload=? WHERE kind='paper_event' ORDER BY id DESC LIMIT 1",
                         (json.dumps(p),))
            conn.commit()
        from scripts.paper_recovery import _digest
        with self.assertRaises((ValueError, PaperJournalError)):restore(snap,target,_digest(snap))
        self.assertFalse(target.exists())

    def test_sigkill_before_publication_never_publishes(self):
        snap=self.root/'snap.db';target=self.root/'restore.db';info=snapshot(self.db,snap)
        cmd="from scripts import paper_recovery as r; import os,signal,sys; r._publish=lambda *a: os.kill(os.getpid(),signal.SIGKILL); r.restore(sys.argv[1],sys.argv[2],sys.argv[3])"
        proc=subprocess.run([sys.executable,'-c',cmd,str(snap),str(target),info['sha256']],capture_output=True)
        self.assertEqual(proc.returncode,-9);self.assertFalse(target.exists())
        # Uncatchable termination may leave a private temporary file.
        stale=list(self.root.glob('.paper-restore-*'));self.assertEqual(len(stale),1)
        self.assertEqual(stale[0].stat().st_mode & 0o077,0)
        stale[0].unlink()
        self.assertEqual(restore(snap,target,info['sha256'])['status'],'LOCAL_RESTORE_VERIFIED')

    def test_synthetic_cross_runner_fixture_and_tamper(self):
        from cross_runner_fixture import create, recover
        bundle=create();self.assertLess(len(bundle['archive']),100000)
        result=recover(bundle)
        self.assertEqual(result['status'],'SYNTHETIC_RECOVERY_VERIFIED')
        for update in ({'sha256':'0'*64},{'account_sha256':'0'*64},{'fixture':'REAL'}, {'sequence':0}, {'archive':'bad!'}):
            with self.subTest(update=update), self.assertRaises((ValueError, KeyError)):
                recover({**bundle,**update})

    def test_missing_journal_and_non_staging_fail(self):
        with patch.dict(os.environ,{'NEXUS_ENV':'development'}):
            with self.assertRaises(ValueError):snapshot(self.db,self.root/'s.db')
        empty=self.root/'empty.db'
        with sqlite3.connect(empty):pass
        empty.chmod(0o600)
        with self.assertRaises(ValueError):snapshot(empty,self.root/'invalid.db')
        self.assertFalse((self.root/'invalid.db').exists())

if __name__=='__main__':unittest.main()
