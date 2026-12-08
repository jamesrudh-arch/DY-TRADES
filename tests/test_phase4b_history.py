"""Phase 4B archive tests use synthetic fixtures, never external connectivity."""
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus_ai.history_store import HistoryError, HistoryStore
from nexus_ai.market_data import Bar

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)


def make_bar(i, source='SYNTHETIC_REPLAY', iid='BTCUSDT.SPOT'):
    return Bar(iid, T0 + timedelta(hours=i), 100+i, 102+i, 99+i, 101+i, 30, i, source)


class HistoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'history.db'
        self.store = HistoryStore(self.path)
        self.receipt = T0 + timedelta(hours=12)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def add(self, bars, **kw):
        return self.store.append_bars('BTCUSDT.SPOT', 'SYNTHETIC_REPLAY', 3600, bars,
                                      classification='SYNTHETIC_REPLAY', received_at=self.receipt, **kw)

    def query(self, as_of=None):
        return self.store.query('BTCUSDT.SPOT', 'SYNTHETIC_REPLAY', 3600,
                                start=T0, end=T0+timedelta(hours=12), as_of=as_of or self.receipt)

    def test_restart_idempotence_and_stable_ids(self):
        first = self.add([make_bar(0), make_bar(1)])
        self.store.close()
        self.store = HistoryStore(self.path)
        second = self.add([make_bar(0), make_bar(1), make_bar(2)])
        self.assertEqual((second['added'], second['duplicates']), (1, 2))
        self.assertEqual(first['observation_ids'], second['observation_ids'][:2])
        self.assertEqual(len(self.query()), 3)
        self.assertEqual(len(self.store.recent_attempts()), 2)
        self.assertEqual(self.store.checkpoint('BTCUSDT.SPOT','SYNTHETIC_REPLAY',3600)['newest_open_ts'],
                         (T0+timedelta(hours=2)).isoformat(timespec='microseconds'))

    def test_point_in_time_receipt_prevents_lookahead(self):
        self.add([make_bar(0)])
        self.assertEqual(self.query(self.receipt-timedelta(microseconds=1)), [])
        self.assertEqual(len(self.query(self.receipt)), 1)

    def test_conflict_rolls_back_entire_batch(self):
        self.add([make_bar(1)])
        conflict = make_bar(1); conflict.close = 100.5
        with self.assertRaises(HistoryError): self.add([make_bar(0), conflict, make_bar(2)])
        result = self.query()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['close'], 102)

    def test_invalid_bars_rejected_without_partial_write(self):
        for bad in (make_bar(1), make_bar(2), make_bar(3), make_bar(4), make_bar(12)):
            if bad.seq == 1: bad.ts = bad.ts.replace(tzinfo=None)
            if bad.seq == 2: bad.high = 1
            if bad.seq == 3: bad.volume = float('nan')
            if bad.seq == 4: bad.source = 'OTHER'
            with self.subTest(seq=bad.seq), self.assertRaises(HistoryError):
                self.add([make_bar(0), bad])
            self.assertEqual(self.query(), [])
        with self.assertRaises(HistoryError): self.add([make_bar(0), make_bar(0)])
        with self.assertRaises(HistoryError): self.add([make_bar(1), make_bar(0)])

    def test_database_triggers_prevent_history_or_audit_mutations(self):
        self.add([make_bar(0)])
        for sql in ('UPDATE historical_bars SET close=123', 'DELETE FROM historical_bars',
                    'DELETE FROM acquisition_attempts', "UPDATE acquisition_attempts SET status='FAILED'",
                    'INSERT OR REPLACE INTO historical_bars SELECT * FROM historical_bars'):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                self.store._conn.execute(sql)
            self.store._conn.rollback()
        self.assertEqual(len(self.query()), 1)

    def test_synthetic_cannot_be_labelled_historical(self):
        with self.assertRaises(HistoryError):
            self.store.append_bars('BTCUSDT.SPOT','SYNTHETIC_REPLAY',3600,[make_bar(0)],
                                   classification='HISTORICAL', received_at=self.receipt)

    def test_gaps_are_reported_not_assumed_closures(self):
        self.add([make_bar(0), make_bar(2)])
        cov = self.store.coverage('BTCUSDT.SPOT','SYNTHETIC_REPLAY',3600,
             start=T0,end=T0+timedelta(hours=10),as_of=self.receipt)
        self.assertEqual(cov['internal_gaps'][0]['missing_intervals_estimate'], 1)
        self.assertEqual(cov['internal_gaps'][0]['calendar_status'], 'UNKNOWN')

    def test_online_backup_and_restore(self):
        self.add([make_bar(0), make_bar(1)])
        target = Path(self.tmp.name) / 'backup.db'
        self.store.backup(target)
        self.add([make_bar(2)])
        restored = HistoryStore(target)
        try:
            rows = restored.query('BTCUSDT.SPOT','SYNTHETIC_REPLAY',3600,
                                  start=T0,end=T0+timedelta(hours=10),as_of=self.receipt)
            self.assertEqual(len(rows), 2)
            self.assertEqual(len(restored.recent_attempts()), 1)
        finally: restored.close()
        with self.assertRaises(ValueError): self.store.backup(self.path)

    def test_attempt_failure_persists_across_restart(self):
        self.store.record_attempt('BTCUSDT.SPOT','KRAKEN_PUBLIC',3600,'FAILED','unavailable',at=self.receipt)
        self.store.close(); self.store = HistoryStore(self.path)
        self.assertEqual(self.store.recent_attempts()[0]['status'], 'FAILED')
        self.assertIsNone(self.store.checkpoint('BTCUSDT.SPOT','KRAKEN_PUBLIC',3600))

if __name__ == '__main__': unittest.main()
