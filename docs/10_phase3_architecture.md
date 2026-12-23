# Phase 3 — Architecture & Research Notes

Date: 2026-12-05 · Builds on docs/07 (Phase-2 architecture); all Phase-1/2
APIs and modules preserved. Phase 3 operates **paper-only** (the pre-existing
MT4/MT5 connect option is preserved untouched, not expanded; no real-money
execution was performed or claimed).

## Increment 1 — Real-data infrastructure (`real_data.py`, `store.py`, engine)
- **Provider routing matrix** per asset class (`PROVIDER_MATRIX`, `providers_for`):
  crypto→Binance first; bonds→FRED first; options→Cboe delayed; others→Stooq.
- **Data classification** on every observation: `LIVE | DELAYED | HISTORICAL |
  CACHED | SYNTHETIC_REPLAY` (`classify_source`, `CachedFeed` labels hits CACHED).
- **Latency**: FailoverFeed times provider calls (`last_latency_ms`).
- **Timestamp verification** (`verify_timestamps`): monotonicity, future bars,
  quote age, quote-vs-bar skew.
- **Lineage hashing** (`lineage_hash`): SHA-256 content hash per bar series —
  dataset version identity for reproducibility.
- **Observation ledger**: every v2 cycle persists
  `{instrument, source, label, provider, observation_ts, latency_ms, quality,
  timestamps, lineage, n_bars}` → `GET /api/data/observations`. Synthetic
  fallback is recorded as `SYNTHETIC_REPLAY(fallback)` — never hidden.

## Increment 2 — Advanced research (`intelligence.py`)
Every discipline now reports **confidence** (evidence strength, explicitly
*not* a calibrated probability) and **limitations**.
- TECHNICAL: swing support/resistance, breakout detection, multi-timeframe votes.
- QUANTITATIVE: EWMA volatility forecast (λ=0.94), latest-return anomaly (≥3σ),
  in-sample conditional probabilities (labelled), normal-approx p-value.
- FUNDAMENTAL: earnings yield, FCF yield, leverage guard (supplied inputs only).
- MACRO: transmission channels (real-rate sign, curve inversion), labelled qualitative.
- NEWS: keyword event classification (central bank / earnings / geopolitical /
  regulatory / macro data), significance proxy, reliability weighting.
- SENTIMENT: reliability assessment (sample size, source agreement, staleness discounts).
- CROSS_ASSET: correlation breakdown (recent-20 vs prior-40 shift ≥0.5 flagged).
- MICROSTRUCTURE: + `liquidity_and_activity` — Amihud illiquidity, volume z-score,
  abnormal-activity/manipulation-suspicion flags. Adversarial reviewer now
  treats anomalies and abnormal activity as material contradictions.
- `regime_transition`: current vs 20-bars-ago regime.

## Increment 3 — Model intelligence (`models_eval.py`, `registry.py`)
- **Calibration**: reliability bins, ECE/MCE (Guo et al. formulation).
- **Bayesian updating**: Beta(2,2) posterior over resolved OOS predictions.
- **Leakage audit**: empirical future-perturbation test (features at t invariant).
- **Regime performance + error analysis**: accuracy/Brier/ECE by regime;
  errors by instrument/regime; mean probability on errors vs hits (overconfidence detector).
- **Strict promotion gate** (`promotion_gate`, wired into the registry):
  requires ≥50 resolved OOS predictions, recorded leakage audit, ECE ≤ 0.10,
  and Brier beating the base-rate benchmark. Training performance never promotes.

## Increment 4 — Advanced portfolio (`portfolio.py`)
Correlation clusters (connected components at |ρ|≥0.7), historical VaR and
Expected Shortfall, days-to-liquidate at 20% participation, margin-call stress
(adverse-move loss vs cash), Euler-style risk attribution, unified
`advanced_portfolio_report` → `GET /api/portfolio/advanced`.

## Increment 5 — Strategy discovery (`discovery.py`, `backtest.py`)
Strategy families extended: momentum (default, unchanged), mean-reversion (RSI),
breakout (20-bar range) — all next-bar execution. Discovery generates testable
hypotheses per instrument×strategy plus cross-asset lead-lag relationships,
evaluates them (rejections kept), and reports overfitting via best-vs-neighbourhood
stability. Every evaluation is logged as an experiment (multiple-testing counter).

## Increment 6 — Dashboard/API (`server.py`, `static/index.html`)
New: Live Data Monitoring (observations table), Research Intelligence
(discipline stances/confidence + regime transition), Model Performance
(Brier/log-loss/ECE/gate reasons), Portfolio Risk advanced, Strategy Discovery.
New endpoints: `/api/data/observations`, `/api/models/performance`,
`/api/portfolio/advanced`, `/api/discovery`, `/api/research`.

## Research notes
Calibration: ECE weights each bin's |accuracy − confidence| by bin share [1](https://iclr-blogposts.github.io/2025/blog/calibration/);
values ≲0.02–0.05 are typically well calibrated at large n — our gate uses
0.10 with mandatory n reporting because small samples make ECE noisy.
ALFRED vintages remain the point-in-time macro source [1](https://fred.stlouisfed.org/docs/api/fred/alfred.html).
