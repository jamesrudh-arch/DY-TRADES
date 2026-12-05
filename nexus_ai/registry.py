"""Model registry (slice-scale MLflow-style contract, blueprint §10).

Promotion to champion requires out-of-sample validation evidence with a
minimum sample. Failed versions cannot be promoted. Rollback re-points
the champion alias to the previous version. In production this maps to
MLflow Model Registry aliases/tags (docs/01 §6).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ModelRecord:
    name: str
    version: str
    cohort: str = "candidate"        # candidate|challenger|champion|benchmark|retired
    validation: dict = field(default_factory=dict)
    data_lineage: str = ""
    code_ref: str = ""
    status: str = "CANDIDATE"

    def to_dict(self):
        return dict(vars(self))


class ModelRegistry:
    MIN_OOS_N = 30

    def __init__(self, *, promotion_enabled: bool = False):
        # No constructor/runtime opt-out until independent governance exists.
        self.models: Dict[tuple, ModelRecord] = {}
        self._champion: Dict[str, str] = {}       # name -> version
        self._history: Dict[str, List[str]] = {}  # name -> [versions promoted]

    @property
    def promotion_enabled(self):
        return False

    def register(self, record: ModelRecord) -> ModelRecord:
        self.models[(record.name, record.version)] = record
        return record

    def get(self, name, version):
        return self.models.get((name, version))

    def champion(self, name) -> Optional[ModelRecord]:
        v = self._champion.get(name)
        return self.models.get((name, v)) if v else None

    def promote_to_champion(self, name, version) -> ModelRecord:
        if not self.promotion_enabled:
            raise ValueError("promotion disabled: Phase 4 independent validation not implemented")
        rec = self.get(name, version)
        if rec is None:
            raise KeyError(f"unknown model {name}@{version}")
        oos_n = rec.validation.get("oos_n", 0)
        if oos_n < self.MIN_OOS_N:
            raise ValueError(f"promotion blocked: out-of-sample n={oos_n} < {self.MIN_OOS_N} "
                             "(insufficient untouched evidence)")
        if rec.validation.get("leakage_checked") is not True:
            raise ValueError("promotion blocked: leakage check not recorded as passed")
        prev = self.champion(name)
        if prev:
            prev.cohort, prev.status = "challenger", "CHALLENGER"
        rec.cohort, rec.status = "champion", "CHAMPION"
        self._champion[name] = version
        self._history.setdefault(name, []).append(version)
        return rec

    def rollback(self, name) -> ModelRecord:
        if not self.promotion_enabled:
            raise ValueError("rollback disabled: independent governance not implemented")
        hist = self._history.get(name, [])
        if len(hist) < 2:
            raise ValueError("no previous champion to roll back to")
        hist.pop()  # drop current
        target = hist[-1]
        rec = self.get(name, target)
        cur = self.champion(name)
        if cur:
            cur.cohort, cur.status = "retired", "RETIRED"
        rec.cohort, rec.status = "champion", "CHAMPION"
        self._champion[name] = target
        return rec

    def strict_promotion_gate(self, name, version, predictions) -> dict:
        """Phase-3 gate: calibration + OOS + benchmark evidence required.
        Returns gate dict; does NOT promote (call promote_to_champion after)."""
        from .models_eval import promotion_gate
        rec = self.get(name, version)
        if rec is None:
            raise KeyError(f"unknown model {name}@{version}")
        gate = promotion_gate(rec.to_dict(), predictions)
        if not self.promotion_enabled:
            gate["promotable"] = False
            gate["reasons"] = [r for r in gate["reasons"] if r != "ALL_PROMOTION_GATES_PASSED"]
            gate["reasons"].append("PHASE4_PROMOTION_DISABLED_PENDING_INDEPENDENT_VALIDATION")
        return gate

    def list_models(self):
        return [m.to_dict() for m in self.models.values()]
