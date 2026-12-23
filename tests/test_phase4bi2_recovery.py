"""Interrupted resolution and worker integration using mock transport only."""
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from nexus_ai.acquisition import AcquisitionWorker
from nexus_ai.accountability import PredictionLedger
from nexus_ai.archive_workflow import archive_cycle
from nexus_ai.archive_reporting import prediction_report
from nexus_ai.history_store import HistoryStore
from nexus_ai.market_data import Bar

T=datetime(2025,1,1,tzinfo=timezone.utc); IID='BTCUSDT.SPOT'; SRC='MOCK_PUBLIC'
def mk(i):
    c=100+i*.3
    return Bar(IID,T+timedelta(hours=i),c,c+1,c-1,c,10,i,SRC)
class MockProvider:
    source=SRC
    def __init__(self): self.data=[mk(i) for i in range(120)]
    def bars(self, instrument_id, n): return self.data

class LifecycleRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Path(self.tmp.name)/'archive.db'
        self.h=HistoryStore(self.db); self.clock=T+timedelta(hours=120); self.provider=MockProvider()
        self.worker=AcquisitionWorker(self.h,[self.provider],[IID],clock=lambda:self.clock,
                                      monotonic=lambda:(self.clock-T).total_seconds(),resolve_after_acquisition=True)
        self.worker.run_once()
        self.pred=archive_cycle(self.h,IID,SRC,now=self.clock)['prediction']
    def tearDown(self): self.h.close(); self.tmp.cleanup()
    def advance(self):
        self.clock=T+timedelta(hours=140); self.provider.data=[mk(i) for i in range(120,140)]
    def test_worker_acquisition_resolves_persisted_forecast(self):
        self.advance(); self.worker.run_once()
        self.assertEqual(self.worker.last_resolution['results'][0]['status'],'RESOLVED')
        self.assertEqual(PredictionLedger(self.h).get(self.pred['prediction_id'])['status'],'RESOLVED')
        report=prediction_report(PredictionLedger(self.h))
        self.assertEqual(report['counts']['unverified_historical_predictions'],1)
        self.assertEqual(report['counts']['verified_real_data_predictions'],0)
        self.assertEqual(report['cohorts'][0]['evidence_category'],'UNVERIFIED_HISTORICAL')
        self.assertIsNone(report['cohorts'][0]['overall']['brier'])
    def test_interrupted_resolution_retries_and_backup_restores(self):
        self.advance(); self.worker.resolve_after_acquisition=False; self.worker.run_once()
        self.h._conn.execute("CREATE TRIGGER simulate_crash BEFORE INSERT ON archived_prediction_resolutions BEGIN SELECT RAISE(ABORT,'simulated interruption'); END")
        self.h._conn.commit(); ledger=PredictionLedger(self.h)
        first=ledger.resolve_pending(now=self.clock)
        self.assertEqual(first['results'][0]['status'],'ERROR')
        self.assertIsNone(ledger.get(self.pred['prediction_id'])['resolution'])
        self.h._conn.execute('DROP TRIGGER simulate_crash'); self.h._conn.commit()
        second=ledger.resolve_pending(now=self.clock)
        self.assertEqual(second['results'][0]['status'],'RESOLVED')
        self.assertEqual(ledger.resolve_pending(now=self.clock)['scanned'],0)
        snapshot=Path(self.tmp.name)/'backup.db'; self.h.backup(snapshot)
        restored=HistoryStore(snapshot)
        try:
            r=PredictionLedger(restored).get(self.pred['prediction_id'])
            self.assertEqual(r['status'],'RESOLVED')
            self.assertEqual(len(r['resolution']['outcome_observation_ids']),20)
            self.assertEqual(prediction_report(PredictionLedger(restored))['counts']['failed_resolution_attempts'],1)
        finally: restored.close()
    def test_zero_volume_outcome_stays_open(self):
        self.advance(); self.provider.data[0].volume=0
        self.worker.run_once()
        self.assertEqual(self.worker.last_resolution['results'][0]['reason'],'ZERO_VOLUME_OR_UNVERIFIED_HALT')
        self.assertIsNone(PredictionLedger(self.h).get(self.pred['prediction_id'])['resolution'])

if __name__=='__main__': unittest.main()
