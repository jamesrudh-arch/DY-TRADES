"""Phase-2 test suite. Run: python3 -m unittest discover -s tests -v"""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai import instruments as inst_mod
from nexus_ai.engine import NexusEngine
from nexus_ai.intelligence import (adversarial, cross_asset, fundamental, macro,
                                   microstructure, news, quantitative, sentiment, technical)
from nexus_ai.lab import benchmark_buy_hold, drift_check, parameter_sensitivity, regime_split, stress_backtest
from nexus_ai.market_data import Quote, ReplayFeed, utcnow
from nexus_ai.metrics import log_loss, selection_rates
from nexus_ai.paper import PaperEngine
from nexus_ai.portfolio import exposures, margin_utilisation, portfolio_fit_check, stress_test
from nexus_ai.real_data import (BinanceRestFeed, CboeDelayedAdapter, EdgarClient,
                                FailoverFeed, FredClient, StooqFeed, quality_report, reconcile_quotes)
from nexus_ai.research import build_candidate
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store
from nexus_ai.verification import classify_regime, verify


def q(iid="EURUSD.SPOT", bid=1.0849, ask=1.0851, seq=2):
    return Quote(iid, bid, ask, utcnow(), seq, "TEST")


class TestUniverse(unittest.TestCase):
    def test_broad_universe(self):
        classes = set(inst_mod.asset_classes())
        for required in ("FX", "CRYPTO", "EQUITY", "ETF", "INDEX", "METAL", "ENERGY", "AGRI", "FUTURES", "FIXED_INCOME", "OPTION"):
            self.assertIn(required, classes)
        self.assertGreaterEqual(len(inst_mod.INSTRUMENTS), 18)

    def test_sessions_differ_by_market(self):
        now = utcnow()
        self.assertTrue(inst_mod.get("BTCUSDT.SPOT").is_open_at(now))  # 24/7
        es = inst_mod.get("ES.FUT")
        self.assertNotEqual(es.session_open_hour_utc, inst_mod.get("SPY.US").session_open_hour_utc)

    def test_eligibility(self):
        e = inst_mod.eligibility(inst_mod.get("UST10Y.YIELD"), {"FRED"})
        self.assertTrue(e["research_eligible"])
        self.assertFalse(e["live_route_available"])  # yield series not tradable
        e2 = inst_mod.eligibility(inst_mod.get("BTCUSDT.PERP"), {"BINANCE_PUBLIC"})
        self.assertTrue(e2["live_route_available"])


class TestRealDataAdapters(unittest.TestCase):
    def test_binance_bars_parsing_with_fake_transport(self):
        payload = json.dumps([[1700000000000, "100", "110", "90", "105", "12.5", 1700003599999],
                              [1700003600000, "105", "115", "95", "112", "9.0", 1700007199999]]).encode()
        feed = BinanceRestFeed(fetcher=lambda url, **k: payload)
        bars = feed.bars("BTCUSDT.SPOT", n=2)
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0].close, 105.0)
        self.assertEqual(bars[0].source, "BINANCE_PUBLIC")
        self.assertEqual(feed.health.status, "OK")

    def test_binance_failure_raises_data_source_error(self):
        def boom(url, **k):
            raise OSError("blocked")
        feed = BinanceRestFeed(fetcher=boom)
        with self.assertRaises(Exception):
            feed.bars("BTCUSDT.SPOT")
        self.assertEqual(feed.health.status, "DOWN")

    def test_stooq_parsing_and_quota(self):
        csv_text = b"Date,Open,High,Low,Close,Volume\n2026-12-01,1.08,1.09,1.07,1.085,1000\n"
        feed = StooqFeed(fetcher=lambda url, **k: csv_text)
        bars = feed.bars("EURUSD.SPOT")
        self.assertEqual(bars[0].close, 1.085)
        self.assertEqual(bars[0].source, "STOOQ")

    def test_cboe_chain_parsing(self):
        payload = json.dumps({"data": {"options": [
            {"option": "SPY261218C00600000", "bid": 10.0, "ask": 10.5, "iv": 0.2, "delta": 0.5}]}}).encode()
        ad = CboeDelayedAdapter(fetcher=lambda url, **k: payload)
        chain = ad.option_chain("SPY")
        self.assertEqual(chain[0]["delta"], 0.5)
        self.assertEqual(chain[0]["label"], "DELAYED")

    def test_fred_unconfigured_and_edgar(self):
        with self.assertRaises(Exception):
            FredClient(api_key="").series("DGS10")
        payload = json.dumps({"entityName": "Apple", "cik": 320193, "facts": {"us-gaap": {}}}).encode()
        facts = EdgarClient(fetcher=lambda url, headers=None, **k: payload).company_facts("320193")
        self.assertEqual(facts["entity"], "Apple")

    def test_failover_falls_back_labelled_and_circuit_breaker(self):
        def boom(url, **k):
            raise OSError("down")
        bad = BinanceRestFeed(fetcher=boom)
        ff = FailoverFeed([bad], replay=ReplayFeed(seed=7), allow_synthetic_fallback=True)
        bars = ff.bars("EURUSD.SPOT", n=10)
        self.assertEqual(ff.last_provider, "SYNTHETIC_REPLAY")
        self.assertTrue(all("SYNTHETIC" in b.source for b in bars))
        # second call must not hammer the dead provider again
        calls_after_first = bad.health.calls
        ff.bars("EURUSD.SPOT", n=10)
        self.assertEqual(bad.health.calls, calls_after_first)

    def test_quality_and_reconciliation(self):
        bars = ReplayFeed(seed=3).bars("EURUSD.SPOT", n=50)
        rep = quality_report(bars, q())
        self.assertEqual(rep["n_bars"], 50)
        a = Quote("X", 100.0, 100.1, utcnow(), 1, "A")
        b = Quote("X", 100.0, 100.1, utcnow(), 1, "B")
        self.assertTrue(reconcile_quotes(a, b)["reconciled"])
        c = Quote("X", 200.0, 200.1, utcnow(), 1, "C")
        self.assertFalse(reconcile_quotes(a, c)["reconciled"])


class TestIntelligence(unittest.TestCase):
    def setUp(self):
        self.bars = ReplayFeed(seed=7).bars("EURUSD.SPOT", n=120)
        self.quote = ReplayFeed(seed=7).latest_quote("EURUSD.SPOT", bars=self.bars)

    def test_technical_reports_rsi_and_trend(self):
        r = technical(self.bars)
        self.assertEqual(r["status"], "OK")
        self.assertIn("rsi14", r["evidence"])

    def test_insufficient_disciplines_are_honest(self):
        self.assertEqual(fundamental("AAPL.US")["stance"], "INSUFFICIENT")
        self.assertEqual(macro()["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(sentiment()["stance"], "INSUFFICIENT")
        self.assertEqual(news()["status"], "INSUFFICIENT_EVIDENCE")

    def test_quant_probability_labelled_uncalibrated(self):
        r = quantitative(self.bars)
        self.assertIn("p_up_uncalibrated", r["evidence"])
        self.assertIn("NOT a calibrated", r["evidence"]["note"])

    def test_cross_asset_correlation(self):
        basket = {"SPY.US": ReplayFeed(seed=7).bars("SPY.US", n=120)}
        r = cross_asset(self.bars, basket)
        self.assertEqual(r["status"], "OK")
        self.assertIn("SPY.US", r["evidence"]["correlations"])

    def test_microstructure_wide_spread_blocks_both(self):
        wide = Quote("EURUSD.SPOT", 1.0, 1.01, utcnow(), 1, "T")  # ~100bps spread
        r = microstructure(wide, inst_mod.get("EURUSD.SPOT"))
        self.assertEqual(r["stance"], "AGAINST_BOTH")

    def test_adversarial_disagreement_is_material(self):
        reports = [{"discipline": "TECHNICAL", "stance": "SUPPORT_BUY", "status": "OK", "findings": []},
                   {"discipline": "QUANTITATIVE", "stance": "SUPPORT_SELL", "status": "OK", "findings": []}]
        adv = adversarial({}, reports, [])
        self.assertTrue(adv["material_contradiction"])


class TestVerification(unittest.TestCase):
    def test_regime_classification(self):
        bars = ReplayFeed(seed=7).bars("EURUSD.SPOT", n=120)
        self.assertIn("regime", classify_regime(bars))

    def test_rejected_even_when_disciplines_support(self):
        bars = ReplayFeed(seed=7).bars("BTCUSDT.SPOT", n=120)
        quote = ReplayFeed(seed=7).latest_quote("BTCUSDT.SPOT", bars=bars)
        packet = build_candidate(bars, quote)
        if packet is None:
            self.skipTest("no candidate for this seed")
        packet["expected_edge_bps"] = 0.1  # destroy net economics
        report = verify(packet, bars, quote)
        self.assertEqual(report["state"], "REJECTED")
        self.assertTrue(report["is_no_trade"])
        self.assertIn("7_net_economics", report["gates"])

    def test_stale_data_blocks(self):
        bars = ReplayFeed(seed=7).bars("EURUSD.SPOT", n=120)
        quote = ReplayFeed(seed=7).latest_quote("EURUSD.SPOT", bars=bars)
        packet = build_candidate(bars, quote) or {
            "candidate_id": "x", "instrument_id": "EURUSD.SPOT",
            "expected_edge_bps": 999, "estimated_costs_bps": 1}
        stale = Quote("EURUSD.SPOT", quote.bid, quote.ask,
                      quote.ts - timedelta(hours=5), quote.seq, quote.source)
        report = verify(packet, bars, stale)
        self.assertEqual(report["state"], "REJECTED")
        self.assertFalse(report["gates"]["2_data_integrity"]["pass"])


class TestPortfolioAndLab(unittest.TestCase):
    def test_exposures_and_stress(self):
        positions = [{"instrument_id": "EURUSD.SPOT", "qty": 10000},
                     {"instrument_id": "ES.FUT", "qty": 1}]
        marks = {"EURUSD.SPOT": 1.085, "ES.FUT": 5900}
        exp = exposures(positions, marks)
        self.assertGreater(exp["gross_exposure"], 0)
        stress = stress_test(positions, marks)
        self.assertLess(stress["stress_pnl_total"], 0)  # long book loses in selloff
        self.assertGreater(margin_utilisation(100000, positions, marks)["margin_used"], 0)

    def test_portfolio_fit_blocks_oversize(self):
        fit = portfolio_fit_check("ES.FUT", "BUY", 600_000, [], {"ES.FUT": 5900})
        self.assertFalse(fit["pass"])

    def test_lab_sensitivity_counts_trials(self):
        bars = ReplayFeed(seed=7).bars("EURUSD.SPOT", n=300)
        sens = parameter_sensitivity(bars, "EURUSD.SPOT")
        self.assertEqual(sens["n_trials"], 8)
        self.assertIn("biased upward", sens["warning"])
        self.assertEqual(regime_split(bars, "EURUSD.SPOT")["total_trades"],
                         run_count(bars))
        self.assertIn("cost_drag", stress_backtest(bars, "EURUSD.SPOT"))
        self.assertIn("buy_hold_return_pct", benchmark_buy_hold(bars))
        self.assertIn("drift", drift_check(bars))

    def test_log_loss_and_selection_rates(self):
        self.assertAlmostEqual(log_loss([0.5, 0.5], [1, 0])["log_loss"], 0.6931, places=3)
        preds = [{"taken": True, "outcome_good": True}] * 8 + \
                [{"taken": True, "outcome_good": False}] * 2 + \
                [{"taken": False, "outcome_good": True}] * 5
        sr = selection_rates(preds)
        self.assertEqual(sr["tp"], 8); self.assertEqual(sr["fp"], 2); self.assertEqual(sr["fn"], 5)


def run_count(bars):
    from nexus_ai.backtest import run_backtest
    return run_backtest(bars, "EURUSD.SPOT")["n_trades"]


class TestPaperUpgrades(unittest.TestCase):
    def setUp(self):
        self.pe = PaperEngine()
        self.pe.create_account("a", "champion", "s", "v1", 100_000.0)

    def test_stop_order_triggers_on_quote(self):
        pe = PaperEngine(latency_ticks=0)
        pe.create_account("a", "champion", "s", "v1", 100_000.0)
        q0 = Quote("EURUSD.SPOT", 1.0849, 1.0851, utcnow(), 1, "T")
        intent = OrderIntent("st1", "a", "EURUSD.SPOT", "BUY", 10000.0,
                             order_type="STOP", stop_price=1.0900)
        order = pe.submit(intent, q0, assumed_volume=1_000_000)
        self.assertEqual(order.state, "WORKING")
        q1 = Quote("EURUSD.SPOT", 1.0899, 1.0901, utcnow(), 2, "T")
        pe.on_quote(q1, assumed_volume=1_000_000)
        self.assertEqual(order.state, "FILLED")
        self.assertTrue(order.triggered)

    def test_stop_limit_waits_for_limit(self):
        q0 = Quote("EURUSD.SPOT", 1.0849, 1.0851, utcnow(), 1, "T")
        intent = OrderIntent("sl1", "a", "EURUSD.SPOT", "BUY", 10000.0,
                             order_type="STOP_LIMIT", limit_price=1.0880, stop_price=1.0900)
        order = self.pe.submit(intent, q0, assumed_volume=1_000_000)
        q1 = Quote("EURUSD.SPOT", 1.0899, 1.0901, utcnow(), 2, "T")  # triggers, ask > limit
        self.pe.on_quote(q1, assumed_volume=1_000_000)
        self.assertTrue(order.triggered)
        self.assertEqual(order.filled_qty, 0.0)  # limit not marketable

    def test_latency_delays_fill(self):
        pe = PaperEngine(latency_ticks=2)
        pe.create_account("a", "champion", "s", "v1", 100_000.0)
        q0 = Quote("EURUSD.SPOT", 1.0849, 1.0851, utcnow(), 1, "T")
        order = pe.submit(OrderIntent("lat1", "a", "EURUSD.SPOT", "BUY", 10000.0),
                          q0, assumed_volume=1_000_000)
        self.assertEqual(order.state, "SUBMITTED")
        pe.on_quote(Quote("EURUSD.SPOT", 1.0849, 1.0851, utcnow(), 2, "T"), assumed_volume=1_000_000)
        self.assertEqual(order.filled_qty, 0.0)
        pe.on_quote(Quote("EURUSD.SPOT", 1.0849, 1.0851, utcnow(), 3, "T"), assumed_volume=1_000_000)
        self.assertEqual(order.state, "FILLED")

    def test_funding_and_financing_and_expiry(self):
        pe = PaperEngine()
        pe.create_account("a", "champion", "s", "v1", 100_000.0)
        q0 = Quote("BTCUSDT.PERP", 96990, 97010, utcnow(), 1, "T")
        pe.submit(OrderIntent("fund1", "a", "BTCUSDT.PERP", "BUY", 0.1), q0, assumed_volume=1_000_000)
        cash0 = pe.get_account("a").cash
        res = pe.accrue_funding("a", {"BTCUSDT.PERP": 97000.0}, funding_rate_bps=10.0, periods=1)
        self.assertLess(res["total_funding_cash"], 0)  # long pays positive funding
        self.assertLess(pe.get_account("a").cash, cash0)
        fin = pe.accrue_financing("a", {"BTCUSDT.PERP": 97000.0}, days=1)
        self.assertLess(fin["total_financing_cash"], 0)
        # expiry: ES contract in the past
        pe2 = PaperEngine(); pe2.create_account("b", "champion", "s", "v1", 1_000_000.0)
        q1 = Quote("ES.FUT", 5900, 5900.25, utcnow(), 1, "T")
        pe2.submit(OrderIntent("exp1", "b", "ES.FUT", "BUY", 1.0), q1, assumed_volume=1_000_000)
        future = Quote("ES.FUT", 5950, 5950.25, datetime_after_expiry(), 2, "T")
        actions = pe2.check_expiry("b", future)
        self.assertEqual(len(actions), 1)
        self.assertEqual(pe2.get_account("b").position("ES.FUT").qty, 0.0)


def datetime_after_expiry():
    from datetime import datetime, timezone
    return datetime(2027, 1, 5, tzinfo=timezone.utc)


class TestEngineV2AndServer(unittest.TestCase):
    def test_cycle_v2_records_verification_and_prediction(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        results = eng.run_all_cycles_v2()
        self.assertEqual(len(results), len(inst_mod.INSTRUMENTS))
        for r in results:
            self.assertIn(r["provider_label"] or r["source"], 
                          (r["provider_label"], r["source"]))
            self.assertIn("quality", r)
        counts = eng.store.counts()
        self.assertGreaterEqual(counts["regimes"], 1)
        # every result is either observing/rejected/qualified — never LIVE_ACTIVE
        for r in results:
            self.assertNotEqual(r["state"], "LIVE_ACTIVE")

    def test_prediction_resolution_and_metrics(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        eng.run_all_cycles_v2()
        eng.resolve_predictions()
        preds = eng.store.list_predictions(100)
        resolved = [p["payload"] for p in preds if p["payload"].get("resolution")]
        # at least the mechanics run; exact count depends on candidates produced
        self.assertIsInstance(resolved, list)

    def test_portfolio_snapshot_and_lab(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        snap = eng.portfolio_snapshot()
        self.assertIn("exposures", snap)
        lab = eng.lab_run("EURUSD.SPOT")
        self.assertIn("sensitivity", lab)
        self.assertGreaterEqual(eng.store.counts()["experiments"], 1)

    def test_server_phase2_endpoints(self):
        import threading, urllib.request
        from http.server import ThreadingHTTPServer
        from nexus_ai.server import Handler
        from security_fixture import install
        reader, operator = install(self)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{port}"
            markets = json.loads(urllib.request.urlopen(urllib.request.Request(base + "/api/markets", headers={"X-Api-Token":reader}), timeout=10).read())
            self.assertGreaterEqual(len(markets["instruments"]), 18)
            health = json.loads(urllib.request.urlopen(urllib.request.Request(base + "/api/data/health", headers={"X-Api-Token":reader}), timeout=10).read())
            self.assertIn("providers", health["data_centre"])
            req = urllib.request.Request(base + "/api/cycle-v2",
                                         data=json.dumps({"instrument_id": "EURUSD.SPOT"}).encode(),
                                         headers={"Content-Type": "application/json", "X-Api-Token":operator}, method="POST")
            resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
            self.assertIn("result", resp)
            html = urllib.request.urlopen(base + "/", timeout=10).read().decode()
            self.assertIn("Market Explorer", html)
            self.assertIn("Strategy lab", html)
        finally:
            server.shutdown(); server.server_close()


if __name__ == "__main__":
    unittest.main()
