"""Supervised monitor integration uses local mock data only."""
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from nexus_ai.acquisition import AcquisitionWorker
from nexus_ai.history_store import HistoryStore
from nexus_ai.market_data import Bar
from nexus_ai.paper_monitor import PaperMonitor
from nexus_ai.store import Store

T=datetime(2025,1,1,tzinfo=timezone.utc)
NOW=T+timedelta(hours=120)
IID='BTCUSDT.SPOT'
class Provider:
    source='MOCK_PUBLIC'
    def __init__(self):self.fail=True
    def bars(self, iid, n=120):
        if self.fail:raise OSError('private upstream detail')
        return [Bar(iid,T+timedelta(hours=i),100+i*.1,101+i*.1,99+i*.1,100.1+i*.1,10,i,self.source) for i in range(120)]

class MonitorTests(unittest.TestCase):
    def test_failed_provider_recovery_restart_and_no_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            archive=HistoryStore(Path(directory)/'archive.db');ledger=Store(Path(directory)/'ledger.db');provider=Provider()
            worker=AcquisitionWorker(archive,[provider],[IID],clock=lambda:NOW)
            monitor=PaperMonitor(worker,ledger)
            first=monitor.run_once()[0]
            self.assertEqual(first['acquisition_status'],'FAILED');self.assertTrue(first['is_no_trade']);self.assertIsNone(first['paper_order'])
            provider.fail=False;second=monitor.run_once()[0]
            self.assertEqual(second['acquisition_status'],'OK');self.assertTrue(second['is_no_trade']);self.assertFalse(second['verified_real_data_eligible'])
            self.assertIsNone(second['paper_order'])
            self.assertNotIn('private upstream detail',str(ledger.recent_audit(100)))
            self.assertEqual(ledger._conn.execute('SELECT COUNT(*) FROM orders').fetchone()[0],0)
            archive.close();ledger.close()
            archive=HistoryStore(Path(directory)/'archive.db');ledger=Store(Path(directory)/'ledger.db')
            try:
                worker=AcquisitionWorker(archive,[provider],[IID],clock=lambda:NOW)
                third=PaperMonitor(worker,ledger).run_once()[0]
                self.assertEqual(third['acquisition_status'],'OK');self.assertTrue(third['is_no_trade'])
                self.assertEqual(ledger._conn.execute("SELECT COUNT(*) FROM audit_events WHERE kind='paper_monitor_cycle'").fetchone()[0],3)
                self.assertEqual(ledger._conn.execute('SELECT COUNT(*) FROM orders').fetchone()[0],0)
            finally:archive.close();ledger.close()

    def test_clock_jump_before_research_blocks_prediction(self):
        with tempfile.TemporaryDirectory() as directory:
            archive=HistoryStore(Path(directory)/'archive.db');ledger=Store(Path(directory)/'ledger.db');provider=Provider()
            provider.fail=False
            wall=iter([NOW,NOW+timedelta(seconds=1),NOW+timedelta(seconds=100)])
            tick=iter([0,1,2])
            worker=AcquisitionWorker(archive,[provider],[IID],clock=lambda:next(wall),monotonic=lambda:next(tick))
            try:
                item=PaperMonitor(worker,ledger).run_once()[0]
                self.assertEqual(item['reason'],'CLOCK_DISCONTINUITY')
                self.assertEqual(item['acquisition_status'],'FAILED')
                self.assertTrue(item['is_no_trade'])
                self.assertTrue(worker.clock_fault)
                self.assertEqual(archive._conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='archived_predictions'").fetchone()[0],0)
            finally:archive.close();ledger.close()

    def test_stop_and_fast_poll_rejection(self):
        class Worker:
            clock=staticmethod(lambda:NOW)
            clock_fault=False
        monitor=PaperMonitor(Worker(),None)
        with self.assertRaises(ValueError):monitor.run_forever(threading.Event(),1)
        stop=threading.Event();stop.set();self.assertTrue(monitor.run_forever(stop,60))

if __name__=='__main__':unittest.main()
