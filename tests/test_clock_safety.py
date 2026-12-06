"""Clock safety tests use deterministic local fixtures, never real market data."""
import math
import unittest
from datetime import datetime, timedelta, timezone
from email.message import Message

from nexus_ai.acquisition import AcquisitionWorker
from nexus_ai.history_store import HistoryStore
from nexus_ai.market_data import Bar
from scripts.clock_diagnostics import measure

T = datetime(2025, 1, 2, tzinfo=timezone.utc)
IID = 'BTCUSDT.SPOT'

class Provider:
    source = 'MOCK_PUBLIC'
    def __init__(self, fail=False): self.calls=0; self.fail=fail
    def bars(self, instrument_id, n):
        self.calls+=1
        if self.fail: raise OSError('sensitive error text')
        return [Bar(IID,T-timedelta(hours=2),100,102,99,101,5,1,self.source)]

class ClockWorkerTests(unittest.TestCase):
    def test_step_latches_and_prevents_fallback_writes_and_resolution(self):
        for jump in (-30,30):
            for fail in (False, True):
                with self.subTest(jump=jump, fail=fail):
                    store=HistoryStore(':memory:'); first=Provider(fail); fallback=Provider()
                    fallback.source='OTHER_PUBLIC'
                    walls=iter([T,T+timedelta(seconds=jump)])
                    ticks=iter([10,11])
                    worker=AcquisitionWorker(store,[first,fallback],[IID],clock=lambda:next(walls),
                                             monotonic=lambda:next(ticks),resolve_after_acquisition=True)
                    try:
                        result=worker.run_once()[0]
                        self.assertEqual(result['reason'],'CLOCK_DISCONTINUITY')
                        self.assertTrue(worker.clock_fault); self.assertEqual(first.calls,1)
                        self.assertEqual(fallback.calls,0); self.assertIsNone(worker.last_resolution)
                        self.assertEqual(store._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
                        self.assertEqual(store.recent_attempts()[0]['detail'],'CLOCK_DISCONTINUITY')
                        self.assertEqual(worker.run_once()[0]['reason'],'CLOCK_DISCONTINUITY')
                        self.assertEqual(first.calls,1)
                    finally:store.close()

    def test_valid_elapsed_and_invalid_monotonic(self):
        for ticks, expected in (([10,11],'OK'),([10,9],'FAILED'),([10,math.nan],'FAILED')):
            with self.subTest(ticks=ticks):
                store=HistoryStore(':memory:'); p=Provider(); wall=iter([T,T+timedelta(seconds=1)]); mono=iter(ticks)
                worker=AcquisitionWorker(store,[p],[IID],clock=lambda:next(wall),monotonic=lambda:next(mono))
                try:self.assertEqual(worker.run_once()[0]['status'],expected)
                finally:store.close()

    def test_discontinuity_between_cycles_blocks_next_fetch(self):
        for jump in (-30,30):
            with self.subTest(jump=jump):
                store=HistoryStore(':memory:'); p=Provider()
                walls=iter([T,T+timedelta(seconds=1),T+timedelta(seconds=jump+61)])
                ticks=iter([10,11,71])
                worker=AcquisitionWorker(store,[p],[IID],clock=lambda:next(walls),monotonic=lambda:next(ticks))
                try:
                    self.assertEqual(worker.run_once()[0]['status'],'OK')
                    result=worker.run_once()[0]
                    self.assertEqual(result['reason'],'CLOCK_DISCONTINUITY')
                    self.assertEqual(p.calls,1)
                    self.assertTrue(worker.clock_fault)
                finally:store.close()

    def test_accumulated_drift_across_cycles_latches(self):
        store=HistoryStore(':memory:');p=Provider()
        walls=iter(T+timedelta(seconds=s) for s in (0,1,64,65,128))
        ticks=iter([0,1,61,62,122])
        worker=AcquisitionWorker(store,[p],[IID],clock=lambda:next(walls),monotonic=lambda:next(ticks))
        try:
            self.assertEqual(worker.run_once()[0]['status'],'OK')
            self.assertEqual(worker.run_once()[0]['status'],'OK')
            self.assertEqual(worker.run_once()[0]['reason'],'CLOCK_DISCONTINUITY')
            self.assertTrue(worker.clock_fault)
            self.assertEqual(p.calls,2)
        finally:store.close()

    def test_discontinuity_before_resolution_does_not_resolve(self):
        store=HistoryStore(':memory:');p=Provider()
        walls=iter([T,T+timedelta(seconds=1),T+timedelta(seconds=50)])
        ticks=iter([10,11,12])
        worker=AcquisitionWorker(store,[p],[IID],clock=lambda:next(walls),monotonic=lambda:next(ticks),resolve_after_acquisition=True)
        try:
            result=worker.run_once()[0]
            self.assertEqual(result['status'],'FAILED')
            self.assertEqual(result['reason'],'CLOCK_DISCONTINUITY_AFTER_ACQUISITION')
            self.assertTrue(worker.clock_fault)
            self.assertIsNone(worker.last_resolution)
            # The prior valid acquisition is not rewritten or deleted.
            self.assertEqual(store._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],1)
        finally:store.close()

    def test_naive_clock_rejected_and_loop_stops(self):
        import threading
        store=HistoryStore(':memory:'); p=Provider()
        worker=AcquisitionWorker(store,[p],[IID],clock=lambda:T.replace(tzinfo=None))
        try:
            self.assertFalse(worker.run_forever(threading.Event(),60))
            self.assertTrue(worker.clock_fault); self.assertEqual(p.calls,0)
            self.assertEqual(store._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
        finally:store.close()

class Response:
    status=200
    def __init__(self, date, url):
        self.headers=Message(); self.headers['Date']=date; self.url=url
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def geturl(self):return self.url

class ClockDiagnosticTests(unittest.TestCase):
    def test_header_is_only_untrusted_observation(self):
        url='https://api.github.com/'
        class Open:
            def open(self, req, timeout):
                self.asserted=(req.full_url, req.get_method(), timeout)
                return Response('Thu, 02 Jan 2025 00:00:00 GMT',url)
        opener=Open(); clock=iter([T,T+timedelta(seconds=1)]); tick=iter([10,11])
        result=measure('github',url,opener=opener,clock=lambda:next(clock),monotonic=lambda:next(tick))
        self.assertEqual(result['status'],'OBSERVED_UNTRUSTED')
        self.assertEqual(result['date_minus_local_end_seconds'],-1)
        self.assertEqual(opener.asserted,(url,'HEAD',8))

    def test_invalid_header_and_redirect_fail_closed(self):
        for url in ('https://unexpected.invalid/', 'https://api.github.com/'):
            with self.subTest(url=url):
                class Open:
                    def open(self, req, timeout):return Response('not a date',url)
                result=measure('github','https://api.github.com/',opener=Open(),clock=lambda:T,monotonic=lambda:1)
                self.assertEqual(result['status'],'UNAVAILABLE')
                self.assertNotIn('date_minus_local_end_seconds',result)

if __name__=='__main__':unittest.main()
