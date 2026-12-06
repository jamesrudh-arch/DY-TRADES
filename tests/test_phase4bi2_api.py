"""HTTP and performance integration on synthetic fixtures only."""
import json
import os
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime,timedelta,timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from nexus_ai.accountability import PredictionLedger
from nexus_ai.archive_reporting import prediction_report
from nexus_ai.history_store import HistoryStore
from nexus_ai.market_data import Bar

IID='BTCUSDT.SPOT'; SRC='SYNTHETIC_REPLAY'
def mkbar(ts,i):
    c=100+i*.3
    return Bar(IID,ts,c,c+1,c-1,c,100,i,SRC)

class ArchiveApiTests(unittest.TestCase):
    def test_archive_http_cycle_and_safe_resolver(self):
        from nexus_ai.server import Handler
        from security_fixture import install
        reader, operator = install(self)
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'history.db'); h=HistoryStore(path)
            now=datetime.now(timezone.utc); end=now.replace(minute=0,second=0,microsecond=0)
            bars=[mkbar(end-timedelta(hours=120-i),i) for i in range(120)]
            h.append_bars(IID,SRC,3600,bars,classification=SRC,received_at=now)
            old=os.environ.get('NEXUS_HISTORY_DB'); os.environ['NEXUS_HISTORY_DB']=path
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            root='http://127.0.0.1:%d'%server.server_port
            def post(path,body):
                req=urllib.request.Request(root+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-Api-Token':operator},method='POST')
                with urllib.request.urlopen(req) as r:return json.load(r)
            try:
                os.environ['NEXUS_HISTORY_DB']=str(Path(d)/'missing.db')
                legacy=post('/api/predictions/resolve',{})
                self.assertIn('resolution',legacy)
                self.assertEqual(legacy['archive_resolution']['status'],'ARCHIVE_UNAVAILABLE')
                os.environ['NEXUS_HISTORY_DB']=path
                with self.assertRaises(urllib.error.HTTPError) as error:
                    post('/api/predictions/archive/cycle',{'instrument_id':IID,'source':SRC,'now':'2100-01-01T00:00:00Z'})
                self.assertEqual(error.exception.code,400)
                r=post('/api/predictions/archive/cycle',{'instrument_id':IID,'source':SRC})
                self.assertEqual(r['result']['prediction_status'],'CREATED')
                self.assertLess(datetime.fromisoformat(r['result']['prediction']['prediction_ts']).year,2100)
                r2=post('/api/predictions/archive/cycle',{'instrument_id':IID,'source':SRC})
                self.assertEqual(r2['result']['prediction_status'],'ALREADY_EXISTS')
                resolve=post('/api/predictions/archive/resolve',{})['resolution']
                self.assertEqual(resolve['results'][0]['status'],'UNRESOLVED')
                with urllib.request.urlopen(urllib.request.Request(root+'/api/predictions/archive',headers={'X-Api-Token':reader})) as response: rows=json.load(response)['predictions']
                self.assertEqual(len(rows),1); self.assertEqual(rows[0]['status'],'OPEN')
                with urllib.request.urlopen(urllib.request.Request(root+'/api/predictions/archive/performance',headers={'X-Api-Token':reader})) as response: report=json.load(response)
                self.assertEqual(report['counts']['unresolved'],1)
                self.assertEqual(report['counts']['synthetic_test_predictions'],1)
                self.assertEqual(report['counts']['verified_real_data_predictions'],0)
                self.assertEqual(report['cohorts'],[])
            finally:
                server.shutdown(); server.server_close(); thread.join(); h.close()
                if old is None: os.environ.pop('NEXUS_HISTORY_DB',None)
                else: os.environ['NEXUS_HISTORY_DB']=old

class ReportTests(unittest.TestCase):
    def test_metrics_minimum_sample_and_cohort_identity(self):
        with tempfile.TemporaryDirectory() as d:
            h=HistoryStore(Path(d)/'x.db'); ledger=PredictionLedger(h)
            try:
                t=datetime(2025,1,1,tzinfo=timezone.utc)
                bar=mkbar(t,0); entry=h.append_bars(IID,SRC,3600,[bar],classification=SRC,received_at=t+timedelta(hours=1))['observation_ids'][0]
                for i in range(30):
                    ledger.create(prediction_id='p'+str(i),prediction_ts=t+timedelta(hours=1),instrument_id=IID,
                        entry_observation_id=entry,observation_ids=[entry],horizon_bars=1,direction='BUY',probability=.6,
                        expected_movement_bps=10,model_version='m',strategy_id='s',evidence=[],contradictory_evidence=[],regime='RANGING')
                h.append_bars(IID,SRC,3600,[mkbar(t+timedelta(hours=1),1)],classification=SRC,received_at=t+timedelta(hours=2))
                r=ledger.resolve_pending(now=t+timedelta(hours=2)); self.assertEqual(r['scanned'],30)
                report=prediction_report(ledger)
                self.assertEqual(report['counts']['resolved'],30)
                c=report['cohorts'][0]; self.assertEqual(c['evidence_category'],'SYNTHETIC_TEST_ONLY')
                self.assertEqual(c['overall']['status'],'DESCRIPTIVE_ONLY_NOT_VALIDATED')
                self.assertEqual(c['overall']['directional_accuracy']['successes'],30)
                self.assertAlmostEqual(c['overall']['brier']['brier'],.16)
                self.assertEqual(c['breakdowns']['strategy']['s']['n'],30)
                self.assertEqual(report['counts']['verified_real_data_predictions'],0)
                truncated=prediction_report(ledger,max_records=10)
                self.assertTrue(truncated['truncated']); self.assertEqual(truncated['cohorts'],[])
            finally:h.close()
    def test_fewer_than_30_withholds_all_metrics(self):
        from nexus_ai.archive_reporting import _metrics
        result=_metrics([{'prediction':{},'resolution':{}}])
        self.assertEqual(result['status'],'INSUFFICIENT_SAMPLE')
        self.assertIsNone(result['directional_accuracy']); self.assertIsNone(result['brier'])

if __name__=='__main__': unittest.main()
