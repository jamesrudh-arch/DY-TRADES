# NEXUS-AI — Verification Report (Deliverable D)

Date: 5 December 2026 · Environment: Arena sandbox, Python 3.11.2 (stdlib only),
no MT4/MT5 terminal, outbound exchange APIs unreachable (verified: Binance ping fails).

## What was actually run

| Check | Command | Result |
|---|---|---|
| Unit/integration suite | `python3 -m unittest discover -s tests -v` | **33 tests, OK** |
| Demo vertical slice | `python3 scripts/run_demo.py` | See below |
| HTTP server | `python3 -m nexus_ai.server` (0.0.0.0:8000) | Health/cycle/dashboard verified by curl |
| MT5 connect (sandbox) | `POST /api/live/connect {platform:MT5}` | `MT5_PACKAGE_NOT_INSTALLED` (honest — no terminal here) |
| MT4 connect (no bridge) | `POST /api/live/connect {platform:MT4,port:1}` | `MT4_BRIDGE_UNREACHABLE` (honest) |
| Live order unarmed | `POST /api/live/order` | HTTP 403 `live trading is not armed` |

## Demo run (deterministic, seed=7, identical across processes)

```
EURUSD.SPOT: OBSERVING      (no candidate — momentum below threshold)
SPY.US:      OBSERVING
BTCUSDT.SPOT: REJECTED      WEAK_NET_EDGE: expected 31.4 bps vs est costs 27.5 bps (need >1.5x)
ES.FUT:      QUALIFIED_FOR_PAPER → risk-approved → paper order FILLED (1 contract)
AGG.US:      OBSERVING
Backtest EURUSD (synthetic): 11 trades, net +139.58 on $100k lab account,
  win rate 8/11 = 0.727, Wilson 95% CI [0.434, 0.903]  ← n=11, interval is wide:
  this proves the lab mechanics, NOT a market edge. No 99.9% claim.
Ledger: candidates=2, decisions=2 (1 qualified, 1 rejected), orders=1, experiments=1
```

## Test coverage highlights (33 tests)

Data validation (crossed/stale/duplicate/gap) · no-lookahead features ·
decision gates (weak edge/contradiction/insufficient ⇒ NO_TRADE; paper pass
never live-eligible) · risk gate (kill switch, oversized, duplicate,
live-unarmed) · paper engine (slippage+fees fill, idempotency, partial fill,
resting limit, realised P&L, futures margin round-trip) · walk-forward
purge/embargo + next-bar execution + costs · metrics (Wilson/Brier/coverage)
· registry promotion gate + rollback · **MT4/MT5 adapters: honest failure
without a terminal; connect→authorise→arm→live-route proven with a fake
test-double adapter; wrong confirmation phrase blocked** · engine slice
ledger assertions · HTTP smoke (health, dashboard, cycle, live connect).

## Failures found during verification (all fixed)

1. `Decision.is_no_trade` was a dict key, not an attribute → property added.
2. Replay seed used builtin `hash()` (randomised per process) → switched to
   MD5-derived seeds; demo output now identical across runs.
3. Risk gate flagged replay quotes stale against the wall clock → explicit
   evaluation clock (`now=quote.ts` for replay; wall clock for live).
4. ES futures: 1 contract = ~$295k notional exceeded cash/notional limits →
   proper margin model (12% assumption): margin deducted on open, refunded
   with realised P&L on close; round-trip test added.

## Known limitations (not hidden)

- Feed is synthetic replay — no real prices, sessions, corporate actions,
  funding/borrow, futures rolls, options Greeks/exercise, queue position,
  or tick matching. Paper fills ≠ live fills.
- No ML model, calibration, or 99.9% measurement yet (metrics framework only,
  demonstrated on synthetic outcomes).
- MT5 needs a Windows host + terminal; MT4 needs the bridge EA (contract in
  docs/02 §9, EA code is Phase 2 on an MT4 host). Neither was connectable here.
- Auth is a single optional API token; production needs HTTPS + passkeys/2FA.
- Server state is in-memory unless `NEXUS_DB` points at a file (paper account
  objects are rebuilt on restart; the SQLite ledger persists).

## Dependencies

Runtime: Python ≥3.11 stdlib only. Optional (live MT5 host): `MetaTrader5`.
Recommended Phase-2 host: Python 3.13+ for the NautilusTrader spike.

## Next milestone (Phase 2)

1. Windows/VPS host: MT5 demo connect test + MT4 bridge EA implementation;
   verify order/cancel/reconcile on demo accounts.
2. Real-data wiring behind the same adapters (Binance public / broker feed)
   with data-rights check; CSV replay import for historical lab.
3. NautilusTrader vs LEAN proof-of-fit spike (ADR-001) on Python 3.13+.
4. Predeclared paper-evaluation window + first calibrated model candidate
   through the registry promotion gate.
