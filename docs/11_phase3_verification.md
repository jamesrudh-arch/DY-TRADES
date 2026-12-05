# Phase 3 — Verification Report & Remaining Limitations

> **Phase-4 correction:** the prediction-resolution method regenerated replay
> rather than verifying elapsed outcomes against the original observation.
> The 11 resolved forecasts and associated ECE/Brier figures below are
> invalid as evidence and are retained only as a record of the earlier report.
> See `12_phase4_audit_and_plan.md` and the Phase-4 implementation report.

Date: 2026-12-05 · Baseline: Phase-2 commit 858735a, 64 tests OK before changes.

## Results
| Check | Result |
|---|---|
| Full suite | **91 tests OK** (64 preserved + 27 Phase-3) |
| Phase-3 demo (seed=7, 20 instruments) | 1 paper order; 11 predictions resolved; **ECE 0.298, Brier 0.206** on the slice's uncalibrated probabilities; champion promotion gate **refuses** (OOS n=11<50, no leakage audit, ECE>0.10) |
| Discovery demo | 67 hypotheses tested, 39 supported-in-sample / 28 rejected **on synthetic bars** (methodology only — sinusoidal replay drift inflates support; not market evidence) |
| Server | cycle-v2 provenance (label/source/lineage), observations, model performance, research disciplines (9 reports with confidence), advanced portfolio, dashboard sections — curl-verified |

## Notable test-driven findings (gates working as designed)
1. Promotion gate refused constant-probability predictions (no edge over
   base-rate Brier) — correct; test data fixed to calibrated+discriminating.
2. Gate then refused discriminating-but-miscalibrated probabilities (ECE 0.28) — correct.
3. Phase-1 quirk fixed: champion alias was never set by the seed (champion()
   returned None); alias now set, validation fields honestly remain empty.
4. Empty-book tail-risk key inconsistency aligned (`var_pct`/`expected_shortfall_pct`).

## Provider connectivity — verified separately from mocks
Binance/Stooq remain **DOWN from this sandbox** (outbound exchange network
blocked; circuit-breaker engages, fallback labelled SYNTHETIC_REPLAY).
Adapter parsing is unit-tested with injected transports. **No live-data
claim is made.** Cache, routing, latency, lineage and timestamp layers are
tested locally.

## Remaining limitations
- Real-data adapters unproven against live networks; fundamentals/news/
  sentiment still need licensed point-in-time feeds to leave INSUFFICIENT_EVIDENCE.
- Probabilities remain uncalibrated transforms; ECE/Bayesian machinery exists
  but needs ≥50 (ideally ≫) resolved *real-data* OOS predictions to certify.
- Discovery/backtests run on synthetic replay here — support rates are
  methodology demonstrations, not edges. Survivorship/DST/holiday calendars absent.
- Manipulation/anomaly flags are heuristics for review, not findings of fact.
- MT4/MT5 live option preserved from Phase 1; Phase 3 performed no real-money
  execution (paper-only directive) and terminals remain unavailable here.
- Paper account objects are per-process; ledger persists via `NEXUS_DB`.

## Next milestone (Phase 4)
Hosted real-data run (Binance/Stooq keys + rights check) accumulating resolved
OOS predictions; NautilusTrader spike on Python 3.13+; MT5 demo/MT4 EA live
tests on a Windows host; first model through the strict promotion gate.
