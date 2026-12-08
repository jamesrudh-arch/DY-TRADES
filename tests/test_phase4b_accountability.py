"""Archive-linked prediction tests: synthetic fixtures, no market claims."""
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from nexus_ai.accountability import PredictionLedger
from nexus_ai.history_store import HistoryError, HistoryStore
from nexus_ai.market_data import Bar

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
IID, SOURCE = 'BTCUSDT.SPOT', 'SYNTHETIC_REPLAY'

def bar(i, close=None):
    c = 101+i if close is None else close
    return Bar(IID, T0+timedelta(hours=i), c, c+1, c-1, c, 100, i, SOURCE)

class AccountabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.db=Path(self.tmp.name)/'history.db'
        self.h = HistoryStore(self.db); self.ledger = PredictionLedger(self.h)
        self.predtime = T0+timedelta(hours=1)
        self.entry = self.h.append_bars(IID,SOURCE,3600,[bar(0)],classification=SOURCE,received_at=self.predtime)['observation_ids'][0]
    def tearDown(self): self.h.close(); self.tmp.cleanup()
    def create(self, **overrides):
        params=dict(prediction_id='p1',prediction_ts=self.predtime,instrument_id=IID,
                    entry_observation_id=self.entry,observation_ids=[self.entry],horizon_bars=2,
                    direction='BUY',probability=0.6,expected_movement_bps=12,model_version='test',
                    evidence=['x'],contradictory_evidence=['y'],regime='UNKNOWN')
        params.update(overrides)
        return self.ledger.create(**params)
    def store_bars(self, items, received):
        return self.h.append_bars(IID,SOURCE,3600,items,classification=SOURCE,received_at=received)
    def test_missing_future_or_unexpired_remain_unresolved(self):
        self.create()
        self.assertEqual(self.ledger.resolve('p1',now=T0+timedelta(hours=2))['reason'],'HORIZON_INCOMPLETE')
        self.assertEqual(self.ledger.resolve('p1',now=T0+timedelta(hours=4))['reason'],'MISSING_OR_UNAVAILABLE_OUTCOME_BAR')
        self.assertIsNone(self.ledger.get('p1')['resolution'])
    def test_independently_archived_outcomes_and_restart(self):
        p=self.create(); self.assertEqual(p['observation_ids'],[self.entry])
        a=self.store_bars([bar(1),bar(2)],T0+timedelta(hours=3))
        result=self.ledger.resolve('p1',now=T0+timedelta(hours=3))
        self.assertEqual(result['status'],'RESOLVED')
        self.assertTrue(result['resolution']['correct'])
        self.assertEqual(result['resolution']['classification'],SOURCE)
        self.assertEqual(result['resolution']['outcome_observation_ids'],a['observation_ids'])
        self.h.close(); self.h=HistoryStore(self.db); self.ledger=PredictionLedger(self.h)
        self.assertEqual(self.ledger.resolve('p1',now=T0+timedelta(hours=4))['status'],'ALREADY_RESOLVED')
        with self.assertRaises(sqlite3.IntegrityError): self.create()
    def test_outcome_received_after_now_cannot_resolve(self):
        self.create(); self.store_bars([bar(1),bar(2)],T0+timedelta(hours=5))
        self.assertEqual(self.ledger.resolve('p1',now=T0+timedelta(hours=4))['status'],'UNRESOLVED')
    def test_forecasts_and_resolutions_are_append_only(self):
        self.create(); self.store_bars([bar(1),bar(2)],T0+timedelta(hours=3))
        self.ledger.resolve('p1',now=T0+timedelta(hours=3))
        for sql in ("DELETE FROM archived_predictions", "UPDATE archived_predictions SET payload='{}'",
                    "DELETE FROM archived_prediction_resolutions", "UPDATE archived_prediction_resolutions SET payload='{}'"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                self.h._conn.execute(sql)
            self.h._conn.rollback()
        self.assertIsNotNone(self.ledger.get('p1')['resolution'])

    def test_future_information_rejected(self):
        future=self.store_bars([bar(1)],T0+timedelta(hours=2))['observation_ids'][0]
        with self.assertRaises(HistoryError): self.create(observation_ids=[self.entry,future])
    def test_gaps_stay_open(self):
        self.create(); self.store_bars([bar(2)],T0+timedelta(hours=4))
        self.assertEqual(self.ledger.resolve('p1',now=T0+timedelta(hours=4))['reason'],'MISSING_OR_UNAVAILABLE_OUTCOME_BAR')
    def test_delayed_forecast_does_not_use_preforecast_open(self):
        self.predtime=T0+timedelta(hours=1,minutes=5)
        self.create()
        self.store_bars([bar(1),bar(2),bar(3)],T0+timedelta(hours=4))
        self.assertEqual(self.ledger.resolve('p1',now=T0+timedelta(hours=3))['reason'],'HORIZON_INCOMPLETE')
        r=self.ledger.resolve('p1',now=T0+timedelta(hours=4))
        self.assertEqual(len(r['resolution']['outcome_observation_ids']),2)
        ids=self.h.query(IID,SOURCE,3600,start=T0,end=T0+timedelta(hours=5),as_of=T0+timedelta(hours=4))
        self.assertEqual(r['resolution']['outcome_observation_ids'],[ids[2]['observation_id'],ids[3]['observation_id']])
    def test_mixed_source_information_set_rejected(self):
        other = Bar(IID, T0, 101, 102, 100, 101, 100, 1, 'OTHER')
        oid = self.h.append_bars(IID, 'OTHER', 3600, [other], classification='HISTORICAL',
                                 received_at=self.predtime)['observation_ids'][0]
        with self.assertRaises(HistoryError):
            self.create(observation_ids=[self.entry, oid])

    def test_scan_pagination_retries_unresolved(self):
        for i in range(5): self.create(prediction_id='page'+str(i))
        a=self.ledger.resolve_pending(now=self.predtime, limit=2)
        b=self.ledger.resolve_pending(now=self.predtime, limit=2, after_rowid=a['next_rowid'])
        c=self.ledger.resolve_pending(now=self.predtime, limit=2, after_rowid=b['next_rowid'])
        self.assertEqual([a['scanned'],b['scanned'],c['scanned']],[2,2,1])
        self.assertEqual(c['next_rowid'],0)
        self.assertEqual(len({r['prediction_id'] for page in (a,b,c) for r in page['results']}),5)
        self.assertEqual(self.ledger.resolve_pending(now=self.predtime,limit=2)['scanned'],2)

    def test_no_synthetic_mislabelling(self):
        p=self.create(); self.assertEqual(p['classification'],'SYNTHETIC_REPLAY')
        with self.assertRaises(HistoryError): self.create(prediction_id='p2',probability=1.5)

if __name__ == '__main__': unittest.main()
