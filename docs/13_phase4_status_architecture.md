# Phase 4 — implementation status, architecture and verification

**Status: partial foundation, not the completed Phase-4 platform.**
Baseline audit: `12_phase4_audit_and_plan.md`. No external dependency added;
Python 3.11 stdlib remains sufficient. `NO_TRADE` is valid. Execution sessions
are unconditionally locked paper-only during this phase; legacy broker adapter
code is retained but there is no application authorisation/submit opt-out.
Application model promotion is disabled pending the complete independent gate.

## Implemented paths and limitations

* Data: Binance and Kraken spot adapter parsing, a small explicit Stooq mapping,
  injected transports, limited HTTP retry, observational health counters,
  content lineage, cached-origin source, observation inventory and failover.
  Kraken/Binance spot are not routed as perpetuals. Historical candle results
  are not labelled live. A quote modelled from a bar is labelled derived and
  blocks qualification. Unsupported providers/instruments fall back to an
  explicitly labelled replay. Reliability is a simple process-local observed
  success fraction, not a provider SLA; incomplete counters yield no score.
  A circuit breaker may need manual reset; automatic network recovery is not
  yet implemented. The existing optional cache and provider routing need more
  integration, tests, persistent audit and operating experience.
* Historical: closed-bar point-in-time dataset slicing with declared interval;
  aggregation, sessions, split/roll transforms, funding and regime helpers.
  Actions after the cutoff or without a known-at timestamp are excluded when a
  cutoff is supplied. This is **not** a production historical database, a
  trading calendar or a survivorship-free universe. Resampled bar timestamps
  represent the last input bar's **open**, not final availability; consumers
  must still account for the input interval. Splits and rolls outside
  `HistoricalDataset.build(..., as_of_ts=...)` require caller diligence.
* Accountability: Phase-4 candidate records include instrument, asset class,
  source, time, horizon, directional probability proxy, evidence, disagreement
  and risk. Resolution requires explicitly supplied matching source/entry,
  exact contiguous future bars, valid OHLCV and a completed horizon. It never
  regenerates outcomes. The HTTP resolve action does not yet fetch or accept
  outcome bars, so it deliberately resolves nothing. Legacy records lacking
  traceable resolution fields are excluded from the application performance
  report. The raw ledger is preserved. Phase-1 candidate records remain sparse.
  Scoring groups include failure cases but precision/recall, independent OOS
  cohort verification and a calibrated forecasting model remain outstanding.
* Cross-asset: descriptive named hypotheses, exact interval alignment,
  first/second-half stability, Fisher intervals and coincident extremes. The
  API report is **synthetic replay only**; intervals rely on IID assumptions,
  are not adjusted for multiple testing or serial dependence, and no OOS
  repeatability, causality, lead-lag inference or market conclusion is proven.
* Adversarial checklist: ten explicit heuristic challenges attached to gate 9;
  material findings can veto, and contradictions are saved. This is not an
  independently trained model or proof of a priced-in event.
* Research: anomaly leads and competing explanatory hypotheses run on supplied
  bars, with no automatic strategy deployment. API demonstrations are synthetic;
  durable experiment design, external macro events and independent follow-up
  are still missing.
* Portfolio: hypothetical crisis shocks, approximate per-instrument absolute
  historical-move stress and funding stress supplement existing exposures, ES,
  liquidity and margin. Crisis vectors are stylised, not observed crisis
  histories. Gap uses close-to-close moves rather than actual overnight gaps;
  zero position count yields zero impact and is not proof of safety.
* Lab and promotion: existing sensitivity, cost stress, walk-forward and
  Phase-3 gate remain. Deflated Sharpe, PBO, comprehensive rolling OOS,
  multiple-testing correction, human signoff, independent validation and
  degradation demotion are **not implemented**. Phase-4 application promotion
  is disabled; existing seeded champion is an unvalidated incumbent alias.
* Dashboard: paper-only status plus buttons for inventory, reliability,
  synthetic research and stress; earlier sections remain. This is an interim
  dashboard, not the full requested responsive information architecture.

## Evidence and reports

* **Connection evidence:** actual attempts to Binance, Kraken, Stooq and Cboe
  returned `000 FAILED/BLOCKED` in the sandbox. Mocks do not prove connectivity.
  No real-market dataset has been verified. Provider terms, redistribution,
  retention, geographic access and required subscriptions must be checked with
  the provider before use; no legal entitlement is asserted.
* **Reliability/inventory:** with no successful data retrieval, no measured
  real-provider reliability score or verified external dataset inventory exists.
  `/api/data/reliability` and `/api/data/inventory` expose process observations,
  not an independently audited long-term coverage database.
* **Prediction validation:** no valid independent real-data OOS results exist.
  The older 11 replay 'resolutions' and their ECE/Brier have been invalidated;
  they were calculated from regenerated data, not observed future outcomes.
* **Cross-asset / adversarial / portfolio:** new APIs/tests exercise mechanics
  on labelled synthetic inputs. No market relationship, opportunity or crisis
  loss has been independently established. Empty paper books have zero scenario
  exposure. All heuristic outputs require further independent review.
* **Strategy robustness / promotion:** existing lab output is a demonstration,
  not robustness proof. Application promotion is intentionally unavailable.
* **Tests:** `python3 -m unittest discover -s tests` — 109 passed, including 18
  Phase-4 tests; older live-option assertions were updated to enforce the new
  mandatory paper-only boundary. Existing server tests emit socket ResourceWarnings.
* **Actual local API check:** GET `/api/health`, `/api/data/inventory`,
  `/api/data/reliability`, `/api/phase4/research`,
  `/api/phase4/portfolio-stress`, `/api/models/performance` → 200. Research
  and stress returned `SYNTHETIC_REPLAY`; live availability was false.
  POST `/api/live/authorise` and `/api/live/order` → 403 paper-only; POST
  `/api/predictions/resolve` → 200, zero resolutions without supplied bars.
  A BTCUSDT cycle returned REJECTED with `SYNTHETIC_REPLAY`. These are
  localhost checks of the running service, not provider connections.

## Recommended next work before claiming Phase 4 complete

1. Hosted, permissioned provider trials with auditable connection evidence,
   exact symbol mapping, exchange calendars, robust recovery and provenance.
2. Persistent append-only closed-bar history, scheduled acquisition, point-in-
   time corporate actions, economic vintage data and survivorship controls.
3. An independently sourced and scheduled outcome resolver, OOS cohort
   assignment and complete grouped precision/recall/calibration benchmarks.
4. Robust cross-asset alignment, multiple-testing-adjusted OOS studies and
   realistic observed crisis datasets; preserve all failed experiments.
5. PBO/deflated Sharpe with explicit assumptions, realistic trading frictions,
   independent manual approval, durable promotion records and demotion.
6. Authentication/authorization for **all** routes, TLS, CSRF/CORS controls,
   rate limits, hardened deployment, restart/backup recovery and accessibility.
7. Only then consider a Phase-5 pilot accumulating genuinely independent,
   permissioned market observations; keep it paper-only and do not claim skill
   until statistically adequate held-out results exist.
