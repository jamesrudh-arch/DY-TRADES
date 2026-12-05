# Phase 2 — Verification, Security Assessment & Limitations (directive Phases 15–16)

Date: 2026-12-05 · Environment: Python 3.11.2 sandbox, outbound exchange
network blocked (providers report DOWN honestly).

## What actually ran
| Check | Result |
|---|---|
| Full suite `python3 -m unittest discover -s tests` | **64 tests OK** (33 Phase-1 preserved + 31 Phase-2) |
| Phase-2 demo (20 instruments, seed=7) | 11 candidates → 10 REJECTED, 1 QUALIFIED_FOR_PAPER (MSFT, 1 paper order); 11/11 predictions recorded then resolved (evaluation on replay bars); providers BINANCE/STOOQ = DOWN → labelled replay fallback |
| Server (0.0.0.0:8000) | `/api/markets` (20 instruments, 11 classes), `/api/cycle-v2`, `/api/data/health`, `/api/portfolio`, dashboard sections, security headers — all curl-verified |
| Backup script | `scripts/backup.py` copies DB + writes JSON audit export |

## Bugs caught by Phase-2 tests (fixed)
1. Triggered **stop-limit filled as market** (branch checked `== "LIMIT"` only) → fixed; regression test added.
2. **Staleness could never trigger** (quote validated against its own ts) → evaluation clock = freshest held timestamp; stale-quote test now rejects.

## Security assessment
Implemented: optional `NEXUS_API_TOKEN` on POSTs; per-IP rate limit
(120/min, `NEXUS_RATE_LIMIT_PER_MIN`); security headers
(`X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`,
`Cache-Control: no-store`); broker passwords in memory only, never returned
or logged; append-only audit; emergency stop. **Not yet:** HTTPS/TLS
(terminate at host proxy), passkey/2FA auth, secrets manager, DB encryption
at rest, dependency scanning (no dependencies to scan — stdlib only).
Residual risk: token-only auth is demo-grade; do not expose publicly without TLS + stronger auth.

## Dependency & licence report
Runtime: Python ≥3.11 stdlib only (zero pip dependencies). Optional on a
Windows live host: `MetaTrader5`. Data licences per provider in docs/06.
No copyleft code is bundled; NautilusTrader (LGPL-3.0) / LEAN (Apache-2.0)
remain Phase-2 spike candidates, not vendored.

## Known limitations
- Real adapters unproven against live networks (blocked here); parsing is
  transport-injected and unit-tested, live behaviour is not claimed.
- Fundamental/macro/news/sentiment disciplines honestly return
  INSUFFICIENT_EVIDENCE until wired to licensed feeds with point-in-time data.
- Options are represented (master + Cboe delayed chain parser); no options
  pricing/Greeks strategy. Futures rolls are explicit operator decisions
  (expiry force-close, no auto-roll). Sessions use UTC-hour approximations
  (no DST/holiday calendars yet).
- Paper state is in-memory per process; ledger persists via `NEXUS_DB`.
- Prediction probabilities remain **uncalibrated** transforms; calibration
  requires resolved real-data samples accumulated over time.

## Next milestone (Phase 3)
Windows/VPS host: MT5 demo + MT4 bridge EA live tests; real feed wiring
(Binance/Stooq keys) with data-rights verification; NautilusTrader spike
(Python 3.13+); first calibrated model through the registry gate.
