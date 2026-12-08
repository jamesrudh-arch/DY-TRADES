"""Market-data gateway: canonical Quote/Bar types, data-quality validation,
and feed adapters.

Honesty rule (blueprint §4/§7): the feed used in this environment is a
deterministic SYNTHETIC REPLAY. It is never labelled live. A Binance public
adapter interface is provided for a host where outbound exchange access and
data rights are verified; it is not faked here.
"""
from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, List, Optional

from . import instruments as inst_mod


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Quote:
    instrument_id: str
    bid: float
    ask: float
    ts: datetime          # exchange/event time (UTC)
    seq: int              # per-instrument sequence
    source: str = "SYNTHETIC_REPLAY"
    receive_ts: Optional[datetime] = None

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0

    @property
    def spread_bps(self) -> float:
        m = self.mid
        return ((self.ask - self.bid) / m * 10_000.0) if m > 0 else float("inf")

    def to_dict(self):
        d = asdict(self)
        d["ts"] = self.ts.isoformat()
        d["receive_ts"] = (self.receive_ts.isoformat() if self.receive_ts else None)
        d["mid"] = self.mid
        d["spread_bps"] = self.spread_bps
        return d


@dataclass
class Bar:
    instrument_id: str
    ts: datetime          # bar open time (UTC)
    open: float
    high: float
    low: float
    close: float
    volume: float
    seq: int = 0
    source: str = "SYNTHETIC_REPLAY"

    def to_dict(self):
        d = asdict(self)
        d["ts"] = self.ts.isoformat()
        return d


def validate_quote(q: Quote, *, now: Optional[datetime] = None,
                   max_staleness_sec: float = 120.0,
                   prev_seq: Optional[int] = None) -> List[str]:
    """Return data-quality issue codes. Empty list = pass.

    Checks per blueprint §4 data-quality contract: crossed/impossible
    quotes, staleness, sequence integrity, spread sanity.
    """
    issues = []
    now = now or utcnow()
    def finite_price(value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
        try:
            return math.isfinite(value)
        except OverflowError:
            return False
    valid_prices = all(finite_price(v) for v in (q.bid, q.ask))
    if valid_prices:
        try:
            valid_prices = math.isfinite(q.mid) and math.isfinite(q.ask - q.bid)
        except OverflowError:
            valid_prices = False
    if not valid_prices:
        issues.append("INVALID_PRICE")
    else:
        if q.bid <= 0 or q.ask <= 0:
            issues.append("NON_POSITIVE_PRICE")
        if q.ask < q.bid:
            issues.append("CROSSED_QUOTE")
        if q.ask == q.bid:
            issues.append("ZERO_SPREAD_SUSPECT")
    if (not isinstance(q.ts, datetime) or q.ts.tzinfo is None or q.ts.utcoffset() is None or
        not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None):
        issues.append("INVALID_TIMESTAMP")
    else:
        age = (now - q.ts).total_seconds()
        if age > max_staleness_sec:
            issues.append("STALE_QUOTE")
        if age < -5.0:
            issues.append("FUTURE_TIMESTAMP")
    if prev_seq is not None:
        if q.seq == prev_seq:
            issues.append("DUPLICATE_SEQ")
        elif q.seq < prev_seq:
            issues.append("OUT_OF_ORDER_SEQ")
        elif q.seq > prev_seq + 1:
            issues.append("SEQUENCE_GAP")
    inst = inst_mod.INSTRUMENTS.get(q.instrument_id) if isinstance(q.instrument_id, str) else None
    if valid_prices and inst and q.mid > 0 and q.spread_bps > inst.max_spread_bps:
        issues.append("SPREAD_TOO_WIDE")
    return issues


class ReplayFeed:
    """Deterministic synthetic random-walk feed. Labelled SYNTHETIC_REPLAY.

    Same seed => same bars/quotes, so backtests and paper cycles are
    reproducible. This is a test double, NOT market data.
    """

    source = "SYNTHETIC_REPLAY"

    def __init__(self, seed: int = 7):
        self.seed = seed

    def bars(self, instrument_id: str, n: int = 120,
             start: Optional[datetime] = None,
             interval_sec: int = 3600) -> List[Bar]:
        inst = inst_mod.get(instrument_id)
        # Stable seed derivation (builtin hash() is randomised per process).
        import hashlib
        seed_int = int.from_bytes(hashlib.sha256(f"{self.seed}:{instrument_id}".encode()).digest(), "big")
        rng = random.Random(seed_int)
        start = start or (utcnow() - timedelta(seconds=interval_sec * n))
        price = inst.start_price
        vol = inst.volatility_bps / 10_000.0
        out = []
        for i in range(n):
            drift = 0.0
            # gentle sinusoidal regime so momentum candidates sometimes exist
            drift = math.sin(i / 18.0) * vol * 0.6
            ret = drift + rng.gauss(0.0, vol)
            o = price
            c = max(o * (1.0 + ret), inst.tick_size)
            h = max(o, c) * (1.0 + abs(rng.gauss(0, vol * 0.4)))
            l = min(o, c) * (1.0 - abs(rng.gauss(0, vol * 0.4)))
            volume = round(rng.uniform(500, 5000), 3)
            out.append(Bar(instrument_id=instrument_id,
                           ts=start + timedelta(seconds=interval_sec * i),
                           open=round(o, 8), high=round(h, 8), low=round(l, 8),
                           close=round(c, 8), volume=volume, seq=i + 1,
                           source=self.source))
            price = c
        return out

    def latest_quote(self, instrument_id: str, bars: Optional[List[Bar]] = None,
                     now: Optional[datetime] = None) -> Quote:
        inst = inst_mod.get(instrument_id)
        bars = bars or self.bars(instrument_id, n=60)
        last = bars[-1]
        half_spread_bps = max(inst.max_spread_bps * 0.15, 1.0) / 2.0
        mid = last.close
        bid = mid * (1.0 - half_spread_bps / 10_000.0)
        ask = mid * (1.0 + half_spread_bps / 10_000.0)
        ts = (now or last.ts + timedelta(seconds=60))
        return Quote(instrument_id=instrument_id, bid=round(bid, 8),
                     ask=round(ask, 8), ts=ts, seq=last.seq + 1,
                     source=self.source, receive_ts=ts)


class CsvBarFeed:
    """Replay bars from a CSV with columns ts,open,high,low,close,volume.

    Point-in-time rule: callers must only pass bars with ts <= decision time.
    """

    source = "CSV_REPLAY"

    def __init__(self, path: str | Path, instrument_id: str):
        self.path = Path(path)
        self.instrument_id = instrument_id

    def bars(self, upto: Optional[datetime] = None) -> List[Bar]:
        out = []
        with self.path.open(newline="") as f:
            for i, row in enumerate(csv.DictReader(f)):
                ts = datetime.fromisoformat(row["ts"].replace("Z", "+00:00"))
                if upto is not None and ts > upto:
                    continue
                out.append(Bar(instrument_id=self.instrument_id, ts=ts,
                               open=float(row["open"]), high=float(row["high"]),
                               low=float(row["low"]), close=float(row["close"]),
                               volume=float(row.get("volume") or 0.0),
                               seq=i + 1, source=self.source))
        out.sort(key=lambda b: b.ts)
        return out


class BinancePublicAdapter:
    """Interface stub for a real feed — deliberately NOT faked.

    On a host with verified outbound access + data rights, implement
    bars()/latest_quote() against Binance public REST/WebSocket market-data
    endpoints (klines, bookTicker) or data.binance.vision archives.
    In this sandbox outbound exchange access is blocked, so constructing
    quotes from it raises instead of fabricating data.
    """

    source = "BINANCE_PUBLIC_UNVERIFIED_IN_THIS_ENV"

    def bars(self, instrument_id: str, **kw) -> List[Bar]:
        raise NotImplementedError(
            "Binance public adapter not wired in this environment: outbound "
            "exchange access is unavailable here. Provide a CSV replay or run "
            "on a host with verified feed access + data rights. See "
            "docs/01_research_report.md §4.")
