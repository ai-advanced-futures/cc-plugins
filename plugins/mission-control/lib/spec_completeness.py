"""DPO spec completeness scorer.

Evaluates how complete and well-specified a DPO is across five dimensions,
returning a verdict of 'sufficient', 'ambiguous', or 'insufficient'.
"""
from __future__ import annotations

import re
from typing import Optional

# --- Dimension weights ---
_WEIGHTS = {
    "length": 0.15,
    "action_specificity": 0.25,
    "step_structure": 0.20,
    "technical_anchoring": 0.25,
    "edge_case_coverage": 0.15,
}

# --- Action verbs ---
_ACTION_VERBS = re.compile(
    r"\b(implement|create|migrate|refactor|configure|add|update|remove|write|test|deploy"
    r"|build|integrate|fix|validate)\b",
    re.IGNORECASE,
)

# --- Step / phase / milestone keywords ---
_STEP_KEYWORDS = re.compile(r"\b(step|phase|milestone)\b", re.IGNORECASE)

# --- Numbered list pattern (e.g. "1." or "2.") ---
_NUMBERED_PATTERN = re.compile(r"\d+\.")

# --- Bullet point pattern (line starting with - or *) ---
_BULLET_PATTERN = re.compile(r"(?:^|\s)[-*]\s", re.MULTILINE)

# --- Backtick-wrapped references ---
_BACKTICK_PATTERN = re.compile(r"`[^`]+`")

# --- File extension references ---
_FILE_EXT_PATTERN = re.compile(
    r"\b\w[\w/.-]*\.(?:py|ts|tsx|js|jsx|yaml|yml|json|toml|sh|md|go|rs|java|rb|cpp|c|h)\b"
)

# --- Path-like patterns ---
_PATH_PATTERN = re.compile(r"(?:src/|/api/|/lib/|/tests?/|/dist/|/build/|/app/|/config/)")

# --- Edge case / error handling terms ---
_EDGE_CASE_PATTERN = re.compile(
    r"\b(error|exception|handle|handling|fallback|rollback|constraint|edge\s+case"
    r"|if|when|fail|failure|retry|timeout|invalid|missing)\b",
    re.IGNORECASE,
)


def _score_length(text: str) -> float:
    """Word count proxy: 50 words = perfect score."""
    word_count = len(text.split())
    return min(word_count / 50.0, 1.0)


def _score_action_specificity(text: str) -> float:
    """Count action verb matches; 3+ = perfect score."""
    matches = _ACTION_VERBS.findall(text)
    return min(len(matches) / 3.0, 1.0)


def _score_step_structure(text: str) -> float:
    """Multi-step signals: numbered lists, bullets, step/phase/milestone keywords."""
    signals = 0

    # Numbered pattern: count distinct number prefixes (1., 2., 3., ...)
    numbered_matches = _NUMBERED_PATTERN.findall(text)
    if numbered_matches:
        signals += 1

    # Bullet points
    bullet_matches = _BULLET_PATTERN.findall(text)
    if bullet_matches:
        signals += 1

    # Step/phase/milestone keywords
    keyword_matches = _STEP_KEYWORDS.findall(text)
    if keyword_matches:
        signals += 1

    return min(signals / 2.0, 1.0)


def _score_technical_anchoring(text: str) -> float:
    """Technical specificity: backticks, file extensions, path patterns."""
    count = 0

    backtick_matches = _BACKTICK_PATTERN.findall(text)
    count += len(backtick_matches)

    file_ext_matches = _FILE_EXT_PATTERN.findall(text)
    count += len(file_ext_matches)

    path_matches = _PATH_PATTERN.findall(text)
    count += len(path_matches)

    return min(count / 3.0, 1.0)


def _score_edge_case_coverage(text: str) -> float:
    """Error handling, fallback, rollback, constraint, edge case language."""
    matches = _EDGE_CASE_PATTERN.findall(text)
    return min(len(matches) / 3.0, 1.0)


def _compute_threshold(duration_hours: Optional[float]) -> float:
    """Calibrate acceptance threshold based on task duration."""
    base = 0.40
    if duration_hours is None:
        return base
    if duration_hours <= 1.0:
        return base - 0.10
    if duration_hours <= 4.0:
        return base
    if duration_hours <= 8.0:
        return base + 0.10
    return base + 0.20


def score_dpo_spec(
    pathway: str,
    outcome: str,
    duration_hours: Optional[float] = None,
) -> dict:
    """Score how complete/well-specified a DPO is.

    Args:
        pathway: The pathway text of the DPO.
        outcome: The outcome text of the DPO.
        duration_hours: Optional estimated task duration for threshold calibration.

    Returns:
        {
            "score": float,          # 0.0–1.0 weighted sum
            "threshold": float,      # calibrated threshold
            "verdict": str,          # "sufficient" | "ambiguous" | "insufficient"
            "dimension_scores": {    # individual dimension scores
                "length": float,
                "action_specificity": float,
                "step_structure": float,
                "technical_anchoring": float,
                "edge_case_coverage": float,
            }
        }
    """
    text = (pathway + " " + outcome).strip()

    dimension_scores = {
        "length": _score_length(text) if text else 0.0,
        "action_specificity": _score_action_specificity(text) if text else 0.0,
        "step_structure": _score_step_structure(text) if text else 0.0,
        "technical_anchoring": _score_technical_anchoring(text) if text else 0.0,
        "edge_case_coverage": _score_edge_case_coverage(text) if text else 0.0,
    }

    score = sum(
        dimension_scores[dim] * weight
        for dim, weight in _WEIGHTS.items()
    )

    threshold = _compute_threshold(duration_hours)

    if score >= threshold + 0.10:
        verdict = "sufficient"
    elif score >= threshold - 0.10:
        verdict = "ambiguous"
    else:
        verdict = "insufficient"

    return {
        "score": score,
        "threshold": threshold,
        "verdict": verdict,
        "dimension_scores": dimension_scores,
    }
