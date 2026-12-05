"""HTTP API + iPhone PWA dashboard server (stdlib only).

Binds 0.0.0.0:$PORT (default 8000). Optional token: set NEXUS_API_TOKEN to
require `X-Api-Token` on POST endpoints. Secrets (broker passwords) are
accepted only on POST /api/live/connect, kept in memory for the session,
never persisted, logged, or returned (see BrokerConfig.public_dict).
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from .brokers import BrokerConfig
from .engine import NexusEngine
from .execution import LiveAuthorisation, LiveNotArmed, CONFIRM_PHRASE
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
ENGINE = NexusEngine(store=Store(os.environ.get("NEXUS_DB", ":memory:")))


def _token_ok(handler) -> bool:
    expected = os.environ.get("NEXUS_API_TOKEN", "")
    if not expected:
        return True
    return handler.headers.get("X-Api-Token", "") == expected


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # keep logs clean; audit trail lives in Store
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Api-Token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, name, ctype):
        p = STATIC / name
        if not p.exists():
            return self._json({"error": f"static file not found: {name}"}, 404)
        data = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode() or "{}")
        except Exception:
            return {}

    def do_OPTIONS(self):
        self._json({})

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            return self._static("index.html", "text/html; charset=utf-8")
        if path == "/manifest.webmanifest":
            return self._static("manifest.webmanifest", "application/manifest+json")
        if path == "/sw.js":
            return self._static("sw.js", "application/javascript")
        if path == "/api/health":
            return self._json({"ok": True, "service": "nexus-ai",
                               "feed": "SYNTHETIC_REPLAY",
                               "live": ENGINE.live.state_dict()})
        if path == "/api/state":
            return self._json(ENGINE.dashboard_state())
        if path == "/api/decisions":
            return self._json({"decisions": ENGINE.store.recent_decisions(50)})
        if path == "/api/audit":
            return self._json({"audit": ENGINE.store.recent_audit(50)})
        if path == "/api/live/status":
            return self._json(ENGINE.live.state_dict())
        return self._json({"error": "not found", "path": path}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        if not _token_ok(self):
            return self._json({"error": "unauthorised: set X-Api-Token (NEXUS_API_TOKEN)"}, 401)
        body = self._body()
        try:
            if path == "/api/cycle":
                iid = body.get("instrument_id")
                if iid:
                    return self._json({"result": ENGINE.run_cycle(iid)})
                return self._json({"results": ENGINE.run_all_cycles()})
            if path == "/api/backtest":
                iid = body.get("instrument_id", "EURUSD.SPOT")
                return self._json({"report": ENGINE.run_backtest(iid)})
            if path == "/api/kill-switch":
                if body.get("active") is True:
                    ENGINE.risk.emergency_stop()
                    ENGINE.store.log("kill_switch_on", {})
                    return self._json({"kill_switch_active": True})
                ENGINE.risk.reset_kill_switch(body.get("confirm", ""))
                ENGINE.store.log("kill_switch_off", {})
                return self._json({"kill_switch_active": False})
            if path == "/api/live/connect":
                platform = str(body.get("platform", "MT5")).upper()
                cfg = BrokerConfig(
                    platform=platform,
                    login=str(body.get("login", "")),
                    password=str(body.get("password", "")),
                    server=str(body.get("server", "")),
                    terminal_path=str(body.get("terminal_path", "")),
                    host=str(body.get("host", "127.0.0.1")),
                    port=int(body.get("port", 9050)),
                    symbol_map=body.get("symbol_map") or {})
                status = ENGINE.live.connect(platform, cfg)
                ENGINE.store.log("live_connect_attempt",
                                 {"platform": platform, "status": status.status})
                return self._json({"connection": status.to_dict(),
                                   "live": ENGINE.live.state_dict()})
            if path == "/api/live/authorise":
                auth = LiveAuthorisation(
                    authorised_by=str(body.get("authorised_by", "owner")),
                    capital_mandate=float(body.get("capital_mandate", 0)),
                    max_daily_loss=float(body.get("max_daily_loss", 0)),
                    instruments=list(body.get("instruments", [])),
                    confirm=str(body.get("confirm", "")))
                state = ENGINE.live.authorise(auth)
                ENGINE.store.log("live_authorised", {"instruments": auth.instruments})
                return self._json({"live": state})
            if path == "/api/live/disarm":
                ENGINE.live.disarm()
                ENGINE.store.log("live_disarmed", {})
                return self._json({"live": ENGINE.live.state_dict()})
            if path == "/api/live/disconnect":
                ENGINE.live.disconnect()
                ENGINE.store.log("live_disconnected", {})
                return self._json({"live": ENGINE.live.state_dict()})
            if path == "/api/live/reconcile":
                return self._json({"reconciliation": ENGINE.live.reconcile()})
            if path == "/api/live/order":
                result = ENGINE.live_submit_if_armed(
                    body.get("instrument_id", "EURUSD.SPOT"),
                    body.get("side", "BUY"), float(body.get("qty", 1000)))
                return self._json({"result": result})
        except LiveNotArmed as e:
            return self._json({"error": str(e)}, 403)
        except Exception as e:
            return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
        return self._json({"error": "not found", "path": path}, 404)


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"NEXUS-AI listening on 0.0.0.0:{port}  (feed: SYNTHETIC_REPLAY, paper internal; "
          f"live via MT4/MT5 connect+authorise)  confirm phrase for live: {CONFIRM_PHRASE!r}")
    server.serve_forever()


if __name__ == "__main__":
    main()
