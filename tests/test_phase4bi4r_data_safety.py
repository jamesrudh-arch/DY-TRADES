"""Security regressions; fixtures and replay are not genuine market data."""
import json
import traceback
import unittest
from datetime import datetime,timezone
from unittest.mock import patch, MagicMock
from nexus_ai.market_data import ReplayFeed
from nexus_ai.real_data import DataSourceError, FailoverFeed, FredClient, urllib_fetcher

class DataSafetyTests(unittest.TestCase):
    def test_replay_seed_uses_sha256_and_is_deterministic(self):
        at=datetime(2025,1,1,tzinfo=timezone.utc)
        with patch('hashlib.md5',side_effect=AssertionError('MD5 must not be used')):
            a=ReplayFeed(seed=9).bars('BTCUSDT.SPOT',n=10,start=at)
            b=ReplayFeed(seed=9).bars('BTCUSDT.SPOT',n=10,start=at)
        self.assertEqual([x.close for x in a],[x.close for x in b])
        self.assertTrue(all('SYNTHETIC' in x.source for x in a))
    def test_provider_url_rejects_unsafe_origins_before_network(self):
        for url in ('file:///etc/passwd','http://api.binance.com/x',
                    'https://api.binance.com.evil.test/x','https://user@api.binance.com/x'):
            with self.subTest(url=url), patch('urllib.request.build_opener') as opener:
                with self.assertRaises(DataSourceError): urllib_fetcher(url)
                opener.assert_not_called()
    def test_transport_blocks_redirects_proxies_and_oversize(self):
        from nexus_ai.provider_http import _NoRedirect
        self.assertIsNone(_NoRedirect().redirect_request(None,None,302,'',{},'https://evil.test'))
        response=MagicMock(); response.__enter__.return_value=response
        response.read.return_value=b'x'*(8*1024*1024+1)
        with patch('urllib.request.build_opener') as opener:
            opener.return_value.open.return_value=response
            with self.assertRaises(DataSourceError):urllib_fetcher('https://api.binance.com/test')
            self.assertTrue(any(isinstance(x,_NoRedirect) for x in opener.call_args.args))
            import urllib.request
            proxy=next(x for x in opener.call_args.args if isinstance(x,urllib.request.ProxyHandler))
            self.assertEqual(proxy.proxies,{})
            response.read.assert_called_once_with(8*1024*1024+1)

    def test_quote_failover_does_not_use_replay_when_disabled(self):
        class Failure:
            source='BAD'
            def latest_quote(self,*args,**kwargs):raise OSError('secret')
        feed=FailoverFeed([Failure()],allow_synthetic_fallback=False)
        with self.assertRaises(DataSourceError) as error:feed.latest_quote('BTCUSDT.SPOT')
        self.assertNotIn('secret',str(error.exception))
    def test_provider_exception_does_not_leak_secret(self):
        def broken(url):raise OSError('example-secret-'+url)
        feed=FredClient(fetcher=broken,api_key='example-secret')
        with self.assertRaises(DataSourceError) as error: feed.series('DGS10')
        self.assertNotIn('example-secret',str(error.exception)); self.assertNotIn('example-secret',feed.health.last_error)
        self.assertNotIn('example-secret',''.join(traceback.format_exception(error.exception)))

if __name__=='__main__':unittest.main()
