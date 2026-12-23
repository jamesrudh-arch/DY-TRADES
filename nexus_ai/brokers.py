"""Broker / platform adapters — MT5, MT4 bridge, and internal paper.

Live trading is an OPTION that becomes available when a platform is
connected and authorised (see nexus_ai.execution.LiveSession). It is off
by default only in the sense that nothing is connected or authorised yet:
connect MT4/MT5 (or another adapter), test the connection, authorise a
mandate, arm live — then orders can route to that platform.

Honesty rule: an adapter that cannot reach a real terminal/bridge reports
that plainly. It never fabricates a connection, account, or fill.
Credentials are taken from the runtime environment / caller config at
connect time, are never stored in source, logs, or the dashboard, and
live keys must have withdrawals disabled where the platform allows it.
"""
from __future__ import annotations

import json
import socket
from dataclasses import dataclass, field
from typing import Optional

from .risk import OrderIntent


@dataclass
class BrokerConfig:
    platform: str = "MT5"            # MT5 | MT4 | PAPER_INTERNAL
    login: str = ""
    password: str = ""               # runtime only; never persisted/logged
    server: str = ""                 # e.g. broker demo/live server name (MT5)
    terminal_path: str = ""          # path to terminal64.exe (MT5, Windows)
    host: str = "127.0.0.1"          # MT4 bridge host
    port: int = 9050                 # MT4 bridge port (EA listens here)
    symbol_map: dict = field(default_factory=dict)  # instrument_id -> broker symbol

    def public_dict(self):
        """Safe-to-display view: no password, ever."""
        return {"platform": self.platform, "login": self.login,
                "server": self.server, "host": self.host, "port": self.port,
                "terminal_path": self.terminal_path,
                "password_configured": bool(self.password)}


@dataclass
class ConnectionStatus:
    platform: str
    connected: bool
    status: str
    detail: str = ""
    account_id: str = ""
    currency: str = ""
    balance: Optional[float] = None

    def to_dict(self):
        return dict(vars(self))


class BrokerNotConnected(RuntimeError):
    pass


class BrokerAdapter:
    """Common interface every platform adapter implements."""
    platform = "GENERIC"

    def connect(self, config: BrokerConfig) -> ConnectionStatus:
        raise NotImplementedError

    def disconnect(self):
        pass

    def is_connected(self) -> bool:
        return False

    def account_info(self) -> dict:
        raise BrokerNotConnected(f"{self.platform} not connected")

    def submit_order(self, intent: OrderIntent, quote) -> dict:
        raise BrokerNotConnected(f"{self.platform} not connected")

    def cancel_order(self, broker_order_id: str) -> dict:
        raise BrokerNotConnected(f"{self.platform} not connected")

    def reconcile(self) -> dict:
        raise BrokerNotConnected(f"{self.platform} not connected")


class MT5Adapter(BrokerAdapter):
    """MetaTrader 5 via the official `MetaTrader5` Python package.

    Real requirements (docs/01 §5): Windows host with the MT5 terminal
    installed and running/logged in, `pip install MetaTrader5`, and a
    broker account (demo first). On Linux/iPhone-only setups this adapter
    cannot connect — it says so instead of pretending.
    """
    platform = "MT5"

    def __init__(self):
        self._mt5 = None
        self._connected = False
        self._config: Optional[BrokerConfig] = None
        self._account = {}

    def _load(self):
        if self._mt5 is None:
            try:
                import MetaTrader5 as mt5  # type: ignore
                self._mt5 = mt5
            except Exception:
                self._mt5 = False
        return self._mt5 or None

    def connect(self, config: BrokerConfig) -> ConnectionStatus:
        self._config = config
        mt5 = self._load()
        if mt5 is None:
            return ConnectionStatus("MT5", False, "MT5_PACKAGE_NOT_INSTALLED",
                "Install MetaTrader5 (`pip install MetaTrader5`) on a Windows host "
                "with the MT5 terminal running, then connect again. "
                "See docs/04_handoff_iphone.md.")
        kwargs = {}
        if config.terminal_path:
            kwargs["path"] = config.terminal_path
        if config.login:
            kwargs["login"] = int(config.login)
        if config.password:
            kwargs["password"] = config.password
        if config.server:
            kwargs["server"] = config.server
        ok = mt5.initialize(**kwargs)
        if not ok:
            return ConnectionStatus("MT5", False, "MT5_INITIALIZE_FAILED",
                                    f"mt5.initialize() failed: {mt5.last_error()}")
        info = mt5.account_info()
        if info is None:
            mt5.shutdown()
            return ConnectionStatus("MT5", False, "MT5_NO_ACCOUNT",
                                    f"No logged-in account: {mt5.last_error()}")
        self._connected = True
        self._account = {"login": str(info.login), "currency": info.currency,
                         "balance": float(info.balance), "server": info.server,
                         "trade_allowed": bool(info.trade_allowed)}
        return ConnectionStatus("MT5", True, "CONNECTED",
                                "MT5 terminal initialised and account read.",
                                account_id=str(info.login), currency=info.currency,
                                balance=float(info.balance))

    def disconnect(self):
        if self._mt5 and self._connected:
            self._mt5.shutdown()
        self._connected = False

    def is_connected(self):
        return self._connected

    def account_info(self):
        if not self._connected:
            raise BrokerNotConnected("MT5 not connected")
        return dict(self._account)

    def _symbol(self, instrument_id: str) -> str:
        cfg = self._config
        if cfg and instrument_id in cfg.symbol_map:
            return cfg.symbol_map[instrument_id]
        # EURUSD.SPOT -> EURUSD ; ES.FUT -> ES (broker suffixes vary — map in config)
        return instrument_id.split(".")[0]

    def submit_order(self, intent: OrderIntent, quote) -> dict:
        if not self._connected:
            raise BrokerNotConnected("MT5 not connected")
        mt5 = self._mt5
        symbol = self._symbol(intent.instrument_id)
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return {"state": "REJECTED", "reason": f"symbol not available: {symbol}",
                    "broker_order_id": ""}
        order_type = mt5.TRADE_ACTION_DEAL
        req_type = mt5.ORDER_TYPE_BUY if intent.side == "BUY" else mt5.ORDER_TYPE_SELL
        price = tick.ask if intent.side == "BUY" else tick.bid
        req = {"action": order_type, "symbol": symbol, "volume": float(intent.qty),
               "type": req_type, "price": float(price), "deviation": 20,
               "magic": 20261205, "comment": f"nexus:{intent.client_order_id[:24]}",
               "type_time": mt5.ORDER_TIME_GTC, "type_filling": mt5.ORDER_FILLING_IOC}
        result = mt5.order_send(req)
        if result is None:
            # Unknown outcome: caller must reconcile, never blind-resubmit.
            return {"state": "UNKNOWN_REQUIRES_RECONCILIATION",
                    "reason": f"order_send returned None: {mt5.last_error()}",
                    "broker_order_id": ""}
        done = result.retcode == mt5.TRADE_RETCODE_DONE
        return {"state": "FILLED" if done else "REJECTED",
                "reason": str(result.comment), "broker_order_id": str(result.order),
                "filled_price": float(result.price), "filled_qty": float(result.volume),
                "retcode": int(result.retcode)}

    def cancel_order(self, broker_order_id: str) -> dict:
        if not self._connected:
            raise BrokerNotConnected("MT5 not connected")
        mt5 = self._mt5
        req = {"action": mt5.TRADE_ACTION_REMOVE, "order": int(broker_order_id)}
        r = mt5.order_send(req)
        return {"state": "CANCELLED" if r is not None and r.retcode == mt5.TRADE_RETCODE_DONE
                else "REJECTED", "broker_order_id": str(broker_order_id)}

    def reconcile(self) -> dict:
        if not self._connected:
            raise BrokerNotConnected("MT5 not connected")
        mt5 = self._mt5
        positions = mt5.positions_get() or []
        orders = mt5.orders_get() or []
        return {"positions": [{"ticket": int(p.ticket), "symbol": p.symbol,
                                "volume": float(p.volume), "price_open": float(p.price_open)}
                               for p in positions],
                "open_orders": [{"ticket": int(o.ticket), "symbol": o.symbol,
                                  "volume_current": float(o.volume_current)} for o in orders],
                "account": dict(self._account)}


class MT4BridgeAdapter(BrokerAdapter):
    """MetaTrader 4 via a bridge EA (MT4 has no official Python API).

    Contract: an Expert Advisor in the running MT4 terminal listens on
    TCP host:port and speaks newline-delimited JSON:
      -> {"cmd":"ping"}                       <- {"pong":true,"account":"123","currency":"USD","balance":...}
      -> {"cmd":"order","symbol":"EURUSD","side":"BUY","volume":0.01,
          "price":0,"magic":20261205,"comment":"nexus:..."}
                                              <- {"state":"FILLED","ticket":456,"price":1.085}
      -> {"cmd":"cancel","ticket":456}        <- {"state":"CANCELLED"}
      -> {"cmd":"reconcile"}                  <- {"positions":[...],"open_orders":[...]}
    If the bridge is unreachable, connect() reports that — no fake fills.
    The EA-side skeleton is documented in docs/02 §9.
    """
    platform = "MT4"

    def __init__(self, timeout_sec: float = 5.0):
        self._connected = False
        self._config: Optional[BrokerConfig] = None
        self._account = {}
        self.timeout = timeout_sec

    def _send(self, payload: dict) -> dict:
        cfg = self._config
        with socket.create_connection((cfg.host, cfg.port), timeout=self.timeout) as s:
            s.sendall((json.dumps(payload) + "\n").encode())
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        return json.loads(buf.decode().strip())

    def connect(self, config: BrokerConfig) -> ConnectionStatus:
        self._config = config
        try:
            resp = self._send({"cmd": "ping"})
        except Exception as e:
            self._connected = False
            return ConnectionStatus("MT4", False, "MT4_BRIDGE_UNREACHABLE",
                f"Cannot reach MT4 bridge EA at {config.host}:{config.port} ({e}). "
                "Start the NEXUS bridge EA in your MT4 terminal, then connect again.")
        if not resp.get("pong"):
            return ConnectionStatus("MT4", False, "MT4_BRIDGE_BAD_RESPONSE",
                                    f"Unexpected bridge reply: {resp!r}")
        self._connected = True
        self._account = {"login": str(resp.get("account", "")),
                         "currency": resp.get("currency", ""),
                         "balance": resp.get("balance")}
        return ConnectionStatus("MT4", True, "CONNECTED",
                                "MT4 bridge EA responded to ping.",
                                account_id=self._account["login"],
                                currency=self._account["currency"],
                                balance=self._account.get("balance"))

    def disconnect(self):
        self._connected = False

    def is_connected(self):
        return self._connected

    def account_info(self):
        if not self._connected:
            raise BrokerNotConnected("MT4 bridge not connected")
        return dict(self._account)

    def _symbol(self, instrument_id: str) -> str:
        cfg = self._config
        if cfg and instrument_id in cfg.symbol_map:
            return cfg.symbol_map[instrument_id]
        return instrument_id.split(".")[0]

    def submit_order(self, intent: OrderIntent, quote) -> dict:
        if not self._connected:
            raise BrokerNotConnected("MT4 bridge not connected")
        price = 0.0
        if quote is not None:
            price = quote.ask if intent.side == "BUY" else quote.bid
        resp = self._send({"cmd": "order", "symbol": self._symbol(intent.instrument_id),
                           "side": intent.side, "volume": float(intent.qty),
                           "price": float(price), "magic": 20261205,
                           "comment": f"nexus:{intent.client_order_id[:24]}"})
        return {"state": resp.get("state", "REJECTED"),
                "reason": resp.get("reason", ""), "broker_order_id": str(resp.get("ticket", "")),
                "filled_price": resp.get("price"), "filled_qty": resp.get("volume")}

    def cancel_order(self, broker_order_id: str) -> dict:
        if not self._connected:
            raise BrokerNotConnected("MT4 bridge not connected")
        resp = self._send({"cmd": "cancel", "ticket": int(broker_order_id)})
        return {"state": resp.get("state", "REJECTED"), "broker_order_id": str(broker_order_id)}

    def reconcile(self) -> dict:
        if not self._connected:
            raise BrokerNotConnected("MT4 bridge not connected")
        return self._send({"cmd": "reconcile"})


class FakeBrokerAdapter(BrokerAdapter):
    """Test double ONLY — records orders, never touches real money."""
    platform = "FAKE_TEST_DOUBLE"

    def __init__(self, connected=True):
        self._connected = connected
        self.orders = []
        self.config = None

    def connect(self, config: BrokerConfig) -> ConnectionStatus:
        self.config = config
        self._connected = True
        return ConnectionStatus("FAKE_TEST_DOUBLE", True, "CONNECTED",
                                "test double", account_id="fake-1", currency="USD", balance=100000.0)

    def disconnect(self):
        self._connected = False

    def is_connected(self):
        return self._connected

    def account_info(self):
        if not self._connected:
            raise BrokerNotConnected("fake not connected")
        return {"login": "fake-1", "currency": "USD", "balance": 100000.0}

    def submit_order(self, intent: OrderIntent, quote) -> dict:
        if not self._connected:
            raise BrokerNotConnected("fake not connected")
        self.orders.append(intent)
        price = quote.ask if intent.side == "BUY" else quote.bid
        return {"state": "FILLED", "reason": "fake fill", "broker_order_id": f"fake-{len(self.orders)}",
                "filled_price": price, "filled_qty": intent.qty}

    def cancel_order(self, broker_order_id: str) -> dict:
        return {"state": "CANCELLED", "broker_order_id": broker_order_id}

    def reconcile(self) -> dict:
        return {"positions": [], "open_orders": [], "account": self.account_info()}


def get_adapter(platform: str) -> BrokerAdapter:
    p = (platform or "").upper()
    if p == "MT5":
        return MT5Adapter()
    if p == "MT4":
        return MT4BridgeAdapter()
    if p in ("FAKE", "TEST"):
        return FakeBrokerAdapter()
    raise ValueError(f"unsupported live platform {platform!r} (supported: MT5, MT4). "
                     "Internal paper trading needs no platform connection.")
