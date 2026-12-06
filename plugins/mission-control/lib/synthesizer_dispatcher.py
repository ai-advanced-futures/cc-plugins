# lib/synthesizer_dispatcher.py
"""Synthesizer dispatcher — decides when to invoke synthesizer-agent (haiku)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_RISK_THRESHOLD = 0.3


def should_invoke_synthesizer(risk_score: float, threshold: float = DEFAULT_RISK_THRESHOLD) -> bool:
    return risk_score >= threshold


@dataclass
class SynthesizerConfig:
    dpo_id: int
    pathway: str
    outcome: str
    mission_dir: str
    risk_threshold: float = DEFAULT_RISK_THRESHOLD
    model: str = "haiku"


class SynthesizerDispatcher:
    def __init__(self, config: SynthesizerConfig):
        self.config = config

    def build_dispatch_context(self, risk_score: float) -> dict:
        out = Path(self.config.mission_dir) / f"dpo{self.config.dpo_id}-sim" / "definition_of_done.json"
        return {
            "dpo_id": self.config.dpo_id,
            "pathway": self.config.pathway,
            "outcome": self.config.outcome,
            "risk_score": risk_score,
            "output_path": str(out),
            "model": self.config.model,
        }

    def validate_dod(self, dod_path: str) -> bool:
        try:
            data = json.loads(Path(dod_path).read_text())
            required = {"dpo_id", "risk_score", "criteria", "generated_at"}
            if not required.issubset(data.keys()):
                return False
            if not isinstance(data["criteria"], list) or not (3 <= len(data["criteria"]) <= 5):
                return False
            return True
        except Exception:
            return False
