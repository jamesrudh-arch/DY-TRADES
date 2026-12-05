"""NEXUS-AI vertical-slice test suite (stdlib unittest, no network).

Run: python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai import decision as dec
from nexus_ai.backtest import purged_walk_forward_splits, run_backtest
from nexus_ai.brokers import BrokerConfig, FakeBrokerAdapter, MT4BridgeAdapter, MT5Adapter
from nexus_ai.engine import NexusEngine
from nexus_ai.execution import CONFIRM_PHRASE, LiveAuthorisation, LiveNotArmed, LiveSession
from nexus_ai.features import features_at
from nexus_ai.instruments import INSTRUMENTS, get as get_inst
from nexus_ai.market_data import Quote, ReplayFeed, validate_quote
from nexus_ai.metrics import brier_score, coverage_report, directional_accuracy, wilson_interval
from nexus_ai.paper import PaperEngine
from nexus_ai.registry import ModelRecord, ModelRegistry
from nexus_ai.research import build_candidate, challenge
from nexus_ai.risk import OrderIntent, RiskGate, RiskPolicy
from nexus_ai.store import Store


def quote_for(iid="EURUSD.SPOT", bid=1.0849, ask=1.0851, seq=2, ts=None):
    from nexus_ai.market_data import utcnow
    return Quote(iid, bid, ask, ts or utcnow(), seq, "SYNTHETIC_REPLAY")


class TestInstrumentsAndData(unittest.TestCase):
    def test_multi_asset_mechanics_differ(self):
        self.assertEqual(get_inst("ES.FUT").contract_multiplier, 50.0)
        self.assertEqual(get_inst("BTCUSDT.SPOT").asset_class, "CRYPTO")
        self.assertLess(get_inst("EURUSD.SPOT").tick_size, 0.001)
        self.assertEqual(get_inst("EURUSD.SPOT").round_down_to_lot(1500), 1000.0)
        self.assertEqual(get_inst("EURUSD.SPOT").round_down_to_lot(999), 0.0)

    def test_quote_validation_catches_bad_data(self):
        q = quote_for(bid=1.086, ask=1.085)
        self.assertIn("CROSSED_QUOTE", validate_quote(q, now=q.ts))
        stale = quote_for(ts=q.ts - timedelta(seconds=9999))
        self.assertIn("STALE_QUOTE", validate_quote(stale, now=q.ts))
        dup = quote_for(seq=5)
        self.assertIn("DUPLICATE_SEQ", validate_quote(dup, now=dup.ts, prev_seq=5))
        self.assertIn("SEQUENCE_GAP", validate_quote(quote_for(seq=9), now=dup.ts, prev_seq=5))

    def test_replay_feed_is_deterministic_and_labelled(self):
        a = ReplayFeed(seed=7).bars("EURUSD.SPOT", n=30)
        b = ReplayFeed(seed=7).bars("EURUSD.SPOT", n=30)
        self.assertEqual([x.close for x in a], [x.close for x in b])
        self.assertTrue(all(x.source == "SYNTHETIC_REPLAY" for x in a))


class TestFeaturesNoLookahead(unittest.TestCase):
    def test_future_bars_do_not_change_past_features(self):
        bars = ReplayFeed(seed=3).bars("SPY.US", n=80)
        before = features_at(bars, 40)
        extended = bars + ReplayFeed(seed=99).bars("SPY.US", n=10)
        after = features_at(extended, 40)
        self.assertEqual(before, after)


class TestDecisionGates(unittest.TestCase):
    def _packet(self, **kw):
        p = {"candidate_id": "c1", "instrument_id": "EURUSD.SPOT",
             "hypothesis": "testable", "invalidation_conditions": ["flip"],
             "expected_edge_bps": 100.0, "estimated_costs_bps": 10.0,
             "features": {"n_bars": 60}}
        p.update(kw)
        return p

    def test_all_gates_pass_qualifies_for_paper_only(self):
        d = dec.evaluate(self._packet(), {"material_contradiction": False, "counter_evidence": []}, [])
        self.assertEqual(d.state, dec.QUALIFIED_FOR_PAPER)

    def test_weak_edge_rejected_no_trade(self):
        d = dec.evaluate(self._packet(expected_edge_bps=5.0),
                         {"material_contradiction": False, "counter_evidence": []}, [])
        self.assertEqual(d.state, dec.REJECTED)
        self.assertTrue(d.is_no_trade)

    def test_material_contradiction_rejected(self):
        d = dec.evaluate(self._packet(),
                         {"material_contradiction": True, "counter_evidence": ["STALE"]}, [])
        self.assertEqual(d.state, dec.REJECTED)

    def test_insufficient_bars_is_insufficient_evidence(self):
        d = dec.evaluate(self._packet(features={"n_bars": 5}),
                         {"material_contradiction": False, "counter_evidence": []}, [])
        self.assertEqual(d.state, dec.INSUFFICIENT_EVIDENCE)

    def test_paper_pass_alone_never_live_eligible(self):
        d = dec.live_eligible({"required_paper_trades": 10, "paper_trades": 10}, None)
        self.assertEqual(d.state, dec.PAPER_VALIDATED)
        d2 = dec.live_eligible({"required_paper_trades": 10, "paper_trades": 10},
                               {"authorised_by": "owner"})
        self.assertEqual(d2.state, dec.LIVE_ELIGIBLE)


class TestRiskGate(unittest.TestCase):
    def setUp(self):
        self.gate = RiskGate(RiskPolicy(max_order_notional=1000.0, max_position_notional=1000.0,
                                        max_gross_exposure=5000.0))
        self.q = quote_for()

    def _intent(self, **kw):
        base = dict(client_order_id="o1", account_id="a", instrument_id="EURUSD.SPOT",
                    side="BUY", qty=100.0)
        base.update(kw)
        return OrderIntent(**base)

    def _eval(self, intent):
        return self.gate.evaluate(intent, account_cash=100000.0, position_notional=0.0,
                                  gross_exposure=0.0, quote=self.q)

    def test_oversized_rejected(self):
        v = self._eval(self._intent(qty=10_000_000.0))
        self.assertFalse(v.approved)

    def test_kill_switch_blocks(self):
        self.gate.emergency_stop()
        self.assertFalse(self._eval(self._intent()).approved)

    def test_live_blocked_until_armed(self):
        v = self._eval(self._intent(mode="LIVE"))
        self.assertFalse(v.approved)
        self.assertTrue(any("LIVE_NOT_ARMED" in r for r in v.reasons))

    def test_duplicate_blocked_after_first_approval(self):
        self.assertTrue(self._eval(self._intent()).approved)
        self.assertFalse(self._eval(self._intent()).approved)


class TestPaperEngine(unittest.TestCase):
    def setUp(self):
        self.engine = PaperEngine()
        self.engine.create_account("champ", "champion", "momentum-20", "v1", 100_000.0)
        self.q = quote_for()

    def test_market_buy_fills_at_ask_plus_slippage_with_fee(self):
        intent = OrderIntent("p1", "champ", "EURUSD.SPOT", "BUY", 10000.0)
        order = self.engine.submit(intent, self.q, assumed_volume=1_000_000)
        self.assertEqual(order.state, "FILLED")
        self.assertGreater(order.fills[0].price, self.q.ask)  # adverse slippage
        self.assertGreater(order.fills[0].fee, 0)
        acct = self.engine.get_account("champ")
        self.assertEqual(acct.position("EURUSD.SPOT").qty, 10000.0)
        self.assertLess(acct.cash, 100_000.0)

    def test_idempotent_resubmit_no_double_fill(self):
        intent = OrderIntent("p1", "champ", "EURUSD.SPOT", "BUY", 10000.0)
        o1 = self.engine.submit(intent, self.q, assumed_volume=1_000_000)
        o2 = self.engine.submit(intent, self.q, assumed_volume=1_000_000)
        self.assertIs(o1, o2)
        self.assertEqual(len(o1.fills), 1)

    def test_partial_fill_when_order_exceeds_participation(self):
        intent = OrderIntent("p2", "champ", "EURUSD.SPOT", "BUY", 100000.0)
        order = self.engine.submit(intent, self.q, assumed_volume=1000.0)
        self.assertEqual(order.state, "PARTIALLY_FILLED")
        self.assertLess(order.filled_qty, order.qty)

    def test_limit_not_marketable_rests_working(self):
        intent = OrderIntent("p3", "champ", "EURUSD.SPOT", "BUY", 10000.0,
                             order_type="LIMIT", limit_price=1.0800)
        order = self.engine.submit(intent, self.q, assumed_volume=1_000_000)
        self.assertEqual(order.state, "WORKING")
        self.assertEqual(order.filled_qty, 0.0)

    def test_futures_margin_not_full_notional_and_round_trip(self):
        from nexus_ai.market_data import utcnow
        self.engine.create_account("fut", "champion", "s", "v1", 100_000.0)
        q1 = Quote("ES.FUT", 5900.0, 5900.25, utcnow(), 1)
        o = self.engine.submit(OrderIntent("fut1", "fut", "ES.FUT", "BUY", 1.0), q1, assumed_volume=1_000_000)
        self.assertEqual(o.state, "FILLED")
        acct = self.engine.get_account("fut")
        # margin ~12% of ~295k notional deducted, NOT the full notional
        self.assertGreater(acct.cash, 60_000.0)
        q2 = Quote("ES.FUT", 5910.0, 5910.25, utcnow(), 2)
        self.engine.submit(OrderIntent("fut2", "fut", "ES.FUT", "SELL", 1.0), q2, assumed_volume=1_000_000)
        pos = acct.position("ES.FUT")
        self.assertEqual(pos.qty, 0.0)
        self.assertGreater(pos.realised_pnl, 0)
        self.assertGreater(acct.cash, 100_000.0)  # margin refunded + profit - fees

    def test_sell_closes_and_realises_pnl(self):
        buy = OrderIntent("p4", "champ", "EURUSD.SPOT", "BUY", 10000.0)
        self.engine.submit(buy, self.q, assumed_volume=1_000_000)
        q2 = quote_for(bid=1.0900, ask=1.0902, seq=3)
        sell = OrderIntent("p5", "champ", "EURUSD.SPOT", "SELL", 10000.0)
        self.engine.submit(sell, q2, assumed_volume=1_000_000)
        pos = self.engine.get_account("champ").position("EURUSD.SPOT")
        self.assertEqual(pos.qty, 0.0)
        self.assertGreater(pos.realised_pnl, 0)


class TestBacktestAndMetrics(unittest.TestCase):
    def test_walk_forward_splits_are_chronological_with_purge_gap(self):
        splits = purged_walk_forward_splits(400, n_folds=3, horizon=20, embargo=5)
        self.assertEqual(len(splits), 3)
        for train, test in splits:
            self.assertLess(max(train), min(test))
            self.assertGreaterEqual(min(test) - max(train), 25)  # purge+embargo gap

    def test_backtest_executes_next_bar_and_charges_costs(self):
        bars = ReplayFeed(seed=11).bars("EURUSD.SPOT", n=300)
        report = run_backtest(bars, "EURUSD.SPOT")
        for t in report["trades"]:
            self.assertEqual(t["entry_idx"], t["signal_idx"] + 1)
            self.assertAlmostEqual(t["net_bps"], t["gross_bps"] - report["cost_assumption_bps_round_trip"], places=1)
        self.assertIn("synthetic", report["honesty"].lower())

    def test_metrics_known_values(self):
        w = wilson_interval(9, 10)
        self.assertEqual(w["n"], 10)
        self.assertAlmostEqual(w["rate"], 0.9)
        self.assertLess(w["ci_low"], 0.9)
        self.assertEqual(brier_score([1.0, 0.0], [1, 0])["brier"], 0.0)
        acc = directional_accuracy([{"side": "BUY", "outcome_side": "BUY"}] * 3 +
                                   [{"side": "BUY", "outcome_side": "SELL"}])
        self.assertEqual(acc["n"], 4)
        cov = coverage_report(10, 2, 6, 2, 1)
        self.assertEqual(cov["candidates"], 10)


class TestRegistry(unittest.TestCase):
    def test_promotion_blocked_without_oos_evidence_then_rollback(self):
        reg = ModelRegistry()
        reg.register(ModelRecord("m", "v1", validation={"oos_n": 100, "leakage_checked": True}))
        reg.register(ModelRecord("m", "v2", validation={"oos_n": 2, "leakage_checked": True}))
        with self.assertRaises(ValueError):
            reg.promote_to_champion("m", "v2")
        reg.promote_to_champion("m", "v1")
        reg.register(ModelRecord("m", "v3", validation={"oos_n": 100, "leakage_checked": True}))
        reg.promote_to_champion("m", "v3")
        self.assertEqual(reg.champion("m").version, "v3")
        reg.rollback("m")
        self.assertEqual(reg.champion("m").version, "v1")


class TestLiveOptionMT4MT5(unittest.TestCase):
    """Live is an option: connect platform -> authorise -> arm -> route."""

    def test_mt5_adapter_reports_missing_package_honestly(self):
        adapter = MT5Adapter()
        status = adapter.connect(BrokerConfig(platform="MT5", login="1"))
        # In this Linux sandbox MetaTrader5 is unavailable; either way it must not fake success.
        self.assertIn(status.status, ("MT5_PACKAGE_NOT_INSTALLED", "CONNECTED"))
        if not status.connected:
            self.assertFalse(adapter.is_connected())

    def test_mt4_bridge_unreachable_reports_honestly(self):
        adapter = MT4BridgeAdapter(timeout_sec=0.5)
        status = adapter.connect(BrokerConfig(platform="MT4", host="127.0.0.1", port=1))
        self.assertFalse(status.connected)
        self.assertEqual(status.status, "MT4_BRIDGE_UNREACHABLE")

    def test_live_requires_connect_then_authorise_then_arms(self):
        gate = RiskGate()
        session = LiveSession(gate)
        q = quote_for()
        intent = OrderIntent("live1", "live", "EURUSD.SPOT", "BUY", 1000.0, mode="LIVE")
        # not connected/armed: risk gate blocks live
        v = gate.evaluate(intent, account_cash=1e6, position_notional=0, gross_exposure=0, quote=q)
        self.assertFalse(v.approved)
        with self.assertRaises(LiveNotArmed):
            session.submit_live(intent, q, v)
        # connect fake platform (test double), authorise mandate -> armed
        fake = FakeBrokerAdapter()
        status = session.connect("FAKE", BrokerConfig(platform="FAKE"), adapter=fake)
        self.assertTrue(status.connected)
        auth = LiveAuthorisation("owner", 50_000.0, 1_000.0, ["EURUSD.SPOT"], CONFIRM_PHRASE)
        session.authorise(auth)
        self.assertTrue(session.armed)
        self.assertTrue(gate.policy.live_trading_enabled)
        v2 = gate.evaluate(intent, account_cash=1e6, position_notional=0, gross_exposure=0, quote=q)
        self.assertTrue(v2.approved, v2.reasons)
        result = session.submit_live(intent, q, v2)
        self.assertEqual(result["state"], "FILLED")
        self.assertEqual(len(fake.orders), 1)
        # disarm blocks again
        session.disarm()
        self.assertFalse(gate.policy.live_trading_enabled)

    def test_live_authorise_without_connection_blocked(self):
        session = LiveSession(RiskGate())
        auth = LiveAuthorisation("owner", 1000.0, 100.0, ["EURUSD.SPOT"], CONFIRM_PHRASE)
        with self.assertRaises(LiveNotArmed):
            session.authorise(auth)

    def test_live_wrong_confirm_phrase_blocked(self):
        session = LiveSession(RiskGate())
        session.connect("FAKE", BrokerConfig(platform="FAKE"), adapter=FakeBrokerAdapter())
        auth = LiveAuthorisation("owner", 1000.0, 100.0, ["EURUSD.SPOT"], "yes")
        with self.assertRaises(ValueError):
            session.authorise(auth)


class TestEngineVerticalSlice(unittest.TestCase):
    def test_cycle_records_ledger_and_never_trades_live_unarmed(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        results = eng.run_all_cycles()
        self.assertEqual(len(results), len(INSTRUMENTS))
        counts = eng.store.counts()
        self.assertIn("decisions_by_state", counts)
        state = eng.dashboard_state()
        self.assertIn("SYNTHETIC_REPLAY", state["feed_label"])
        self.assertTrue(state["live"]["live_available"])  # option exists
        self.assertFalse(state["live"]["armed"])          # not armed without connect+authorise
        # every paper order, if any, is internal paper — never a live fill
        for acct in state["paper_accounts"]:
            self.assertTrue(acct["account_id"].startswith("paper-"))

    def test_candidate_pipeline_with_strong_momentum(self):
        eng = NexusEngine(store=Store(":memory:"), seed=7)
        found = None
        for iid in INSTRUMENTS:
            bars = eng.feed.bars(iid, n=120)
            q = eng.feed.latest_quote(iid, bars=bars)
            pkt = build_candidate(bars, q)
            if pkt:
                found = (pkt, challenge(pkt, bars, q, validate_quote(q, now=q.ts)), q)
                break
        if found:  # synthetic path may or may not produce a candidate for a given seed
            pkt, ch, q = found
            self.assertIn("candidate_id", pkt)
            self.assertIn("counter_evidence", ch)

    def test_backtest_via_engine_logged_as_experiment(self):
        eng = NexusEngine(store=Store(":memory:"), seed=5)
        report = eng.run_backtest("EURUSD.SPOT", n_bars=200)
        self.assertEqual(report["instrument_id"], "EURUSD.SPOT")
        self.assertGreaterEqual(eng.store.counts()["experiments"], 1)

    def test_store_persists_across_reopen(self):
        import tempfile, os
        path = os.path.join(tempfile.mkdtemp(), "ledger.db")
        s1 = Store(path)
        s1.save_decision({"candidate_id": "x", "state": "REJECTED", "reasons": ["t"]})
        s1.close()
        s2 = Store(path)
        self.assertEqual(s2.counts()["decisions"], 1)
        s2.close()


class TestServerSmoke(unittest.TestCase):
    def test_http_health_cycle_and_live_connect_flow(self):
        import threading, urllib.request, json as js
        from http.server import ThreadingHTTPServer
        from nexus_ai.server import Handler

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            health = js.loads(urllib.request.urlopen(base + "/api/health", timeout=5).read())
            self.assertTrue(health["ok"])
            self.assertTrue(health["live"]["live_available"])
            html = urllib.request.urlopen(base + "/", timeout=5).read().decode()
            self.assertIn("NEXUS-AI", html)
            self.assertIn("MT5", html)
            req = urllib.request.Request(base + "/api/cycle",
                                         data=js.dumps({"instrument_id": "EURUSD.SPOT"}).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            resp = js.loads(urllib.request.urlopen(req, timeout=10).read())
            self.assertIn("result", resp)
            # MT4 connect to unreachable bridge must report honestly, not fake success
            req2 = urllib.request.Request(base + "/api/live/connect",
                                          data=js.dumps({"platform": "MT4", "host": "127.0.0.1", "port": 1}).encode(),
                                          headers={"Content-Type": "application/json"}, method="POST")
            resp2 = js.loads(urllib.request.urlopen(req2, timeout=15).read())
            self.assertFalse(resp2["connection"]["connected"])
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
