# lib/yolo_decision_engine.py
"""YOLO mode decision engine — contextual question resolution for autonomous missions.

Intercepts AskUserQuestion calls from sub-agents and resolves them using:
  1. Direct single-option resolution (only one option → select it, confidence=1.0)
  2. Prior summaries + mission goal context matching (keyword signal scoring)
  3. Default: first option (standard YOLO convention)

Hard exception: Any question containing "devil's advocate" (case-insensitive)
raises DevilsAdvocateBlockedError — this checkpoint ALWAYS requires human input.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

_DEVILS_ADVOCATE_PATTERN = re.compile(r"devil'?s?\s+advocate", re.IGNORECASE)


class DevilsAdvocateBlockedError(Exception):
    """Raised when YOLO mode attempts to auto-resolve a Devil's Advocate checkpoint.

    This exception is intentional — the DA checkpoint must always go to the user.
    """


@dataclass
class YoloDecisionContext:
    """Input context for a YOLO mode decision."""
    question: str
    options: List[str]
    dpo_pathway: str
    mission_goal: str
    prior_summaries: List[str] = field(default_factory=list)


@dataclass
class YoloDecisionResult:
    """Result of a YOLO mode decision."""
    answer: str
    reasoning: str
    confidence: Optional[float] = None


class YoloDecisionEngine:
    """Resolves AskUserQuestion calls autonomously in YOLO mode.

    All resolution is local (no LLM calls from this Python module).
    The decision-agent.md (haiku) handles the LLM reasoning pass and
    calls this engine as a helper for context loading and deterministic resolution.
    """

    def __init__(self, mission_dir: Path):
        self.mission_dir = Path(mission_dir)

    def resolve(self, ctx: YoloDecisionContext) -> YoloDecisionResult:
        """Resolve a question autonomously.

        Args:
            ctx: YoloDecisionContext with question, options, and mission context.

        Returns:
            YoloDecisionResult with the selected answer and reasoning.

        Raises:
            DevilsAdvocateBlockedError: If question is a Devil's Advocate checkpoint.
        """
        # --- Hard gate: Devil's Advocate is never auto-resolved ---
        if _DEVILS_ADVOCATE_PATTERN.search(ctx.question) or (
            ctx.dpo_pathway and _DEVILS_ADVOCATE_PATTERN.search(ctx.dpo_pathway)
        ):
            raise DevilsAdvocateBlockedError(
                "Devil's Advocate checkpoint cannot be auto-resolved in YOLO mode. "
                "Human input required."
            )

        # --- Load summaries from file-system if available ---
        summaries = list(ctx.prior_summaries)
        for f in sorted(self.mission_dir.glob("dpo-*/summaries/*.md")):
            text = f.read_text().strip()
            if text and text not in summaries:
                summaries.append(text)

        # --- Single-option shortcut ---
        if len(ctx.options) == 1:
            return YoloDecisionResult(
                answer=ctx.options[0],
                reasoning=f"Single option available: '{ctx.options[0]}' — selected automatically.",
                confidence=1.0,
            )

        # --- No options shortcut ---
        if not ctx.options:
            return YoloDecisionResult(
                answer="yes",
                reasoning="No explicit options provided; defaulting to affirmative continuation.",
                confidence=0.5,
            )

        # --- Context signal scoring ---
        context_text = " ".join([
            ctx.question.lower(),
            ctx.dpo_pathway.lower(),
            ctx.mission_goal.lower(),
            " ".join(s.lower() for s in summaries),
        ])

        best_option = ctx.options[0]
        best_score = -1
        for option in ctx.options:
            score = context_text.count(option.lower().replace("_", " "))
            if score > best_score:
                best_score = score
                best_option = option

        reasoning = (
            f"Selected '{best_option}' based on contextual signal matching "
            f"(mission goal: '{ctx.mission_goal[:60]}', "
            f"{len(summaries)} prior DPO summaries consulted)."
        )

        return YoloDecisionResult(
            answer=best_option,
            reasoning=reasoning,
            confidence=None,
        )
