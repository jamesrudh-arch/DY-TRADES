"""Walk-forward OOS evaluation tests for backtest.run_walk_forward.

Synthetic replay bars only — no real market edge is claimed.
OOS folds are still discovery data (same bar series, purge+embargo only).
"""
import unittest
from datetime import datetime, timedelta, timezone

from nexus_ai.backtest import run_walk_forward
from nexus_ai.market_data import Bar

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)


def make_bars(n: int, start: float = 100.0, iid: str = "BTCUSDT.SPOT") -> list:
    """Generate n hourly bars with a slight upward drift (deterministic)."""
    bars = []
    price = start
    for i in range(n):
        ts = T0 + timedelta(hours=i)
        price = start + i * 0.5  # steady drift up
        bars.append(Bar(iid, ts, price, price + 1.0, price - 1.0, price + 0.5, 10.0, i, "SYNTHETIC_REPLAY"))
    return bars


class WalkForwardTests(unittest.TestCase):
    def test_runs_folds_and_returns_aggregate(self):
        bars = make_bars(400)
        result = run_walk_forward(bars, "BTCUSDT.SPOT", n_folds=3)
        self.assertEqual(result["n_folds_run"], 3)
        self.assertEqual(len(result["oos_folds"]), 3)
        self.assertIsNotNone(result["aggregate"])
        self.assertEqual(result["instrument_id"], "BTCUSDT.SPOT")
        self.assertEqual(result["strategy"], "momentum")

    def test_folds_do_not_overlap_and_are_chronological(self):
        bars = make_bars(400)
        result = run_walk_forward(bars, "BTCUSDT.SPOT", n_folds=3)
        prev_end = -1
        for fold in result["oos_folds"]:
            self.assertGreater(fold["test_start_idx"], prev_end)
            prev_end = fold["test_end_idx"]
            self.assertGreater(fold["train_n"], 0)
            self.assertGreater(fold["test_n"], 0)
            self.assertEqual(fold["test_n"], fold["test_end_idx"] - fold["test_start_idx"] + 1)

    def test_insufficient_bars_returns_reason(self):
        bars = make_bars(10)
        result = run_walk_forward(bars, "BTCUSDT.SPOT", n_folds=3)
        self.assertEqual(result["oos_folds"], [])
        self.assertIsNone(result["aggregate"])
        self.assertEqual(result["reason"], "INSUFFICIENT_BARS_FOR_WALK_FORWARD")

    def test_folds_never_exceed_requested(self):
        bars = make_bars(40)
        result = run_walk_forward(bars, "BTCUSDT.SPOT", n_folds=3)
        self.assertLessEqual(len(result["oos_folds"]), 3)
        # Aggregate should exist when at least one fold ran
        if result["oos_folds"]:
            self.assertIsNotNone(result["aggregate"])

    def test_aggregate_has_all_fields(self):
        bars = make_bars(400)
        result = run_walk_forward(bars, "BTCUSDT.SPOT", n_folds=3)
        agg = result["aggregate"]
        required = {"n_oos_trades", "net_pnl", "win_rate", "expectancy_per_trade",
                    "profit_factor", "max_drawdown", "sharpe_approx"}
        self.assertTrue(required.issubset(set(agg)), f"missing: {required - set(agg)}")
        if agg["n_oos_trades"] > 0:
            self.assertIsInstance(agg["net_pnl"], float)
            self.assertIsInstance(agg["expectancy_per_trade"], float)
            self.assertIsInstance(agg["max_drawdown"], float)

    def test_honesty_label_present(self):
        bars = make_bars(400)
        result = run_walk_forward(bars, "BTCUSDT.SPOT", n_folds=3)
        self.assertIn("honesty", result)
        self.assertIn("discovery", result["honesty"].lower())
        self.assertIn("not independent", result["honesty"].lower())


if __name__ == "__main__":
    unittest.main()
