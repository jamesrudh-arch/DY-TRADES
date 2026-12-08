# Phase 4 — Phase-3 Audit & Staged Development Plan

Date: 2026-12-05 · Baseline: HEAD `1b8cde1`, branch `arena/74bfeb06-dy-trades`,
**91 tests OK** before any Phase-4 change. Paper-only throughout; MT4/MT5
preserved untouched (not expanded, per directive).

## Connectivity evidence (this sandbox, actual attempts)
```
api.binance.com/ping        -> 000 FAILED/BLOCKED
api.kraken.com/0/public/Time-> 000 FAILED/BLOCKED
stooq.com/q/d/l/            -> 000 FAILED/BLOCKED
cdn.cboe.com delayed quotes -> 000 FAILED/BLOCKED
```
Sandbox egress allows only github/pypi/npm. Therefore no live connection can
be proven here; Phase-4 real-data work is verified by (a) correct documented
API parsing with injected transports, (b) honest DOWN health + failover, and
(c) explicit instructions/evidence requirements for a hosted run. No live
claim will be made.

## Gap analysis (Phase-3 system vs Phase-4 programme)
| # | Area | Gap found in audit | Increment |
|---|---|---|---|
| 1 | Providers | Single crypto route (Binance); no reliability scoring; no 429/backoff handling; no dataset inventory | Kraken second crypto source, retry+rate-limit handling, reliability scorecards, dataset inventory endpoint |
| 2 | Historical data | No resampling, session filtering, split/roll adjustment, funding history, regime history | `historical.py` point-in-time dataset builder |
| 3 | Predictions | Payload lacks asset class/source/evidence/contributions/risk; resolution ignores outcome-data validity; no by-asset/horizon breakdowns | Enriched ledger + validity-checked resolution + breakdowns |
| 4 | Cross-asset | Pairwise corr + breakdown only; no significance, stability halves, contagion, named economic relationships | `cross_asset.py` relationship registry with Fisher-z CIs |
| 5 | Adversarial | Heuristic flags inside challenger; no explicit 10-question checklist | `adversarial.py` checklist wired into verification gate 9 |
| 6 | Autonomous research | Discovery = strategy families + lead-lag only; no anomaly-driven hypotheses or competing explanations | Scanner + competing-explanations engine |
| 7 | Portfolio | No crisis scenarios, gap risk, funding stress | Crisis/gap/funding stress suite (observed vs hypothetical labelled) |
| 8 | Strategy lab | No deflated Sharpe, PBO, rolling-OOS degradation monitor | Robustness module in `lab.py` |
| 9 | Promotion | Gate lacks multi-regime + cost-robustness requirements; no demotion path | Gate v2 + degradation demotion with alerts |
| 10 | Dashboard | Missing reliability scores, datasets, cross-asset, crises, promotion status, system health | New sections/endpoints |
| 11 | Deployment | No hosting/scheduling/cost analysis | `docs/13_phase4_deployment.md` |

## Staged plan (each: implement → tests → regression → fix)
1. Data infra hardening → 2. Historical datasets → 3. Prediction accountability
→ 4. Cross-asset engine → 5. Adversarial layer → 6. Autonomous research
→ 7. Portfolio crises → 8. Lab robustness (DSR/PBO) → 9. Promotion/demotion
→ 10. Dashboard/API/docs/deployment → full verification + commit.

## Follow-up safety findings (implementation review)

* The Phase-3 API exposed the live connect/authorise/order path. Merely not
  using it did not enforce the Phase-4 paper-only requirement. The Phase-4
  application must lock authorisation and submission at the session boundary;
  the existing broker implementation remains available as isolated legacy code.
* Phase-3 prediction resolution regenerated replay with a longer series and
  treated bar indices as outcomes regardless of elapsed wall time or original
  source. Therefore the 11 resolved predictions, ECE 0.298 and Brier 0.206
  quoted in `11_phase3_verification.md` are **invalidated**, not predictive
  evidence. Existing legacy resolution records must be excluded from metrics.
* The Phase-3 promotion mutation checks only an OOS count and a leakage flag;
  the separate calibration gate can be bypassed. Application promotion must
  remain disabled until the complete independent gate and human review exist.
* Provider symbol mappings require explicit verification; spot cannot stand in
  for USDT perpetuals or USD for USDT. Bar-open timestamps are not bar-close
  availability timestamps. Timestamp-indexed cross-asset data must not be
  aligned merely by taking equal-length tails.

The stage table is a roadmap, not a claim of completion. The implementation
report explicitly distinguishes built primitives, unverified behaviour, and
remaining work. No new third-party dependency was introduced.
