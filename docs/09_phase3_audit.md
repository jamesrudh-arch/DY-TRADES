# Phase 3 — Audit of Phase 2 (2026-12-05)

Baseline verified: HEAD `858735a`, `python3 -m unittest discover -s tests` → **64 OK**.

| Area | Phase-2 state | Phase-3 gap → action |
|---|---|---|
| Data providers | Binance/Stooq/Cboe/FRED/EDGAR adapters, failover+circuit breaker, quality report | No per-asset provider routing, no latency measurement, no caching label, no lineage hash, observations not persisted → **Increment 1** |
| Disciplines | 8 disciplines, honest INSUFFICIENT | No confidence/limitations fields, thin technical/quant/news/sentiment, no anomaly/manipulation/correlation-breakdown/regime-transition → **Increment 2** |
| Models | Registry promotion (OOS n + leakage flag), metrics (Brier/Wilson) | No calibration error (ECE), Bayesian updating, leakage *audit*, regime performance, error analysis, strict promotion gate → **Increment 3** |
| Portfolio | Exposures, correlations, simple stress, margin, fit gate | No clusters, tail risk (ES), liquidity days, margin-call stress, scenarios, risk attribution → **Increment 4** |
| Lab/discovery | Sensitivity, regime split, cost stress, drift, 1 strategy family | No hypothesis discovery, no overfitting report, momentum only → **Increment 5** |
| Dashboard/API | Markets/portfolio/predictions/data/lab sections | No live-data monitoring (latency/labels), model performance, regime monitoring, experiment history, gate-by-gate explainability → **Increment 6** |
| Live option | MT4/MT5 connect→authorise→arm (Phase 1) | Phase-3 directive is paper-only: preserved untouched, not expanded, no real-money execution in Phase 3 |

Rules honoured throughout: paper-only operation in Phase 3, NO_TRADE valid,
no synthetic-as-live, no look-ahead, no self-promotion, risk controls unchanged.
