"""Evidence export only reports unverified fixture data, never genuine acceptance."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import parse_qs,urlparse
from nexus_ai.backfill import BinanceBackfill, ENDPOINT
from nexus_ai.provider_http import ProviderResponse
from nexus_ai.history_store import HistoryStore
from scripts.archive_evidence import report

class EvidenceTests(unittest.TestCase):
    def test_empty_research_cycle_is_not_real_acceptance(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'archive.db'; h=HistoryStore(path); h.close(); path.chmod(0o600)
            env=dict(os.environ,NEXUS_ENV='staging')
            cmd=[sys.executable,'scripts/archive_research_evidence.py','--db',str(path),'--instrument','BTCUSDT.SPOT','--source','BINANCE_PUBLIC','--action','cycle']
            result=subprocess.run(cmd,env=env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            output=json.loads(result.stdout)
            self.assertEqual(output['result']['state'],'INSUFFICIENT_EVIDENCE')
            self.assertEqual(output['acceptance'],'NOT_ACCEPTED')
            self.assertFalse(output['verified_real_data_eligible'])
            self.assertIsNone(output['result']['paper_order'])

    def test_fixture_counts_do_not_claim_genuine_acceptance(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'history.db'; h=HistoryStore(path); now=datetime(2025,1,2,tzinfo=timezone.utc); start=now-timedelta(hours=2)
            def fetch(url):
                ms=int(parse_qs(urlparse(url).query)['startTime'][0])
                rows=[[ms+i*3600000,'100','102','99','101','10',ms+(i+1)*3600000-1] for i in range(2)]
                return ProviderResponse(json.dumps(rows).encode(),200,ENDPOINT,'application/json')
            try:
                worker=BinanceBackfill(h,fetcher=fetch,clock=lambda:now)
                self.assertEqual(worker.run_page(worker.create_job('BTCUSDT.SPOT',start,now))['status'],'COMPLETE')
            finally:h.close()
            data=report(path,'binance','BTCUSDT.SPOT')
            self.assertEqual(data['distinct_linked_observations_unverified'],2)
            self.assertEqual(data['raw_receipts_unverified'],1)
            self.assertEqual(data['acceptance'],'NOT_ACCEPTED')
            self.assertEqual(data['stages']['genuine_https_response'],'UNVERIFIED')
            self.assertEqual(data['stages']['independent_off_host_recovery'],'UNVERIFIED')
            proc=subprocess.run([sys.executable,'scripts/archive_evidence.py','--db',str(path),'--provider','binance','--instrument','BTCUSDT.SPOT'],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertEqual(json.loads(proc.stdout)['acceptance'],'NOT_ACCEPTED')
            proc=subprocess.run([sys.executable,'scripts/archive_evidence.py','--db',str(path),'--provider','kraken','--instrument','BTCUSDT.SPOT'],capture_output=True,text=True)
            self.assertEqual(proc.returncode,1)
            self.assertEqual(json.loads(proc.stdout)['distinct_linked_observations_unverified'],0)

if __name__=='__main__':unittest.main()
