# NEXUS-AI — iPhone Handoff (Deliverable E)

## Open the control centre (2 minutes)
1. Start the server (see README): `python3 -m nexus_ai.server` → it binds
   `0.0.0.0:$PORT` (default 8000) and shows a live preview link in Arena.
2. Open that link in Safari on your iPhone. Tap Share → **Add to Home Screen**
   to install it as a PWA.
3. You’ll see: PAPER internal engine status, feed labelled
   **SYNTHETIC_REPLAY — NOT LIVE**, paper accounts, instruments, decisions.

## Daily use
- **Run evaluation cycle** — feeds replay bars through validation → research →
  challenge → decision → risk → paper. `NO_TRADE` with a reason is a correct result.
- **Run backtest** — walk-forward lab result (synthetic bars; methodology demo, not an edge claim).
- **EMERGENCY STOP** — blocks all new orders instantly (paper and live). Reset needs typing `CONFIRM`.

## Enable LIVE via MT4/MT5 (when you’re ready)
Paper needs no setup. For live, you need one of:
- **MT5 (recommended):** a Windows PC/VPS with MetaTrader 5 installed and
  logged into your broker (**demo account first**), then:
  `pip install MetaTrader5` on that PC, run this server there, and in the app:
  Platform=MT5, login/password/server (terminal path optional) → **Connect & test**.
- **MT4:** the same PC with MT4 running the bridge EA from docs/02 §9
  (listening on 127.0.0.1:9050), then Platform=MT4 → **Connect & test**.

Then: set capital mandate + max daily loss + instruments, type
`I AUTHORISE LIVE TRADING` → **Authorise & arm live**. Only then can live
orders route, and only within your mandate + risk limits. **Disarm** anytime.

Honest status: in this cloud sandbox there is no MT5 terminal/MT4, so
Connect reports exactly what’s missing (e.g. `MT5_PACKAGE_NOT_INSTALLED` /
`MT4_BRIDGE_UNREACHABLE`). That’s the system telling the truth, not failing.

## Safety checklist before real money
Demo-account test both platforms end-to-end · confirm order/cancel/reconcile
work · set a small mandate first · broker key/terminal with withdrawals
disabled where possible · keep the emergency stop reachable · never paste
passwords anywhere except the Connect form on your own server · set
`NEXUS_API_TOKEN` before exposing the server beyond your own network.
