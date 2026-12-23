"""Execution plane: paper routing + optional live routing via a connected
platform (MT4/MT5), gated by connection + explicit authorisation.

Live lifecycle:
  NOT_CONNECTED --connect(platform)--> CONNECTED --authorise(mandate)--> ARMED
  ARMED --disarm()/disconnect()--> CONNECTED / NOT_CONNECTED
Orders only route live while ARMED. A paper pass never auto-arms live.
Unknown broker outcomes enter UNKNOWN_REQUIRES_RECONCILIATION and are
never blindly resubmitted (blueprint §9).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .brokers import BrokerAdapter, BrokerConfig, ConnectionStatus, get_adapter
from .risk import OrderIntent, RiskGate

CONFIRM_PHRASE = "I AUTHORISE LIVE TRADING"


class LiveNotArmed(RuntimeError):
    pass


@dataclass
class LiveAuthorisation:
    authorised_by: str
    capital_mandate: float          # max capital exposed live (quote ccy)
    max_daily_loss: float
    instruments: List[str] = field(default_factory=list)
    confirm: str = ""

    def validate(self):
        if self.confirm != CONFIRM_PHRASE:
            raise ValueError(f"live authorisation requires confirm={CONFIRM_PHRASE!r}")
        if self.capital_mandate <= 0 or self.max_daily_loss <= 0:
            raise ValueError("capital_mandate and max_daily_loss must be positive")
        if not self.instruments:
            raise ValueError("authorisation must list at least one instrument")


class LiveSession:
    """Owns the optional live connection. Paper trading works without it."""

    def __init__(self, risk_gate: RiskGate, adapter: Optional[BrokerAdapter] = None, *, paper_only: bool = True):
        self.risk = risk_gate
        # Phase 4 is unconditionally paper-only; no runtime opt-out.
        self.paper_only = True
        self.adapter = adapter
        self.config: Optional[BrokerConfig] = None
        self.status: Optional[ConnectionStatus] = None
        self.authorisation: Optional[LiveAuthorisation] = None
        self.armed = False
        self.unknown_outcomes: List[dict] = []

    # -- connection -------------------------------------------------------
    def connect(self, platform: str, config: BrokerConfig | None = None,
                adapter: Optional[BrokerAdapter] = None) -> ConnectionStatus:
        cfg = config or BrokerConfig(platform=platform.upper())
        cfg.platform = platform.upper()
        self.config = cfg
        self.adapter = adapter or get_adapter(cfg.platform)
        self.status = self.adapter.connect(cfg)
        if not self.status.connected:
            self.armed = False
            self.authorisation = None
            self.risk.policy.live_trading_enabled = False
        return self.status

    def disconnect(self):
        if self.adapter:
            self.adapter.disconnect()
        self.armed = False
        self.authorisation = None
        self.risk.policy.live_trading_enabled = False
        if self.status:
            self.status = ConnectionStatus(self.status.platform, False, "DISCONNECTED")

    # -- authorisation ------------------------------------------------------
    def authorise(self, auth: LiveAuthorisation):
        if self.paper_only:
            raise LiveNotArmed("PHASE4_PAPER_ONLY: live authorisation disabled")
        if not self.adapter or not self.adapter.is_connected():
            raise LiveNotArmed("cannot authorise live: no platform connected "
                               "(connect MT4/MT5 first and test the connection)")
        auth.validate()
        self.authorisation = auth
        self.armed = True
        # Deterministic risk policy now permits LIVE mode, bounded by mandate.
        self.risk.policy.live_trading_enabled = True
        self.risk.policy.max_order_notional = min(self.risk.policy.max_order_notional,
                                                  auth.capital_mandate)
        self.risk.policy.max_position_notional = min(self.risk.policy.max_position_notional,
                                                     auth.capital_mandate)
        return self.state_dict()

    def disarm(self):
        self.armed = False
        self.risk.policy.live_trading_enabled = False

    def state_dict(self):
        return {
            "live_available": not self.paper_only,
            "paper_only": self.paper_only,
            "platform": self.config.platform if self.config else None,
            "connected": bool(self.adapter and self.adapter.is_connected()),
            "armed": self.armed,
            "connection": self.status.to_dict() if self.status else None,
            "authorisation": ({"by": self.authorisation.authorised_by,
                               "capital_mandate": self.authorisation.capital_mandate,
                               "max_daily_loss": self.authorisation.max_daily_loss,
                               "instruments": self.authorisation.instruments}
                              if self.authorisation else None),
            "config_public": self.config.public_dict() if self.config else None,
            "unknown_outcomes": list(self.unknown_outcomes),
            "next_step": ("Phase 4: paper-only; live execution disabled." if self.paper_only else None if self.armed else
                          "Connect MT4/MT5, then authorise a live mandate to arm live trading."
                          if (self.adapter and self.adapter.is_connected()) else
                          "Connect a platform (MT4/MT5) to enable the live option. Paper trading works now."),
        }

    # -- order routing --------------------------------------------------------
    def submit_live(self, intent: OrderIntent, quote, risk_verdict) -> dict:
        if self.paper_only:
            raise LiveNotArmed("PHASE4_PAPER_ONLY: live submission disabled")
        if not self.armed:
            raise LiveNotArmed("live trading is not armed (connect + authorise first)")
        if not risk_verdict.approved:
            return {"state": "REJECTED", "reason": "risk gate: " + "; ".join(risk_verdict.reasons)}
        if self.authorisation and intent.instrument_id not in self.authorisation.instruments:
            return {"state": "REJECTED",
                    "reason": f"instrument {intent.instrument_id} not in live mandate"}
        try:
            result = self.adapter.submit_order(intent, quote)
        except Exception as e:  # timeout etc: outcome unknown, do NOT resubmit
            result = {"state": "UNKNOWN_REQUIRES_RECONCILIATION", "reason": str(e),
                      "broker_order_id": ""}
        if result.get("state") == "UNKNOWN_REQUIRES_RECONCILIATION":
            self.unknown_outcomes.append({"client_order_id": intent.client_order_id,
                                          "instrument_id": intent.instrument_id,
                                          "reason": result.get("reason", "")})
        result["client_order_id"] = intent.client_order_id
        result["mode"] = "LIVE"
        result["platform"] = self.adapter.platform
        return result

    def reconcile(self) -> dict:
        if not self.adapter or not self.adapter.is_connected():
            raise LiveNotArmed("no platform connected to reconcile against")
        return self.adapter.reconcile()
