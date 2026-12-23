"""Opportunity qualification state machine (blueprint §6).

States: OBSERVING -> RESEARCHING -> CHALLENGING -> QUALIFIED_FOR_PAPER /
REJECTED / INSUFFICIENT_EVIDENCE -> PAPER_VALIDATED -> LIVE_ELIGIBLE ->
LIVE_ACTIVE, plus SUSPENDED / EXPIRED.

This module can only reach QUALIFIED_FOR_PAPER. LIVE_ELIGIBLE requires a
separate, explicit authorisation record — a paper pass never grants it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

OBSERVING = "OBSERVING"
RESEARCHING = "RESEARCHING"
CHALLENGING = "CHALLENGING"
QUALIFIED_FOR_PAPER = "QUALIFIED_FOR_PAPER"
REJECTED = "REJECTED"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
PAPER_VALIDATED = "PAPER_VALIDATED"
LIVE_ELIGIBLE = "LIVE_ELIGIBLE"
LIVE_ACTIVE = "LIVE_ACTIVE"
SUSPENDED = "SUSPENDED"
EXPIRED = "EXPIRED"

MIN_BARS = 25


@dataclass
class Decision:
    candidate_id: str
    state: str
    reasons: List[str] = field(default_factory=list)
    gates: dict = field(default_factory=dict)
    transitions: List[str] = field(default_factory=list)

    @property
    def is_no_trade(self) -> bool:
        return self.state in (REJECTED, INSUFFICIENT_EVIDENCE)

    def to_dict(self):
        return {"candidate_id": self.candidate_id, "state": self.state,
                "reasons": self.reasons, "gates": self.gates,
                "transitions": self.transitions,
                "is_no_trade": self.state in (REJECTED, INSUFFICIENT_EVIDENCE)}


def evaluate(packet: dict, challenge_result: dict,
             data_quality_issues: List[str]) -> Decision:
    """Run the predeclared gates in order. Every failure is recorded."""
    cid = packet["candidate_id"]
    transitions = [OBSERVING, RESEARCHING, CHALLENGING]
    gates = {}
    reasons: List[str] = []

    # Gate: statistical sufficiency — not enough history is not a rejection
    # of the idea, it is INSUFFICIENT_EVIDENCE.
    n = packet["features"].get("n_bars", 0)
    gates["statistical_sufficiency"] = n >= MIN_BARS
    if not gates["statistical_sufficiency"]:
        return Decision(cid, INSUFFICIENT_EVIDENCE,
                        [f"INSUFFICIENT_BARS: {n} < {MIN_BARS} required"],
                        gates, transitions)

    # Gate: data integrity
    gates["data_integrity"] = not data_quality_issues
    if data_quality_issues:
        reasons.append(f"DATA_INTEGRITY_FAIL: {','.join(data_quality_issues)}")

    # Gate: testable thesis present
    gates["testable_thesis"] = bool(packet.get("hypothesis")) and bool(packet.get("invalidation_conditions"))
    if not gates["testable_thesis"]:
        reasons.append("NO_TESTABLE_THESIS")

    # Gate: independent challenge survived
    gates["independent_challenge"] = not challenge_result.get("material_contradiction", True)
    if not gates["independent_challenge"]:
        reasons.extend(challenge_result.get("counter_evidence", ["CHALLENGE_FAILED"]))

    # Gate: net economics — edge must survive spread+fees+slippage+buffer
    edge = packet.get("expected_edge_bps", 0.0)
    costs = packet.get("estimated_costs_bps", float("inf"))
    gates["net_economics"] = edge > costs * 1.5  # 1.5x safety buffer, predeclared
    if not gates["net_economics"]:
        reasons.append(f"WEAK_NET_EDGE: expected {edge:.1f} bps vs est costs {costs:.1f} bps (need >1.5x)")

    if reasons:
        return Decision(cid, REJECTED, reasons, gates, transitions + [REJECTED])
    return Decision(cid, QUALIFIED_FOR_PAPER,
                    ["ALL_GATES_PASSED"], gates, transitions + [QUALIFIED_FOR_PAPER])


def live_eligible(paper_evidence: dict, authorisation: dict | None) -> Decision:
    """LIVE_ELIGIBLE only with (a) predeclared paper evidence met AND
    (b) a separate explicit authorisation record. Paper pass alone = NO."""
    dummy = "live-check"
    if not authorisation:
        return Decision(dummy, PAPER_VALIDATED,
                        ["NO_LIVE_AUTHORISATION: paper validation does not authorise live trading"],
                        {}, [QUALIFIED_FOR_PAPER, PAPER_VALIDATED])
    required = paper_evidence.get("required_paper_trades", 0)
    done = paper_evidence.get("paper_trades", 0)
    if done < required:
        return Decision(dummy, PAPER_VALIDATED,
                        [f"PAPER_EVIDENCE_INCOMPLETE: {done}/{required}"],
                        {}, [QUALIFIED_FOR_PAPER, PAPER_VALIDATED])
    return Decision(dummy, LIVE_ELIGIBLE, ["AUTHORISED"],
                    {}, [QUALIFIED_FOR_PAPER, PAPER_VALIDATED, LIVE_ELIGIBLE])
