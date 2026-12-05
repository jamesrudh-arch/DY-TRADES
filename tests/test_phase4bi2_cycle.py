"""Archive-first lifecycle; fixtures are synthetic and never market evidence."""
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from nexus_ai.archive_workflow import archive_cycle
from nexus_ai.archive_reporting import prediction_report
from nexus_ai.accountability import PredictionLedger
from nexus_ai.history_store import HistoryStore, HistoryError
from nexus_ai.market_data import Bar

T0=datetime(2025,1,1,tzinfo=timezone.utc)
IID='BTCUSDT.SPOT'; SRC='SYNTHETIC_REPLAY'

def bar(i):
    c=100+i*.3
    return Bar(IID,T0+timedelta(hours=i),c,c+1,c-1,c,100,i,SRC)

class ArchiveCycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Path(self.tmp.name)/'history.db'
        self.h=HistoryStore(self.db); self.now=T0+timedelta(hours=120)
        self.h.append_bars(IID,SRC,3600,[bar(i) for i in range(120)],classification=SRC,received_at=self.now)
    def tearDown(self): self.h.close(); self.tmp.cleanup()
    def test_create_resolve_idempotence_and_restart(self):
        result=archive_cycle(self.h,IID,SRC,now=self.now)
        self.assertEqual(result['prediction_status'],'CREATED')
        self.assertTrue(result['is_no_trade']); self.assertIsNone(result['paper_order'])
        self.assertFalse(result['verified_real_data_eligible'])
        p=result['prediction']; self.assertEqual(p['classification'],SRC)
        self.assertEqual(len(p['observation_ids']),120)
        self.assertEqual(p['observation_cutoff'],p['prediction_ts'])
        self.assertEqual(archive_cycle(self.h,IID,SRC,now=self.now)['prediction_status'],'ALREADY_EXISTS')
        ledger=PredictionLedger(self.h)
        self.assertEqual(ledger.resolve(p['prediction_id'],now=self.now)['status'],'UNRESOLVED')
        self.h.append_bars(IID,SRC,3600,[bar(i) for i in range(120,140)],classification=SRC,
                           received_at=T0+timedelta(hours=140))
        r=ledger.resolve(p['prediction_id'],now=T0+timedelta(hours=140))
        self.assertEqual(r['status'],'RESOLVED')
        self.assertEqual(len(r['resolution']['outcome_observation_ids']),20)
        self.assertEqual(r['resolution']['classification'],'SYNTHETIC_REPLAY')
        self.h.close(); self.h=HistoryStore(self.db); ledger=PredictionLedger(self.h)
        self.assertEqual(ledger.resolve(p['prediction_id'],now=T0+timedelta(hours=141))['status'],'ALREADY_RESOLVED')
        self.assertEqual(len(ledger.list()),1)
    def test_conflict_blocks_resolution_and_preserves_observations(self):
        p=archive_cycle(self.h,IID,SRC,now=self.now)['prediction']
        later=T0+timedelta(hours=140)
        self.h.append_bars(IID,SRC,3600,[bar(i) for i in range(120,140)],classification=SRC,received_at=later)
        corrected=bar(139); corrected.close -= .1
        with self.assertRaises(HistoryError):
            self.h.append_bars(IID,SRC,3600,[corrected],classification=SRC,received_at=later)
        r=PredictionLedger(self.h).resolve(p['prediction_id'],now=later)
        self.assertEqual(r['reason'],'CONFLICTING_OUTCOME_OBSERVATION')
        self.assertIsNone(PredictionLedger(self.h).get(p['prediction_id'])['resolution'])
    def test_correction_is_review_only_and_original_is_preserved(self):
        p=archive_cycle(self.h,IID,SRC,now=self.now)['prediction']
        end=T0+timedelta(hours=140)
        self.h.append_bars(IID,SRC,3600,[bar(i) for i in range(120,140)],classification=SRC,received_at=end)
        ledger=PredictionLedger(self.h); original=ledger.resolve(p['prediction_id'],now=end)['resolution']
        corrected=bar(139); corrected.open=100; corrected.high=101; corrected.low=99; corrected.close=100
        conflict_time=T0+timedelta(hours=141)
        with self.assertRaises(HistoryError):
            self.h.append_bars(IID,SRC,3600,[corrected],classification=SRC,received_at=conflict_time)
        self.assertEqual(ledger.get(p['prediction_id'])['status'],'DISPUTED')
        performance=prediction_report(ledger)
        self.assertEqual(performance['counts']['disputed'],1)
        self.assertEqual(performance['counts']['resolved'],0)
        self.assertEqual(performance['cohorts'],[])
        self.assertEqual(ledger.resolve(p['prediction_id'],now=conflict_time)['status'],'DISPUTED')
        correction=self.h.record_manual_correction(original['outcome_observation_ids'][-1],corrected,
                                    reviewer='operator',reason='source dispute',at=conflict_time)
        review=ledger.reevaluate_manual(p['prediction_id'],[correction['correction_id']],
                           reviewer='operator',reason='inspect revision',now=conflict_time)
        self.assertEqual(review['classification'],'MANUAL_REVIEW_ONLY')
        self.assertFalse(review['correct'])
        self.assertEqual(ledger.get(p['prediction_id'])['resolution'],original)
        self.assertEqual(ledger.reevaluate_manual(p['prediction_id'],[correction['correction_id']],
                           reviewer='other',reason='repeated',now=conflict_time),review)

    def test_future_receipt_cannot_enter_information_set(self):
        self.h.append_bars(IID,SRC,3600,[bar(120)],classification=SRC,received_at=T0+timedelta(hours=121))
        p=archive_cycle(self.h,IID,SRC,now=self.now)['prediction']
        future=self.h.query(IID,SRC,3600,start=T0+timedelta(hours=120),end=T0+timedelta(hours=121),as_of=T0+timedelta(hours=121))[0]
        self.assertNotIn(future['observation_id'],p['observation_ids'])
    def test_missing_and_unsupported_fail_closed(self):
        self.assertEqual(archive_cycle(self.h,IID,'OTHER',now=self.now)['reason'],'INSUFFICIENT_ARCHIVED_BARS')
        with self.assertRaises(HistoryError): archive_cycle(self.h,'SPY.US',SRC,now=self.now)
    def test_declared_cutoff_is_enforced_even_if_prediction_is_later(self):
        pred=PredictionLedger(self.h)
        ids=self.h.query(IID,SRC,3600,start=T0,end=self.now,as_of=self.now)
        with self.assertRaises(HistoryError):
            pred.create(prediction_id='cutoff',prediction_ts=self.now,observation_cutoff=self.now-timedelta(seconds=1),
                        instrument_id=IID,entry_observation_id=ids[-1]['observation_id'],observation_ids=[ids[-1]['observation_id']],
                        horizon_bars=1,direction='BUY',probability=.5,expected_movement_bps=1,model_version='m',
                        evidence=[],contradictory_evidence=[],regime='UNKNOWN')

if __name__=='__main__': unittest.main()
