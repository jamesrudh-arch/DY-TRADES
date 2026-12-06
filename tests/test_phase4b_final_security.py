"""Fail-closed provider failure and deterministic non-security PRNG checks."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import ReplayFeed
from nexus_ai.stat_validation import block_bootstrap_mean
from nexus_ai.store import Store


class FinalSecurityTests(unittest.TestCase):
    def test_provider_exception_cannot_override_disabled_fallback(self):
        class FailingFeed:
            allow_synthetic_fallback = False
            def bars(self,*args,**kwargs):
                raise OSError('credential-should-not-be-logged')
        store=Store(':memory:'); engine=NexusEngine(store); engine._failover=FailingFeed()
        try:
            with patch.object(engine.feed,'bars',side_effect=AssertionError('no fallback')):
                result=engine.run_cycle_v2('BTCUSDT.SPOT')
            self.assertEqual(result['state'],'INSUFFICIENT_EVIDENCE')
            self.assertEqual(result['reason'],'DATA_UNAVAILABLE')
            self.assertTrue(result['is_no_trade'])
            self.assertIsNone(result['paper_order'])
            self.assertEqual(store._conn.execute('SELECT COUNT(*) FROM observations').fetchone()[0],0)
            self.assertNotIn('credential-should-not-be-logged',str(store.recent_incidents(20)))
        finally:store.close()

    def test_empty_provider_result_is_not_synthetic_success(self):
        class EmptyFeed:
            def bars(self,*args,**kwargs):return []
        store=Store(':memory:'); engine=NexusEngine(store); engine._failover=EmptyFeed()
        try:
            with patch.object(engine.feed,'bars',side_effect=AssertionError('no fallback')):
                result=engine.run_cycle_v2('BTCUSDT.SPOT')
            self.assertEqual(result['reason'],'DATA_UNAVAILABLE')
            self.assertEqual(result['data_label'],'UNAVAILABLE')
        finally:store.close()

    def test_explicit_replay_fallback_is_labeled_and_not_real(self):
        from nexus_ai.real_data import FailoverFeed
        class FailedProvider:
            source='TEST_PROVIDER'
            def bars(self, instrument_id, n=120):raise OSError('unavailable')
        store=Store(':memory:'); engine=NexusEngine(store)
        engine._failover=FailoverFeed([FailedProvider()],replay=engine.feed,allow_synthetic_fallback=True)
        try:
            result=engine.run_cycle_v2('BTCUSDT.SPOT')
            self.assertEqual(result['data_label'],'SYNTHETIC_REPLAY')
            self.assertEqual(result['fallback_notice'],'PROVIDERS_UNAVAILABLE_SYNTHETIC_REPLAY_ONLY')
            self.assertIn('SYNTHETIC_REPLAY',result['data_source'])
        finally:store.close()

    def test_unknown_source_fails_instrument_eligibility(self):
        from nexus_ai.research import build_candidate
        from nexus_ai.verification import verify
        feed=ReplayFeed(seed=7)
        bars=feed.bars('BTCUSDT.SPOT',n=120,start=datetime(2025,1,1,tzinfo=timezone.utc))
        quote=feed.latest_quote('BTCUSDT.SPOT',bars=bars)
        packet=build_candidate(bars,quote)
        self.assertIsNotNone(packet)
        normal=verify(packet,bars,quote,data_issues=[])
        self.assertTrue(normal['gates']['1_instrument_eligibility']['pass'])
        for bar in bars:bar.source='UNTRUSTED_UNKNOWN'
        # A trusted quote label cannot launder unknown bars.
        quote.source='SYNTHETIC_REPLAY'
        result=verify(packet,bars,quote,data_issues=[])
        self.assertFalse(result['gates']['1_instrument_eligibility']['pass'])
        self.assertTrue(result['is_no_trade'])
        self.assertIn('NO_ELIGIBLE_DATA_SOURCE',result['reasons'])
        bars[0].source='SYNTHETIC_REPLAY'  # mixed provenance also fails
        result=verify(packet,bars,quote,data_issues=[])
        self.assertFalse(result['gates']['1_instrument_eligibility']['pass'])
        self.assertTrue(result['is_no_trade'])
        for bar in bars:bar.source='SYNTHETIC_REPLAY'
        quote.source='UNRELATED_PROVIDER'
        result=verify(packet,bars,quote,data_issues=[])
        self.assertFalse(result['gates']['1_instrument_eligibility']['pass'])
        self.assertTrue(result['is_no_trade'])

    def test_deterministic_replay_and_bootstrap_baseline(self):
        start=datetime(2025,1,1,tzinfo=timezone.utc)
        bars=ReplayFeed(seed=7).bars('BTCUSDT.SPOT',n=3,start=start)
        for actual,expected in zip([b.close for b in bars],[96782.19583187,96866.90852836,96724.41942373]):
            self.assertAlmostEqual(actual,expected,places=6)
        self.assertTrue(all(b.source=='SYNTHETIC_REPLAY' for b in bars))
        values=[float(i) for i in range(20)]
        result=block_bootstrap_mean(values,dataset_id='SYNTHETIC',block_size=4,samples=200,seed=42)
        self.assertEqual(result['interval'],[5.3,13.7])
        self.assertEqual(result,block_bootstrap_mean(values,dataset_id='SYNTHETIC',block_size=4,samples=200,seed=42))

if __name__=='__main__':unittest.main()
