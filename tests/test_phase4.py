"""Phase 4 safety and research primitives; all providers mocked."""
import json
import unittest
from unittest.mock import patch
import urllib.error
from datetime import datetime, timedelta, timezone

from nexus_ai.adversarial import adversarial_checklist
from nexus_ai.brokers import BrokerConfig, FakeBrokerAdapter
from nexus_ai.cross_asset import evaluate_relationships, contagion_scan
from nexus_ai.discovery import competing_explanations
from nexus_ai.engine import NexusEngine
from nexus_ai.execution import LiveAuthorisation, LiveNotArmed, CONFIRM_PHRASE
from nexus_ai.historical import HistoricalDataset, resample
from nexus_ai.market_data import Bar, Quote
from nexus_ai.models_eval import performance_breakdowns
from nexus_ai.portfolio import crisis_simulations, funding_stress, gap_risk
from nexus_ai.real_data import (KrakenFeed, BinanceRestFeed, DataSourceError,
                                ProviderHealth, reliability_score, classify_source, urllib_fetcher, StooqFeed)
from nexus_ai.store import Store

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)

def bars(iid='BTCUSDT.SPOT', n=30, start=T0, source='TEST'):
    return [Bar(iid, start + timedelta(hours=i), 100+i, 102+i, 99+i,
                101+i, 100, i, source) for i in range(n)]

class SafetyTests(unittest.TestCase):
    def test_connected_fake_broker_cannot_arm_or_submit(self):
        eng = NexusEngine(Store(':memory:'))
        broker = FakeBrokerAdapter()
        eng.live.connect('FAKE', BrokerConfig(platform='FAKE'), adapter=broker)
        auth = LiveAuthorisation('tester', 1000, 100, ['BTCUSDT.SPOT'], CONFIRM_PHRASE)
        with self.assertRaises(LiveNotArmed): eng.live.authorise(auth)
        eng.live.armed = True  # defense in depth at submission
        with self.assertRaises(LiveNotArmed): eng.live.submit_live(None, None, None)
        self.assertFalse(eng.risk.policy.live_trading_enabled)
        self.assertFalse(eng.live.state_dict()['live_available'])

    def test_engine_promotion_disabled(self):
        eng = NexusEngine(Store(':memory:'))
        with self.assertRaises(ValueError): eng.registry.promote_to_champion("momentum-20", "v1")
        self.assertFalse(eng.registry.strict_promotion_gate("momentum-20", "v1", [])["promotable"])

    def test_spot_mapping_rejects_perp_and_other_instruments(self):
        def fail(_): raise AssertionError('must not access network')
        for provider in (KrakenFeed(fetcher=fail), BinanceRestFeed(fetcher=fail)):
            for iid in ('BTCUSDT.PERP', 'EURUSD.SPOT'):
                with self.assertRaises(DataSourceError): provider.bars(iid)

    def test_kraken_mock_parsing_and_historical_label(self):
        def fetch(url):
            self.assertIn('XBTUSDT', url)
            return json.dumps({'error': [], 'result': {'XBTUSDT': [[1735689600,'100','102','99','101','100','25',4]], 'last': 1}}).encode()
        feed = KrakenFeed(fetcher=fetch)
        got = feed.bars('BTCUSDT.SPOT')
        self.assertEqual(got[0].volume, 25)
        self.assertEqual(feed.label, 'HISTORICAL')
        self.assertEqual(feed.health.successes, 1)
        self.assertEqual(reliability_score(feed.health)['success_rate'], 1)

    def test_long_retry_after_is_not_retried_early(self):
        error = urllib.error.HTTPError('https://api.binance.com', 429, 'rate limited',
                                       {'Retry-After': '60'}, None)
        waits = []
        with patch('urllib.request.build_opener') as factory:
            request = factory.return_value.open
            request.side_effect = error
            with self.assertRaises(DataSourceError):
                urllib_fetcher('https://api.binance.com', _sleep=waits.append)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(waits, [])

    def test_stooq_does_not_map_perpetual_to_spot(self):
        with self.assertRaises(DataSourceError):
            StooqFeed(fetcher=lambda url: b'').bars('BTCUSDT.PERP')

    def test_unaccounted_calls_have_no_score(self):
        h = ProviderHealth('X', status='OK', calls=2, successes=1)
        self.assertIsNone(reliability_score(h)['success_rate'])
        self.assertEqual(classify_source('CACHED:SYNTHETIC_REPLAY'), 'CACHED')

class HistoricalTests(unittest.TestCase):
    def test_no_incomplete_or_future_actions(self):
        sample = bars(n=5)
        cutoff = T0 + timedelta(hours=3, minutes=30)
        action = {'date':'2025-01-02', 'ratio':2, 'known_at':T0.isoformat()}
        ds = HistoricalDataset.build('BTCUSDT.SPOT', sample, as_of_ts=cutoff, splits=[action])
        self.assertEqual(len(ds.bars), 3)
        self.assertEqual(ds.bars[0].close, sample[0].close)
        changed = bars(n=10)
        ds2 = HistoricalDataset.build('BTCUSDT.SPOT', changed, as_of_ts=cutoff, splits=[action])
        self.assertEqual(ds.lineage, ds2.lineage)

    def test_resampled_timestamp_not_first_bar(self):
        sample = bars(n=4)
        aggregated = resample(sample, 2)
        self.assertEqual(aggregated[0].ts, sample[1].ts)
        self.assertEqual(aggregated[0].close, sample[1].close)

class ResolutionTests(unittest.TestCase):
    def setUp(self):
        self.eng = NexusEngine(Store(':memory:'))
        self.b = bars(n=4)
        p = {'candidate_id':'c1', 'instrument_id':'BTCUSDT.SPOT', 'side':'BUY',
             'entry_bar_ts_utc':T0.isoformat(), 'prediction_ts_utc':(T0+timedelta(hours=1)).isoformat(),
             'entry_close':self.b[0].close, 'bar_interval_seconds':3600, 'horizon_bars':2,
             'data_source':'TEST', 'probability_of_side':0.7}
        self.eng.store.save_prediction('c1', p)
    def test_no_data_no_resolution(self):
        self.assertEqual(self.eng.resolve_predictions()['resolved_this_call'], 0)
    def test_future_unclosed_wrong_source_and_gap_not_resolved(self):
        def run(items, now): return self.eng.resolve_predictions({'BTCUSDT.SPOT':items}, now=now)['resolved_this_call']
        self.assertEqual(run(self.b, T0+timedelta(hours=2, minutes=59)), 0)
        self.assertEqual(run([self.b[0], self.b[2]], T0+timedelta(hours=4)), 0)
        changed = bars(n=4, source='OTHER')
        self.assertEqual(run(changed, T0+timedelta(hours=4)), 0)
        self.assertEqual(run(self.b, T0+timedelta(hours=3)), 1)
        self.assertEqual(run(self.b, T0+timedelta(hours=4)), 0)
        result = self.eng.store.list_predictions()[0]['payload']['resolution']
        self.assertEqual(result['source'], 'TEST')
        self.assertTrue(result['correct'])
    def test_legacy_replay_resolutions_excluded_from_performance(self):
        self.eng.store.save_prediction('legacy', {'candidate_id':'legacy', 'resolution':{'correct':True},
                                                'probability_of_side':0.8})
        report = self.eng.model_performance()
        self.assertEqual(report['excluded_legacy_resolutions'], 1)
        self.assertEqual(report['n_resolved_with_probability'], 0)

    def test_legacy_matching_source_still_excluded(self):
        self.assertEqual(self.eng.resolve_predictions({'BTCUSDT.SPOT': self.b},
                         now=T0+timedelta(hours=3))['resolved_this_call'], 1)
        report = self.eng.model_performance()
        self.assertEqual(report['excluded_legacy_resolutions'], 1)
        self.assertEqual(report['n_resolved_with_probability'], 0)
        self.assertIn('archive lineage', report['dataset_methodology'])

    def test_duplicate_timestamp_rejected(self):
        self.assertEqual(self.eng.resolve_predictions({'BTCUSDT.SPOT':self.b+[self.b[1]]}, now=T0+timedelta(hours=4))['resolved_this_call'], 0)

class ResearchTests(unittest.TestCase):
    def test_cross_asset_timestamp_alignment(self):
        a = bars('BTCUSDT.SPOT', n=50)
        b = bars('ETHUSDT.SPOT', n=50, start=T0+timedelta(minutes=30))
        r = evaluate_relationships({'a':a,'b':b}, [('a','b','hypothesis')])[0]
        self.assertEqual(r['verdict'], 'INSUFFICIENT_EVIDENCE')
        self.assertEqual(contagion_scan({'a':a, 'b':b})['n_events'], 0)
    def test_missing_probability_accuracy_denominator(self):
        p = [{'asset_class':'CRYPTO','resolution':{'correct':True}},
             {'asset_class':'CRYPTO','resolution':{'correct':False}}]
        r = performance_breakdowns(p)['by_asset_class']['CRYPTO']
        self.assertEqual(r['n'], 2)
        self.assertIsNone(r['brier'])
    def test_zero_volume_research(self):
        sample = bars(n=60)
        for b in sample: b.volume = 0
        self.assertEqual(competing_explanations('BTCUSDT.SPOT', sample)['verdict'][:10], 'UNRESOLVED')
    def test_portfolio_stress_labels_and_sign(self):
        p = [{'instrument_id':'BTCUSDT.PERP','qty':1}]
        r = crisis_simulations(p, {'BTCUSDT.PERP':100})
        self.assertIn('HYPOTHETICAL', r['scenarios']['LIQUIDITY_CRUNCH']['kind'])
        self.assertLess(r['scenarios']['LIQUIDITY_CRUNCH']['pnl'], 0)
        self.assertLess(funding_stress(p, {'BTCUSDT.PERP':100})['total_funding_cash'], 0)
        self.assertIsNone(gap_risk(p, {}, {})['per_position'][0]['gap_risk'])
    def test_adversarial_veto_on_bad_data(self):
        sample = bars(n=80)
        q = Quote('BTCUSDT.SPOT',100,101,T0,1,'TEST')
        packet = {'side':'BUY','features':{'volatility_20_bps':100},'expected_edge_bps':100,
                  'estimated_costs_bps':5,'invalidation_conditions':['momentum flips']}
        r = adversarial_checklist(packet, sample, q, [], ['BAD_DATA'])
        self.assertTrue(r['material_contradiction'])
        self.assertEqual(len(r['checks']), 10)

if __name__ == '__main__': unittest.main()
