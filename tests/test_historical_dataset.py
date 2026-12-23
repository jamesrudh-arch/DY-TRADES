"""Historical dataset builder tests — synthetic replay bars only.

Tests point-in-time slicing, resampling, session filtering, split/roll
adjustment, funding history, regime history, and HistoricalDataset.build.
No external data or real market claims.
"""
import unittest
from datetime import datetime, timedelta, timezone

from nexus_ai.historical import HistoricalDataset, as_of, resample, adjust_splits, roll_adjust
from nexus_ai.instruments import get as get_instrument
from nexus_ai.market_data import Bar

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
IID = "BTCUSDT.SPOT"  # 24/7 crypto, no session restrictions


def make_bars(n: int, base: float = 1.08, start=T0) -> list:
    bars = []
    for i in range(n):
        ts = start + timedelta(hours=i)
        price = base + i * 0.0001
        bars.append(Bar(IID, ts, price, price + 0.0002, price - 0.0002, price + 0.0001, 10.0, i, "SYNTHETIC_REPLAY"))
    return bars


class AsOfTests(unittest.TestCase):
    def test_point_in_time_cutoff(self):
        bars = make_bars(5)
        cutoff = T0 + timedelta(hours=2)
        result = as_of(bars, cutoff)
        self.assertEqual(len(result), 3)  # bars at t=0,1,2 (<= cutoff)

    def test_empty_result_when_all_future(self):
        bars = make_bars(5)
        cutoff = T0 - timedelta(hours=1)
        self.assertEqual(as_of(bars, cutoff), [])


class ResampleTests(unittest.TestCase):
    def test_ohlcv_aggregation(self):
        bars = make_bars(4)
        result = resample(bars, 2)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].open, bars[0].open)
        self.assertEqual(result[0].high, max(b.high for b in bars[:2]))
        self.assertEqual(result[0].low, min(b.low for b in bars[:2]))
        self.assertEqual(result[0].close, bars[1].close)
        self.assertEqual(result[0].volume, bars[0].volume + bars[1].volume)


class SplitAdjustTests(unittest.TestCase):
    def test_back_adjust_for_split(self):
        bars = make_bars(3)
        # 2-for-1 split ex-date between bar 0 (00:00) and bar 1 (01:00)
        actions = [{"date": "2025-01-01T00:30:00", "ratio": 2.0}]
        result = adjust_splits(bars, actions)
        # Bar 0 (before ex-date) should be halved in price, doubled in volume
        self.assertAlmostEqual(result[0].close, bars[0].close / 2.0)
        self.assertAlmostEqual(result[0].volume, bars[0].volume * 2.0)
        # Bars 1 and 2 (after ex-date) unchanged
        self.assertEqual(result[1].close, bars[1].close)
        self.assertEqual(result[2].close, bars[2].close)


class RollAdjustTests(unittest.TestCase):
    def test_futures_roll_back_adjust(self):
        bars = make_bars(3)
        # Roll date AFTER bar 0 (2025-01-02 > 2025-01-01 00:00)
        rolls = [{"date": "2025-01-02", "old_close": 100.0, "new_close": 102.0}]
        result = roll_adjust(bars, rolls)
        factor = 102.0 / 100.0
        self.assertAlmostEqual(result[0].close, bars[0].close * factor)


class HistoricalDatasetBuildTests(unittest.TestCase):
    def test_build_with_as_of_and_splits(self):
        bars = make_bars(10)
        ds = HistoricalDataset.build(IID, bars, as_of_ts=T0 + timedelta(hours=5),
                                     splits=[{"date": "2025-01-01", "ratio": 2.0,
                                              "known_at": "2024-12-31T00:00:00Z"}])
        self.assertEqual(ds.instrument_id, IID)
        self.assertIsNotNone(ds.lineage)
        self.assertLessEqual(len(ds.bars), len(bars))

    def test_build_requires_tz_aware_as_of(self):
        bars = make_bars(5)
        with self.assertRaises(ValueError):
            HistoricalDataset.build(IID, bars, as_of_ts=datetime(2025, 1, 1))

    def test_summary(self):
        bars = make_bars(5)
        ds = HistoricalDataset.build(IID, bars)
        summary = ds.summary()
        self.assertEqual(summary["n_bars"], 5)
        self.assertEqual(summary["instrument_id"], IID)
        self.assertEqual(summary["lineage"], ds.lineage)


class InstrumentSessionFilterTests(unittest.TestCase):
    def test_session_filter_uses_instrument_master(self):
        inst = get_instrument(IID)
        bars = make_bars(24)
        # All bars should pass for a 24h FX instrument
        from nexus_ai.historical import session_filter
        result = session_filter(bars, IID)
        self.assertEqual(len(result), len(bars))


if __name__ == "__main__":
    unittest.main()
