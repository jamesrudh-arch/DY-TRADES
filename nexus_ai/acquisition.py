"""Explicit, paper-only historical acquisition worker (Phase 4B).

This worker never falls back to synthetic data. A successful fetch is not
independent proof of origin, entitlement, or dataset quality. Only explicitly
configured spot sources and hourly bars are supported. Restart uses the same
persistent archive; provider endpoints currently return a bounded latest
window, so gaps outside that window cannot be backfilled automatically.
"""
from __future__ import annotations

import argparse
import math
import signal
import threading
import time
from datetime import datetime, timedelta, timezone

from .history_store import HistoryStore
from .real_data import BinanceRestFeed, KrakenFeed

SUPPORTED_INSTRUMENTS = ("BTCUSDT.SPOT", "ETHUSDT.SPOT")
INTERVAL_SECONDS = 3600


class ClockDiscontinuity(RuntimeError):
    """Wall clock moved inconsistently with monotonic time during acquisition."""


class AcquisitionWorker:
    def __init__(self, store: HistoryStore, providers: list, instruments: list,
                 *, n_bars: int = 120, clock=None, monotonic=None,
                 resolve_after_acquisition: bool = False):
        if not providers or not instruments:
            raise ValueError("at least one provider and instrument required")
        if len(instruments) != len(set(instruments)) or any(i not in SUPPORTED_INSTRUMENTS for i in instruments):
            raise ValueError("unsupported or duplicate instrument")
        sources = [getattr(p, "source", "") for p in providers]
        if len(set(sources)) != len(sources) or any(not s or "SYNTHETIC" in s.upper() for s in sources):
            raise ValueError("unique non-synthetic provider identities required")
        if not 1 <= n_bars <= 720:
            raise ValueError("n_bars must be in 1..720")
        self.store, self.providers, self.instruments = store, providers, instruments
        self.n_bars = n_bars
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.monotonic = monotonic or time.monotonic
        self.clock_fault = False
        self._clock_last = None
        self._clock_anchor = None
        self.resolve_after_acquisition = resolve_after_acquisition
        self.last_resolution = None
        self._resolution_cursor = 0

    def _clock_sample(self):
        """Compare every sampled wall time to monotonic time, across cycles.

        This only detects observed discontinuities; it cannot authenticate UTC,
        survive process restart, or catch a jump that reverses between samples.
        """
        try:
            wall, tick = self.clock(), self.monotonic()
            if not isinstance(wall, datetime) or wall.tzinfo is None or wall.utcoffset() is None:
                raise ValueError('naive or invalid clock')
            wall = wall.astimezone(timezone.utc)
            tick = float(tick)
            if not math.isfinite(tick):
                raise ValueError('invalid monotonic clock')
            if self._clock_last is not None:
                previous_wall, previous_tick = self._clock_last
                elapsed = tick - previous_tick
                if elapsed < 0 or not math.isfinite(elapsed) or abs((wall-previous_wall).total_seconds()-elapsed) > 5.0:
                    raise ValueError('wall and monotonic elapsed time differ')
            if self._clock_anchor is None:
                self._clock_anchor = wall, tick
            anchor_wall, anchor_tick = self._clock_anchor
            if abs((wall-anchor_wall).total_seconds()-(tick-anchor_tick)) > 5.0:
                raise ValueError('accumulated wall and monotonic drift')
            self._clock_last = wall, tick
            return wall
        except Exception:
            raise ClockDiscontinuity('clock sample unavailable or discontinuous') from None

    def checked_time(self):
        """Sample the worker clock and latch on detected discontinuity."""
        if self.clock_fault:
            raise ClockDiscontinuity('clock fault latched')
        try:
            return self._clock_sample()
        except ClockDiscontinuity:
            self.clock_fault = True
            raise

    def _fetch_checked(self, provider, instrument_id, attempted_sources):
        """Check before and after the provider call, including failed calls."""
        self._clock_sample()
        attempted_sources.append(provider.source)
        try:
            bars = provider.bars(instrument_id, n=self.n_bars)
        finally:
            end = self._clock_sample()
        return bars, end

    def run_once(self) -> list:
        """Try providers in order per instrument; retry failed providers next run.

        No retry loop inside a cycle (provider HTTP retries may still apply).
        A malformed response, source mismatch, data conflict or no completed
        candles counts as failure; fallback tries the next independent source.
        """
        results = []
        self.last_resolution = None
        for iid in self.instruments:
            result = {"instrument_id": iid, "status": "FAILED", "attempted_sources": []}
            if self.clock_fault:
                result["reason"] = "CLOCK_DISCONTINUITY"
                results.append(result)
                continue
            for provider in self.providers:
                source = provider.source
                try:
                    bars, received = self._fetch_checked(provider, iid, result["attempted_sources"])
                    # Discard forming candles, but reject invalid/mixed sources;
                    # a provider's malformed timestamp must not be ignored.
                    for bar in bars:
                        if bar.ts.tzinfo is None or bar.ts.utcoffset() is None:
                            raise ValueError("naive provider timestamp")
                        if bar.instrument_id != iid or bar.source != source:
                            raise ValueError("provider identity mismatch")
                        if bar.ts > received:
                            raise ValueError("future provider bar")
                    closed = [bar for bar in bars if bar.ts + timedelta(seconds=INTERVAL_SECONDS) <= received]
                    saved = self.store.append_bars(iid, source, INTERVAL_SECONDS, closed,
                                                   classification="HISTORICAL", received_at=received)
                    result.update({"status": "OK", "source": source, **saved})
                    break
                except ClockDiscontinuity:
                    self.clock_fault = True
                    result["reason"] = "CLOCK_DISCONTINUITY"
                    self.store.record_attempt(iid, source, INTERVAL_SECONDS, "FAILED", "CLOCK_DISCONTINUITY")
                    break
                except Exception as exc:
                    # Don't persist exception text: provider errors may contain
                    # credentials or URLs. The status is not an uptime SLA.
                    self.store.record_attempt(iid, source, INTERVAL_SECONDS, "FAILED",
                                              f"{type(exc).__name__}: acquisition or validation failed")
            results.append(result)
        if self.resolve_after_acquisition and not self.clock_fault:
            from .accountability import PredictionLedger
            try:
                resolution_time = self._clock_sample()
            except ClockDiscontinuity:
                self.clock_fault = True
                for result in results:
                    result['status'] = 'FAILED'
                    result['reason'] = 'CLOCK_DISCONTINUITY_AFTER_ACQUISITION'
            else:
                self.last_resolution = PredictionLedger(self.store).resolve_pending(now=resolution_time, after_rowid=self._resolution_cursor)
                self._resolution_cursor = self.last_resolution['next_rowid']
        return results

    def run_forever(self, stop: threading.Event, period_seconds: float):
        if period_seconds < 60:
            raise ValueError("poll period must be at least 60 seconds")
        while not stop.is_set():
            self.run_once()
            if self.clock_fault:
                return False
            stop.wait(period_seconds)
        return True


def main():
    parser = argparse.ArgumentParser(description="Collect supported hourly spot bars to a persistent SQLite archive")
    parser.add_argument("--db", required=True, help="persistent SQLite file (never :memory:)")
    parser.add_argument("--provider", action="append", choices=("binance", "kraken"), required=True)
    parser.add_argument("--instrument", action="append", choices=SUPPORTED_INSTRUMENTS, required=True)
    parser.add_argument("--period-seconds", type=int, default=3600)
    parser.add_argument("--bars", type=int, default=120)
    parser.add_argument("--once", action="store_true", help="run one acquisition cycle and exit")
    parser.add_argument("--resolve-predictions", action="store_true", help="resolve open archive forecasts after each cycle")
    args = parser.parse_args()
    if args.db == ":memory:":
        parser.error("a persistent database path is required")
    if args.period_seconds < 60:
        parser.error("period-seconds must be at least 60")
    providers = [BinanceRestFeed() if p == "binance" else KrakenFeed() for p in args.provider]
    store = HistoryStore(args.db)
    try:
        worker = AcquisitionWorker(store, providers, args.instrument, n_bars=args.bars, resolve_after_acquisition=args.resolve_predictions)
        if args.once:
            import json
            results = worker.run_once()
            print(json.dumps(results))
            return 0 if all(r["status"] == "OK" for r in results) else 1
        stop = threading.Event()
        def shutdown(_sig, _frame): stop.set()
        signal.signal(signal.SIGINT, shutdown)
        signal.signal(signal.SIGTERM, shutdown)
        return 0 if worker.run_forever(stop, args.period_seconds) else 1
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
