# Phase 2 — Full Audit of Phase 1 (2026-12-05)

Method: inspected every module, ran `python3 -m unittest discover -s tests`
(**33 tests OK**), ran the demo and live HTTP checks. Verdicts below are from
inspection + execution, not from Phase-1 claims.

## Component-by-component

| Component | State | Weakness / gap → Phase-2 action |
|---|---|---|
| Instrument master | Works (5 instruments, tick/lot/multiplier/margin) | Too narrow; no calendars/sector/settlement/liquidity → **expand to full universe + eligibility + sessions** |
| Market data | ReplayFeed + CSV + Binance stub (raises) | No real adapter, no health/failover/outlier/reconciliation → **real_data.py: Binance REST, Stooq, Cboe delayed, FRED, EDGAR + FailoverFeed + quality reports** |
| Validation | Crossed/stale/dup/gap/spread checks | No outlier/missing/reconciliation → add to quality layer |
| Features | Point-in-time, tested | Only momentum/SMA/vol → intelligence modules add RSI, structure, distribution stats |
| Research | Single momentum hypothesis + deterministic challenger | One discipline only → **8 independent disciplines with preserved disagreement** |
| Decision | 5 gates, NO_TRADE states | No regime/fundamental/macro/liquidity/portfolio gates → **11-step verification pipeline** |
| Risk | Deterministic gate, kill switch, duplicate, margin | No portfolio-level checks (correlation/concentration) → portfolio module feeds risk |
| Paper engine | Market/limit, partial fills, fees/slippage, futures margin, idempotent | No stop/stop-limit, funding, financing, expiry/roll, latency, market impact → **upgrade** |
| Backtest/lab | Next-bar execution, purge+embargo, costs, 1 strategy | No sensitivity/regime/stress/benchmark/drift → **lab.py** |
| Metrics | Wilson, Brier, coverage, PnL, drawdown | No log-loss, FP/FN, calibration curve output → extend |
| Store | SQLite ledgers, append-only audit, persistence tested | Predictions never resolved; no regimes/incidents/snapshots → extend |
| Registry | Promotion gate (OOS n≥30 + leakage), rollback | No drift/expiry of champion → drift check in lab |
| MT4/MT5 | Real adapters, honest failure, arm flow tested with fake | Untested against real terminals (impossible here) → unchanged, documented |
| Server | Stdlib HTTP, optional token, JSON API | No rate limiting/security headers; few endpoints → add |
| Dashboard | Mobile PWA: status/live/risk/accounts/decisions | Missing explorer/research/portfolio/predictions/data/lab views → expand |
| Tests | 33 passing | No Phase-2 coverage → test_phase2.py |
| Security | Token option, secrets in-memory only | No rate limit, no backup tooling → add both |
| Deployment | `PORT`, `NEXUS_DB`, `.env.example` | In-memory paper state on restart (ledger persists) → document + backup script |

## Simulated vs real (explicit)
Synthetic replay feed, modelled fills, fake-broker tests — all labelled.
Real code paths added in Phase 2 (Binance/Stooq/Cboe/FRED/EDGAR HTTP adapters)
will fail honestly in this sandbox (outbound exchange access blocked) and
fail over to labelled replay; they are unit-tested with injected transports.

## Decision
Preserve all Phase-1 modules and their tests. Add new modules beside them;
wire the new pipeline into the engine as `run_cycle_v2` and new API routes,
keeping Phase-1 endpoints working.
