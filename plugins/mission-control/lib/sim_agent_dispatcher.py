# lib/sim_agent_dispatcher.py
"""Quality gate dispatcher — coordinates the 5-layer gate per DPO.

Determines which gate layers run (based on risk score / shadow trigger),
manages completion flags, summaries, and writes gate_plan.json to
.mission-NNN/dpoN-sim/.

NOTE: This module does NOT invoke LLM agents directly. Agent invocation
is done by orchestrator.md via the Task tool. This module:
  1. Plans which layers should run (plan())
  2. Writes/reads file-bus artifacts (flags, summaries, gate_plan)
  3. Provides helpers for the thin orchestrator to read state
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import List

from time_utils import utc_now_iso

try:
    from .dpo_path_resolver import resolve_dpo_dir
    from .mission_state import DPO, MissionState
    from .risk_policy import compute_risk_policy
    from .risk_scorer import compute_risk_score
    from .spec_completeness import score_dpo_spec
except ImportError:
    from dpo_path_resolver import resolve_dpo_dir
    from mission_state import DPO, MissionState
    from risk_policy import compute_risk_policy
    from risk_scorer import compute_risk_score
    from spec_completeness import score_dpo_spec


def should_run_sim(dpo: dict, yolo_safe: bool = False) -> bool:
    """Delegate to risk_policy — replaces _SIM_THRESHOLD constant."""
    return compute_risk_policy(dpo, yolo_safe)["run_simulate"]


class GateLayer(Enum):
    PRECONDITION = "precondition"
    SIMULATION = "simulation"
    SHADOW = "shadow"
    EVALUATION = "evaluation"


@dataclass
class QualityGatePlan:
    """Which gate layers should run for a DPO."""
    dpo_id: int
    run_sim: bool
    run_shadow: bool
    run_eval: bool
    risk_score: float

    # Brainstorm gate fields (added in v3.8.0)
    run_brainstorm: bool = False
    brainstorm_trigger_reasons: List[str] = field(default_factory=list)
    spec_completeness_verdict: str = "sufficient"
    spec_completeness_score: float = 1.0

    def to_dict(self) -> dict:
        return {
            "dpo_id": self.dpo_id,
            "run_sim": self.run_sim,
            "run_shadow": self.run_shadow,
            "run_eval": self.run_eval,
            "risk_score": self.risk_score,
            "run_brainstorm": self.run_brainstorm,
            "brainstorm_trigger_reasons": self.brainstorm_trigger_reasons,
            "spec_completeness_verdict": self.spec_completeness_verdict,
            "spec_completeness_score": self.spec_completeness_score,
        }

    @classmethod
    def plan(cls, dpo: DPO, rigor: str = "standard",
             risk_policy: dict | None = None) -> "QualityGatePlan":
        """Determine brainstorm gate triggers for a DPO.

        Evaluates trigger conditions:
          T1:high_risk            — computed risk_score >= 0.5
          T2:design_type          — dpo_type in ("design", "architecture", "strategy")
          T3:insufficient_spec    — spec_completeness scorer verdict == "insufficient"
          T5:spec_quality_low     — dpo.spec_quality == "low"
          T6:prior_context_required — risk_policy["prior_context_required"] is True
                                      (set by detect_prior_context_required in
                                      risk_policy.py)

        Note: T4 (ambiguous_spec + haiku_verdict) is evaluated by the orchestrator
        agent (requires LLM), not here.

        Args:
            dpo: The DPO to evaluate.
            rigor: Gate rigor level ("standard" | "strict"). Reserved for future use.
            risk_policy: Optional dict from compute_risk_policy(). When provided
                and prior_context_required is True, T6 fires.

        Returns:
            QualityGatePlan with brainstorm fields populated.
        """
        risk = compute_risk_score(dpo)
        spec_result = score_dpo_spec(dpo.pathway, dpo.outcome, dpo.duration_hours)

        trigger_reasons: List[str] = []

        if risk >= 0.5:
            trigger_reasons.append("T1:high_risk")

        if dpo.dpo_type in ("design", "architecture", "strategy"):
            trigger_reasons.append("T2:design_type")

        if spec_result["verdict"] == "insufficient":
            trigger_reasons.append("T3:insufficient_spec")

        if dpo.spec_quality == "low":
            trigger_reasons.append("T5:spec_quality_low")

        if risk_policy and risk_policy.get("prior_context_required"):
            if "T6:prior_context_required" not in trigger_reasons:
                trigger_reasons.append("T6:prior_context_required")

        return cls(
            dpo_id=dpo.id,
            run_sim=False,
            run_shadow=False,
            run_eval=False,
            risk_score=risk,
            run_brainstorm=len(trigger_reasons) > 0,
            brainstorm_trigger_reasons=trigger_reasons,
            spec_completeness_verdict=spec_result["verdict"],
            spec_completeness_score=spec_result["score"],
        )


class SimAgentDispatcher:
    """Coordinates the 5-layer quality gate file-bus for a mission."""

    def __init__(self, mission_dir: Path):
        self.mission_dir = Path(mission_dir)

    # ------------------------------------------------------------------
    # Gate planning
    # ------------------------------------------------------------------

    def plan(
        self,
        dpo: DPO,
        state: MissionState,
        write_plan: bool = False,
    ) -> QualityGatePlan:
        """Determine which quality gate layers should run for this DPO.

        Args:
            dpo: The DPO about to be executed.
            state: Current mission state.
            write_plan: If True, write gate_plan.json to dpoN-sim/ dir.

        Returns:
            QualityGatePlan with boolean flags for each optional layer.
        """
        dpo_dict = dpo.__dict__ if hasattr(dpo, "__dict__") else {}
        score = compute_risk_score(dpo)
        policy = compute_risk_policy({**dpo_dict, "risk_score": score}, yolo_safe=False)
        run_sim = policy["run_simulate"]
        run_shadow = policy["run_shadow"]
        run_eval = policy["generate_dod"]

        # Build gate plan with brainstorm fields populated
        base = QualityGatePlan.plan(dpo, rigor="standard", risk_policy=policy)
        gate_plan = QualityGatePlan(
            dpo_id=base.dpo_id,
            run_sim=run_sim,
            run_shadow=run_shadow,
            run_eval=run_eval,
            risk_score=base.risk_score,
            run_brainstorm=base.run_brainstorm,
            brainstorm_trigger_reasons=base.brainstorm_trigger_reasons,
            spec_completeness_verdict=base.spec_completeness_verdict,
            spec_completeness_score=base.spec_completeness_score,
        )

        if write_plan:
            self._write_gate_plan(dpo.id, gate_plan)

        return gate_plan

    # ------------------------------------------------------------------
    # Completion flags
    # ------------------------------------------------------------------

    def write_completion_flag(self, dpo_id: int) -> None:
        """Write dpoN.done to completion_flags/ directory."""
        flags_dir = self.mission_dir / "completion_flags"
        flags_dir.mkdir(parents=True, exist_ok=True)
        flag_path = flags_dir / f"dpo{dpo_id}.done"
        flag_path.write_text(f"completed at {utc_now_iso()}")

    def is_completed(self, dpo_id: int) -> bool:
        """Check whether dpoN.done exists."""
        flag_path = self.mission_dir / "completion_flags" / f"dpo{dpo_id}.done"
        return flag_path.exists()

    # ------------------------------------------------------------------
    # Summaries
    # ------------------------------------------------------------------

    def write_summary(self, dpo_id: int, summary_text: str) -> None:
        """Write dpoN-summary.md to dpo-{dpo_id}/summaries/ directory."""
        summaries_dir = resolve_dpo_dir(self.mission_dir, dpo_id) / "summaries"
        summaries_dir.mkdir(parents=True, exist_ok=True)
        summary_path = summaries_dir / f"dpo{dpo_id}-summary.md"
        summary_path.write_text(summary_text)

    def read_summaries(self) -> List[str]:
        """Read all DPO summaries from dpo-*/summaries/ dirs, sorted by filename."""
        return [
            text
            for f in sorted(self.mission_dir.glob("dpo-*/summaries/*.md"))
            if (text := f.read_text().strip())
        ]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _write_gate_plan(self, dpo_id: int, plan: QualityGatePlan) -> None:
        sim_dir = self.mission_dir / f"dpo{dpo_id}-sim"
        sim_dir.mkdir(parents=True, exist_ok=True)
        (sim_dir / "gate_plan.json").write_text(json.dumps(plan.to_dict(), indent=2))
