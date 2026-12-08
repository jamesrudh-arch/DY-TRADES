# Phase 2 — Updated Architecture

```
                        ┌──────────────── iPhone PWA (static/) ────────────────┐
                        │ Overview · Live(MT4/MT5) · Risk · Paper · Markets   │
                        │ Research/Verification · Portfolio · Predictions     │
                        │ Data Centre · Strategy Lab · Audit/Decisions        │
                        └──────────────────────┬───────────────────────────────┘
                                               │ JSON API (rate-limited, token optional)
┌──────────────────────────────▼──────────────────────────────────────────────┐
│ server.py → NexusEngine                                                     │
│   data: FailoverFeed[BinanceRest | Stooq] → SYNTHETIC_REPLAY (labelled)     │
│         quality_report (missing/outlier/dup/stale) + reconcile_quotes       │
│   research: intelligence.py — TECHNICAL · QUANTITATIVE · FUNDAMENTAL ·      │
│             MACRO · NEWS · SENTIMENT · CROSS_ASSET · MICROSTRUCTURE         │
│   verification.py — 11 gates (eligibility→data→regime→disciplines→context→  │
│             quant→economics→liquidity→adversarial veto→portfolio→risk)     │
│   portfolio.py — exposures/correlations/stress/margin/sizing gate           │
│   execution: PaperEngine (market/limit/stop/stop-limit, latency, impact,    │
│             funding, financing, expiry) | LiveSession → MT5 / MT4 bridge    │
│   lab.py — sensitivity · regime split · cost stress · benchmark · drift     │
│   store.py — SQLite: candidates/decisions/orders/predictions(+resolution)/ │
│             experiments/regimes/incidents/snapshots/audit (append-only)     │
└──────────────────────────────────────────────────────────────────────────────┘
Side adapters: CboeDelayedAdapter (options chains, DELAYED), FredClient
(ALFRED vintages), EdgarClient (XBRL facts) — research inputs, labelled.
```

Key contracts preserved from Phase 1: decision states, risk-gate independence,
paper idempotency, live connect→authorise→arm (ADR-002). New: every discipline
report is stored inside the verification report; predictions are recorded
*before* outcomes and resolved afterwards (`resolve_predictions`, evaluation
only — resolutions never feed trading decisions in the same cycle).

## New API
`GET /api/markets` · `GET /api/portfolio` · `GET /api/predictions` ·
`GET /api/data/health` · `GET /api/lab?instrument_id=` · `GET /api/regimes` ·
`POST /api/cycle-v2` · `POST /api/predictions/resolve` · `POST /api/data/reset-health` · `POST /api/lab`
(Phase-1 endpoints unchanged.)
