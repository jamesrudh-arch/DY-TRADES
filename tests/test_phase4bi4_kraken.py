"""Injected Kraken fixtures: never external provider evidence."""
import json
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from nexus_ai.kraken_capture import capture, ENDPOINT
from nexus_ai.provider_http import ProviderResponse
from nexus_ai.history_store import HistoryStore
from scripts.verify_archive import verify

T=datetime(2025,1,1,tzinfo=timezone.utc); NOW=T+timedelta(hours=3,minutes=30)
IID='BTCUSDT.SPOT'

def mock(pair='XBTUSDT',missing=False):
    rows=[[int((T+timedelta(hours=i)).timestamp()),'100','102','99',str(100+i/10),'100','10',5] for i in range(4) if not (missing and i==1)]
    body=json.dumps({'error':[],'result':{pair:rows,'last':str(int(T.timestamp()))}}).encode()
    return lambda url:ProviderResponse(body,200,ENDPOINT,'application/json')

class KrakenTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.path=Path(self.temp.name)/'h.db'; self.h=HistoryStore(self.path)
    def tearDown(self):self.h.close(); self.temp.cleanup()
    def run_capture(self,fetcher): return capture(self.h,IID,count=2,fetcher=fetcher,clock=lambda:NOW)
    def test_raw_receipt_normalisation_restart_and_duplicate(self):
        self.assertEqual(self.run_capture(mock())['status'],'ACCEPTED_UNVERIFIED')
        self.assertEqual(self.run_capture(mock())['duplicates'],2)
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM kraken_capture_receipts').fetchone()[0],2)
        self.h.close(); self.h=HistoryStore(self.path)
        result=verify(self.path)
        self.assertEqual(result['errors'],[])
        self.assertEqual(result['kraken_receipts_checked'],2)
        self.assertEqual(result['kraken_observation_links_checked'],4)
        snapshot=Path(self.temp.name)/'backup.db'; self.h.backup(snapshot)
        self.assertEqual(verify(snapshot)['errors'],[])
    def test_wrong_pair_and_gap_are_rejected(self):
        self.assertEqual(self.run_capture(mock('ETHUSDT'))['status'],'FAILED')
        self.assertEqual(self.run_capture(mock(missing=True))['status'],'FAILED')
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
        self.assertEqual(self.h._conn.execute("SELECT COUNT(*) FROM kraken_capture_receipts WHERE outcome='REJECTED'").fetchone()[0],2)
    def test_interrupted_receipt_rolls_back_observations(self):
        from nexus_ai.kraken_capture import SCHEMA
        self.h._conn.executescript(SCHEMA)
        self.h._conn.execute("CREATE TRIGGER fake_crash BEFORE INSERT ON kraken_capture_receipts WHEN NEW.outcome='ACCEPTED' BEGIN SELECT RAISE(ABORT,'fail'); END")
        self.h._conn.commit()
        self.assertEqual(self.run_capture(mock())['status'],'FAILED')
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
        self.h._conn.execute('DROP TRIGGER fake_crash'); self.h._conn.commit()
        self.assertEqual(self.run_capture(mock())['status'],'ACCEPTED_UNVERIFIED')

if __name__=='__main__': unittest.main()
