# Phase 2 — Engineering Research Update (directive Phase 14)

Date: 2026-12-05. Primary sources preferred; unverified items labelled.

## Engines (carried from Phase 1, re-verified)
- **NautilusTrader** (LGPL-3.0): Rust-native event-driven core shared by
  backtest/sandbox/live; Python control plane. Current wheels need
  Python ≥3.13 — Phase-2 spike host requirement stands (ADR-001).
- **QuantConnect LEAN** (Apache-2.0 engine): broad brokerage matrix;
  cloud/data/CLI tiers are paid separately. Alternative if broker coverage
  (e.g. a specific MT5-style retail broker) dominates the decision.
- Verdict unchanged: neither runs in this sandbox (Python 3.11, Linux, no
  .NET/Docker stack, no exchange network). The modular slice keeps engine
  contracts (event/order/position states) so either can host strategies later.

## Real-data providers (implemented as adapters in `nexus_ai/real_data.py`)
| Provider | Access | Label used | Limits |
|---|---|---|---|
| Binance public REST | No key; klines + bookTicker | `LIVE_PUBLIC`/`HISTORICAL` | Venue-specific; geo terms; **blocked from this sandbox** (health=DOWN, circuit-breaker) |
| Stooq | Free delayed/EOD CSV; API key + daily quota in 2026 | `HISTORICAL_DELAYED` | No real-time; verify quota/terms before production |
| Cboe delayed JSON | Public unauthenticated endpoints backing cboe.com | `DELAYED` (~15 min) | Not a formally supported API product; chains incl. IV/Greeks fields; best-effort research only |
| FRED / ALFRED | Free API key | `HISTORICAL` (vintages point-in-time) | Macro only; ALFRED preserves release-time vintages — required for leakage-free macro features |
| SEC EDGAR | Free, no key, User-Agent, ≤10 req/s | `HISTORICAL` filings | US only; raw XBRL needs parsing/normalisation |

Options chains: Cboe delayed JSON is the implemented free route; official
paid routes (Cboe DataShop/LiveVol OAuth, Polygon/Massive, Schwab API with
account) are Phase-3 procurement decisions. No options strategy is claimed.

## ML / statistics / storage / registry (Phase-2 choices)
- Statistics: hand-rolled, dependency-free estimators (t-stat, autocorrelation,
  skew, Wilson intervals, Brier/log-loss) — auditable and sufficient for the
  lab; scikit-learn/statsmodels are drop-in later behind the same interfaces.
- Storage: SQLite ledgers (single-node) + JSON audit export (`scripts/backup.py`).
  Postgres/Timescale only when tick volume justifies it (costed in Phase 1).
- Model registry: in-house contract mirroring MLflow aliases (champion/
  challenger, lineage, promotion gate, rollback). MLflow adoption deferred
  until real model artifacts exist.
- Mobile: installable PWA (manifest + service worker), phone-independent backend.

## Licence summary
Project code: this repo. Runtime deps: **none** (stdlib). Optional live-host
dep: `MetaTrader5` (MetaQuotes terms; Windows only). Data licences remain
per-provider (above) — "free to fetch" ≠ redistribution/trading rights.
