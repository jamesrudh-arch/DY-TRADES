# NEXUS-AI — Technical Specification (Deliverable B, vertical slice)

## 1. Architecture

```
iPhone PWA (static/) ──HTTP/JSON──► nexus_ai/server.py ──► NexusEngine
                                                              │
        ReplayFeed/CSV/Binance(if wired) ─► validate ─► features (point-in-time)
                                                              │
                                   research packet ─► independent challenger
                                                              │
                                   decision gates ──► NO_TRADE / INSUFFICIENT / QUALIFIED_FOR_PAPER
                                                              │
                                   RiskGate (deterministic, independent)
                                          │ approved            │ live-armed only
                                   PaperEngine (internal)   LiveSession ─► MT5Adapter / MT4BridgeAdapter
                                                              │
                                   Store (SQLite ledgers + append-only audit)
```

Modules (each independently testable): `instruments`, `market_data`,
`features`, `research`, `decision`, `risk`, `paper`, `backtest`, `metrics`,
`store`, `registry`, `brokers`, `execution`, `engine`, `server`.

## 2. Instrument master

Canonical `Instrument` records (never parsed from symbol strings): tick size,
lot step, contract multiplier, commission bps, margin fraction (futures),
max spread, session, expiry. Seeded set spans the blueprint's minimum proof:
EURUSD spot FX, SPY US ETF, BTCUSDT crypto spot, ES futures (×50, margin
12% assumption), AGG bond ETF.

## 3. Data contracts

- `Quote{instrument_id,bid,ask,ts,seq,source,receive_ts}`; `Bar{ts,o,h,l,c,v,seq,source}`.
- Validation codes: `CROSSED_QUOTE`, `STALE_QUOTE`, `FUTURE_TIMESTAMP`,
  `DUPLICATE_SEQ`, `OUT_OF_ORDER_SEQ`, `SEQUENCE_GAP`, `SPREAD_TOO_WIDE`,
  `NON_POSITIVE_PRICE`. Critical issues make the instrument ineligible.
- Features at bar t use only bars ≤ t (tested). Backtest signals at close[t]
  execute at open[t+1].

## 4. Decision state machine

`OBSERVING → RESEARCHING → CHALLENGING → QUALIFIED_FOR_PAPER | REJECTED |
INSUFFICIENT_EVIDENCE → PAPER_VALIDATED → LIVE_ELIGIBLE → LIVE_ACTIVE`
(+ `SUSPENDED`, `EXPIRED`). Gates, in order: statistical sufficiency
(≥25 bars else INSUFFICIENT_EVIDENCE), data integrity, testable thesis,
independent challenge (no material contradiction), net economics
(expected edge > 1.5 × estimated costs). Every failure reason is stored.

## 5. Paper engine

Virtual accounts per cohort (`candidate/challenger/champion/benchmark/
retired`), independent cash/positions/fees. Order states:
`CREATED → RISK_APPROVED → ACKNOWLEDGED → FILLED | PARTIALLY_FILLED |
WORKING (limit) | CANCELLED | REJECTED`. Market fills: ask/bid + 3 bps
adverse slippage; commission per instrument; partial fills capped at 20%
of assumed bar volume; idempotent on `client_order_id`. Futures use the
margin model (margin deducted on open, refunded + realised P&L on close);
spot uses full-notional cash. **Limits:** no queue position, no tick
matching, no funding/borrow/rolls/options exercise — disclosed everywhere.

## 6. Risk gate (deterministic)

Kill switch; duplicate client-order-id; quote validity/spread; order,
position and gross notionals; price collar; cash/margin sufficiency.
Live-mode intents additionally require `live_trading_enabled`, which only
`LiveSession.authorise()` sets (see §8). Emergency stop blocks new orders;
existing positions are left to the operator/broker procedure (explicit policy).

## 7. Ledgers & registry

SQLite tables: `candidates, decisions, orders, predictions, experiments,
audit_events` (append-only audit; experiment count = multiple-testing counter).
Model registry: promotion to champion requires `oos_n ≥ 30` and
`leakage_checked`; rollback re-points the champion alias.

## 8. Live option (MT4/MT5) — connect → authorise → arm

1. `POST /api/live/connect {platform: MT5|MT4, login, password, server,
   terminal_path | host, port, symbol_map}` — tests the real connection.
   MT5 uses the official `MetaTrader5` package; MT4 uses the bridge EA (§9).
   Passwords live in memory only, never returned/persisted/logged.
2. `POST /api/live/authorise {authorised_by, capital_mandate, max_daily_loss,
   instruments[], confirm: "I AUTHORISE LIVE TRADING"}` — only when connected.
   Sets risk limits from the mandate and arms live routing.
3. `POST /api/live/order` / `LiveSession.submit_live` — risk gate first;
   instrument must be in the mandate; adapter timeouts →
   `UNKNOWN_REQUIRES_RECONCILIATION` (never blind-resubmit).
4. `POST /api/live/disarm|disconnect`, `GET /api/live/status`,
   `POST /api/live/reconcile`.

## 9. MT4 bridge EA contract (implement in the MT4 terminal)

Newline-delimited JSON over TCP (default 127.0.0.1:9050):
`ping → {pong,account,currency,balance}`;
`order{symbol,side,volume,price,magic,comment} → {state,ticket,price,volume}`;
`cancel{ticket} → {state}`; `reconcile → {positions[],open_orders[]}`.
Use a **demo account first**, magic number 20261205, and disable AlgoTrading
withdrawals where applicable. Full EA code is a Phase-2 artefact on a
Windows/MT4 host; the Python side is complete and tested against unreachable
and fake bridges.

## 10. Security / operations

Separate DB files + credentials per environment (dev/paper/live); optional
`NEXUS_API_TOKEN` (`X-Api-Token`) required on POSTs when set; secrets never
in source/dashboard/logs; least-privilege broker keys (no withdrawals);
audit every decision/order/live action. Production must add HTTPS,
authentication/passkeys, and a secrets manager — see handoff.

## 11. Acceptance criteria (met in Milestone 1)

Feed→validate→feature→candidate→challenge→decision→risk→paper fill→ledger→
dashboard exercised end-to-end; weak/contradictory/stale evidence ⇒ NO_TRADE;
idempotency, partial fills, kill switch, oversized/duplicate/live-unarmed
rejections, futures margin round-trip, purge/embargo splits, next-bar
execution, registry promotion/rollback, MT4/MT5 connect honesty, and live
arm-with-fake-adapter routing all covered by automated tests.
