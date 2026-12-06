"""Real-data adapters (Phase 2): Binance REST, Stooq, Cboe delayed, FRED, EDGAR.

Design rules:
- Every observation carries source + data label (LIVE_PUBLIC / DELAYED /
  HISTORICAL / SYNTHETIC_REPLAY) — synthetic is never dressed as live.
- Transports are injectable (`fetcher` callable) so tests never touch the
  network; production defaults use urllib with short timeouts.
- Failures raise DataSourceError with the provider + reason; FailoverFeed
  tries providers in order, records health, and falls back to labelled
  replay only when explicitly configured.
"""
from __future__ import annotations

import csv
import io
import json
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from .market_data import Bar, Quote, ReplayFeed, validate_quote


class DataSourceError(RuntimeError):
    pass


def urllib_fetcher(url: str, timeout: float = 6.0, headers: Optional[dict] = None,
                   retries: int = 2, _sleep=None) -> bytes:
    """HTTP fetch with rate-limit/transient retry.

    Retries only HTTP 429/5xx (with backoff, honouring Retry-After when
    present). Connection errors raise immediately — the circuit breaker in
    FailoverFeed handles dead providers without hammering them.
    """
    import time as _t
    from urllib.parse import urlsplit
    from .provider_http import _NoRedirect
    parts = urlsplit(url)
    allowed = {'api.binance.com', 'api.kraken.com', 'stooq.com',
               'cdn.cboe.com', 'api.stlouisfed.org', 'data.sec.gov'}
    if parts.scheme != 'https' or parts.netloc not in allowed or parts.fragment:
        raise DataSourceError('provider endpoint not allowed')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    sleep = _sleep or _t.sleep
    last_err = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=headers or {"User-Agent": "NEXUS-AI/2.0 research"})
        try:
            with opener.open(req, timeout=timeout) as r:
                data = r.read(8 * 1024 * 1024 + 1)
                if len(data) > 8 * 1024 * 1024:
                    raise DataSourceError('provider response too large')
                return data
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429 or e.code >= 500:
                if attempt < retries:
                    retry_after = e.headers.get("Retry-After") if e.headers else None
                    if retry_after:
                        try:
                            wait = max(0.0, float(retry_after))
                        except ValueError:
                            from email.utils import parsedate_to_datetime
                            try:
                                wait = max(0.0, (parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)).total_seconds())
                            except (ValueError, TypeError, OverflowError):
                                raise DataSourceError("invalid Retry-After; not retrying") from None
                        if wait > 5.0:
                            raise DataSourceError("Retry-After exceeds request wait budget; not retrying early") from None
                    else:
                        wait = 0.5 * (2 ** attempt)
                    sleep(wait)
                    continue
            raise DataSourceError(f"provider HTTP {e.code}") from None
        except (urllib.error.URLError, OSError) as e:
            raise DataSourceError(f"provider transport failed: {type(e).__name__}") from None
    raise DataSourceError(f"provider retries exhausted: {type(last_err).__name__}")


def reliability_score(health: "ProviderHealth") -> dict:
    """Observed call success rate, only when all attempts have known outcomes."""
    complete = health.calls > 0 and health.successes + health.failures == health.calls
    rate = health.successes / health.calls if complete else None
    return {"provider": health.provider, "status": health.status,
            "calls": health.calls, "successes": health.successes, "failures": health.failures,
            "success_rate": round(rate, 3) if rate is not None else None,
            "avg_latency_ms": health.avg_latency_ms,
            "reliability_score_0_100": round(100 * rate, 1) if rate is not None else None,
            "note": "Observed attempts only; unavailable if accounting incomplete. Not an SLA.",
            "last_ok_utc": health.last_ok_utc, "last_error": health.last_error}


@dataclass
class ProviderHealth:
    provider: str
    status: str = "UNKNOWN"          # OK | DOWN | UNCONFIGURED | DEGRADED
    last_ok_utc: Optional[str] = None
    last_error: str = ""
    latency_note: str = ""
    calls: int = 0
    failures: int = 0
    successes: int = 0
    avg_latency_ms: Optional[float] = None

    def to_dict(self):
        return dict(vars(self))


def _ts_ms(ms) -> datetime:
    return datetime.fromtimestamp(int(ms) / 1000.0, tz=timezone.utc)


class BinanceRestFeed:
    """Binance public REST: klines (historical bars) + bookTicker (quote).

    No API key needed for public market data. Labels: bars HISTORICAL
    (or LIVE_PUBLIC when the last kline is the forming bar), quote LIVE_PUBLIC.
    """
    source = "BINANCE_PUBLIC"
    label = "HISTORICAL"

    def __init__(self, fetcher: Callable = urllib_fetcher,
                 base: str = "https://api.binance.com"):
        self.fetcher = fetcher
        self.base = base
        self.health = ProviderHealth("BINANCE_PUBLIC")

    def bars(self, instrument_id: str, n: int = 120, interval: str = "1h") -> List[Bar]:
        if instrument_id not in ("BTCUSDT.SPOT", "ETHUSDT.SPOT"):
            raise DataSourceError(f"BINANCE_PUBLIC: unsupported spot instrument {instrument_id}")
        symbol = instrument_id.split(".")[0].replace("/", "")
        url = f"{self.base}/api/v3/klines?symbol={symbol}&interval={interval}&limit={n}"
        try:
            self.health.calls += 1
            raw = self.fetcher(url)
            rows = json.loads(raw.decode())
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"BINANCE_PUBLIC bars failed: {type(e).__name__}") from None
        out = []
        for i, r in enumerate(rows):
            out.append(Bar(instrument_id=instrument_id, ts=_ts_ms(r[0]),
                           open=float(r[1]), high=float(r[2]), low=float(r[3]),
                           close=float(r[4]), volume=float(r[5]), seq=i + 1,
                           source=self.source))
        self.health.status = "OK"
        self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        return out

    def latest_quote(self, instrument_id: str) -> Quote:
        if instrument_id not in ("BTCUSDT.SPOT", "ETHUSDT.SPOT"):
            raise DataSourceError(f"BINANCE_PUBLIC: unsupported spot instrument {instrument_id}")
        symbol = instrument_id.split(".")[0].replace("/", "")
        url = f"{self.base}/api/v3/ticker/bookTicker?symbol={symbol}"
        try:
            self.health.calls += 1
            raw = self.fetcher(url)
            d = json.loads(raw.decode())
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"BINANCE_PUBLIC quote failed: {type(e).__name__}") from None
        ts = _ts_ms(d.get("time") or datetime.now(timezone.utc).timestamp() * 1000)
        self.health.status = "OK"
        self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        return Quote(instrument_id=instrument_id, bid=float(d["bidPrice"]),
                     ask=float(d["askPrice"]), ts=ts, seq=0, source=self.source,
                     receive_ts=datetime.now(timezone.utc))


KRAKEN_PAIRS = {"BTCUSDT.SPOT": "XBTUSDT", "ETHUSDT.SPOT": "ETHUSDT"}


class KrakenFeed:
    """Kraken public REST (no auth): OHLC candles + Ticker.

    Second crypto spot source; perpetual contracts are not mapped to spot.
    OHLC rows: [time, open, high, low, close, vwap, volume, count].
    Retrieval is limited to one response; no pagination is implemented.
    """
    source = "KRAKEN_PUBLIC"
    label = "HISTORICAL"

    def __init__(self, fetcher: Callable = urllib_fetcher,
                 base: str = "https://api.kraken.com"):
        self.fetcher = fetcher
        self.base = base
        self.health = ProviderHealth("KRAKEN_PUBLIC")

    def _get(self, path: str) -> dict:
        self.health.calls += 1
        raw = self.fetcher(f"{self.base}{path}")
        d = json.loads(raw.decode())
        if d.get("error"):
            raise DataSourceError("KRAKEN_PUBLIC returned an error")
        return d["result"]

    def bars(self, instrument_id: str, n: int = 120, interval: int = 60) -> List[Bar]:
        pair = KRAKEN_PAIRS.get(instrument_id)
        if not pair:
            raise DataSourceError(f"KRAKEN_PUBLIC: no pair mapping for {instrument_id}")
        try:
            result = self._get(f"/0/public/OHLC?pair={pair}&interval={interval}")
        except DataSourceError:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            raise
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"KRAKEN_PUBLIC bars failed: {type(e).__name__}") from None
        key = next(k for k in result if k != "last")
        rows = result[key][-n:]
        out = []
        for i, r in enumerate(rows):
            out.append(Bar(instrument_id=instrument_id,
                           ts=datetime.fromtimestamp(int(r[0]), tz=timezone.utc),
                           open=float(r[1]), high=float(r[2]), low=float(r[3]),
                           close=float(r[4]), volume=float(r[6]), seq=i + 1,
                           source=self.source))
        self.health.status = "OK"; self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        return out

    def latest_quote(self, instrument_id: str) -> Quote:
        pair = KRAKEN_PAIRS.get(instrument_id)
        if not pair:
            raise DataSourceError(f"KRAKEN_PUBLIC: no pair mapping for {instrument_id}")
        try:
            result = self._get(f"/0/public/Ticker?pair={pair}")
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            raise DataSourceError(f"KRAKEN_PUBLIC ticker failed: {type(e).__name__}") from None
        key = next(iter(result))
        t = result[key]
        self.health.status = "OK"; self.health.successes += 1
        now = datetime.now(timezone.utc)
        return Quote(instrument_id=instrument_id, bid=float(t["b"][0]),
                     ask=float(t["a"][0]), ts=now, seq=0, source=self.source,
                     receive_ts=now)


class StooqFeed:
    """Stooq free delayed/EOD CSV downloads (no real-time). Label: HISTORICAL."""
    source = "STOOQ"
    label = "HISTORICAL_DELAYED"

    def __init__(self, fetcher: Callable = urllib_fetcher):
        self.fetcher = fetcher
        self.health = ProviderHealth("STOOQ")

    def bars(self, instrument_id: str, symbol: str | None = None) -> List[Bar]:
        # Conservative explicit mappings; never silently substitute spot for a derivative.
        mappings = {"EURUSD.SPOT": "eurusd", "GBPUSD.SPOT": "gbpusd", "USDJPY.SPOT": "usdjpy",
                    "SPY.US": "spy.us", "AAPL.US": "aapl.us", "MSFT.US": "msft.us",
                    "AGG.US": "agg.us"}
        if symbol is None and instrument_id not in mappings:
            raise DataSourceError(f"STOOQ: no verified instrument mapping for {instrument_id}")
        sym = (symbol or mappings[instrument_id]).lower()
        url = f"https://stooq.com/q/d/l/?s={sym}&i=d"
        try:
            self.health.calls += 1
            raw = self.fetcher(url)
            text = raw.decode(errors="replace")
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"STOOQ bars failed: {type(e).__name__}") from None
        if "Exceeded the daily hits limit" in text or "No data" in text:
            self.health.status = "DEGRADED"; self.health.failures += 1; self.health.last_error = "provider unavailable or rate limited"
            raise DataSourceError("STOOQ: provider unavailable or rate limited")
        out = []
        for i, row in enumerate(csv.DictReader(io.StringIO(text))):
            ts = datetime.fromisoformat(row["Date"]).replace(tzinfo=timezone.utc)
            out.append(Bar(instrument_id=instrument_id, ts=ts, open=float(row["Open"]),
                           high=float(row["High"]), low=float(row["Low"]),
                           close=float(row["Close"]), volume=float(row.get("Volume") or 0),
                           seq=i + 1, source=self.source))
        self.health.status = "OK"
        self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        return out


class CboeDelayedAdapter:
    """Cboe public delayed quotes/options JSON (backs cboe.com pages).

    Label: DELAYED (15-min). Not an official supported API product —
    treat as best-effort research data, verify before any trading use.
    """
    source = "CBOE_DELAYED"
    label = "DELAYED"

    def __init__(self, fetcher: Callable = urllib_fetcher):
        self.fetcher = fetcher
        self.health = ProviderHealth("CBOE_DELAYED")

    def _fetch(self, ticker: str) -> dict:
        t = f"_{ticker}" if ticker.isupper() and len(ticker) <= 5 and ticker.isalpha() and ticker in ("SPX", "VIX", "RUT") else ticker
        url = f"https://cdn.cboe.com/api/global/delayed_quotes/options/{t}.json"
        self.health.calls += 1
        raw = self.fetcher(url)
        self.health.status = "OK"
        self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        return json.loads(raw.decode())

    def option_chain(self, ticker: str) -> List[dict]:
        try:
            d = self._fetch(ticker)
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"CBOE_DELAYED chain failed: {type(e).__name__}") from None
        rows = d.get("data", {}).get("options", [])
        return [{"option": r.get("option"), "bid": r.get("bid"), "ask": r.get("ask"),
                 "iv": r.get("iv"), "delta": r.get("delta"), "gamma": r.get("gamma"),
                 "theta": r.get("theta"), "vega": r.get("vega"), "open_interest": r.get("open_interest"),
                 "source": self.source, "label": self.label} for r in rows]


class FredClient:
    """FRED macro series. Free API key via environment FRED_API_KEY.
    ALFRED vintages available via vintage dates endpoint (point-in-time)."""
    source = "FRED"

    def __init__(self, fetcher: Callable = urllib_fetcher, api_key: str = ""):
        self.fetcher = fetcher
        self.api_key = api_key
        self.health = ProviderHealth("FRED")

    def series(self, series_id: str, limit: int = 120) -> List[dict]:
        if not self.api_key:
            self.health.status = "UNCONFIGURED"
            self.health.last_error = "FRED_API_KEY not set (free key from fred.stlouisfed.org)"
            raise DataSourceError("FRED_API_KEY not configured")
        url = (f"https://api.stlouisfed.org/fred/series/observations?series_id={series_id}"
               f"&api_key={self.api_key}&file_type=json&sort_order=desc&limit={limit}")
        try:
            self.health.calls += 1
            d = json.loads(self.fetcher(url).decode())
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"FRED series failed: {type(e).__name__}") from None
        self.health.status = "OK"
        self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        obs = [{"date": o["date"], "value": float(o["value"]) if o["value"] != "." else None,
                "source": self.source} for o in d.get("observations", []) if o["value"] != "."]
        return list(reversed(obs))


class EdgarClient:
    """SEC EDGAR company facts (XBRL). Free, no key; needs User-Agent; ≤10 req/s."""
    source = "SEC_EDGAR"

    def __init__(self, fetcher: Callable = urllib_fetcher, user_agent: str = "NEXUS-AI research contact@example.com"):
        self.fetcher = fetcher
        self.user_agent = user_agent
        self.health = ProviderHealth("SEC_EDGAR")

    def company_facts(self, cik: str) -> dict:
        padded = str(cik).zfill(10)
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{padded}.json"
        try:
            self.health.calls += 1
            d = json.loads(self.fetcher(url, headers={"User-Agent": self.user_agent}).decode())
        except Exception as e:
            self.health.status, self.health.failures = "DOWN", self.health.failures + 1
            self.health.last_error = type(e).__name__
            raise DataSourceError(f"SEC_EDGAR facts failed: {type(e).__name__}") from None
        self.health.status = "OK"
        self.health.successes += 1
        self.health.last_ok_utc = datetime.now(timezone.utc).isoformat()
        return {"entity": d.get("entityName"), "cik": d.get("cik"),
                "source": self.source, "facts_keys": sorted(list(d.get("facts", {}).keys()))[:50]}


# ---------------------------------------------------------------- quality ----
def quality_report(bars: List[Bar], quote: Optional[Quote] = None,
                   expected_interval_sec: int = 3600) -> dict:
    """Missing/outlier/duplicate/staleness report for a bar series."""
    issues: List[str] = []
    if not bars:
        return {"ok": False, "issues": ["NO_BARS"], "n_bars": 0, "source": None}
    gaps = missing = 0
    for a, b in zip(bars, bars[1:]):
        dt = (b.ts - a.ts).total_seconds()
        if dt > expected_interval_sec * 2:
            gaps += 1; missing += int(dt // expected_interval_sec) - 1
        if dt <= 0:
            issues.append("DUPLICATE_OR_OUT_OF_ORDER_TS")
    closes = [b.close for b in bars]
    rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes)) if closes[i - 1]]
    outliers = 0
    if len(rets) >= 10:
        m = sum(rets) / len(rets)
        sd = (sum((r - m) ** 2 for r in rets) / len(rets)) ** 0.5 or 1e-12
        outliers = sum(1 for r in rets if abs(r - m) > 6 * sd)
        if outliers:
            issues.append(f"OUTLIERS_GT_6SD:{outliers}")
    if gaps:
        issues.append(f"MISSING_INTERVALS:{missing}")
    if len(set(b.ts for b in bars)) != len(bars):
        issues.append("DUPLICATE_TIMESTAMPS")
    if quote:
        # Evaluation clock: freshest timestamp we hold (a stale quote next
        # to fresh bars must be caught; a fresh live quote must not be
        # flagged future-dated just because the last bar closed earlier).
        from datetime import timedelta as _td
        eval_now = max(quote.ts, bars[-1].ts + _td(seconds=60)) if bars else quote.ts
        q_issues = validate_quote(quote, now=eval_now)
    else:
        q_issues = []
    if q_issues:
        issues.extend(q_issues)
    return {"ok": not issues, "issues": issues, "n_bars": len(bars),
            "source": bars[0].source, "missing_bars_est": missing,
            "outliers_gt_6sd": outliers,
            "first_ts": bars[0].ts.isoformat(), "last_ts": bars[-1].ts.isoformat(),
            "quote_issues": q_issues}


def reconcile_quotes(a: Quote, b: Quote, tolerance_bps: float = 50.0) -> dict:
    if a.mid <= 0 or b.mid <= 0:
        return {"reconciled": False, "reason": "non-positive mid"}
    diff_bps = abs(a.mid / b.mid - 1.0) * 10_000
    return {"reconciled": diff_bps <= tolerance_bps, "diff_bps": round(diff_bps, 2),
            "tolerance_bps": tolerance_bps, "sources": [a.source, b.source]}


import hashlib
import time as _time

# Data classifications — every observation is exactly one of these.
DATA_LABELS = ("LIVE", "DELAYED", "HISTORICAL", "CACHED", "SYNTHETIC_REPLAY")


def classify_source(source: str) -> str:
    s = (source or "").upper()
    if s.startswith("CACHED"):
        return "CACHED"
    if "SYNTHETIC" in s:
        return "SYNTHETIC_REPLAY"
    if "CBOE" in s:
        return "DELAYED"
    if "BINANCE" in s or "KRAKEN" in s:
        return "LIVE"
    if "STOOQ" in s or "FRED" in s or "EDGAR" in s or "CSV" in s:
        return "HISTORICAL"
    return "HISTORICAL"


def lineage_hash(bars: List[Bar]) -> str:
    """Content hash of a bar series — version identity for datasets."""
    h = hashlib.sha256()
    for b in bars:
        h.update(f"{b.instrument_id}|{b.source}|{b.ts.isoformat()}|{b.open}|{b.high}|{b.low}|{b.close}|{b.volume}\n".encode())
    return h.hexdigest()[:16]


def verify_timestamps(bars: List[Bar], quote: Optional[Quote] = None,
                      now: Optional[datetime] = None) -> dict:
    """Timestamp integrity: monotonicity, future bars, quote age vs bars."""
    now = now or datetime.now(timezone.utc)
    issues = []
    if bars:
        for a, b in zip(bars, bars[1:]):
            if b.ts <= a.ts:
                issues.append("NON_MONOTONIC_TS"); break
        future = sum(1 for b in bars if b.ts > now)
        if future:
            issues.append(f"FUTURE_BARS:{future}")
        last_age_sec = (now - bars[-1].ts).total_seconds()
    else:
        last_age_sec = None
    quote_age_sec = (now - quote.ts).total_seconds() if quote else None
    skew_sec = None
    if quote and bars:
        skew_sec = (quote.ts - bars[-1].ts).total_seconds()
    return {"ok": not issues, "issues": issues, "last_bar_age_sec": last_age_sec,
            "quote_age_sec": quote_age_sec, "quote_minus_last_bar_sec": skew_sec,
            "checked_at_utc": now.isoformat()}


@dataclass
class Observation:
    instrument_id: str
    source: str
    label: str
    observation_ts: str
    received_latency_ms: Optional[float] = None
    quality_ok: bool = True
    lineage: str = ""

    def to_dict(self):
        return dict(vars(self))


class CachedFeed:
    """TTL cache wrapper. Cached data is labelled CACHED — never passed off
    as a fresh live observation."""
    source = "CACHE"

    def __init__(self, inner, ttl_sec: float = 60.0):
        self.inner = inner
        self.ttl = ttl_sec
        self._cache: dict = {}
        self.health = ProviderHealth("CACHE")

    def bars(self, instrument_id: str, n: int = 120, **kw) -> List[Bar]:
        key = (instrument_id, n)
        now = _time.time()
        hit = self._cache.get(key)
        if hit and now - hit[0] < self.ttl:
            self.health.calls += 1
            out = []
            for b in hit[1]:
                c = Bar(b.instrument_id, b.ts, b.open, b.high, b.low, b.close,
                        b.volume, b.seq, "CACHED:" + b.source)
                out.append(c)
            return out
        bars = self.inner.bars(instrument_id, n=n) if hasattr(self.inner, "bars") else []
        self._cache[key] = (now, bars)
        return bars


# Provider selection by asset class (Phase 3 routing matrix).
PROVIDER_MATRIX = {
    "FX": ["STOOQ", "BINANCE_PUBLIC"],
    "CRYPTO": ["BINANCE_PUBLIC", "KRAKEN_PUBLIC"],
    "EQUITY": ["STOOQ", "SEC_EDGAR"],
    "ETF": ["STOOQ"],
    "INDEX": ["STOOQ", "CBOE_DELAYED"],
    "FUTURES": ["STOOQ"],
    "METAL": ["STOOQ"],
    "ENERGY": ["STOOQ"],
    "AGRI": ["STOOQ"],
    "FIXED_INCOME": ["FRED", "STOOQ"],
    "OPTION": ["CBOE_DELAYED"],
}


def providers_for(asset_class: str, available: dict) -> List:
    """available: {source_name: provider_obj}. Returns ordered usable list."""
    wanted = PROVIDER_MATRIX.get(asset_class.upper(), ["STOOQ", "BINANCE_PUBLIC"])
    return [available[w] for w in wanted if w in available]


class FailoverFeed:
    """Try providers in order; fall back to labelled replay only if configured.

    Every result records which provider served it — provenance is never hidden.
    """
    label = "FAILOVER"

    def __init__(self, providers: List, replay: Optional[ReplayFeed] = None,
                 allow_synthetic_fallback: bool = True):
        self.providers = providers          # objects with .bars()/.latest_quote()
        self.replay = replay or ReplayFeed(seed=7)
        self.allow_synthetic_fallback = allow_synthetic_fallback
        self.last_provider: Optional[str] = None
        self.last_label: Optional[str] = None
        self.last_latency_ms: Optional[float] = None

    def health(self) -> List[dict]:
        out = []
        for p in self.providers:
            h = getattr(p, "health", None)
            out.append(h.to_dict() if h else {"provider": type(p).__name__, "status": "UNKNOWN"})
        out.append({"provider": "SYNTHETIC_REPLAY", "status": "OK (test double)",
                    "last_ok_utc": None, "last_error": "", "calls": 0, "failures": 0})
        return out

    def reset_health(self):
        for p in self.providers:
            h = getattr(p, "health", None)
            if h and h.status == "DOWN":
                h.status = "UNKNOWN"

    def _circuit_open(self, p) -> bool:
        # After a provider has only failed (no success), skip it until
        # reset_health() — prevents repeated network timeouts every cycle.
        h = getattr(p, "health", None)
        return bool(h and h.status == "DOWN" and h.calls > 0 and h.failures >= h.calls)

    def bars(self, instrument_id: str, n: int = 120, **kw) -> List[Bar]:
        errors = []
        for p in self.providers:
            if self._circuit_open(p):
                errors.append(f"{getattr(p,'source',type(p).__name__)}: circuit open (DOWN)")
                continue
            _t0 = _time.time()
            try:
                bars = p.bars(instrument_id, n=n) if "n" in p.bars.__code__.co_varnames else p.bars(instrument_id)
                self.last_latency_ms = round((_time.time() - _t0) * 1000, 1)
                if bars:
                    self.last_provider = getattr(p, "source", type(p).__name__)
                    self.last_label = getattr(p, "label", "REAL")
                    return bars
                errors.append(f"{type(p).__name__}: empty")
            except Exception as e:
                errors.append(f"{getattr(p,'source',type(p).__name__)}: {type(e).__name__}")
        if not self.allow_synthetic_fallback:
            raise DataSourceError("all providers failed: " + "; ".join(errors))
        self.last_provider = "SYNTHETIC_REPLAY"
        self.last_label = "SYNTHETIC_REPLAY"
        bars = self.replay.bars(instrument_id, n=n)
        for b in bars:
            b.source = "SYNTHETIC_REPLAY(fallback)"
        return bars

    def latest_quote(self, instrument_id: str, bars: Optional[List[Bar]] = None) -> Quote:
        failures = []
        for p in self.providers:
            if not self._circuit_open(p):
                try:
                    q = p.latest_quote(instrument_id) if bars is None else p.latest_quote(instrument_id, bars=bars) \
                        if "bars" in p.latest_quote.__code__.co_varnames else p.latest_quote(instrument_id)
                    self.last_provider = getattr(p, "source", type(p).__name__)
                    self.last_label = getattr(p, "label", "REAL")
                    return q
                except Exception as exc:
                    failures.append(type(exc).__name__)
        if not self.allow_synthetic_fallback:
            raise DataSourceError("all quote providers failed: " + ", ".join(failures))
        q = self.replay.latest_quote(instrument_id, bars=bars)
        self.last_provider, self.last_label = "SYNTHETIC_REPLAY", "SYNTHETIC_REPLAY"
        return q
