# lib/risk_scorer.py
"""Composite DPO risk score engine — used by Layer 1 (precondition) and shadow trigger."""
from __future__ import annotations

from typing import List

try:
    from .complexity_evaluator import ComplexityEvaluator
    from .mission_state import DPO, MissionState
except ImportError:
    from complexity_evaluator import ComplexityEvaluator
    from mission_state import DPO, MissionState

DOMAIN_RISK_HIGH: frozenset = frozenset({
    "database", "migration", "security", "auth",
    "infrastructure", "production", "schema", "credentials",
})

_EVALUATOR = ComplexityEvaluator()

# Shadow trigger threshold — overall score must reach this to qualify
_SHADOW_SCORE_THRESHOLD = 0.8

# Historical failure rate threshold for shadow trigger condition 2b
_FAILURE_RATE_THRESHOLD = 0.3

# Domain-primary score for a single keyword match (baseline ≥ 0.5)
_DOMAIN_SINGLE_MATCH_SCORE = 0.5

# Increment per additional keyword above the first
_DOMAIN_ADDITIONAL_MATCH_INCREMENT = 0.1

def compute_risk_score(dpo: DPO) -> float:
    """Compute composite 0.0–1.0 risk score for a DPO.

    Scoring strategy:
      - If ANY domain-risk keyword is present in the pathway, the score is
        domain-primary: baseline 0.5 for the first keyword, +0.1 per additional
        keyword, capped at 1.0.
      - If NO domain-risk keyword is present, the score is complexity-only:
        (files_modified / FILE_THRESHOLD), capped at 1.0. High-complexity
        no-domain pathways can reach 1.0, allowing the failure-rate branch in
        shadow_trigger to fire for architecturally complex DPOs.

    This ensures all single-keyword domain-risk DPOs produce a score >= 0.5
    while genuinely simple documentation/cleanup pathways stay below 0.5.

    Returns:
        float in [0.0, 1.0]
    """
    pathway_lower = dpo.pathway.lower()
    matched = sum(1 for kw in DOMAIN_RISK_HIGH if kw in pathway_lower)

    if matched > 0:
        # Domain-primary: 0.5 for first match, +0.1 per additional
        score = _DOMAIN_SINGLE_MATCH_SCORE + (matched - 1) * _DOMAIN_ADDITIONAL_MATCH_INCREMENT
        return round(min(1.0, score), 4)

    # No domain keywords — complexity-only path (uncapped so score can reach 1.0)
    metrics = _EVALUATOR.evaluate(dpo)
    complexity_score = min(1.0, metrics.files_modified / ComplexityEvaluator.FILE_THRESHOLD)
    return round(complexity_score, 4)


def shadow_trigger(dpo: DPO, state: MissionState) -> bool:
    """2D risk matrix gate for shadow execution (Layer 3).

    Shadow runs only when BOTH conditions are true:
      1. overall risk score >= 0.8  (high effort + multi-layer)
      2. domain_risk is True OR historical failure_rate >= 0.3

    Args:
        dpo: The DPO being evaluated.
        state: Current MissionState with dpo_assessments list.

    Returns:
        True if shadow execution should run, False otherwise.
    """
    pathway_lower = dpo.pathway.lower()

    # Condition 1: overall risk score threshold
    score = compute_risk_score(dpo)
    if score < _SHADOW_SCORE_THRESHOLD:
        return False

    # Condition 2a: domain risk keyword present
    domain_risk = any(kw in pathway_lower for kw in DOMAIN_RISK_HIGH)

    # Condition 2b: historical failure rate >= 30%
    assessments: List[dict] = getattr(state, "dpo_assessments", []) or []
    failure_rate = (
        sum(1 for a in assessments if a.get("failure_count", 0) > 0)
        / max(len(assessments), 1)
    )

    return domain_risk or failure_rate >= _FAILURE_RATE_THRESHOLD
