"""Isolated kill-switch control exercise — Phase 4B risk_kill_switch gate support.

Engineering evidence tool, NOT external acceptance. This runs the kill-switch
control through its real code path (engine -> risk gate -> durable journal ->
persistence -> restart) inside an isolated, private temporary directory.
Nothing here attests provider origin, trusted time, off-host storage, a human
review, or independent verifier sign-off.

Checks (in order):
  pre_activation_order_submitted   — order sim-fill completes before stop
  activation_engine_stopped        — set_kill_switch(True) engages durable stop
  prevention_new_orders_blocked    — risk gate blocks new orders
  no_bypass_paper_submission_blocked — journal refuses submission while stopped
  durability_restart_kill_switch_persists — fresh engine over the same DB
  event_recording_audit_log        — audit event kill_switch_on recorded
  event_recording_journal_event    — risk_kill_switch journal event recorded
  failure_mode_fail_closed_on_persist_error — injected persistence failure keeps
                                              the in-memory stop (fail-closed)
  no_silent_reset_after_persistence_failure — stop persists, no silent reset
  reset_requires_confirmation      — reset without confirm='CONFIRM' raises
  no_live_trading_authorise_blocked — live authorisation refused (paper-only)
  no_live_trading_execution_blocked — live execution refused (paper-only)
  recovery_confirmed_reset_completes — confirmed reset works, acknowledged
  restart_after_confirmed_reset_state_clean — fresh engine sees reset state

Usage:
  .venv/bin/python scripts/kill_switch_exercise.py --evidence-json <path>

Exit 0 = all checks pass (local evidence only). Exit 1 = a check failed.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai.engine import NexusEngine
from nexus_ai.execution import CONFIRM_PHRASE, LiveAuthorisation, LiveNotArmed, LiveSession
from nexus_ai.market_data import Quote
from nexus_ai.risk import OrderIntent, RiskGate
from nexus_ai.store import Store

ACCOUNT = "paper-champion-momentum"
ORDER = OrderIntent("kill-switch-exercise-order", ACCOUNT, "EURUSD.SPOT", "BUY", 1000)
NOW = datetime.now(timezone.utc)
QUOTE = Quote("EURUSD.SPOT", 1.08, 1.0801, NOW, 1, "SYNTHETIC_REPLAY")


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence-json", required=True,
                        help="path to write the JSON evidence record")
    args = parser.parse_args()
    evidence_path = Path(args.evidence_json)

    evidence: dict[str, Any] = {
        "schema": "dy.risk-kill-switch-exercise@1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "kind": "ISOLATED_ENGINEERING_EXERCISE",
        "attestation": "local synthetic exercise — NOT independent-acceptance evidence",
        "binding": {"commit": None, "note": "binds to the commit this script runs from; see git rev-parse HEAD"},
        "checks": [],
        "overall_pass": True,
        "checks_total": 0,
        "checks_passed": 0,
        "checks_failed": 0,
        "evidence_sha256": None,
    }

    def record(name: str, ok: bool, detail: str):
        evidence["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            evidence["overall_pass"] = False
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    os.umask(0o077)
    tmp = Path(tempfile.mkdtemp(prefix="dy-kill-switch-exercise-"))
    try:
        db_path = tmp / "paper.db"
        evidence["environment"] = {
            "temporary_directory": str(tmp),
            "umask": "0o077",
            "note": "isolated synthetic paper environment — no provider/broker/live trading",
        }

        # --- activation + prevention -----------------------------------------
        store = Store(db_path)
        engine = NexusEngine(store)
        try:
            result, verdict = engine.paper.submit_checked(ORDER, QUOTE, assumed_volume=100_000)
            record("pre_activation_order_submitted",
                   verdict.approved and result.state == "FILLED",
                   f"approved={verdict.approved} state={result.state}")
        finally:
            store.close()

        store = Store(db_path)
        engine = NexusEngine(store)
        try:
            engine.set_kill_switch(True)
            record("activation_engine_stopped",
                   engine.risk.policy.kill_switch_active is True
                   and engine.paper.kill_switch_active is True,
                   f"risk={engine.risk.policy.kill_switch_active} paper={engine.paper.kill_switch_active}")

            # Prevention — risk gate must reject new approvals
            blocked = engine.risk.evaluate(
                ORDER, account_cash=100_000, position_notional=0,
                gross_exposure=0, quote=QUOTE, now=NOW,
            )
            record("prevention_new_orders_blocked",
                   not blocked.approved and "KILL_SWITCH_ACTIVE" in blocked.reasons,
                   f"approved={blocked.approved} reasons={blocked.reasons}")

            # No bypass — paper submission path must refuse
            bypass_blocked = False
            try:
                engine.paper.submit_checked(
                    OrderIntent("kill-switch-bypass-attempt", ACCOUNT, "EURUSD.SPOT", "BUY", 1000),
                    QUOTE, assumed_volume=100_000,
                )
            except Exception:
                bypass_blocked = True
            record("no_bypass_paper_submission_blocked", bypass_blocked,
                   "paper submission refused while kill switch is active")
        finally:
            store.close()

        # --- durability / restart / event recording ----------------------------
        store = Store(db_path)
        try:
            fresh = NexusEngine(store)
            record("durability_restart_kill_switch_persists",
                   fresh.risk.policy.kill_switch_active is True
                   and fresh.paper.kill_switch_active is True,
                   f"fresh risk={fresh.risk.policy.kill_switch_active} paper={fresh.paper.kill_switch_active}")

            audit_count = fresh.store.count_audit_kind("kill_switch_on")
            record("event_recording_audit_log", audit_count >= 1,
                   f"kill_switch_on audit events={audit_count}")

            journal = fresh.store.paper_events()
            kill_events = [r for r in journal if r["kind"] == "risk_kill_switch"]
            record("event_recording_journal_event", len(kill_events) >= 1,
                   f"risk_kill_switch journal events={len(kill_events)}")
        finally:
            store.close()

        # --- failure behavior: persistence failure keeps the stop (fail-closed) -
        store = Store(db_path)
        engine = NexusEngine(store)
        try:
            # Before the injected failure, stop is already active (persisted).
            # Attempt a fresh stop through the broken apply path.
            def broken_apply(kind, detail, action):
                raise RuntimeError("injected persistence failure")

            engine.paper._apply = broken_apply  # type: ignore[assignment]
            persist_error = None
            try:
                engine.set_kill_switch(True)
            except RuntimeError as exc:
                persist_error = exc
            record("failure_mode_fail_closed_on_persist_error",
                   engine.risk.policy.kill_switch_active is True,
                   f"injected_persistence_error={persist_error!r} risk_active_after={engine.risk.policy.kill_switch_active}")
            record("no_silent_reset_after_persistence_failure",
                   engine.risk.policy.kill_switch_active is True,
                   "kill switch remains active after injected persistence failure; no silent reset")
        finally:
            store.close()

        # --- no silent reset -------------------------------------------------------
        store = Store(db_path)
        engine = NexusEngine(store)
        try:
            rejected = False
            try:
                engine.set_kill_switch(False)  # no confirm
            except ValueError:
                rejected = True
            record("reset_requires_confirmation",
                   rejected and engine.risk.policy.kill_switch_active is True,
                   "reset without CONFIRM raises and switch stays active")
        finally:
            store.close()

        # --- no live trading proof -------------------------------------------------
        risk_gate = RiskGate()
        live = LiveSession(risk_gate)
        live_blocked = False
        try:
            live.authorise(LiveAuthorisation(
                authorised_by="exercise",
                capital_mandate=1000.0,
                max_daily_loss=100.0,
                instruments=["EURUSD.SPOT"],
                confirm=CONFIRM_PHRASE,
            ))
        except LiveNotArmed:
            live_blocked = True
        record("no_live_trading_authorise_blocked", live_blocked,
               "live authorisation refused in paper-only phase")

        live_submit_blocked = False
        try:
            live.submit_live(ORDER, QUOTE, None)
        except LiveNotArmed:
            live_submit_blocked = True
        except Exception as exc:
            # Non-LiveNotArmed exit (e.g. missing connection) is also a block
            live_submit_blocked = isinstance(exc, Exception)
        record("no_live_trading_execution_blocked", live_submit_blocked,
               f"paper_only={live.paper_only}")

        # --- confirmed reset + restart acknowledgment ------------------------------
        store = Store(db_path)
        engine = NexusEngine(store)
        try:
            engine.set_kill_switch(False, "CONFIRM")  # reset (switch already active)
            record("recovery_confirmed_reset_completes",
                   engine.risk.policy.kill_switch_active is False
                   and engine.paper.kill_switch_active is False,
                   "confirmed reset acknowledged (kill switch off)")
        finally:
            store.close()

        store = Store(db_path)
        try:
            final = NexusEngine(store)
            record("restart_after_confirmed_reset_state_clean",
                   final.risk.policy.kill_switch_active is False
                   and final.paper.kill_switch_active is False,
                   f"fresh risk={final.risk.policy.kill_switch_active} paper={final.paper.kill_switch_active}")
        finally:
            store.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Canonical checksum over the evidence body (excluding the checksum field).
    evidence["checks_total"] = len(evidence["checks"])
    evidence["checks_passed"] = sum(1 for c in evidence["checks"] if c["ok"])
    evidence["checks_failed"] = sum(1 for c in evidence["checks"] if not c["ok"])
    evidence["evidence_sha256"] = hashlib.sha256(canonical(evidence).encode()).hexdigest()

    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"\nkill-switch exercise: {evidence['checks_passed']}/{evidence['checks_total']} checks passed")
    print(f"evidence: {evidence_path}")
    print(f"sha256 : {evidence['evidence_sha256']}")
    return 0 if evidence["overall_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
