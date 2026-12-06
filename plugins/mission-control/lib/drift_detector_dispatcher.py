# lib/drift_detector_dispatcher.py
"""Drift detector dispatcher — background coherence check after each DPO."""
from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import Optional


class DriftAction(str, Enum):
    CONTINUE = "continue"
    REPLAN = "replan"
    ESCALATE = "escalate"


DRIFT_CONTINUE_THRESHOLD = 0.7
DRIFT_REPLAN_THRESHOLD = 0.5


def get_drift_action(coherence_score: float) -> DriftAction:
    if coherence_score >= DRIFT_CONTINUE_THRESHOLD:
        return DriftAction.CONTINUE
    if coherence_score >= DRIFT_REPLAN_THRESHOLD:
        return DriftAction.REPLAN
    return DriftAction.ESCALATE


def parse_coherence_check(path: str) -> Optional[dict]:
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


class DriftDetectorDispatcher:
    def __init__(self, mission_goal: str, dpo_id: int, mission_dir: str):
        self.mission_goal = mission_goal
        self.dpo_id = dpo_id
        self.mission_dir = mission_dir

    def should_run(self) -> bool:
        # Drift detection requires at least one prior DPO summary for comparison.
        # DPO 1 is always skipped — no baseline exists yet.
        return self.dpo_id > 1

    def build_dispatch_context(self, summaries: list[str]) -> dict:
        out = Path(self.mission_dir) / f"dpo{self.dpo_id}-sim" / "coherence-check.json"
        return {
            "mission_goal": self.mission_goal,
            "dpo_id": self.dpo_id,
            "summaries": summaries,
            "output_file": str(out),
            "model": "haiku",
            "background": True,
        }
