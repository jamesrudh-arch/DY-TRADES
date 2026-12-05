"""NEXUS-AI orchestrator — the vertical slice path (blueprint §7):

verified/labelled feed -> data validation -> features -> research candidate
-> independent challenge -> decision gates -> deterministic risk gate ->
paper order/fill -> ledger -> dashboard state.

Zero paper trades is a valid, first-class outcome when nothing qualifies.
Live routing exists only through LiveSession (connected platform + mandate).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from . import decision as dec
from . import instruments as inst_mod
from . import research as research_mod
from .backtest import run_backtest
from .execution import LiveSession
from .market_data import ReplayFeed, validate_quote
from .paper import PaperEngine
from .registry import ModelRegistry, ModelRecord
from .risk import OrderIntent, RiskGate, RiskPolicy
from .store import Store


class NexusEngine:
    def __init__(self, store: Store | None = None, seed: int = 7):
        self.store = store or Store(":memory:")
        self.feed = ReplayFeed(seed=seed)
        self.seed = seed
        self.paper = PaperEngine()
        self.risk = RiskGate(RiskPolicy())
        self.live = LiveSession(self.risk)
        self.registry = ModelRegistry()
        self._seed_accounts_and_models()

    def _seed_accounts_and_models(self):
        self.paper.create_account("paper-champion-momentum", "champion",
                                  "momentum-20", "momentum-20@v1", 100_000.0)
        self.paper.create_account("paper-challenger-meanrev", "challenger",
                                  "mean-reversion-5", "meanrev-5@v1", 100_000.0)
        self.paper.create_account("paper-candidate-momentum", "candidate",
                                  "momentum-20", "momentum-20@v1", 100_000.0)
        self.paper.create_account("paper-benchmark", "benchmark",
                                  "buy-and-hold-benchmark", "benchmark@v1", 100_000.0)
        self.registry.register(ModelRecord(
            name="momentum-20", version="v1", cohort="champion",
            validation={"oos_n": 0, "leakage_checked": False},
            data_lineage="synthetic replay (slice); real lineage required before promotion",
            code_ref="nexus_ai/research.py"))
        self.store.log("engine_started", {"mode": "PAPER_INTERNAL",
                                          "feed": "SYNTHETIC_REPLAY",
                                          "live_option": "MT4/MT5 via connect+authorise"})

    # -- one full cycle for one instrument --------------------------------
    def run_cycle(self, instrument_id: str, n_bars: int = 120) -> dict:
        inst = inst_mod.get(instrument_id)
        bars = self.feed.bars(instrument_id, n=n_bars)
        quote = self.feed.latest_quote(instrument_id, bars=bars)
        issues = validate_quote(quote, now=quote.ts)
        packet = research_mod.build_candidate(bars, quote)
        marks = {instrument_id: quote.mid}

        if packet is None:
            result = {"instrument_id": instrument_id, "state": dec.OBSERVING,
                      "candidate": None, "decision": None,
                      "reason": "NO_CANDIDATE: momentum below predeclared threshold; still observing",
                      "quote": quote.to_dict(), "data_quality_issues": issues,
                      "paper_order": None, "source": "SYNTHETIC_REPLAY"}
            self.store.log("cycle_no_candidate", {"instrument_id": instrument_id})
            return result

        self.store.save_candidate(packet)
        challenge = research_mod.challenge(packet, bars, quote, issues)
        packet["counter_evidence"] = challenge["counter_evidence"]
        packet["challenge"] = challenge
        decision = dec.evaluate(packet, challenge, issues)
        self.store.save_decision(decision.to_dict())
        self.store.save_prediction(packet["candidate_id"], {
            "side": packet["side"], "horizon": packet["horizon"],
            "expected_edge_bps": packet["expected_edge_bps"],
            "probability": None,  # slice makes no calibrated probability claim
            "outcome_side": None,  # unresolved in replay slice
        })

        result = {"instrument_id": instrument_id, "state": decision.state,
                  "candidate": packet, "challenge": challenge,
                  "decision": decision.to_dict(), "quote": quote.to_dict(),
                  "data_quality_issues": issues, "paper_order": None,
                  "source": "SYNTHETIC_REPLAY"}
        if decision.state != dec.QUALIFIED_FOR_PAPER:
            return result  # NO_TRADE: zero paper trades is correct behaviour

        # Deterministic risk gate — independent of the research thesis.
        intent = OrderIntent(
            client_order_id=f"paper-{uuid.uuid4().hex[:12]}",
            account_id="paper-champion-momentum",
            instrument_id=instrument_id, side=packet["side"],
            qty=self._suggest_qty(inst, quote.mid), order_type="MARKET", mode="PAPER")
        acct = self.paper.get_account(intent.account_id)
        pos = acct.position(instrument_id)
        verdict = self.risk.evaluate(
            intent, account_cash=acct.cash,
            position_notional=abs(pos.qty) * quote.mid * inst.contract_multiplier,
            gross_exposure=self._gross_exposure(acct, marks), quote=quote, now=quote.ts)
        result["risk_verdict"] = verdict.to_dict()
        result["order_intent"] = vars(intent)
        self.store.log("risk_verdict", {"candidate_id": packet["candidate_id"],
                                        "approved": verdict.approved, "reasons": verdict.reasons})
        if not verdict.approved:
            result["state"] = dec.SUSPENDED
            result["reason"] = "RISK_REJECTED: " + "; ".join(verdict.reasons)
            return result

        order = self.paper.submit(intent, quote, assumed_volume=bars[-1].volume)
        self.store.save_order(order.to_dict())
        result["paper_order"] = order.to_dict()
        result["reason"] = "QUALIFIED_FOR_PAPER and risk-approved; simulated fill recorded."
        return result

    def run_all_cycles(self, n_bars: int = 120) -> List[dict]:
        return [self.run_cycle(iid, n_bars=n_bars) for iid in inst_mod.INSTRUMENTS]

    def run_backtest(self, instrument_id: str, n_bars: int = 300) -> dict:
        bars = self.feed.bars(instrument_id, n=n_bars)
        report = run_backtest(bars, instrument_id)
        self.store.save_experiment(f"backtest:{instrument_id}", {
            "n_trades": report["n_trades"],
            "net_pnl": report["pnl_summary_net_of_costs"]["net_pnl"],
            "source": report["source"]})
        return report

    # -- live option ---------------------------------------------------------
    def live_submit_if_armed(self, instrument_id: str, side: str, qty: float) -> dict:
        """Route a live order ONLY if a platform is connected+armed and the
        deterministic risk gate approves. Used by tests/API after authorise."""
        inst = inst_mod.get(instrument_id)
        bars = self.feed.bars(instrument_id, n=60)
        quote = self.feed.latest_quote(instrument_id, bars=bars)
        intent = OrderIntent(f"live-{uuid.uuid4().hex[:12]}", "live-account",
                             instrument_id, side, qty, "MARKET", mode="LIVE")
        acct_cash = 1_000_000.0
        verdict = self.risk.evaluate(intent, account_cash=acct_cash,
                                     position_notional=0.0, gross_exposure=0.0, quote=quote, now=quote.ts)
        result = self.live.submit_live(intent, quote, verdict)
        self.store.log("live_submit", {"result": result})
        return result

    # -- helpers ---------------------------------------------------------------
    def _suggest_qty(self, inst, price: float) -> float:
        # 2% of champion paper cash per idea, rounded down to lot step.
        notional = 2_000.0
        raw = notional / max(price * inst.contract_multiplier, 1e-9)
        return inst.round_down_to_lot(raw) or inst.lot_step

    def _gross_exposure(self, acct, marks: Dict[str, float]) -> float:
        total = 0.0
        for iid, pos in acct.positions.items():
            if pos.qty and iid in marks:
                total += abs(pos.qty) * marks[iid] * inst_mod.get(iid).contract_multiplier
        return total

    def latest_marks(self) -> Dict[str, float]:
        marks = {}
        for iid in inst_mod.INSTRUMENTS:
            bars = self.feed.bars(iid, n=60)
            marks[iid] = self.feed.latest_quote(iid, bars=bars).mid
        return marks

    def dashboard_state(self) -> dict:
        marks = self.latest_marks()
        return {
            "system": "NEXUS-AI vertical slice",
            "version": "0.1.0-vertical-slice",
            "mode": "PAPER_INTERNAL (live optional via MT4/MT5 connect+authorise)",
            "feed_label": "SYNTHETIC_REPLAY — NOT LIVE MARKET DATA",
            "feed_source": "ReplayFeed (deterministic test double)",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "kill_switch_active": self.risk.policy.kill_switch_active,
            "risk_policy": self.risk.policy.to_dict(),
            "live": self.live.state_dict(),
            "instruments": [i.to_dict() for i in inst_mod.INSTRUMENTS.values()],
            "marks_synthetic_replay": marks,
            "paper_accounts": [a.to_dict(marks) for a in self.paper.accounts.values()],
            "recent_decisions": self.store.recent_decisions(10),
            "recent_orders": self.store.recent_orders(10),
            "recent_audit": self.store.recent_audit(15),
            "ledger_counts": self.store.counts(),
            "models": self.registry.list_models(),
            "champion_model": (self.registry.champion("momentum-20").to_dict()
                               if self.registry.champion("momentum-20") else None),
            "honesty": [
                "Prices shown are synthetic replay values, never live quotes.",
                "Paper fills use modelled spread/slippage/fees; they will not equal live fills.",
                "No calibrated probability or 99.9% claim is made in this slice.",
                "Live trading routes only after connecting MT4/MT5 and authorising a mandate.",
            ],
        }
