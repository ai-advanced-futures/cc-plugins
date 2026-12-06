# lib/precondition_check.py
"""Layer 1 quality gate — pure Python precondition checks before every DPO."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

try:
    from .mission_state import DPO, MissionState
    from .risk_scorer import compute_risk_score
except ImportError:
    from mission_state import DPO, MissionState
    from risk_scorer import compute_risk_score

_COMPLEX_WARNING_KEYWORDS = {
    "architecture", "refactor", "redesign", "entire", "whole", "complete",
    "rewrite", "overhaul"
}


@dataclass
class PreconditionResult:
    """Result of Layer 1 precondition check."""
    passed: bool
    risk_score: float
    blocking_issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dpo_id: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "risk_score": self.risk_score,
            "blocking_issues": self.blocking_issues,
            "warnings": self.warnings,
            "dpo_id": self.dpo_id,
        }


class PreconditionChecker:
    """Checks preconditions for a DPO before execution begins (Layer 1)."""

    def __init__(self, mission_dir: Path):
        self.mission_dir = Path(mission_dir)

    def check(
        self,
        dpo: DPO,
        state: MissionState,
        write_output: bool = False,
    ) -> PreconditionResult:
        """Run all precondition checks for a DPO."""
        if not dpo.pathway or not dpo.pathway.strip():
            raise ValueError(f"DPO {dpo.id}: pathway must not be empty")

        blocking_issues: List[str] = []
        warnings: List[str] = []

        # Check 1: Plugin installed
        if dpo.assigned_plugin:
            installed = getattr(state, "installed_plugins", []) or []
            if dpo.assigned_plugin not in installed:
                blocking_issues.append(
                    f"Plugin '{dpo.assigned_plugin}' is assigned but not installed"
                )

        # Check 2: Dependencies met
        completed = set(getattr(state, "completed_dpo_ids", []) or [])
        unmet = [dep for dep in (dpo.dependencies or []) if dep not in completed]
        if unmet:
            blocking_issues.append(
                f"Unmet dependency DPO(s): {unmet} must complete before DPO {dpo.id}"
            )

        # Check 3: Warn on complex pathway with no plugin
        pathway_lower = dpo.pathway.lower()
        if dpo.assigned_plugin is None:
            if any(kw in pathway_lower for kw in _COMPLEX_WARNING_KEYWORDS):
                warnings.append(
                    "Complex pathway detected but no plugin assigned — consider assigning an agent plugin"
                )

        risk_score = compute_risk_score(dpo)

        result = PreconditionResult(
            passed=len(blocking_issues) == 0,
            risk_score=risk_score,
            blocking_issues=blocking_issues,
            warnings=warnings,
            dpo_id=dpo.id,
        )

        if write_output:
            self._write_output(dpo.id, result)

        return result

    def _write_output(self, dpo_id: int, result: PreconditionResult) -> None:
        sim_dir = self.mission_dir / f"dpo{dpo_id}-sim"
        sim_dir.mkdir(parents=True, exist_ok=True)
        output_path = sim_dir / "precondition.json"
        output_path.write_text(json.dumps(result.to_dict(), indent=2))
