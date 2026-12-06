"""Safety and UTC ordering regressions; generated fixtures are not market data."""
import unittest
from datetime import datetime, timedelta, timezone
from nexus_ai.history_store import HistoryError, HistoryStore, _iso
from nexus_ai.market_data import Bar, ReplayFeed
from nexus_ai.research import build_candidate
from nexus_ai.verification import verify

class ClosureTests(unittest.TestCase):
    def test_unassessed_or_nonboolean_portfolio_never_qualifies(self):
        start=datetime(2025,1,1,tzinfo=timezone.utc)
        feed=ReplayFeed(seed=7); bars=feed.bars('BTCUSDT.SPOT',n=120,start=start)
        quote=feed.latest_quote('BTCUSDT.SPOT',bars=bars); packet=build_candidate(bars,quote)
        self.assertIsNotNone(packet)
        missing=verify(packet,bars,quote,data_issues=[])
        self.assertFalse(missing['gates']['10_portfolio_fit']['pass'])
        self.assertIn('PORTFOLIO_FIT_UNASSESSED',missing['reasons'])
        self.assertTrue(missing['is_no_trade'])
        for invalid in ('true',1,None):
            with self.subTest(value=invalid):
                bad=verify(packet,bars,quote,data_issues=[],portfolio_check={'pass':invalid,'reasons':[]})
                self.assertFalse(bad['gates']['10_portfolio_fit']['pass'])
                self.assertTrue(bad['is_no_trade'])
        assessed=verify(packet,bars,quote,data_issues=[],portfolio_check={'pass':True,'reasons':[]})
        self.assertTrue(assessed['gates']['10_portfolio_fit']['pass'])

    def test_timezone_normalization_and_receipt_ordering(self):
        utc=datetime(2025,1,1,tzinfo=timezone.utc)
        offset=timezone(timedelta(hours=2)); iid='BTCUSDT.SPOT'; source='SYNTHETIC_REPLAY'
        self.assertEqual(_iso(utc.astimezone(offset)),'2025-01-01T00:00:00.000000+00:00')
        with self.assertRaises(HistoryError):_iso(utc.replace(tzinfo=None))
        bar=Bar(iid,utc.astimezone(offset),100,102,99,101,5,1,source)
        archive=HistoryStore(':memory:')
        try:
            with self.assertRaises(HistoryError):
                archive.append_bars(iid,source,3600,[bar],classification=source,received_at=utc+timedelta(minutes=59))
            self.assertEqual(archive._conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0],0)
            receipt=utc+timedelta(hours=2)
            archive.append_bars(iid,source,3600,[bar],classification=source,received_at=receipt.astimezone(offset))
            kwargs=dict(start=utc,end=utc+timedelta(hours=2))
            self.assertEqual(archive.query(iid,source,3600,as_of=receipt-timedelta(microseconds=1),**kwargs),[])
            rows=archive.query(iid,source,3600,as_of=receipt,**kwargs)
            self.assertEqual(rows[0]['open_ts'],'2025-01-01T00:00:00.000000+00:00')
            self.assertEqual(rows[0]['received_ts'],'2025-01-01T02:00:00.000000+00:00')
        finally:archive.close()

if __name__=='__main__':unittest.main()
