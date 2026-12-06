"""
Mission gate validator for Mission Control.

Validates mission readiness criteria (WHY statement + SMART completion criterion)
and classifies goal framing (decision-gate vs activity) to prevent mission drift.

Usage:
    from lib.mission_gate_validator import MissionGateValidator

    validator = MissionGateValidator()
    result = validator.validate_why_statement("To protect IP so that the engagement can proceed")
    result.valid  # True
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List

# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclass
class ValidationResult:
    """Result of a validation check."""

    valid: bool
    reason: str
    suggestion: str = ""


class GoalFraming(str, Enum):
    """Classification of a goal's framing style."""

    DECISION_GATE = "decision_gate"
    ACTIVITY = "activity"
    AMBIGUOUS = "ambiguous"


@dataclass
class ActiveMissionInfo:
    """Metadata about a discovered active mission directory."""

    directory: str  # e.g. ".mission-001"
    goal: str  # from discovery YAML if available, else ""
    status: str = "unknown"  # "active" | "completed" | "aborted" | "unknown"
    dpos_completed: int = 0  # from execution-state.yaml progress block
    dpos_total: int = 0  # from execution-state.yaml progress block


# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

_MISSION_DIR_PATTERN = re.compile(r"^\.mission-\d{3}$")

# Personal-gain keywords checked against the impact clause (text after "so that").
# A WHY whose impact focuses purely on personal benefit with no
# organizational/team/product outcome is rejected.
_PERSONAL_GAIN_PATTERNS: List[str] = [
    "i get a raise",
    "i get promoted",
    "i get a promotion",
    "my bonus",
    "my performance review",
    "i look good",
    "i look better",
    "i look great",
    "i seem competent",
    "i seem capable",
    "my reputation",
    "i impress",
    "i get credit",
    "i get recognition",
    "my career",
    "i advance my career",
    "my personal brand",
    "i get paid more",
    "my salary",
    "i earn more",
    "i make more money",
    "my title",
    "i get a better title",
]


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------


class MissionGateValidator:
    """Validates mission readiness criteria and classifies goal framing."""

    # ------------------------------------------------------------------
    # Class-level constants
    # ------------------------------------------------------------------

    WHY_PATTERN = re.compile(r"to\s+.+\s+so\s+that\s+.+", re.IGNORECASE | re.DOTALL)

    ACTIVITY_GERUNDS: List[str] = [
        "reviewing",
        "creating",
        "sending",
        "writing",
        "building",
        "fixing",
        "updating",
        "checking",
        "finishing",
        "completing",
        "drafting",
        "editing",
        "cleaning",
        "testing",
        "deploying",
        "preparing",
        "organizing",
        "gathering",
        "collecting",
    ]

    VAGUE_COMPLETION_PHRASES: List[str] = [
        "everything is done",
        "all done",
        "work is complete",
        "it is finished",
        "tasks are finished",
        "things are done",
    ]

    CIRCULAR_WHY_PHRASES: List[str] = [
        "so that the work is done",
        "so that it is done",
        "so that i finish",
        "so that i complete",
        "so that we finish",
        "so that we complete",
        "so that it gets done",
        "so that it can be done",
    ]

    # Outcome-oriented lead verbs that classify a goal as DECISION_GATE
    # even when secondary gerunds are present.
    _OUTCOME_LEAD_VERBS: List[str] = [
        "secure",
        "protect",
        "achieve",
        "validate",
        "ensure",
        "establish",
        "deliver",
        "launch",
    ]

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def validate_why_statement(self, statement: str) -> ValidationResult:
        """Validate a Sinek WHY statement: 'To [contribution] so that [impact].'

        Args:
            statement: The WHY statement to validate.

        Returns:
            ValidationResult with valid=True when all checks pass.
        """
        # Check 1 — structural match
        if not self.WHY_PATTERN.match(statement.strip()):
            return ValidationResult(
                valid=False,
                reason="WHY statement must follow 'To [contribution] so that [impact].' format.",
                suggestion=(
                    "Example: 'To protect IP and working conditions so that the engagement"
                    " can proceed without legal risk.'"
                ),
            )

        # Check 2 — circular impact
        statement_lower = statement.lower()
        for phrase in self.CIRCULAR_WHY_PHRASES:
            if phrase in statement_lower:
                return ValidationResult(
                    valid=False,
                    reason="WHY statement is circular — the impact restates the activity, not the outcome.",
                    suggestion=(
                        "Focus on what changes in the world, not that the work gets done."
                    ),
                )

        # Check 3 — minimum clause length
        # Split at "so that" (case-insensitive) to get contribution and impact parts.
        split_pattern = re.compile(r"so\s+that", re.IGNORECASE)
        parts = split_pattern.split(statement, maxsplit=1)
        if len(parts) < 2:
            # Shouldn't reach here given check 1, but be defensive.
            return ValidationResult(
                valid=False,
                reason="WHY statement must follow 'To [contribution] so that [impact].' format.",
                suggestion=(
                    "Example: 'To protect IP and working conditions so that the engagement"
                    " can proceed without legal risk.'"
                ),
            )

        contribution_part = re.sub(r"(?i)^\s*to\s+", "", parts[0]).strip()
        impact_part = parts[1].strip().rstrip(".")

        contribution_words = [w for w in contribution_part.split() if w]
        impact_words = [w for w in impact_part.split() if w]

        if len(contribution_words) < 3 or len(impact_words) < 3:
            return ValidationResult(
                valid=False,
                reason="WHY statement clauses are too short to be meaningful.",
                suggestion=(
                    "Be specific about who is served and what lasting change occurs."
                ),
            )

        # Check 4 — personal gain only (no organizational/team/product outcome)
        impact_lower = impact_part.lower()
        for pattern in _PERSONAL_GAIN_PATTERNS:
            if pattern in impact_lower:
                return ValidationResult(
                    valid=False,
                    reason=(
                        "WHY statement focuses on personal gain only — the impact must"
                        " describe an organizational, team, or product outcome."
                    ),
                    suggestion=(
                        "Replace the personal benefit with a team or business outcome:"
                        " e.g., 'so that the team can ship with confidence' or"
                        " 'so that customers can rely on the product.'"
                    ),
                )

        return ValidationResult(
            valid=True,
            reason="WHY statement is valid: clear contribution and impact.",
        )

    def validate_completion_criterion(self, criterion: str) -> ValidationResult:
        """Validate a SMART completion criterion.

        Args:
            criterion: The completion criterion to validate.

        Returns:
            ValidationResult with valid=True when all checks pass.
        """
        words = [w for w in criterion.split() if w]

        # Check 1 — minimum 5 words
        if len(words) < 5:
            return ValidationResult(
                valid=False,
                reason="Completion criterion is too vague — needs more specificity.",
                suggestion=(
                    "Describe a concrete artifact, decision, or state that can be verified"
                    " by a third party."
                ),
            )

        # Check 2 — vague phrases
        criterion_lower = criterion.lower()
        for phrase in self.VAGUE_COMPLETION_PHRASES:
            if phrase in criterion_lower:
                return ValidationResult(
                    valid=False,
                    reason=(
                        "Completion criterion is too vague — describes activity completion,"
                        " not a verifiable outcome."
                    ),
                    suggestion=(
                        "Name the specific artifact, agreement, or state that marks the end:"
                        " e.g., 'both parties have signed the ICA.'"
                    ),
                )

        # Check 3 — starts with gerund
        first_word = words[0].lower().rstrip(string.punctuation)
        if first_word.endswith("ing"):
            return ValidationResult(
                valid=False,
                reason=(
                    f"Completion criterion starts with an activity ('{words[0]}') instead"
                    " of an outcome."
                ),
                suggestion=(
                    "Start with the outcome state: 'The [artifact] is [state]' or"
                    " 'Both parties have [action].'"
                ),
            )

        return ValidationResult(
            valid=True,
            reason="Completion criterion is specific and verifiable.",
        )

    def classify_goal_framing(self, goal: str) -> GoalFraming:
        """Classify whether a goal is a decision-gate or an activity.

        Args:
            goal: The goal text to classify.

        Returns:
            GoalFraming enum value.
        """
        # Normalize: lowercase and strip punctuation.
        normalized = goal.lower().translate(str.maketrans("", "", string.punctuation))
        words = normalized.split()

        # Check for outcome-oriented lead verb first.
        # Strip common filler prefixes to find the first meaningful verb.
        filler_prefixes = {"to", "help", "me", "i", "want", "lets", "let", "us", "we", "need"}
        meaningful_words = [w for w in words if w not in filler_prefixes]

        if meaningful_words:
            lead_verb = meaningful_words[0]
            if lead_verb in self._OUTCOME_LEAD_VERBS:
                return GoalFraming.DECISION_GATE

        # Check for activity gerunds as primary verb (word-boundary match).
        for gerund in self.ACTIVITY_GERUNDS:
            pattern = re.compile(r"\b" + re.escape(gerund) + r"\b")
            if pattern.search(normalized):
                return GoalFraming.ACTIVITY

        # Additional activity signals (non-gerund patterns).
        activity_signal_patterns = [
            re.compile(r"\bhelp\s+me\s+\w+ing\b"),
            re.compile(r"\bi\s+need\s+to\s+\w+ing\b"),
            re.compile(r"\bfinish\s+\w+"),
            re.compile(r"\bcomplete\s+\w+"),
            re.compile(r"\bsend\s+\w+"),
        ]
        for pat in activity_signal_patterns:
            if pat.search(normalized):
                return GoalFraming.ACTIVITY

        return GoalFraming.DECISION_GATE

    def detect_active_missions(
        self,
        repo_root: str,
        skip_statuses: list[str] | None = None,
        state_dir: str = ".mission-control",
    ) -> list[ActiveMissionInfo]:
        """Scan repo_root for .mission-NNN/ directories, enriched with execution state.

        Args:
            repo_root: Path to the repository root to scan.
            skip_statuses: Mission statuses to exclude. Defaults to
                ["completed", "aborted"]. Pass [] to return all missions.
            state_dir: State directory name relative to repo_root.
                Defaults to ".mission-control". Injectable for testing.

        Returns:
            Sorted list of ActiveMissionInfo, filtered by skip_statuses.
            Empty list on any error.
        """
        if skip_statuses is None:
            skip_statuses = ["completed", "aborted"]

        try:
            root = Path(repo_root)
            if not root.exists() or not root.is_dir():
                return []

            # 1. Collect and parse all execution-state.yaml files
            state_yamls = list(
                (root / state_dir).glob("state/*/execution-state.yaml")
            )
            parsed_states: list[dict] = []
            for yaml_path in state_yamls:
                try:
                    import yaml as _yaml  # local import; PyYAML is a project dep

                    with yaml_path.open() as fh:
                        data = _yaml.safe_load(fh)
                    if isinstance(data, dict):
                        parsed_states.append(
                            {
                                "path": yaml_path,
                                "status": str(data.get("status", "unknown")),
                                "goal": str(
                                    data.get("mission", {}).get("goal", "")
                                ),
                                "dpos_completed": int(
                                    data.get("progress", {}).get("dpos_completed", 0)
                                ),
                                "dpos_total": int(
                                    data.get("progress", {}).get("dpos_total", 0)
                                ),
                                "mtime": yaml_path.stat().st_mtime,
                            }
                        )
                except Exception:  # noqa: BLE001
                    continue

            # Sort newest-first for fallback selection
            parsed_states.sort(key=lambda s: s["mtime"], reverse=True)

            # 2. Scan mission directories
            missions: list[ActiveMissionInfo] = []
            for entry in root.iterdir():
                if not entry.is_dir():
                    continue
                if not _MISSION_DIR_PATTERN.match(entry.name):
                    continue

                discovery_goal = self._read_goal_from_discovery_yaml(entry)

                # 3. Join by goal string match
                matched = next(
                    (
                        s
                        for s in parsed_states
                        if s["goal"] == discovery_goal and discovery_goal
                    ),
                    None,
                )

                # 4. No goal match → status "unknown" (never filtered by default skip_statuses).
                # Do NOT fall back to the most-recently-modified state: inheriting another
                # mission's completed/aborted status could silently filter an active mission.
                if matched is not None:
                    status = matched["status"]
                    dpos_completed = matched["dpos_completed"]
                    dpos_total = matched["dpos_total"]
                else:
                    status = "unknown"
                    dpos_completed = 0
                    dpos_total = 0

                # 5. Filter by skip_statuses
                if status in skip_statuses:
                    continue

                missions.append(
                    ActiveMissionInfo(
                        directory=entry.name,
                        goal=discovery_goal,
                        status=status,
                        dpos_completed=dpos_completed,
                        dpos_total=dpos_total,
                    )
                )

            missions.sort(key=lambda m: m.directory)
            return missions
        except Exception:  # noqa: BLE001
            return []

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _read_goal_from_discovery_yaml(self, mission_dir: Path) -> str:
        """Try to read the `goal` field from the first discovery YAML in mission_dir."""
        try:
            import yaml  # local import — yaml (PyYAML) is available via project deps

            yaml_files = sorted(mission_dir.glob("*.yaml"))
            for yaml_file in yaml_files:
                try:
                    with yaml_file.open() as fh:
                        data = yaml.safe_load(fh)
                    if isinstance(data, dict) and "goal" in data:
                        return str(data["goal"])
                except Exception:  # noqa: BLE001
                    continue
        except Exception:  # noqa: BLE001
            pass
        return ""


# ---------------------------------------------------------------------------
# Module-level convenience function
# ---------------------------------------------------------------------------


def validate_mission_readiness(
    why_statement: str,
    completion_criterion: str,
) -> tuple[ValidationResult, ValidationResult]:
    """Validate both WHY statement and completion criterion.

    Args:
        why_statement: The Sinek WHY statement to validate.
        completion_criterion: The SMART completion criterion to validate.

    Returns:
        Tuple of (why_result, completion_result).
    """
    validator = MissionGateValidator()
    why_result = validator.validate_why_statement(why_statement)
    completion_result = validator.validate_completion_criterion(completion_criterion)
    return why_result, completion_result
