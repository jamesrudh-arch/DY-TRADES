"""Mock-data local transfer/restore tests, not off-host recovery evidence."""
import json
import os
import tempfile
import subprocess
import sys
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,urlparse
from nexus_ai.backfill import BinanceBackfill, ENDPOINT
from nexus_ai.provider_http import ProviderResponse
from nexus_ai.history_store import HistoryStore
from scripts.staging_backup import backup
from scripts.staging_recovery import transfer
from scripts.verify_archive import verify

T=datetime(2025,1,1,tzinfo=timezone.utc)
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name); root.chmod(0o700)
        self.live=root/'live'; self.remote=root/'separate'; self.restore=root/'isolated'
        for p in (self.live,self.remote,self.restore): p.mkdir(mode=0o700)
        self.src=self.live/'archive.db'; self.h=HistoryStore(self.src); self.src.chmod(0o600)
        def fetch(url):
            start=int(parse_qs(urlparse(url).query)['startTime'][0]); rows=[]
            for i in range(2):
                ms=start+i*3600000; rows.append([ms,'100','102','99',str(100+i),'10',ms+3599999])
            return ProviderResponse(json.dumps(rows).encode(),200,ENDPOINT,'application/json')
        worker=BinanceBackfill(self.h,fetcher=fetch,clock=lambda:T+timedelta(days=1))
        job=worker.create_job('BTCUSDT.SPOT',T,T+timedelta(hours=2))
        self.assertEqual(worker.run_page(job)['status'],'COMPLETE')
        self.env=patch.dict(os.environ,{'NEXUS_ENV':'staging'}); self.env.start()
    def tearDown(self):self.env.stop();self.h.close();self.tmp.cleanup()
    def test_snapshot_transfer_restore_and_links(self):
        snap=self.live/'snapshot.db'; transferred=self.remote/'snapshot.db'; restored=self.restore/'archive.db'
        backup(self.src,snap); a=transfer(snap,transferred); b=transfer(transferred,restored)
        self.assertEqual(a['sha256'],b['sha256']); report=verify(restored)
        self.assertEqual(report['errors'],[]); self.assertEqual(report['receipts_checked'],1)
        self.assertEqual(report['observation_links_checked'],2)
        with self.assertRaises(FileExistsError):transfer(transferred,restored)
        self.assertEqual(verify(restored)['integrity_check'],['ok'])
    def test_killed_backup_and_restore_do_not_publish_partial_files(self):
        snap=self.live/'crash-snapshot.db'; env=os.environ.copy()
        cmd = "from scripts import staging_backup as b; import os,signal,sys; b.verify=lambda p: os.kill(os.getpid(),signal.SIGKILL); b.backup(sys.argv[1],sys.argv[2])"
        killed=subprocess.run([sys.executable,'-c',cmd,str(self.src),str(snap)],env=env,capture_output=True)
        self.assertEqual(killed.returncode,-9); self.assertFalse(snap.exists())
        # An uncatchable kill can leave a private temporary file; operator cleanup is needed.
        stale=list(self.live.glob('.nexus-snapshot-*')); self.assertTrue(stale)
        for f in stale:f.unlink()
        backup(self.src,snap)
        dst=self.restore/'crash-restore.db'
        cmd = "from scripts import staging_recovery as r; import os,signal,sys; r._publish=lambda *a: os.kill(os.getpid(),signal.SIGKILL); r.transfer(sys.argv[1],sys.argv[2])"
        killed=subprocess.run([sys.executable,'-c',cmd,str(snap),str(dst)],env=env,capture_output=True)
        self.assertEqual(killed.returncode,-9); self.assertFalse(dst.exists())
        stale=list(self.restore.glob('.nexus-recovery-*')); self.assertTrue(stale)
        for f in stale:f.unlink()
        self.assertEqual(transfer(snap,dst)['status'],'LOCAL_TRANSFER_VERIFIED')
        self.assertEqual(verify(dst)['observation_links_checked'],2)

    def test_interruption_does_not_publish_partial_backup_or_restore(self):
        snap=self.live/'snapshot.db'
        with patch('scripts.staging_backup.verify',side_effect=RuntimeError('interrupt')):
            with self.assertRaises(RuntimeError):backup(self.src,snap)
        self.assertFalse(snap.exists()); self.assertFalse(list(self.live.glob('.nexus-snapshot-*')))
        backup(self.src,snap); dst=self.restore/'archive.db'
        with patch('scripts.staging_recovery._publish',side_effect=RuntimeError('interrupt')):
            with self.assertRaises(RuntimeError):transfer(snap,dst)
        self.assertFalse(dst.exists()); self.assertFalse(list(self.restore.glob('.nexus-recovery-*')))
        self.assertEqual(transfer(snap,dst)['status'],'LOCAL_TRANSFER_VERIFIED')

if __name__=='__main__':unittest.main()
