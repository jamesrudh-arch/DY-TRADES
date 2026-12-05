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
        # Alias fix (Phase-3 audit): cohort label alone never set the champion
        # alias, so champion() returned None. Alias points at v1 (seed incumbent,
        # NOT a validated promotion — validation fields above remain empty).
        self.registry._champion["momentum-20"] = "v1"
        self.registry._history["momentum-20"] = ["v1"]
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

    # -- Phase 2: real-data failover + advanced research -------------------
    @property
    def data_feed(self):
        """Shared FailoverFeed (Binance public → Stooq → labelled replay)."""
        if getattr(self, "_failover", None) is None:
            from .real_data import BinanceRestFeed, FailoverFeed, StooqFeed
            self._binance = BinanceRestFeed()
            self._stooq = StooqFeed()
            self._failover = FailoverFeed([self._binance, self._stooq],
                                          replay=self.feed, allow_synthetic_fallback=True)
        return self._failover

    def data_health(self) -> dict:
        feed = self.data_feed
        sources = {"BINANCE_PUBLIC", "STOOQ", "SYNTHETIC_REPLAY"}
        return {"providers": feed.health(), "last_provider": feed.last_provider,
                "last_label": feed.last_label,
                "instruments_eligible": [inst_mod.eligibility(i, sources)
                                         for i in inst_mod.all_instruments()],
                "note": "Provider DOWN = unreachable from this host (honest status, circuit-breaker on). "
                        "Replay fallback is always labelled SYNTHETIC_REPLAY."}

    def run_cycle_v2(self, instrument_id: str, n_bars: int = 120,
                     context: Optional[dict] = None) -> dict:
        """Phase-2 pipeline: failover feed → quality → candidate → 11-gate
        verification (8 disciplines + adversarial + portfolio) → risk →
        paper (incl. stop/funding/expiry handling) → prediction ledger."""
        from .portfolio import exposures as pf_exposures, portfolio_fit_check
        from .real_data import quality_report
        from .verification import verify
        inst = inst_mod.get(instrument_id)
        feed = self.data_feed
        try:
            bars = feed.bars(instrument_id, n=n_bars)
        except Exception as e:
            self.store.save_incident("data_all_providers_failed",
                                     {"instrument_id": instrument_id, "error": str(e)})
            bars = self.feed.bars(instrument_id, n=n_bars)
        provider_label = feed.last_label or (bars[0].source if bars else None)
        quote = self.feed.latest_quote(instrument_id, bars=bars) \
            if provider_label and "SYNTHETIC" in str(provider_label) else None
        if quote is None:
            # real bars: derive quote from last close (labelled by bar source)
            from .market_data import Quote as _Q
            last = bars[-1]
            half = max(inst.max_spread_bps * 0.15, 1.0) / 2.0 / 10_000.0
            quote = _Q(instrument_id, round(last.close * (1 - half), 8),
                       round(last.close * (1 + half), 8), last.ts, last.seq + 1,
                       source=bars[0].source, receive_ts=last.ts)
        quality = quality_report(bars, quote)
        from .real_data import Observation, classify_source, lineage_hash, verify_timestamps
        ts_check = verify_timestamps(bars, quote, now=quote.ts)
        lineage = lineage_hash(bars)
        obs = Observation(instrument_id=instrument_id,
                          source=bars[0].source if bars else (feed.last_provider or "UNKNOWN"),
                          label=classify_source(bars[0].source) if bars else "SYNTHETIC_REPLAY",
                          observation_ts=quote.ts.isoformat(),
                          received_latency_ms=getattr(feed, "last_latency_ms", None),
                          quality_ok=quality["ok"] and ts_check["ok"],
                          lineage=lineage)
        self.store.save_observation({**obs.to_dict(), "provider": feed.last_provider,
                                     "provider_label": provider_label,
                                     "quality": quality, "timestamps": ts_check,
                                     "n_bars": len(bars)})
        packet = research_mod.build_candidate(bars, quote)
        marks = self.latest_marks()
        marks[instrument_id] = quote.mid
        base = {"instrument_id": instrument_id, "provider_label": provider_label,
                "provider": feed.last_provider, "quality": quality,
                "data_label": obs.label, "data_source": obs.source,
                "observation_ts": obs.observation_ts,
                "latency_ms": obs.received_latency_ms,
                "lineage_hash": lineage, "timestamp_check": ts_check,
                "quote": quote.to_dict(), "source": bars[0].source if bars else None}
        if packet is None:
            self.store.save_regime(instrument_id, {"state": dec.OBSERVING})
            return {**base, "state": dec.OBSERVING, "candidate": None,
                    "reason": "NO_CANDIDATE: below predeclared momentum threshold; still observing",
                    "paper_order": None, "verification": None}
        self.store.save_candidate(packet)
        # portfolio fit (gate 10)
        acct0 = self.paper.get_account("paper-champion-momentum")
        positions = [{"instrument_id": iid, "qty": p.qty}
                     for iid, p in acct0.positions.items() if p.qty != 0]
        proposed = self._suggest_qty(inst, quote.mid) * quote.mid * inst.contract_multiplier
        fit = portfolio_fit_check(instrument_id, packet["side"], proposed,
                                  positions, marks)
        report = verify(packet, bars, quote, context=context, portfolio_check=fit,
                        data_issues=quality["issues"] if not quality["ok"] else [])
        self.store.save_decision({"candidate_id": packet["candidate_id"],
                                  "state": report["state"], "reasons": report["reasons"]})
        self.store.save_regime(instrument_id, report["regime"])
        quant = next((r for r in report["discipline_reports"]
                      if r["discipline"] == "QUANTITATIVE"), {})
        p_up = quant.get("evidence", {}).get("p_up_uncalibrated")
        self.store.save_prediction(packet["candidate_id"], {
            "candidate_id": packet["candidate_id"],
            "instrument_id": instrument_id, "side": packet["side"],
            "horizon_bars": 20, "as_of_bar_index": len(bars) - 1,
            "probability_up_uncalibrated": p_up,
            "probability_of_side": (p_up if packet["side"] == "BUY" else
                                    (1 - p_up if p_up is not None else None)),
            "expected_edge_bps": packet["expected_edge_bps"],
            "invalidation": packet["invalidation_conditions"],
            "model_version": packet["model_version"], "regime": report["regime"],
            "outcome_side": None})
        result = {**base, "state": report["state"], "candidate": packet,
                  "verification": report, "paper_order": None}
        if report["state"] != dec.QUALIFIED_FOR_PAPER:
            return result
        intent = OrderIntent(f"paper-{uuid.uuid4().hex[:12]}",
                             "paper-champion-momentum", instrument_id, packet["side"],
                             self._suggest_qty(inst, quote.mid), "MARKET", mode="PAPER")
        acct = self.paper.get_account(intent.account_id)
        pos = acct.position(instrument_id)
        verdict = self.risk.evaluate(
            intent, account_cash=acct.cash,
            position_notional=abs(pos.qty) * quote.mid * inst.contract_multiplier,
            gross_exposure=self._gross_exposure(acct, marks), quote=quote, now=quote.ts)
        result["risk_verdict"] = verdict.to_dict()
        if not verdict.approved:
            result["state"] = dec.SUSPENDED
            result["reason"] = "RISK_REJECTED: " + "; ".join(verdict.reasons)
            return result
        # contract lifecycle + carry before filling (expiry first)
        expiries = self.paper.check_expiry(intent.account_id, quote)
        if expiries:
            result["expiry_actions"] = expiries
        order = self.paper.submit(intent, quote, assumed_volume=bars[-1].volume)
        self.store.save_order(order.to_dict())
        result["paper_order"] = order.to_dict()
        result["reason"] = "QUALIFIED_FOR_PAPER (11 gates) + risk-approved; simulated fill recorded."
        return result

    def run_all_cycles_v2(self, n_bars: int = 120) -> List[dict]:
        return [self.run_cycle_v2(iid, n_bars=n_bars) for iid in inst_mod.INSTRUMENTS]

    def resolve_predictions(self) -> dict:
        """Resolve open predictions whose horizon has elapsed in the replay
        bar series (evaluation only — never feeds trading decisions)."""
        resolved = 0
        for row in self.store.list_predictions(limit=200):
            p = row["payload"]
            if p.get("outcome_side") or p.get("resolution"):
                continue
            iid, idx, horizon = p.get("instrument_id"), p.get("as_of_bar_index"), p.get("horizon_bars", 20)
            if iid is None or idx is None:
                continue
            bars = self.feed.bars(iid, n=idx + horizon + 2)
            if len(bars) <= idx + horizon:
                continue
            entry, exit_ = bars[idx].close, bars[idx + horizon].close
            outcome_side = "BUY" if exit_ >= entry else "SELL"
            # find prediction row id by scanning with ids
            resolved += 1
            p["outcome_side"] = outcome_side
            p["resolution"] = {"entry_close": entry, "exit_close": exit_,
                               "correct": outcome_side == p.get("side"),
                               "resolved_with": "SYNTHETIC_REPLAY bars (evaluation)"}
            # persist via direct update keyed by candidate
            with self.store._lock:
                rows = self.store._conn.execute(
                    "SELECT id,payload FROM predictions").fetchall()
                for rid, raw in rows:
                    import json as _json
                    pl = _json.loads(raw)
                    if pl.get("candidate_id") == p.get("candidate_id") and not pl.get("resolution"):
                        pl["outcome_side"] = outcome_side; pl["resolution"] = p["resolution"]
                        self.store._conn.execute("UPDATE predictions SET payload=? WHERE id=?",
                                                 (_json.dumps(pl, default=str), rid))
                self.store._conn.commit()
        preds = [r["payload"] for r in self.store.list_predictions(limit=200)]
        return {"resolved_this_call": resolved, "predictions": preds}

    def portfolio_snapshot(self) -> dict:
        from .portfolio import correlations, exposures as pf_exposures, margin_utilisation, stress_test
        marks = self.latest_marks()
        acct = self.paper.get_account("paper-champion-momentum")
        positions = [{"instrument_id": iid, "qty": p.qty}
                     for iid, p in acct.positions.items() if p.qty != 0]
        bars_by = {iid: self.feed.bars(iid, n=120) for iid in inst_mod.INSTRUMENTS}
        snap = {"exposures": pf_exposures(positions, marks),
                "correlations": correlations(bars_by),
                "stress": stress_test(positions, marks),
                "margin": margin_utilisation(acct.cash, positions, marks),
                "positions": positions,
                "note": "Marks are synthetic replay; correlations/stress are methodology on labelled data."}
        self.store.save_portfolio_snapshot(snap)
        return snap

    def lab_run(self, instrument_id: str) -> dict:
        from .lab import (benchmark_buy_hold, drift_check, parameter_sensitivity,
                          regime_split, stress_backtest)
        bars = self.feed.bars(instrument_id, n=300)
        report = {"instrument_id": instrument_id,
                  "sensitivity": parameter_sensitivity(bars, instrument_id),
                  "regime_split": regime_split(bars, instrument_id),
                  "stress": stress_backtest(bars, instrument_id),
                  "benchmark": benchmark_buy_hold(bars),
                  "drift": drift_check(bars),
                  "source": "SYNTHETIC_REPLAY (methodology evaluation, not market evidence)"}
        self.store.save_experiment(f"lab:{instrument_id}",
                                   {"trials": report["sensitivity"]["n_trials"]})
        return report

    # -- Phase 3: model intelligence / discovery / advanced portfolio -----
    def model_performance(self) -> dict:
        from .models_eval import model_performance_report
        preds = [r["payload"] for r in self.store.list_predictions(limit=500)]
        report = model_performance_report(preds)
        gate = None
        champ = self.registry.champion("momentum-20")
        if champ:
            gate = self.registry.strict_promotion_gate("momentum-20", champ.version, preds)
        report["champion_promotion_gate"] = gate
        report["experiments_run_total"] = self.store.counts().get("experiments_run", 0)
        return report

    def advanced_portfolio(self) -> dict:
        from .portfolio import advanced_portfolio_report
        marks = self.latest_marks()
        acct = self.paper.get_account("paper-champion-momentum")
        positions = [{"instrument_id": iid, "qty": p.qty}
                     for iid, p in acct.positions.items() if p.qty != 0]
        bars_by = {iid: self.feed.bars(iid, n=120) for iid in inst_mod.INSTRUMENTS}
        report = advanced_portfolio_report(positions, bars_by, marks, acct.cash)
        self.store.save_portfolio_snapshot(report)
        return report

    def discovery_run(self) -> dict:
        from .discovery import discover_hypotheses, evaluate_hypotheses, overfitting_report
        from .lab import parameter_sensitivity
        bars_by = {iid: self.feed.bars(iid, n=300) for iid in inst_mod.INSTRUMENTS}
        hyps = discover_hypotheses(bars_by)
        results = evaluate_hypotheses(bars_by, hyps)
        sens = parameter_sensitivity(bars_by["EURUSD.SPOT"], "EURUSD.SPOT")
        overfit = overfitting_report(sens["results"])
        for r in results:
            self.store.save_experiment(f"discovery:{r['hypothesis_id']}",
                                       {"verdict": r["verdict"]})
        supported = [r for r in results if r["verdict"] == "SUPPORTED_IN_SAMPLE"]
        return {"hypotheses_tested": len(results), "supported_in_sample": len(supported),
                "rejected": len(results) - len(supported), "results": results,
                "overfitting": overfit,
                "note": "In-sample support is NOT validation. Supported hypotheses must still "
                        "pass walk-forward OOS + paper cohorts before any promotion.",
                "source": "SYNTHETIC_REPLAY bars (discovery methodology on labelled data)"}

    def research_run(self, instrument_id: str, context: Optional[dict] = None) -> dict:
        """Full discipline reports for one instrument (explainability endpoint)."""
        from .intelligence import regime_transition, run_all_disciplines
        inst = inst_mod.get(instrument_id)
        bars = self.feed.bars(instrument_id, n=120)
        quote = self.feed.latest_quote(instrument_id, bars=bars)
        reports = run_all_disciplines(bars, quote, inst, context or {})
        return {"instrument_id": instrument_id, "source": bars[0].source,
                "disciplines": reports, "regime_transition": regime_transition(bars),
                "note": "Discipline stances are evidence, not votes. Conflicts are preserved."}

    def data_observations(self, limit: int = 50) -> dict:
        return {"observations": self.store.recent_observations(limit),
                "providers": self.data_feed.health(),
                "last_latency_ms": getattr(self.data_feed, "last_latency_ms", None),
                "last_provider": self.data_feed.last_provider,
                "last_label": self.data_feed.last_label}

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
