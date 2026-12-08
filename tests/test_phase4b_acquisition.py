"""Acquisition tests use injected fakes, not live providers."""
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus_ai.acquisition import AcquisitionWorker
from nexus_ai.history_store import HistoryStore
from nexus_ai.market_data import Bar

NOW = datetime(2025, 1, 2, 0, tzinfo=timezone.utc)
IID = 'BTCUSDT.SPOT'

class Provider:
    def __init__(self, source, bars=None, fail=False):
        self.source, self.data, self.fail, self.calls = source, bars or [], fail, 0
    def bars(self, instrument_id, n):
        self.calls += 1
        if self.fail: raise OSError('secret token should not be saved')
        return self.data

def make_bar(hours_ago=2, source='A'):
    return Bar(IID, NOW-timedelta(hours=hours_ago), 100, 102, 99, 101, 20, 1, source)

class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name)/'bars.db'
        self.store = HistoryStore(self.db)
    def tearDown(self):
        self.store.close(); self.tmp.cleanup()
    def worker(self, ps):
        return AcquisitionWorker(self.store, ps, [IID], clock=lambda: NOW)
    def test_failover_and_failure_persisted_without_secret(self):
        a = Provider('A', fail=True); b = Provider('B', [make_bar(source='B')])
        result = self.worker([a,b]).run_once()[0]
        self.assertEqual(result['source'], 'B')
        attempts = self.store.recent_attempts()
        self.assertEqual([x['status'] for x in attempts], ['OK','FAILED'])
        self.assertNotIn('secret', str(attempts))
        self.assertIsNone(self.store.checkpoint(IID, 'A', 3600))
    def test_outage_recovers_next_cycle_and_restart(self):
        p = Provider('A', [make_bar()], fail=True)
        self.assertEqual(self.worker([p]).run_once()[0]['status'], 'FAILED')
        p.fail = False
        self.assertEqual(self.worker([p]).run_once()[0]['added'], 1)
        self.store.close(); self.store = HistoryStore(self.db)
        self.assertEqual(self.worker([p]).run_once()[0]['duplicates'], 1)
        self.assertEqual([x['status'] for x in self.store.recent_attempts()], ['OK','OK','FAILED'])
    def test_forming_bar_excluded_and_future_bar_rejected(self):
        closed = make_bar(2); forming = make_bar(0)
        r = self.worker([Provider('A', [closed,forming])]).run_once()[0]
        self.assertEqual(r['added'], 1)
        future = make_bar(-1)
        r = self.worker([Provider('A', [future])]).run_once()[0]
        self.assertEqual(r['status'], 'FAILED')
    def test_bad_provenance_and_empty_fail_closed(self):
        for data in ([make_bar(source='WRONG')], []):
            self.assertEqual(self.worker([Provider('A', data)]).run_once()[0]['status'], 'FAILED')
        self.assertIsNone(self.store.checkpoint(IID, 'A', 3600))
    def test_reject_unconfigured_instruments_and_synthetic_sources(self):
        with self.assertRaises(ValueError): AcquisitionWorker(self.store,[Provider('A')],['BTCUSDT.PERP'])
        with self.assertRaises(ValueError): AcquisitionWorker(self.store,[Provider('SYNTHETIC_REPLAY')],[IID])
    def test_loop_stops_and_rejects_fast_polling(self):
        worker = self.worker([Provider('A', fail=True)])
        with self.assertRaises(ValueError): worker.run_forever(threading.Event(), 2)
        stop = threading.Event(); stop.set(); worker.run_forever(stop, 60)
        self.assertEqual(self.store.recent_attempts(), [])

if __name__ == '__main__': unittest.main()
