# Stage 7 — Paper-Only Safety Re-Verification

**Repository:** `jamesrudh-arch/DY-TRADES`
**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `fcef86f` (pre-Stage 7 commits: `970c035`, `edd8ad5`, `7a3aa27`)
**Date:** 2026-12-28 (UTC)
**Status:** Verified in sandbox (production-mode HTTP probe + engine/risk inspection + test suite). **Not** a live-trading release claim.

---

## Scope

Re-verify that the paper-only contract holds after the infrastructure Stages (durable sessions, readiness, Railway IaC, volume init). This is a safety re-verification, not a new feature. No live brokerage connection is enabled, no credentials are stored or used, and no live order can execute.

## Method

1. **Code inspection** — `nexus_ai/execution.py`, `nexus_ai/risk.py`, `nexus_ai/engine.py`, `nexus_ai/server.py`, `nexus_ai/staging_security.py`, `nexus_ai/brokers.py`.
2. **Production-mode HTTP probe** — real server module, real owner credentials (PBKDF2 hash), `NEXUS_ENV=production`, `DY_OWNER_EMAIL`/`DY_OWNER_PASSWORD_HASH` set, TOTP **not** configured (`require_totp() == False`), in-memory session. Routes probed by POST with a valid `X-Session-Token` as the owner. Probe script: `/tmp/stage7_prod_probe.py` (not committed — sandbox-only, never overwrites evidence).
3. **Test suite** — full `discover -s tests` and the paper-only subset (`test_nexus`, `test_phase4`, `test_risk_kill_switch`, `test_dashboard_security`, `test_phase4bi4r_security`, `test_production_infrastructure`).

## Findings

### Lock structure (quadruple, all verified today)

| # | Gate | Location | Result |
|---|------|----------|--------|
| 1 | `LiveSession.__init__` hardcodes `self.paper_only = True` and ignores the `paper_only` argument | `nexus_ai/execution.py:49` | `paper_only=True` ALWAYS — `LiveAuthorisation.authorise()` and `LiveSession.submit_live()` raise `LiveNotArmed` before any broker contact |
| 2 | `RiskPolicy.live_trading_enabled: bool = False` — hard default, never set `True` outside `authorise()` | `nexus_ai/risk.py:24`, `nexus_ai/risk.py:128-131` | LIVE intents are rejected with `LIVE_NOT_ARMED`; risk gates otherwise unchanged |
| 3 | Engine creates the session with `paper_only=True` | `nexus_ai/engine.py:47` | `ENGINE.live` is forced paper-only; the engine exposes `live_available: false` via dashboard state |
| 4 | HTTP layer: `/api/live/connect`, `/api/live/authorise`, `/api/live/order` are NOT in the POST body schema allowlist | `nexus_ai/server.py:385-394` | every such POST is rejected at body validation with HTTP 400 `invalid request body` — the route never reaches the handler, the broker never sees credentials |

Staging mode additionally blocks `/api/live/connect`, `/api/live/authorise`, `/api/live/order` at the auth gate (403 `blocked_live`).

### Production-mode probe results (fresh, this run)

Owner login: **200** (`session_token` issued, `totp_required=false`).

| Route (owner session) | Result | Notes |
|---|---|---|
| `GET /api/live/status` | **200** | reports `paper_only=true`, `live_available=false`, `armed=false`, `connected=false` |
| `POST /api/live/connect` | **400** | schema rejection — broker never contacted |
| `POST /api/live/authorise` | **400** | schema rejection — no mandate can be arm-ed |
| `POST /api/live/order` | **400** | schema rejection — no order can be submitted |
| `POST /api/live/reconcile` | **403** | `paper-only` (LiveNotArmed — no platform connected) |
| `POST /api/live/disconnect` | **200** | harmless no-op — nothing connected; state stays paper-only |
| `POST /api/live/disarm` | **200** | harmless no-op — armed=false already; state stays paper-only |

Health and dashboard state:

| Payload | Report |
|---|---|
| `GET /api/health` | `ok` (sandbox process), `live.paper_only=true`, `live.live_available=false` |
| `GET /api/state` (owner session) | `live.paper_only=true`, `live.live_available=false`, `live.armed=false`, `live.connected=false` |

### Dashboard

`static/index.html` banner: **"PAPER ONLY — live trading disabled. Order ticket never sends real orders"**. Dashboard (`static/dashboard.js`) renders `Live trading DISABLED` (`rp.live_trading_enabled ? 'ENABLED' : 'DISABLED'`).

### No bypass endpoint

All POST routes are enumerated (`nexus_ai/server.py:543-660`). No admin/live-arm/bypass route exists; the only writer of `live_trading_enabled=True` is `LiveSession.authorise()`, which is unreachable behind the schema gate and the `paper_only` guard. No route accepts or stores live broker credentials — the broker connect path is never dispatched in production. No live brokerage/execution exists in the codebase.

### Test suite

| Suite | Result |
|---|---|
| Full `unittest discover -s tests` | **414 tests, 0 failures**, 1 pre-existing browser-gate error (`test_phase4b_acceptance_command` — needs `.venv/browser/chromium`, not available in sandbox), 4 skipped (jsdom DOM, real-PG integration ×2, real-chromium) |
| Paper-only subset: `test_nexus` + `test_phase4` + `test_risk_kill_switch` + `test_dashboard_security` + `test_phase4bi4r_security` + `test_production_infrastructure` | all OK (see full-suite run) |
| `tests/test_phase4.py::test_connected_fake_broker_cannot_arm_or_submit` | PASS — fake adapter cannot arm or submit even when `armed=True` forced |
| `tests/test_phase4.py::test_live_requires_connect_then_authorise_then_arms` | PASS — `paper_only=False` cannot arm either (hardcoded `True`) |
| `tests/test_nexus.py::test_http_health_cycle_and_live_connect_flow` | PASS — `/api/live/connect` → 403 in staging |
| `tests/test_risk_kill_switch.py` | PASS — `LIVE_NOT_ARMED` by default; risk gates reject LIVE |

## What is NOT claimed

- Not a live-trading release. Live trading is disabled by construction in this PR (no runtime opt-out).
- Not a replacement for the external acceptance runbook (genuine provider data, independent security review, authenticated attestation).
- Not a security review. This is a re-verification of the paper-only contract across code, production-mode HTTP and tests.

## Evidence

- Probe output: see `/tmp/stage7_prod_probe.py` (sandbox-only — not committed, never overwritten)
- Code: `nexus_ai/execution.py`, `nexus_ai/risk.py`, `nexus_ai/engine.py`, `nexus_ai/server.py`
- Tests: full suite + `tests/test_phase4.py`, `tests/test_nexus.py`, `tests/test_risk_kill_switch.py`, `tests/test_dashboard_security.py`, `tests/test_phase4bi4r_security.py`, `tests/test_production_infrastructure.py`
