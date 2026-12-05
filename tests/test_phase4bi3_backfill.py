"""Injected transport tests; no actual provider connection or market evidence."""
import hashlib
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from nexus_ai.backfill import BinanceBackfill
from nexus_ai.history_store import HistoryStore
from nexus_ai.archive_status import archive_status
from nexus_ai.provider_capabilities import capabilities

T = datetime(2025,1,1,tzinfo=timezone.utc)
NOW = T + timedelta(days=10)
IID = 'BTCUSDT.SPOT'

class MockTransport:
    def __init__(self): self.mode='ok'; self.urls=[]
    def __call__(self, url):
        self.urls.append(url)
        if self.mode == 'failure': raise OSError('secret must not be persisted')
        query=parse_qs(urlparse(url).query)
        start=int(query['startTime'][0]); n=int(query['limit'][0])
        rows=[[start+i*3600000,'100',str(max(102,101+i*.1)),'99',str(100+i*.1),'12',start+(i+1)*3600000-1] for i in range(n)]
        if self.mode == 'gap': rows=rows[:-1]
        if self.mode == 'bad_close': rows[0][6] += 1
        return json.dumps(rows).encode()

class BackfillTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'archive.db'
        self.h=HistoryStore(self.path); self.mock=MockTransport()
        self.b=BinanceBackfill(self.h,fetcher=self.mock,clock=lambda:NOW)
    def tearDown(self): self.h.close(); self.tmp.cleanup()
    def job(self): return self.b.create_job(IID,T,T+timedelta(hours=5))
    def test_paged_restart_duplicate_and_receipt_integrity(self):
        job=self.job(); self.assertEqual(self.b.run_page(job,page_hours=2)['added'],2)
        self.h.close(); self.h=HistoryStore(self.path); self.b=BinanceBackfill(self.h,fetcher=self.mock,clock=lambda:NOW)
        self.assertEqual(self.b.run_page(job,page_hours=2)['added'],2)
        self.assertEqual(self.b.run_page(job,page_hours=2)['status'],'COMPLETE')
        self.assertEqual(self.b.run_page(job)['status'],'COMPLETE')
        rows=self.h.query(IID,'BINANCE_PUBLIC',3600,start=T,end=T+timedelta(hours=5),as_of=NOW)
        self.assertEqual(len(rows),5)
        receipts=self.h._conn.execute('SELECT id,body_sha256,body,outcome FROM backfill_receipts').fetchall()
        self.assertEqual(len(receipts),3)
        linked=[]
        for rid,digest,raw,outcome in receipts:
            self.assertEqual(digest,hashlib.sha256(raw).hexdigest()); self.assertEqual(outcome,'ACCEPTED')
            linked.extend(r[0] for r in self.h._conn.execute('SELECT observation_id FROM backfill_receipt_observations WHERE receipt_id=?',(rid,)))
        self.assertEqual(set(linked),{r['observation_id'] for r in rows})
        with self.assertRaises(sqlite3.IntegrityError): self.h._conn.execute('DELETE FROM backfill_receipts')
        self.h._conn.rollback()
        snapshot=Path(self.tmp.name)/'snapshot.db'; self.h.backup(snapshot)
        from scripts.verify_archive import verify
        report=verify(snapshot)
        self.assertEqual(report['errors'],[])
        self.assertEqual(report['observation_links_checked'],5)
        restored=sqlite3.connect(snapshot)
        try:
            self.assertEqual(restored.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(restored.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],5)
            self.assertEqual(restored.execute('SELECT COUNT(*) FROM backfill_receipt_observations').fetchone()[0],5)
        finally: restored.close()
        overlapping=self.b.create_job(IID,T,T+timedelta(hours=2))
        self.assertEqual(self.b.run_page(overlapping)['duplicates'],2)
    def test_integrity_check_detects_tampering(self):
        from scripts.verify_archive import verify
        self.b.run_page(self.job(),page_hours=2)
        self.h._conn.execute('DROP TRIGGER historical_bars_no_update')
        self.h._conn.execute('UPDATE historical_bars SET close=100.5')
        self.h._conn.commit()
        self.assertTrue(verify(self.path)['errors'])

    def test_conflict_rejects_page_without_advancing(self):
        self.b.run_page(self.job(),page_hours=2)
        class Different(MockTransport):
            def __call__(self,url):
                rows=json.loads(super().__call__(url)); rows[0][4]='100.8'
                return json.dumps(rows).encode()
        other=BinanceBackfill(self.h,fetcher=Different(),clock=lambda:NOW)
        overlap=other.create_job(IID,T,T+timedelta(hours=2))
        r=other.run_page(overlap)
        self.assertEqual(r['status'],'FAILED'); self.assertEqual(r['next_ts'],r['start_ts'])
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM historical_conflicts').fetchone()[0],1)
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],2)

    def test_failure_gap_and_recovery(self):
        job=self.job(); self.mock.mode='failure'
        self.assertEqual(self.b.run_page(job)['status'],'FAILED')
        self.assertEqual(self.b.get_job(job)['next_ts'],self.b.get_job(job)['start_ts'])
        self.assertNotIn('secret',str(self.h.recent_attempts()))
        self.mock.mode='gap'; self.assertEqual(self.b.run_page(job)['status'],'FAILED')
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
        self.assertEqual(self.h._conn.execute("SELECT COUNT(*) FROM backfill_receipts WHERE outcome='REJECTED'").fetchone()[0],1)
        self.mock.mode='bad_close'; self.assertEqual(self.b.run_page(job)['status'],'FAILED')
        self.mock.mode='ok'; self.assertEqual(self.b.run_page(job)['status'],'COMPLETE')
    def test_atomic_interruption_and_resume(self):
        job=self.job()
        self.h._conn.execute("CREATE TRIGGER interrupt_receipt BEFORE INSERT ON backfill_receipts WHEN NEW.outcome='ACCEPTED' BEGIN SELECT RAISE(ABORT, 'interrupt'); END")
        self.h._conn.commit()
        result=self.b.run_page(job,page_hours=2); self.assertEqual(result['status'],'FAILED')
        self.assertEqual(result['next_ts'],result['start_ts'])
        self.assertEqual(self.h._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
        self.h._conn.execute('DROP TRIGGER interrupt_receipt'); self.h._conn.commit()
        self.h.close(); self.h=HistoryStore(self.path); self.b=BinanceBackfill(self.h,fetcher=self.mock,clock=lambda:NOW)
        self.assertEqual(self.b.run_page(job,page_hours=2)['next_ts'],(T+timedelta(hours=2)).isoformat(timespec='microseconds'))
    def test_backfill_observations_feed_research_and_later_resolution(self):
        from nexus_ai.archive_workflow import archive_cycle
        from nexus_ai.accountability import PredictionLedger
        clock=[T+timedelta(hours=120)]
        self.b=BinanceBackfill(self.h,fetcher=self.mock,clock=lambda:clock[0])
        first=self.b.create_job(IID,T,clock[0])
        self.assertEqual(self.b.run_page(first)['status'],'COMPLETE')
        p=archive_cycle(self.h,IID,'BINANCE_PUBLIC',now=clock[0])['prediction']
        self.assertEqual(p['classification'],'HISTORICAL')
        ledger=PredictionLedger(self.h)
        self.assertEqual(ledger.resolve(p['prediction_id'],now=clock[0])['status'],'UNRESOLVED')
        start=clock[0]; clock[0]+=timedelta(hours=20)
        second=self.b.create_job(IID,start,clock[0])
        self.assertEqual(self.b.run_page(second)['status'],'COMPLETE')
        result=ledger.resolve(p['prediction_id'],now=clock[0])
        self.assertEqual(result['status'],'RESOLVED')
        self.assertEqual(len(result['resolution']['outcome_observation_ids']),20)
        self.assertTrue(set(p['observation_ids']).isdisjoint(result['resolution']['outcome_observation_ids']))

    def test_reject_nonclosed_unsupported_and_unaligned(self):
        with self.assertRaises(ValueError): self.b.create_job('ES.FUT',T,T+timedelta(hours=1))
        with self.assertRaises(ValueError): self.b.create_job(IID,T,NOW+timedelta(hours=1))
        with self.assertRaises(ValueError): self.b.create_job(IID,T+timedelta(minutes=1),T+timedelta(hours=2))
    def test_monitoring_and_unverified_capabilities(self):
        job=self.job(); self.b.run_page(job,page_hours=2)
        report=archive_status(str(self.path)); self.assertEqual(report['status'],'ARCHIVE_READABLE')
        self.assertEqual(report['recent_backfill_jobs'][0]['status'],'PENDING')
        binance=next(p for p in report['providers'] if p['source']=='BINANCE_PUBLIC')
        self.assertEqual(binance['reliability'],'UNVERIFIED')
        self.assertIn('CURRENT_UNKNOWN',binance['health'])
        self.assertIsNone(next(p for p in capabilities() if p['source']=='STOOQ')['last_successful_acquisition'])
        self.assertEqual(report['datasets'][0]['classification'],'HISTORICAL')
        self.assertGreater(report['archive_file_bytes'],0)

if __name__=='__main__': unittest.main()
