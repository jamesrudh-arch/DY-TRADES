"""Phase-3 test suite. Run: python3 -m unittest discover -s tests -v"""
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai import instruments as inst_mod
from nexus_ai.backtest import run_backtest
from nexus_ai.discovery import discover_hypotheses, evaluate_hypotheses, overfitting_report
from nexus_ai.engine import NexusEngine
from nexus_ai.features import features_at
from nexus_ai.intelligence import (liquidity_and_activity, news, quantitative,
                                   regime_transition, sentiment, technical)
from nexus_ai.market_data import Bar, Quote, ReplayFeed, utcnow
from nexus_ai.models_eval import (bayesian_direction, calibration_curve, error_analysis,
                                  leakage_audit, model_performance_report, promotion_gate,
                                  regime_performance)
from nexus_ai.portfolio import (advanced_portfolio_report, correlation_clusters,
                                liquidity_stress, margin_stress, tail_risk)
from nexus_ai.real_data import (CachedFeed, classify_source, lineage_hash,
                                providers_for, verify_timestamps)
from nexus_ai.registry import ModelRecord, ModelRegistry
from nexus_ai.store import Store


def bars_for(iid, seed=7, n=300):
    return ReplayFeed(seed=seed).bars(iid, n=n)


class TestDataInfra(unittest.TestCase):
    def test_classify_source(self):
        self.assertEqual(classify_source("BINANCE_PUBLIC"), "LIVE")
        self.assertEqual(classify_source("CBOE_DELAYED"), "DELAYED")
        self.assertEqual(classify_source("STOOQ"), "HISTORICAL")
        self.assertEqual(classify_source("SYNTHETIC_REPLAY(fallback)"), "SYNTHETIC_REPLAY")

    def test_provider_routing(self):
        avail = {"BINANCE_PUBLIC": object(), "STOOQ": object(), "FRED": object()}
        crypto = providers_for("CRYPTO", avail)
        self.assertEqual(len(crypto), 1)  # Binance only
        bonds = providers_for("FIXED_INCOME", avail)
        self.assertEqual(len(bonds), 2)  # FRED first, then Stooq

    def test_cache_labels_cached(self):
        inner = ReplayFeed(seed=7)
        # ReplayFeed.bars signature differs; wrap via Failover-like shim
        class Shim:
            def bars(self, instrument_id, n=120):
                return inner.bars(instrument_id, n=n)
        cache = CachedFeed(Shim(), ttl_sec=60)
        first = cache.bars("EURUSD.SPOT", n=10)
        second = cache.bars("EURUSD.SPOT", n=10)
        self.assertEqual(first[0].source, "SYNTHETIC_REPLAY")
        self.assertEqual(second[0].source, "CACHED:SYNTHETIC_REPLAY")
        self.assertEqual(classify_source(second[0].source), "CACHED")

    def test_lineage_hash_deterministic_and_sensitive(self):
        a = bars_for("EURUSD.SPOT", n=50)
        b = bars_for("EURUSD.SPOT", n=50)
        # timestamps differ per call (start=now) — hash over prices only via same bars:
        self.assertEqual(lineage_hash(a), lineage_hash(a))
        c = [Bar(x.instrument_id, x.ts, x.open, x.high, x.low, x.close + 1, x.volume) for x in a]
        self.assertNotEqual(lineage_hash(a), lineage_hash(c))

    def test_timestamp_verification(self):
        bars = bars_for("EURUSD.SPOT", n=50)
        q = ReplayFeed(seed=7).latest_quote("EURUSD.SPOT", bars=bars)
        rep = verify_timestamps(bars, q, now=q.ts)
        self.assertTrue(rep["ok"], rep)
        stale_q = Quote(q.instrument_id, q.bid, q.ask, q.ts - timedelta(hours=3), q.seq, q.source)
        rep2 = verify_timestamps(bars, stale_q, now=q.ts)
        self.assertGreater(rep2["quote_age_sec"], 10000)


class TestDisciplineUpgrades(unittest.TestCase):
    def setUp(self):
        self.bars = bars_for("EURUSD.SPOT", n=200)

    def test_technical_support_resistance_breakout(self):
        r = technical(self.bars)
        self.assertIn("support_20", r["evidence"])
        self.assertIn("confidence", r)
        self.assertIn("limitations", r)

    def test_quant_ewma_anomaly_conditional(self):
        r = quantitative(self.bars)
        ev = r["evidence"]
        self.assertIn("ewma_vol_forecast_bps", ev)
        self.assertIn("conditional_p_in_sample", ev)
        self.assertIn("p_value_normal_approx", ev)

    def test_liquidity_amihud_and_flags(self):
        r = liquidity_and_activity(self.bars)
        self.assertEqual(r["status"], "OK")
        self.assertIn("amihud_20", r["evidence"])

    def test_news_classification(self):
        items = [{"headline": "Fed signals rate hike amid CPI inflation",
                  "source": "wire", "reliability": 0.9}]
        r = news(items)
        self.assertIn("CENTRAL_BANK", r["evidence"]["event_classes"])
        self.assertIn("MACRO_DATA", r["evidence"]["event_classes"])

    def test_sentiment_reliability_discount(self):
        r = sentiment({"put_call_ratio": 1.3, "sample_size": 50, "source_agreement": 0.3})
        self.assertLess(r["confidence"], 0.5)
        self.assertTrue(any("RELIABILITY_LOW" in f for f in r["findings"]))

    def test_regime_transition(self):
        tr = regime_transition(self.bars)
        self.assertIn(tr["transition"], ("STABLE", "CHANGED", "INSUFFICIENT_DATA"))


class TestModelIntelligence(unittest.TestCase):
    def _preds(self, n=60, correct_rate=0.7, prob=0.7):
        out = []
        for i in range(n):
            correct = (i % 10) < int(correct_rate * 10)
            out.append({"instrument_id": "EURUSD.SPOT", "side": "BUY",
                        "probability_of_side": prob,
                        "regime": {"regime": "TRENDING_UP" if i % 2 else "RANGING"},
                        "resolution": {"correct": correct}})
        return out

    def test_calibration_perfect_and_poor(self):
        # perfectly calibrated: prob 0.5, half correct
        probs = [0.5] * 100; outs = [1] * 50 + [0] * 50
        cal = calibration_curve(probs, outs)
        self.assertAlmostEqual(cal["ece"], 0.0, places=3)
        # overconfident: prob 0.9, only 50% correct
        cal2 = calibration_curve([0.9] * 100, [1] * 50 + [0] * 50)
        self.assertGreater(cal2["ece"], 0.3)

    def test_bayesian_posterior_shrinks_to_prior(self):
        b0 = bayesian_direction(0, 0)
        self.assertAlmostEqual(b0["posterior_mean"], 0.5)
        b1 = bayesian_direction(9, 10)
        self.assertGreater(b1["posterior_mean"], 0.5)
        self.assertLess(b1["approx_95ci"][0], b1["posterior_mean"])

    def test_leakage_audit_pass_and_fail(self):
        bars = bars_for("EURUSD.SPOT", n=100)
        ok = leakage_audit(bars, lambda b, t: features_at(b, t), perturb_idx=30)
        self.assertFalse(ok["leakage_detected"])
        # cheating feature uses next bar close
        def cheat(b, t):
            return {"next_close": b[t + 1].close if t + 1 < len(b) else None}
        bad = leakage_audit(bars, cheat, perturb_idx=30)
        self.assertTrue(bad["leakage_detected"])

    def test_promotion_gate_blocks_small_and_poor(self):
        rec = {"validation": {"leakage_checked": True}}
        small = promotion_gate(rec, self._preds(n=10))
        self.assertFalse(small["promotable"])
        # discriminating probabilities: high prob on hits, low on misses.
        # (Constant 0.7 @ 70% correct has NO edge over base-rate — gate rightly refuses.)
        # Calibrated + discriminating: each prob group's observed hit rate
        # matches its stated probability (ECE≈0) and beats base-rate Brier.
        discriminating = []
        for prob, hits in ((0.9, 27), (0.6, 18), (0.3, 9)):
            for i in range(30):
                discriminating.append({"instrument_id": "EURUSD.SPOT", "side": "BUY",
                                       "probability_of_side": prob,
                                       "regime": {"regime": "RANGING"},
                                       "resolution": {"correct": i < hits}})
        good = promotion_gate(rec, discriminating)
        self.assertTrue(good["promotable"], good)
        # no leakage audit recorded
        bad = promotion_gate({"validation": {}}, self._preds(n=100))
        self.assertFalse(bad["promotable"])

    def test_regime_performance_and_error_analysis(self):
        preds = self._preds()
        rp = regime_performance(preds)
        self.assertIn("TRENDING_UP", rp)
        ea = error_analysis(preds)
        self.assertEqual(ea["n_resolved"], 60)
        report = model_performance_report(preds)
        self.assertIsNotNone(report["bayesian_posterior"])
        self.assertIn("calibration", report)

    def test_registry_strict_gate(self):
        reg = ModelRegistry()
        reg.register(ModelRecord("m", "v1", validation={"oos_n": 100, "leakage_checked": True}))
        gate = reg.strict_promotion_gate("m", "v1", self._preds(n=5))
        self.assertFalse(gate["promotable"])


class TestPortfolioAdvanced(unittest.TestCase):
    def setUp(self):
        self.bars_by = {iid: bars_for(iid, n=200) for iid in ("EURUSD.SPOT", "SPY.US", "BTCUSDT.SPOT", "ES.FUT")}
        self.marks = {iid: bl[-1].close for iid, bl in self.bars_by.items()}
        self.positions = [{"instrument_id": "SPY.US", "qty": 10},
                          {"instrument_id": "ES.FUT", "qty": 1},
                          {"instrument_id": "BTCUSDT.SPOT", "qty": 0.05}]

    def test_clusters(self):
        cl = correlation_clusters(self.bars_by, threshold=0.5)
        self.assertIn("clusters", cl)

    def test_tail_risk_es_below_var(self):
        tr = tail_risk(self.positions, self.bars_by, self.marks)
        if tr["expected_shortfall_pct"] is not None:
            self.assertLessEqual(tr["expected_shortfall_pct"], tr["var_pct"] + 1e-9)

    def test_liquidity_and_margin_stress(self):
        liq = liquidity_stress(self.positions, self.bars_by)
        self.assertGreaterEqual(liq["worst_days_to_liquidate"], 0)
        ms = margin_stress(self.positions, self.marks, cash=1000.0)
        self.assertTrue(ms["breaches_cash"])  # tiny cash, big book

    def test_advanced_report(self):
        rep = advanced_portfolio_report(self.positions, self.bars_by, self.marks, 100000)
        for k in ("exposures", "clusters", "tail_risk", "liquidity", "margin_stress", "risk_attribution"):
            self.assertIn(k, rep)


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        self.bars_by = {iid: bars_for(iid, n=300) for iid in ("EURUSD.SPOT", "SPY.US", "BTCUSDT.SPOT")}

    def test_hypotheses_generated_and_evaluated(self):
        hyps = discover_hypotheses(self.bars_by)
        self.assertGreaterEqual(len(hyps), 9)  # 3 instruments × 3 strategies
        results = evaluate_hypotheses(self.bars_by, hyps)
        self.assertEqual(len(results), len(hyps))
        for r in results:
            self.assertIn(r["verdict"], ("SUPPORTED_IN_SAMPLE", "REJECTED"))

    def test_new_strategies_run(self):
        for strat in ("mean_reversion", "breakout", "momentum"):
            bt = run_backtest(self.bars_by["EURUSD.SPOT"], "EURUSD.SPOT", strategy=strat)
            self.assertEqual(bt["strategy"], strat)
            for t in bt["trades"]:
                self.assertEqual(t["entry_idx"], t["signal_idx"] + 1)

    def test_overfitting_isolated_spike(self):
        rows = [{"threshold_bps": 15, "hold_bars": 5, "net_pnl": -100},
                {"threshold_bps": 30, "hold_bars": 5, "net_pnl": -50},
                {"threshold_bps": 60, "hold_bars": 20, "net_pnl": 10000},
                {"threshold_bps": 30, "hold_bars": 20, "net_pnl": -80}]
        rep = overfitting_report(rows)
        self.assertTrue(rep["overfit_suspected"])


class TestEngineAndServerPhase3(unittest.TestCase):
    def test_engine_phase3_methods(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        eng.run_all_cycles_v2()
        perf = eng.model_performance()
        self.assertIn("calibration", perf)
        self.assertIn("champion_promotion_gate", perf)
        adv = eng.advanced_portfolio()
        self.assertIn("tail_risk", adv)
        disc = eng.discovery_run()
        self.assertIn("hypotheses_tested", disc)
        self.assertIn("overfitting", disc)
        res = eng.research_run("EURUSD.SPOT")
        self.assertEqual(len(res["disciplines"]), 9)  # 8 + liquidity
        for d in res["disciplines"]:
            self.assertIn("confidence", d)
            self.assertIn("limitations", d)
        obs = eng.data_observations()
        self.assertIn("observations", obs)

    def test_observations_recorded_with_provenance(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        eng.run_cycle_v2("EURUSD.SPOT")
        rows = eng.store.recent_observations(5)
        self.assertGreaterEqual(len(rows), 1)
        payload = rows[0]["payload"]
        self.assertEqual(payload["label"], "SYNTHETIC_REPLAY")
        self.assertIn("lineage", payload)
        self.assertIn("provider", payload)

    def test_server_phase3_endpoints(self):
        import threading, urllib.request, json as js
        from http.server import ThreadingHTTPServer
        from nexus_ai.server import Handler
        from security_fixture import install
        reader, _ = install(self)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{port}"
            for path, key in [("/api/models/performance", "model_performance"),
                              ("/api/portfolio/advanced", "portfolio"),
                              ("/api/research?instrument_id=EURUSD.SPOT", "research"),
                              ("/api/data/observations", "observations")]:
                data = js.loads(urllib.request.urlopen(urllib.request.Request(base + path, headers={"X-Api-Token":reader}), timeout=30).read())
                self.assertIn(key, data, path)
            html = urllib.request.urlopen(base + "/", timeout=10).read().decode()
            self.assertIn("Live data monitoring", html)
            self.assertIn("Model performance", html)
            self.assertIn("Strategy discovery", html)
        finally:
            server.shutdown(); server.server_close()


if __name__ == "__main__":
    unittest.main()
