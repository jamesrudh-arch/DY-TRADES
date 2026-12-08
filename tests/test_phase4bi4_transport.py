"""Mocked transport and HTTP metadata tests; no external connectivity proof."""
import io
import json
import tempfile
import unittest
import urllib.error
from datetime import datetime,timedelta,timezone
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,urlparse

from nexus_ai.backfill import BinanceBackfill, ENDPOINT
from nexus_ai.provider_http import ProviderHTTPError, ProviderResponse, fetch_binance, MAX_BYTES
from nexus_ai.history_store import HistoryStore
from scripts.verify_archive import verify

T=datetime(2025,1,1,tzinfo=timezone.utc)
class Reply:
    def __init__(self,data=b'[]'):
        self.status=200; self.data=data; self.headers=Message(); self.headers['Content-Type']='application/json'
    def geturl(self): return ENDPOINT+'?symbol=BTCUSDT'
    def read(self,n): return self.data[:n]
    def __enter__(self): return self
    def __exit__(self,*args): return False

class TransportTests(unittest.TestCase):
    def test_rate_limit_retry_and_response_metadata(self):
        hdr=Message(); hdr['Retry-After']='1'
        class Opener:
            def __init__(self): self.calls=0
            def open(self,request,timeout):
                self.calls+=1
                if self.calls==1: raise urllib.error.HTTPError(request.full_url,429,'limited',hdr,io.BytesIO())
                return Reply()
        opener=Opener()
        with patch('nexus_ai.provider_http.urllib.request.build_opener',return_value=opener), patch('nexus_ai.provider_http.time.sleep') as sleep:
            result=fetch_binance(ENDPOINT+'?symbol=BTCUSDT')
        self.assertEqual(result.status,200); self.assertEqual(result.body,b'[]'); sleep.assert_called_once_with(1)
        self.assertEqual(opener.calls,2)
    def test_reject_endpoint_and_oversized_body(self):
        with self.assertRaises(ValueError): fetch_binance('https://example.com/api/v3/klines')
        class Opener:
            def open(self,*args,**kwargs): return Reply(b'x'*(MAX_BYTES+1))
        with patch('nexus_ai.provider_http.urllib.request.build_opener',return_value=Opener()):
            with self.assertRaises(ValueError): fetch_binance(ENDPOINT+'?symbol=BTCUSDT')
    def test_excessive_retry_after_and_timeout_fail_without_retry(self):
        hdr=Message(); hdr['Retry-After']='30'
        class Limited:
            def open(self,request,timeout): raise urllib.error.HTTPError(request.full_url,429,'limited',hdr,io.BytesIO())
        with patch('nexus_ai.provider_http.urllib.request.build_opener',return_value=Limited()), patch('nexus_ai.provider_http.time.sleep') as sleep:
            with self.assertRaises(ProviderHTTPError): fetch_binance(ENDPOINT+'?symbol=BTCUSDT')
            sleep.assert_not_called()
        class Offline:
            def open(self,*args,**kwargs): raise TimeoutError('simulated timeout')
        with patch('nexus_ai.provider_http.urllib.request.build_opener',return_value=Offline()):
            with self.assertRaises(TimeoutError): fetch_binance(ENDPOINT+'?symbol=BTCUSDT')

    def test_http_metadata_is_transactional_and_unverified(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'history.db'; h=HistoryStore(path)
            def mock(url):
                start=int(parse_qs(urlparse(url).query)['startTime'][0])
                raw=json.dumps([[start,'100','102','99','101','10',start+3599999]]).encode()
                return ProviderResponse(raw,200,ENDPOINT,'application/json')
            try:
                b=BinanceBackfill(h,fetcher=mock,clock=lambda:T+timedelta(days=1))
                job=b.create_job('BTCUSDT.SPOT',T,T+timedelta(hours=1))
                self.assertEqual(b.run_page(job)['status'],'COMPLETE')
                row=h._conn.execute('SELECT http_status,normalization_version,evidence FROM backfill_transport_receipts').fetchone()
                self.assertEqual(row,(200,'binance-klines-1h@1','UNVERIFIED_TRANSPORT_CLAIM'))
                self.assertEqual(verify(path)['errors'],[])
                h.close(); h=HistoryStore(path)
                self.assertEqual(h._conn.execute('SELECT COUNT(*) FROM backfill_receipt_observations').fetchone()[0],1)
            finally:h.close()
    def test_http_failure_status_is_persisted_without_secret(self):
        with tempfile.TemporaryDirectory() as d:
            h=HistoryStore(Path(d)/'history.db')
            def failed(url): raise ProviderHTTPError(429)
            try:
                b=BinanceBackfill(h,fetcher=failed,clock=lambda:T+timedelta(days=1))
                job=b.create_job('BTCUSDT.SPOT',T,T+timedelta(hours=1))
                result=b.run_page(job)
                self.assertEqual(result['status'],'FAILED'); self.assertEqual(result['last_error'],'HTTP_429')
                self.assertEqual(h.recent_attempts()[0]['detail'],'HTTP_429')
                self.assertEqual(h._conn.execute('SELECT COUNT(*) FROM backfill_receipts').fetchone()[0],0)
            finally:h.close()

if __name__=='__main__': unittest.main()
