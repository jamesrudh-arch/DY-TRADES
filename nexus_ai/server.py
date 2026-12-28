"""HTTP API + iPhone PWA dashboard server (stdlib only).

Loopback-only server. Reader/operator tokens are required on protected routes.
The staging profile restricts routes further; no public deployment is supported.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import ipaddress
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from .auth import (
    OWNER, SessionPersistenceError, auth_required_for_production,
    create_session, delete_session, generate_totp_secret, hash_password,
    load_owner_config, owner_configured, require_totp, verify_password,
    verify_totp_session, validate_session,
)
from .brokers import BrokerConfig
from .engine import NexusEngine
from .execution import LiveAuthorisation, LiveNotArmed
from .store import Store
from .staging_security import environment, validate_staging, role_for, READ_PATHS, WRITE_PATHS
from . import pg as _pg

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"

_FONT_NAME = re.compile(r"^/fonts/([a-z0-9][a-z0-9-]{0,64}\.woff2)$")


def _is_font_path(path: str) -> bool:
    return bool(_FONT_NAME.match(path))
if environment() == "staging":
    validate_staging()  # before opening/creating the persistent ledger

# Migrations are EXPLICIT, never a hidden startup step: they run either
# via the Railway pre-deploy command (`python -m nexus_ai.migrations`) or,
# if NEXUS_AUTO_MIGRATE=1 is set, at startup behind an advisory lock.
# Ordinary startup never mutates the durable schema; /api/ready reports the
# migration state honestly. Outbox-local mode (no SUPABASE_DB_URL) reports
# that honestly, never faked.
from .migrations import apply_migrations as _apply_migrations

def _auto_migrate_enabled() -> bool:
    """Whether migrations run at startup. Explicit opt-in only.

    Ordinary startup never mutates the durable schema; the Railway pre-deploy
    step is the primary migration mechanism. NEXUS_AUTO_MIGRATE=1 enables the
    locked startup path for single-instance convenience (still never silent).
    """
    return os.environ.get("NEXUS_AUTO_MIGRATE", "").strip().lower() in ("1", "true", "yes", "on")


if _pg.configured():
    if _auto_migrate_enabled():
        _apply_migrations(log=lambda msg: print(msg, flush=True))
    else:
        print("migrations: startup migration disabled (set NEXUS_AUTO_MIGRATE=1 or run the pre-deploy step)", flush=True)
else:
    print("outbox-local mode: SUPABASE_DB_URL not set; no migrations applied", flush=True)

ENGINE = NexusEngine(store=Store(os.environ.get("NEXUS_DB", ":memory:")))

# Setup token used to authorise the one-time owner setup page. Fails closed:
# the setup endpoint is disabled unless this exact token is provided.
# DY_SETUP_TOKEN is a Railway variable, never committed.
SETUP_TOKEN = os.environ.get("DY_SETUP_TOKEN", "").strip()

# Load owner credentials if configured (production). Railway variables
# (DY_OWNER_EMAIL / DY_OWNER_PASSWORD_HASH) take precedence over files.
load_owner_config()


def _open_configured_history(*, readonly=False):
    """Never create an archive implicitly through an HTTP request."""
    from .history_store import HistoryStore
    path = os.environ.get("NEXUS_HISTORY_DB")
    if not path or path == ":memory:" or not Path(path).is_file():
        raise ValueError("persistent archive not configured or not found")
    return HistoryStore(path, readonly=readonly)


class RateLimiter:
    """Simple per-IP token bucket (Phase 2 security): 120 req/min default."""
    def __init__(self, limit_per_min: int = 120):
        self.limit = limit_per_min
        self._hits: dict = {}
        self._lock = threading.Lock()

    def allow(self, ip: str) -> bool:
        import time as _t
        now = _t.time()
        with self._lock:
            window = [t for t in self._hits.get(ip, []) if now - t < 60]
            window.append(now)
            self._hits[ip] = window
            return len(window) <= self.limit


LIMITER = RateLimiter(int(os.environ.get("NEXUS_RATE_LIMIT_PER_MIN", "120")))



class Handler(BaseHTTPRequestHandler):
    server_version = "DY-TRADES"
    sys_version = ""

    def log_message(self, *a):  # keep logs clean; audit trail lives in Store
        pass

    def _rate_ok(self):
        if not LIMITER.allow(self.client_address[0]):
            self._json({"error": "rate limit exceeded (120/min)"}, 429)
            return False
        return True

    def _production_auth_ok(self, method: str, path: str) -> bool:
        """Owner-login enforcement for production.

        Public routes (health, static, login, setup) are always allowed.
        Everything else requires a valid owner session — or fails closed.
        """
        if environment() != "production":
            return True
        public = ("/api/health", "/api/ready", "/api/login", "/api/login/totp", "/api/logout",
                  "/", "/dashboard.js", "/tokens.css", "/fonts.css", "/manifest.webmanifest", "/sw.js",
                  "/setup", "/setup.js", "/api/setup")
        if path in public or _is_font_path(path):
            return True
        if not owner_configured():
            # Fail closed until the owner completes one-time setup.
            self._json({"error": "owner not configured; complete one-time setup"}, 401)
            return False
        token = self.headers.get("X-Session-Token", "")
        session = validate_session(token)
        if session is None:
            self._json({"error": "authentication required"}, 401)
            return False
        if require_totp(session) and not session.totp_verified:
            self._json({"error": "two-step verification required"}, 401)
            return False
        return True

    # -- owner login -------------------------------------------------------

    def _handle_login(self, body: dict):
        """Verify owner password and issue a session token.

        Body: {"email": "...", "password": "..."}
        Returns: {"session_token": "...", "totp_required": true|false}
        """
        import hmac as _hmac
        if not auth_required_for_production():
            return self._json({"error": "owner login not required in this environment"}, 400)
        email = body.get("email", "")
        password = body.get("password", "")
        if not email or not password:
            return self._json({"error": "email and password required"}, 400)
        if not OWNER.is_configured():
            return self._json({"error": "owner not configured"}, 500)
        if not _hmac.compare_digest(email, OWNER.email or ""):
            return self._json({"error": "invalid credentials"}, 401)
        if not verify_password(OWNER.password_hash or "", password):
            return self._json({"error": "invalid credentials"}, 401)
        try:
            token = create_session(email, totp_verified=not OWNER.totp_required)
        except Exception as exc:
            # Durable session persistence failed. Fail closed: do NOT hand the
            # owner a session that would silently live in memory.
            return self._json({"error": "session storage unavailable; try again later"}, 503)
        return self._json({"session_token": token,
                           "totp_required": OWNER.totp_required})

    def _handle_totp(self, body: dict):
        """Complete two-step verification.

        Body: {"session_token": "...", "totp_code": "123456"}
        Returns: {"ok": true}
        """
        session_token = body.get("session_token", "")
        totp_code = body.get("totp_code", "")
        if not session_token or not totp_code:
            return self._json({"error": "session token and TOTP code required"}, 400)
        session = validate_session(session_token)
        if session is None:
            return self._json({"error": "invalid or expired session"}, 401)
        if not require_totp(session):
            return self._json({"error": "TOTP not required for this account"}, 400)
        if not verify_totp_session(session_token, totp_code):
            return self._json({"error": "invalid TOTP code"}, 401)
        return self._json({"ok": True})

    def _handle_logout(self):
        token = self.headers.get("X-Session-Token", "")
        if token:
            try:
                delete_session(token)
            except SessionPersistenceError as exc:
                # Durable deletion did NOT happen. Never report a successful
                # logout that did not occur — fail closed and say so.
                return self._json({"error": "session storage unavailable; try again later"}, 503)
        return self._json({"ok": True})

    # -- one-time owner setup (no shell required) --------------------------

    def _handle_setup(self, body: dict):
        """Create owner credentials at first deploy.

        Body: {"token": "...", "email": "...", "password": "...", "totp": bool}
        Returns: {"ok": true, "email": "...", "password_hash": "...", "totp_secret": "..."?}

        The password is never logged, stored or echoed back. Only its hash
        (and an optional TOTP secret for the owner to copy into Railway)
        travels. The page shows these one-time; the owner pastes them into
        Railway Variables and redeploys. Afterwards the setup page disables
        itself (owner already configured -> 410).
        """
        import hmac as _hmac

        # Fail closed: setup disables itself once the owner exists.
        if owner_configured():
            return self._json({"error": "owner already configured; setup disabled"}, 410)

        # Fail closed: no setup token configured -> setup disabled.
        if not SETUP_TOKEN:
            return self._json({"error": "setup disabled (DY_SETUP_TOKEN not configured)"}, 403)

        # The token is a one-time secret. Never log it.
        token = body.get("token", "")
        if not _hmac.compare_digest(token, SETUP_TOKEN):
            return self._json({"error": "invalid setup token"}, 403)

        # Password is used exactly once: hashed, then discarded. Never logged.
        password = body.get("password", "")
        email = body.get("email", "")
        totp = bool(body.get("totp", False))

        password_hash = hash_password(password)
        totp_secret = generate_totp_secret() if totp else None

        # Refresh owner config in place so health reports owner_configured
        # immediately (Railway env vars take precedence at the next restart).
        try:
            from . import auth as _auth
            _auth.OWNER.email = email
            _auth.OWNER.password_hash = password_hash
            _auth.OWNER.totp_secret = totp_secret
            _auth.OWNER.totp_required = bool(totp_secret)
        except Exception:
            pass

        # Audit the event WITHOUT the password or the token.
        try:
            ENGINE.store.log("owner_setup_completed",
                             {"email": email, "totp": totp})
        except Exception:
            pass

        resp = {"ok": True, "email": email, "password_hash": password_hash}
        if totp_secret:
            resp["totp_secret"] = totp_secret
        return self._json(resp, 201)

    def _json(self, obj, status=200):
        body = json.dumps(obj, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, name, ctype):
        p = STATIC / name
        if not p.exists():
            return self._json({"error": f"static file not found: {name}"}, 404)
        data = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def _staging_authorized(self, method, path):
        staging = environment() == "staging"
        try:
            local = ipaddress.ip_address(self.connection.getsockname()[0]).is_loopback
            client = ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            local = client = False
        if not local or not client:
            self._json({"error": "forbidden"}, 403)
            return False
        if not staging:
            if method == "GET" and (path in ("/", "/dashboard.js", "/tokens.css", "/fonts.css",
                                            "/manifest.webmanifest", "/sw.js",
                                            "/api/health", "/api/ready", "/setup", "/setup.js")
                                   or _is_font_path(path)):
                return True
            if method == "POST" and path in ("/api/login", "/api/login/totp", "/api/logout", "/api/setup"):
                return True
        try:
            role = role_for(self.headers.get("X-Api-Token", ""))
        except (ValueError, OSError, UnicodeError):
            role = None
        allowed_paths = READ_PATHS if method == "GET" else WRITE_PATHS
        safe_path = path if path in READ_PATHS or path in WRITE_PATHS else "OTHER"
        blocked_live = path in ("/api/live/connect", "/api/live/authorise", "/api/live/order")
        mutating_get = method == "GET" and path in ("/api/lab", "/api/discovery")
        status = 401 if role is None else 403 if blocked_live or (staging and path not in allowed_paths) or ((method != "GET" or mutating_get) and role != "operator") else 200
        try:
            # Never log token, body, query string or arbitrary path text.
            ENGINE.store.log("staging_access", {"method": method, "path": safe_path,
                                               "role": role or "unauthenticated", "decision": status})
        except Exception:
            self._json({"error": "audit unavailable"}, 503)
            return False
        if status != 200:
            self._json({"error": "unauthorized" if status == 401 else "forbidden"}, status)
            return False
        return True

    def _staging_body(self, path):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError("transfer encoding unsupported")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isdigit():
            raise ValueError("one content length required")
        length = int(lengths[0])
        if length > 16384:
            raise ValueError("body too large")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("application/json required")
        result = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError("JSON object required")
        if path == "/api/predictions/archive/cycle":
            if set(result) != {"instrument_id", "source"} or any(
                not isinstance(result[key], str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", result[key])
                for key in ("instrument_id", "source")):
                raise ValueError("invalid cycle request")
        elif path == "/api/predictions/archive/resolve":
            if set(result) - {"after_rowid"} or ("after_rowid" in result and
                (type(result["after_rowid"]) is not int or result["after_rowid"] < 0)):
                raise ValueError("invalid scan request")
        else:
            if path == "/api/setup":
                if set(result) - {"token", "email", "password", "totp"}:
                    raise ValueError("unknown fields")
                if not isinstance(result.get("token"), str) or not (16 <= len(result.get("token")) <= 256):
                    raise ValueError("invalid token")
                if not isinstance(result.get("email"), str) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", result.get("email", "")):
                    raise ValueError("invalid email")
                pw = result.get("password")
                if not isinstance(pw, str) or not (12 <= len(pw) <= 256):
                    raise ValueError("invalid password")
                if "totp" in result and type(result["totp"]) is not bool:
                    raise ValueError("invalid totp flag")
                return result
            if path == "/api/login":
                if set(result) - {"email", "password"}:
                    raise ValueError("unknown fields")
                if not isinstance(result.get("email"), str) or len(result.get("email", "")) > 254:
                    raise ValueError("invalid email")
                pw = result.get("password")
                if not isinstance(pw, str) or not (1 <= len(pw) <= 256):
                    raise ValueError("invalid password")
                return result
            if path == "/api/login/totp":
                if set(result) - {"session_token", "totp_code"}:
                    raise ValueError("unknown fields")
                if not isinstance(result.get("session_token"), str) or not (12 <= len(result.get("session_token", "")) <= 256):
                    raise ValueError("invalid session token")
                code = result.get("totp_code")
                if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
                    raise ValueError("invalid totp code")
                return result
            if path == "/api/logout":
                if set(result):
                    raise ValueError("unknown fields")
                return result
            schemas = {
                "/api/cycle": {"instrument_id"},
                "/api/cycle-v2": {"instrument_id", "context"},
                "/api/research/run": {"instrument_id", "context"},
                "/api/discovery/run": set(), "/api/predictions/resolve": set(),
                "/api/data/reset-health": set(), "/api/lab": {"instrument_id"},
                "/api/backtest": {"instrument_id"}, "/api/kill-switch": {"active", "confirm"},
                "/api/live/disarm": set(), "/api/live/disconnect": set(), "/api/live/reconcile": set(),
            }
            if path not in schemas or set(result) - schemas[path]:
                raise ValueError("unknown route or fields")
            if "instrument_id" in result and (not isinstance(result["instrument_id"], str) or
                    not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", result["instrument_id"])):
                raise ValueError("invalid instrument")
            if "context" in result and not isinstance(result["context"], dict):
                raise ValueError("invalid context")
            if "active" in result and type(result["active"]) is not bool:
                raise ValueError("invalid switch")
            if "confirm" in result and (not isinstance(result["confirm"], str) or len(result["confirm"]) > 80):
                raise ValueError("invalid confirmation")
        return result

    def do_OPTIONS(self):
        return self._json({"error": "cross-origin requests disabled"}, 403)

    def do_GET(self):
        try:
            return self._do_GET()
        except Exception:
            return self._json({"error": "request failed"}, 400)

    def _do_GET(self):
        if not self._rate_ok():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        if environment() == "production":
            if not self._production_auth_ok("GET", path):
                return
        else:
            if not self._staging_authorized("GET", path):
                return
        qs = parse_qs(parsed.query)
        if path == "/":
            return self._static("index.html", "text/html; charset=utf-8")
        if path == "/dashboard.js":
            return self._static("dashboard.js", "text/javascript; charset=utf-8")
        if path == "/tokens.css":
            return self._static("tokens.css", "text/css; charset=utf-8")
        if path == "/fonts.css":
            return self._static("fonts.css", "text/css; charset=utf-8")
        if _is_font_path(path):
            name = path[len("/fonts/"):]
            return self._static("fonts/" + name, "font/woff2")
        if path == "/manifest.webmanifest":
            return self._static("manifest.webmanifest", "application/manifest+json")
        if path == "/sw.js":
            return self._static("sw.js", "application/javascript")
        if path == "/api/health":
            return self._json(_health_status())
        if path == "/api/ready":
            payload, status = _readiness_status()
            return self._json(payload, status)
        if path == "/api/verify":
            from .verification import verify_ledger
            return self._json(verify_ledger(ENGINE))
        if path == "/setup":
            return self._static("setup.html", "text/html; charset=utf-8")
        if path == "/setup.js":
            return self._static("setup.js", "text/javascript; charset=utf-8")


        if path == "/api/state":
            return self._json(ENGINE.dashboard_state())
        if path == "/api/decisions":
            return self._json({"decisions": ENGINE.store.recent_decisions(50)})
        if path == "/api/audit":
            return self._json({"audit": ENGINE.store.recent_audit(50)})
        if path == "/api/live/status":
            return self._json(ENGINE.live.state_dict())
        if path == "/api/markets":
            from . import instruments as _inst
            sources = {"BINANCE_PUBLIC", "STOOQ", "FRED", "SEC_EDGAR", "CBOE_DELAYED", "SYNTHETIC_REPLAY"}
            ac = (qs.get("asset_class") or [None])[0]
            items = _inst.all_instruments()
            if ac:
                items = [i for i in items if i.asset_class == ac.upper()]
            freshness = {}
            try:
                for row in ENGINE.store.recent_observations(200):
                    payload = row.get("payload") if isinstance(row, dict) else None
                    if not isinstance(payload, dict):
                        continue
                    iid = payload.get("instrument_id")
                    if not isinstance(iid, str) or iid in freshness:
                        continue
                    freshness[iid] = {"ts": row.get("ts"), "label": payload.get("label"),
                                      "observation_ts": payload.get("observation_ts")}
            except Exception:
                freshness = {}
            return self._json({"instruments": [i.to_dict() for i in items],
                               "eligibility": [_inst.eligibility(i, sources) for i in items],
                               "asset_classes": _inst.asset_classes(),
                               "freshness": freshness})
        if path == "/api/portfolio":
            return self._json({"portfolio": ENGINE.portfolio_snapshot(persist=False)})
        if path in ("/api/predictions/archive", "/api/predictions/archive/performance"):
            try:
                from .accountability import PredictionLedger
                history = _open_configured_history(readonly=True)
                try:
                    ledger = PredictionLedger(history, initialize=False)
                    if path.endswith("/performance"):
                        from .archive_reporting import prediction_report
                        return self._json(prediction_report(ledger))
                    return self._json({"predictions": ledger.list(), "note": "Archive ledger only; legacy records remain separate."})
                finally:
                    history.close()
            except (ValueError, OSError, sqlite3.Error):
                return self._json({"error": "archive unavailable or unreadable", "status": "ARCHIVE_UNAVAILABLE"}, 409)
        if path == "/api/predictions":
            return self._json({"predictions": ENGINE.store.list_predictions(100)})
        if path == "/api/phase4/research":
            return self._json(ENGINE.phase4_research_report())
        if path == "/api/phase4/portfolio-stress":
            return self._json(ENGINE.phase4_portfolio_stress())
        if path == "/api/data/archive-status":
            from .archive_status import archive_status
            return self._json(archive_status(os.environ.get("NEXUS_HISTORY_DB")))
        if path == "/api/data/inventory":
            return self._json(ENGINE.dataset_inventory())
        if path == "/api/data/reliability":
            return self._json(ENGINE.provider_reliability())
        if path == "/api/data/health":
            return self._json({"data_centre": ENGINE.data_health()})
        if path == "/api/lab":
            return self._json({"error": "use POST for experiment"}, 405)
        if path == "/api/data/observations":
            return self._json(ENGINE.data_observations(int((qs.get("limit") or ["50"])[0])))
        if path == "/api/models/performance":
            return self._json({"model_performance": ENGINE.model_performance()})
        if path == "/api/portfolio/advanced":
            return self._json({"portfolio": ENGINE.advanced_portfolio(persist=False)})
        if path == "/api/discovery":
            return self._json({"error": "use POST for experiment"}, 405)
        if path == "/api/research":
            iid = (qs.get("instrument_id") or ["EURUSD.SPOT"])[0]
            return self._json({"research": ENGINE.research_run(iid)})
        if path == "/api/regimes":
            return self._json({"regimes": ENGINE.store.recent_regimes(50),
                               "incidents": ENGINE.store.recent_incidents(20)})
        return self._json({"error": "not found", "path": path}, 404)

    def do_POST(self):
        if not self._rate_ok():
            return
        path = urlparse(self.path).path
        if environment() == "production":
            if not self._production_auth_ok("POST", path):
                return
        else:
            if not self._staging_authorized("POST", path):
                return
        if path == "/api/logout":
            # Logout needs no body (session comes from the X-Session-Token header).
            return self._handle_logout()
        try:
            body = self._staging_body(path)
        except (ValueError, UnicodeError):
            return self._json({"error": "invalid request body"}, 400)
        try:
            if path == "/api/cycle":
                iid = body.get("instrument_id")
                if iid:
                    return self._json({"result": ENGINE.run_cycle(iid)})
                return self._json({"results": ENGINE.run_all_cycles()})
            if path == "/api/cycle-v2":
                iid = body.get("instrument_id")
                ctx = body.get("context") or {}
                if iid:
                    return self._json({"result": ENGINE.run_cycle_v2(iid, context=ctx)})
                return self._json({"results": ENGINE.run_all_cycles_v2()})
            if path == "/api/research/run":
                return self._json({"research": ENGINE.research_run(
                    body.get("instrument_id", "EURUSD.SPOT"), context=body.get("context") or {})})
            if path == "/api/discovery/run":
                return self._json({"discovery": ENGINE.discovery_run()})
            if path in ("/api/predictions/archive/cycle", "/api/predictions/archive/resolve"):
                from .accountability import PredictionLedger
                from datetime import datetime, timezone
                history = _open_configured_history()
                try:
                    if path.endswith("/cycle"):
                        from .archive_workflow import archive_cycle
                        return self._json({"result": archive_cycle(history, body.get("instrument_id", ""), body.get("source", ""))})
                    return self._json({"resolution": PredictionLedger(history).resolve_pending(now=datetime.now(timezone.utc),
                        after_rowid=int(body.get("after_rowid", 0)))})
                finally:
                    history.close()
            if path == "/api/predictions/resolve":
                # Preserve the legacy response while resolving the separate
                # archive ledger when explicitly configured.
                result = {"resolution": ENGINE.resolve_predictions()}
                if os.environ.get("NEXUS_HISTORY_DB"):
                    from .accountability import PredictionLedger
                    from datetime import datetime, timezone
                    try:
                        history = _open_configured_history()
                        try:
                            result["archive_resolution"] = PredictionLedger(history).resolve_pending(now=datetime.now(timezone.utc))
                        finally:
                            history.close()
                    except (ValueError, OSError, sqlite3.Error):
                        # Legacy work already occurred: report its result, not an
                        # ambiguous error suggesting the whole request failed.
                        result["archive_resolution"] = {"status": "ARCHIVE_UNAVAILABLE"}
                return self._json(result)
            if path == "/api/data/reset-health":
                ENGINE.data_feed.reset_health()
                return self._json({"data_centre": ENGINE.data_health()})
            if path == "/api/lab":
                return self._json({"lab": ENGINE.lab_run(body.get("instrument_id", "EURUSD.SPOT"))})
            if path == "/api/backtest":
                iid = body.get("instrument_id", "EURUSD.SPOT")
                return self._json({"report": ENGINE.run_backtest(iid)})
            if path == "/api/kill-switch":
                if body.get("active") is True:
                    ENGINE.set_kill_switch(True)
                    return self._json({"kill_switch_active": True})
                ENGINE.set_kill_switch(False, body.get("confirm", ""))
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
            if path == "/api/login":
                return self._handle_login(body)
            if path == "/api/login/totp":
                return self._handle_totp(body)
            if path == "/api/logout":
                return self._handle_logout()
            if path == "/api/setup":
                return self._handle_setup(body)
        except LiveNotArmed:
            return self._json({"error": "paper-only"}, 403)
        except Exception:
            return self._json({"error": "request failed"}, 400)
        return self._json({"error": "not found", "path": path}, 404)


def _start_heartbeat():
    """Emit a heartbeat every N seconds (default 60s) and on start.

    Runs as a daemon thread; failures are swallowed so a heartbeat hiccup
    never takes down the server (the health endpoint reports honestly).
    """
    import threading
    interval = int(os.environ.get("NEXUS_HEARTBEAT_INTERVAL_SECONDS", "60"))
    stop = threading.Event()

    def loop():
        while not stop.wait(interval):
            try:
                ENGINE.store.heartbeat("dashboard")
            except Exception:
                pass

    t = threading.Thread(target=loop, daemon=True, name="heartbeat")
    t.start()
    try:
        ENGINE.store.heartbeat("dashboard")
    except Exception:
        pass
    return stop


def _start_heartbeat_if_needed():
    try:
        _start_heartbeat()
    except Exception:
        # Heartbeat is a liveness signal, not a startup gate. If it cannot be
        # started, health reports honestly rather than pretending.
        return None


_start_heartbeat_if_needed()


def _readiness_status() -> tuple[dict, int]:
    """Readiness probe — verifies required dependencies without disclosing
    any secrets, paths or connection strings, and with NO side effects:
    nothing is created, migrated or written from this request.

    Public (same spirit as /api/health) but intentionally different: it
    answers "is this deployment ready to take traffic?" with 200 only when
    the durable backend is reachable, migrations are applied, there are no
    failed (unrecoverable) outbox rows, and durable sessions are available in
    production; otherwise 503 with honest per-check detail. Owner setup is
    reported distinctly and never blocks the one-time setup route.
    """
    env = environment()
    production = env == "production"
    checks: dict = {}
    ready = True

    # --- database ---
    if not _pg.configured():
        checks["database"] = "not configured (outbox-local mode)"
        if production:
            ready = False
    else:
        import nexus_ai.pg as _pg_mod
        if _pg_mod.ping():
            checks["database"] = "ok"
        else:
            checks["database"] = "unreachable"
            ready = False

        # --- migrations (honest, read-only, never creates) ---
        try:
            from .migrations import migrations_applied as _migrations_applied
            m = _migrations_applied()
            if m.get("ok"):
                checks["migrations"] = "ok"
            elif m.get("registry_missing"):
                checks["migrations"] = "registry missing (not applied)"
                ready = False
            else:
                checks["migrations"] = "pending:" + ",".join(m.get("pending") or [])
                ready = False
        except Exception:
            checks["migrations"] = "unavailable"
            ready = False

    # --- outbox (failed rows are unrecoverable; pending is honest, not fatal) ---
    try:
        stats = ENGINE.store.outbox_stats()
        pending = int(stats.get("pending") or 0)
        failed = int(stats.get("failed") or 0)
        checks["outbox"] = {"pending": pending, "failed": failed}
        if failed > 0:
            checks["outbox"]["note"] = "failed rows present"
            ready = False
    except Exception:
        checks["outbox"] = "unavailable"
        ready = False

    # --- sessions ---
    from . import auth as _auth_mod
    try:
        if _auth_mod.sessions_durable():
            checks["sessions"] = "durable (durable across restarts)"
        else:
            checks["sessions"] = "in-memory (outbox-local dev mode)"
            if production:
                ready = False
    except Exception:
        checks["sessions"] = "unavailable"
        if production:
            ready = False

    # --- owner setup (distinct; the one-time setup route stays public) ---
    if _auth_mod.owner_configured():
        checks["owner_setup"] = "complete"
    else:
        checks["owner_setup"] = "owner_setup_required"
        # Not blocking readiness: the one-time setup route is public and the
        # operator must be able to complete it while the deploy is up.

    # --- feed honesty ---
    # Never probe live feeds inside a readiness check (healthchecks must not
    # hang on external calls). The mode is reported honestly instead.
    checks["feed"] = "LIVE (production feed, probed at /api/health)" if production else "SYNTHETIC_REPLAY (development/staging labelled feed)"

    # In dev/staging, readiness also passes in outbox-local mode (the local
    # SQLite outbox is the honest, intended dev store). In production,
    # outbox-local mode is not a ready deployment.
    if production and not _pg.configured():
        ready = False
    payload = {"ready": ready, "mode": env, "checks": checks}
    return payload, (200 if ready else 503)


def _ledger_summary() -> dict:
    """Honest lightweight ledger summary for the public health payload.

    No secrets or internal paths; no replay attempt on a GET.
    """
    try:
        store = ENGINE.store
        stats = store.outbox_stats()
        latest = store.heartbeat_latest()
        age = None
        if latest is not None and latest[0]:
            from datetime import datetime as _dt
            from datetime import timezone as _tz
            try:
                ts = _dt.fromisoformat(latest[0])
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=_tz.utc)
                age = max(0.0, (_dt.now(_tz.utc) - ts).total_seconds())
            except Exception:
                age = None
        fresh = age is not None and age <= 300.0
        return {"mode": store.ledger_mode,
                "outbox_pending": int(stats.get("pending") or 0),
                "outbox_failed": int(stats.get("failed") or 0),
                "heartbeat_fresh": fresh,
                "heartbeat_age_seconds": age}
    except Exception:
        return {"mode": getattr(ENGINE.store, "ledger_mode", "unknown"),
                "outbox_pending": None, "outbox_failed": None,
                "heartbeat_fresh": False, "heartbeat_age_seconds": None}


def _health_status() -> dict:
    """Return honest feed status. Production never reports SYNTHETIC_REPLAY.

    Per section A5 of docs/DY_TRADES_MASTER.md: production must never run
    synthetic replay. If a real feed cannot connect, the health endpoint says
    so plainly. Development/staging may use labelled synthetic replay.
    """
    env = environment()
    live = {"live_available": not ENGINE.live.paper_only,
            "paper_only": ENGINE.live.paper_only}

    if env == "production":
        feed = _production_feed_status()
        return {"ok": feed["ok"], "service": "dy-trades", "feed": feed["feed"],
                "feed_status": feed.get("status", ""),
                "provider": feed.get("provider", ""),
                "owner_configured": owner_configured(),
                "live": live,
                "ledger": _ledger_summary()}

    # Development / staging: labelled synthetic replay is permitted.
    return {"ok": True, "service": "dy-trades", "feed": "SYNTHETIC_REPLAY",
            "feed_status": "labelled_development_feed",
            "live": live,
            "ledger": _ledger_summary()}


# ---------------------------------------------------------------------------
# Production feed: live public data for BTC and ETH.
#
# Per docs/DY_TRADES_MASTER.md (section A5, section 41): production never runs
# synthetic replay. Kraken public data is used FIRST, Binance second — both
# need no API keys, so prices are live from the first deploy. The probe is
# cached briefly so the healthcheck and the dashboard do not hammer the APIs.
# ---------------------------------------------------------------------------

_PRODUCTION_PROBE_TTL_SECONDS = 20.0
_PRODUCTION_PROBE_CACHE = {"at": 0.0, "value": None}


def _probe_live_feed() -> dict:
    """Probe Kraken then Binance for BTC and ETH. Never fabricates LIVE."""
    import time as _time
    from .real_data import KrakenFeed, BinanceRestFeed

    instruments = ("BTCUSDT.SPOT", "ETHUSDT.SPOT")

    for provider_cls, label in ((KrakenFeed, "KRAKEN_PUBLIC"), (BinanceRestFeed, "BINANCE_PUBLIC")):
        try:
            feed = provider_cls()
            for iid in instruments:
                quote = feed.latest_quote(iid)
                if not quote or not (quote.bid and quote.ask):
                    raise ValueError("empty quote")
            return {"ok": True, "feed": "LIVE", "provider": label,
                    "status": f"{label} connected (BTC and ETH)"}
        except Exception:
            continue

    return {"ok": False, "feed": "UNAVAILABLE",
            "status": "Kraken and Binance both unreachable; no prices will be shown"}


def _production_feed_status() -> dict:
    """Liveness of the production feed. Never reports synthetic data."""
    import time as _time
    now = _time.time()
    cached = _PRODUCTION_PROBE_CACHE.get("value")
    if cached and now - _PRODUCTION_PROBE_CACHE["at"] < _PRODUCTION_PROBE_TTL_SECONDS:
        return cached
    result = _probe_live_feed()
    _PRODUCTION_PROBE_CACHE["at"] = now
    _PRODUCTION_PROBE_CACHE["value"] = result
    return result


def main():
    port = int(os.environ.get("PORT", "8000"))
    staging = environment() == "staging"
    if staging:
        validate_staging()
    host = os.environ.get("NEXUS_BIND_HOST", "127.0.0.1")
    production = environment() == "production"

    # Loopback-only outside production. In production the app may bind 0.0.0.0 to accept
    # Railway's external traffic — the owner-session authentication and production fail-closed
    # behaviour remain in force while this guard rejects 0.0.0.0 in development and staging.
    # (Bandit B104 flags the 0.0.0.0 literal on this line; the actual bind below is the
    # env-resolved host, which is rejected in dev/staging by the same guard.)
    if host != "127.0.0.1" and not (production and host == "0.0.0.0"):  # nosec
        raise ValueError("only 127.0.0.1 binding is supported outside production (or NEXUS_BIND_HOST=0.0.0.0 in production)")

    server = ThreadingHTTPServer((host, port), Handler)

    def _shutdown(signum, frame):
        # Graceful shutdown on SIGTERM/SIGINT (Railway/Docker/systemd).
        # server.shutdown() must NOT be called from the thread that runs
        # serve_forever() — it is scheduled on a helper thread instead.
        # The ledger/session persistence is closed here, synchronously, so
        # the durable store is never left in an unclear state.
        print(f"received signal {signum}; shutting down", flush=True)
        try:
            ENGINE.store.close()
        except Exception:
            pass

        def _finish():
            try:
                server.shutdown()
            except Exception:
                pass

        import threading as _threading
        _threading.Thread(target=_finish, daemon=True).start()

    import signal
    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    print(f"DY-TRADES listening on {host}:{port} (paper-only; live execution disabled)")
    try:
        server.serve_forever()
    finally:
        try:
            server.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
