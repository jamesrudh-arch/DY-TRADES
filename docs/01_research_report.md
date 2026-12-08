# NEXUS-AI — Research Report (Deliverable A)

Date: 5 December 2026 · Sources are primary/official where a product claim is made.
Unverified items are labelled as such. The uploaded blueprint is preserved at
`docs/blueprint_source.html` for traceability.

## 0. Confirmed requirements (extracted from the blueprint)

1. Opportunity-driven, never trade-driven: no quotas; `NO_TRADE` /
   `INSUFFICIENT_EVIDENCE` are first-class outcomes with recorded reasons.
2. Multi-asset foundation (FX, equities, indices/ETFs, crypto, commodities/
   energy, futures, options, fixed income) with asset-specific mechanics —
   enabled per instrument only after verified data rights + execution route.
3. Permanent internal paper engine (virtual accounts per cohort) distinct
   from historical backtests and from broker sandboxes.
4. Independent deterministic risk gate that AI/research cannot override.
5. Persistent ledgers: research, predictions, experiments, models, trades, audit.
6. iPhone-accessible PWA control centre; engine runs on a server, not the phone.
7. **Live trading is an option when a platform is connected** (user decision,
   5 Dec 2026): connect MT4/MT5 etc. → test connection → authorise a mandate
   → arm. Until connected+authorised, live orders cannot route; paper works
   with no connection. A paper pass alone never arms live.
8. The “99.9%” ambition is a set of separately measured metrics (prediction,
   calibration, coverage/precision, execution correctness, reliability, net
   P&L), each with sample size, interval, window and costs. No metric is
   claimed achieved in this slice.

## 1. Trading engines compared

| | NautilusTrader | QuantConnect LEAN | This slice (stdlib Python) |
|---|---|---|---|
| What it is | Rust-native, event-driven, multi-asset engine; same core for research/simulation/live; Python control plane | Open-source C# engine (Python/C# strategies), modular reality models (fees/fills/slippage/margin) | Modular Python services implementing the blueprint contracts directly |
| Licence | LGPL-3.0-only | Apache-2.0 (engine); cloud/data separate paid terms | MIT-style project code (see repo) |
| Asset classes | FX, equities, futures, options, crypto via adapters | Equities, options, futures, forex, CFD, crypto, indexes | Instrument master spans FX/ETF/crypto/futures/bond-ETF mechanics now; adapters plug in per venue |
| Backtest + paper | BacktestNode + sandbox/live nodes, nanosecond replay | Backtest + live/paper brokerages | Walk-forward lab + internal paper engine built here |
| Broker adapters | 18 integrations listed (incl. Interactive Brokers, Binance, Kraken…) | Brokerage matrix incl. IBKR, OANDA, Binance, Kraken, Alpaca… | MT5 official API + MT4 bridge EA implemented here; others via `BrokerAdapter` interface |
| Costs/limits | Free OSS; data/hosting extra. Requires Python ≥3.13 (2.0.0rc8 wheel) | Engine free; CLI/cloud/data tiers paid; local runs need Docker/.NET + own data | Zero dependencies; runs on Python 3.11 here |
| Fit verdict | **Recommended primary engine for Phase 2** on a Python 3.13+ host | Credible alternative; heavier ops, data entitlements to verify per broker | **Correct for Milestone 1**: proves contracts/vertical slice in this environment today |

Decision: ADR-001. Do not run two full engines in production; re-evaluate
NautilusTrader vs LEAN in a Phase-2 spike on a suitable host (see §7).

## 2. Backtesting / research tooling

- **VectorBT** — fast vectorised portfolio experiments. Useful for parameter
  sweeps, but its signal fills assume same-bar execution unless shifted, and
  it is not a substitute for event-level order/fill simulation. Not used in
  the slice; the lab here enforces next-bar execution explicitly.
- **scikit-learn / statsmodels / SciPy** — appropriate later for statistical
  models; not needed to prove the slice contracts. No ML model is claimed.
- **Validation method** — chronological walk-forward plus purged splits:
  purge training samples whose label window overlaps the test fold and add
  an embargo after test folds (López de Prado). Trial count is logged
  (multiple-testing control); reporting only the best run is prohibited
  by design in `store.counts()["experiments_run"]`.

## 3. Model lifecycle

- **MLflow Model Registry** — versioning, lineage, aliases (e.g. `champion`),
  tags. Adopt when real ML models exist. The slice implements the same
  contract (`nexus_ai/registry.py`): promotion requires out-of-sample
  evidence (n ≥ 30) and a recorded leakage check; rollback re-points the alias.

## 4. Market-data reality (free vs paid)

| Source | Gives | Limits |
|---|---|---|
| Binance public APIs / data.binance.vision | Real-time klines/trades/depth streams; free bulk historical archives | Exchange-specific (no consolidated tape); geo/terms apply; **unreachable from this sandbox** — adapter interface provided, not faked |
| Stooq | Free delayed/EOD CSV for equities, indices, FX, crypto, commodities | No real-time; API key + daily quota reported in 2026; verify current terms |
| FRED (St. Louis Fed) | 800k+ macro series, free API key | Macro only; publication lag; use ALFRED vintages for point-in-time correctness |
| SEC EDGAR | Free US filings/XBRL, no key (User-Agent required, ≤10 req/s) | Raw filings need parsing; US only |
| Exchange/broker feeds (IBKR, Databento, Polygon…) | Institutional real-time/depth/options | Paid + licences; per-venue rights must be verified |

Conclusion: there is no verified “free everything” stack. The slice uses a
deterministic **SYNTHETIC_REPLAY** feed, always labelled as such. A CSV
replay feed (`CsvBarFeed`) and a Binance adapter interface are provided for
real data on a host where access + rights are verified.

## 5. MT4 / MT5 — connecting a live platform

- **MT5**: official `MetaTrader5` Python package. Requires a Windows host
  with the MT5 terminal installed/logged in (demo first). Implemented in
  `nexus_ai/brokers.py::MT5Adapter` (`initialize`, `account_info`,
  `order_send`, `positions_get` reconciliation). In this Linux sandbox the
  package/terminal are unavailable, so connect honestly reports
  `MT5_PACKAGE_NOT_INSTALLED` — try it in the dashboard.
- **MT4**: no official Python API. Standard solution is a bridge Expert
  Advisor in the terminal speaking JSON over TCP. Implemented as
  `MT4BridgeAdapter` with a documented EA contract (docs/02 §9). Unreachable
  bridge → `MT4_BRIDGE_UNREACHABLE`, never a fake fill.
- Other platforms (IBKR, Binance, OANDA…) plug into the same
  `BrokerAdapter` interface; none is claimed connected until tested live.

## 6. Free vs paid cost matrix (honest)

| Item | Slice (today) | Production always-on |
|---|---|---|
| Software licences | $0 (stdlib Python) | $0 OSS (Nautilus/LEAN) to paid cloud tiers |
| Compute/hosting | This sandbox / local | VPS/cloud roughly $5–50/mo at small scale (verify at purchase) |
| Market data | $0 synthetic replay | $0 delayed/free tiers → paid real-time/depth per venue |
| Broker/exchange | $0 paper internal | Commissions/fees/funding per broker; demo accounts free |
| AI inference | $0 (no LLM in decision path) | Optional; deterministic core needs none |

## 7. Conflicts / corrections to the blueprint

1. **Engine timing**: blueprint implies NautilusTrader/LEAN evaluation first.
   NautilusTrader 2.x wheels need Python ≥3.13; this environment has 3.11
   and no MT5 terminal. Correction: build the contract-level slice now
   (stdlib), run the engine spike on a proper host as Phase 2. Consequence:
   no claim of Nautilus/LEAN parity yet.
2. **Live default**: blueprint says live disabled by default. User clarified
   live must be an option on connecting a platform. Implemented exactly so:
   connect → authorise → arm (docs/02 §8). Paper-only remains the state
   before any connection.
3. **99.9%**: retained as separate measured objectives; operational
   correctness (state machines, idempotency, reconciliation) is where very
   high reliability is testable now — and is what the test suite proves.
4. **Coverage**: options/fixed-income analytics (Greeks, duration) are
   represented in the instrument master but not modelled in the slice.

## 8. Sources

- NautilusTrader overview & GitHub (LGPL-3.0, Rust core, Python ≥3.13 wheels): https://nautilustrader.io/docs/latest/concepts/overview/ · https://github.com/nautechsystems/nautilus_trader
- QuantConnect LEAN (Apache-2.0; brokerage/asset matrix; CLI paid tiers): https://www.lean.io/ · https://www.quantconnect.com/brokerages
- Binance Spot API docs (public market-data endpoints, testnet): https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints
- MLflow Model Registry (versions, aliases, lineage): https://mlflow.org/docs/latest/ml/model-registry/
- Purged CV / embargo (López de Prado, *Advances in Financial Machine Learning*): purging removes label-overlap leakage; embargo adds a post-test buffer; trial-count controls remain necessary.
- FRED / SEC EDGAR / Stooq official sites (free-tier terms summarised in §4; re-verify before production use).
