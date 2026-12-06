# plugins/mission-control/lib/dpo_plan_validator.py
"""DPO plan validator for mission-control.

Enforces mandatory DPO ordering invariants and provides atomic rewrite
of the discovery YAML dpos[] (single source of truth for the mission plan).

Invariants:
  1. Devil's Advocate DPO must be second-to-last.
  2. Mission Summary DPO must be last.

Also provides assert_mission_path() — a boundary guard that prevents
mission-specific files from being written to the cross-mission
.mission-control/ directory.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class DPOValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)


_DA_PATTERN = re.compile(r"devil'?s?\s+advocate", re.IGNORECASE)
_SUMMARY_PATTERN = re.compile(r"mission\s+summary", re.IGNORECASE)


def validate_dpo_invariants(dpos: list[dict]) -> DPOValidationResult:
    """Check that DA is second-to-last and Mission Summary is last.

    Returns DPOValidationResult with all errors found (not fail-fast).
    """
    if not dpos:
        return DPOValidationResult(
            valid=False,
            errors=[
                "DPO list is empty — must contain at least a Devil's Advocate and Mission Summary DPO.",
            ],
        )

    errors: list[str] = []
    last = len(dpos) - 1
    second_to_last = len(dpos) - 2

    da_indices = [i for i, d in enumerate(dpos) if _DA_PATTERN.search(d.get("objective", ""))]
    summary_indices = [i for i, d in enumerate(dpos) if _SUMMARY_PATTERN.search(d.get("objective", ""))]

    if not da_indices:
        errors.append(
            "Missing Devil's Advocate DPO. Required: one DPO with \"Devil's Advocate\" in objective."
        )
    elif da_indices[-1] != second_to_last:
        errors.append(
            f"Devil's Advocate DPO must be second-to-last (position {second_to_last}), "
            f"found at position {da_indices[-1]}."
        )

    if not summary_indices:
        errors.append(
            "Missing Mission Summary DPO. Required: one DPO with \"Mission Summary\" in objective."
        )
    elif summary_indices[-1] != last:
        errors.append(
            f"Mission Summary DPO must be last (position {last}), "
            f"found at position {summary_indices[-1]}."
        )

    return DPOValidationResult(valid=len(errors) == 0, errors=errors)


# NOTE: These three constants mirror the canonical agents-block shape defined in
# `schemas/dpo-descriptor.schema.yaml` (lines 177-242). They are kept inline here
# rather than loaded from the schema YAML on every call because validate_agents_block
# also enforces cross-field invariants (primary == 1 entry; plugins_involved superset)
# that the JSON-Schema YAML does not encode. Drift between these constants and the
# schema YAML is caught by `test_constants_match_schema` in tests/unit/test_dpo_plan_validator.py.
_VALID_AGENT_TYPES = frozenset({"agent", "skill"})
_REQUIRED_ENTRY_FIELDS = ("ref", "plugin", "type", "rationale")
_ROLE_TIERS = ("primary", "sequential", "conditional")


def _validate_agent_entry(entry: dict, role: str, index: int, errors: list[str]) -> None:
    """Validate a single agent entry. Mutates errors list."""
    if not isinstance(entry, dict):
        errors.append(f"agents.{role}[{index}] must be a mapping, got {type(entry).__name__}.")
        return
    for field_name in _REQUIRED_ENTRY_FIELDS:
        if field_name not in entry:
            errors.append(f"agents.{role}[{index}] missing required field '{field_name}'.")
        elif not isinstance(entry[field_name], str) or not entry[field_name]:
            errors.append(f"agents.{role}[{index}].{field_name} must be a non-empty string.")
    if "type" in entry and entry["type"] not in _VALID_AGENT_TYPES:
        errors.append(
            f"agents.{role}[{index}].type must be 'agent' or 'skill', got {entry['type']!r}."
        )
    if role == "conditional":
        if "condition" not in entry:
            errors.append(f"agents.conditional[{index}] missing required field 'condition'.")
        elif not isinstance(entry["condition"], str) or not entry["condition"]:
            errors.append(f"agents.conditional[{index}].condition must be a non-empty string.")
        if "trigger" in entry:
            errors.append(
                f"agents.conditional[{index}] uses 'trigger' field — discovery YAML must use 'condition'. "
                "The planner renames condition→trigger when deriving plugin_skills_to_invoke (ADR-038)."
            )


def validate_agents_block(dpo: dict) -> DPOValidationResult:
    """Validate the ADR-038 agents: { primary, sequential, conditional } block in a DPO.

    Enforces:
      - `agents` key exists and is a mapping with keys primary/sequential/conditional
      - `primary` is a list with exactly one entry (the principal executor)
      - `sequential` and `conditional` are lists (may be empty for focused engineering DPOs)
      - Each entry has `ref`, `plugin`, `type` ∈ {agent, skill}, `rationale`
      - Conditional entries also have `condition` (and must NOT have `trigger` — that rename
        happens downstream in the planner per ADR-038 §"Field rename")
      - `plugins_involved` is a non-empty list and contains every plugin referenced in the
        agents block (derived-field consistency check)

    Does NOT enforce DA/summary ordering or plugin name resolution against installed_plugins.json
    — those are separate concerns (validate_dpo_invariants / discoverer agent respectively).

    Returns DPOValidationResult with all errors found (not fail-fast).
    """
    errors: list[str] = []

    if "agents" not in dpo:
        return DPOValidationResult(
            valid=False,
            errors=["DPO is missing required 'agents' block (ADR-038 schema)."],
        )

    agents = dpo["agents"]
    if not isinstance(agents, dict):
        return DPOValidationResult(
            valid=False,
            errors=[f"'agents' must be a mapping, got {type(agents).__name__}."],
        )

    for tier in _ROLE_TIERS:
        if tier not in agents:
            errors.append(f"agents block missing required role tier '{tier}'.")
            continue
        if not isinstance(agents[tier], list):
            errors.append(f"agents.{tier} must be a list, got {type(agents[tier]).__name__}.")
            continue
        for i, entry in enumerate(agents[tier]):
            _validate_agent_entry(entry, tier, i, errors)

    primary = agents.get("primary")
    if isinstance(primary, list) and len(primary) != 1:
        errors.append(
            f"agents.primary must contain exactly one entry, got {len(primary)}."
        )

    if "plugins_involved" not in dpo:
        errors.append("DPO is missing required 'plugins_involved' field (derived from agents block).")
    else:
        plugins_involved = dpo["plugins_involved"]
        if not isinstance(plugins_involved, list):
            errors.append(
                f"'plugins_involved' must be a list, got {type(plugins_involved).__name__}."
            )
        elif not plugins_involved:
            errors.append("'plugins_involved' must be non-empty (at minimum contains the primary plugin).")
        else:
            referenced = {
                entry["plugin"]
                for tier in _ROLE_TIERS
                for entry in agents.get(tier, [])
                if isinstance(entry, dict) and isinstance(entry.get("plugin"), str)
            }
            missing = referenced - set(plugins_involved)
            if missing:
                errors.append(
                    f"'plugins_involved' is missing plugins referenced in the agents block: "
                    f"{sorted(missing)}."
                )

    return DPOValidationResult(valid=len(errors) == 0, errors=errors)


def get_current_dpo_plan(discovery_path: Path) -> list[dict]:
    """Return the dpos[] list from a discovery YAML file.

    Raises FileNotFoundError if the file does not exist.
    Returns [] if the file exists but has no 'dpos' key.
    """
    try:
        with open(discovery_path) as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        raise FileNotFoundError(f"Discovery YAML not found: {discovery_path}")
    return list(data.get("dpos", []))


def rewrite_dpo_plan(discovery_path: Path, new_dpos: list[dict]) -> None:
    """Atomically rewrite the dpos[] in discovery YAML after validating invariants.

    Validation runs before any file I/O. If validation fails, the file is
    NOT modified (read-validate-write pattern, not write-then-validate).

    Raises ValueError (with "invariant" in the message) if invariants are violated.
    Creates the file if it does not exist.
    """
    result = validate_dpo_invariants(new_dpos)
    if not result.valid:
        raise ValueError(
            f"DPO plan invariant violation — file not modified: {result.errors}"
        )
    # Read current state (preserve all non-dpos keys), replace only dpos key
    if discovery_path.exists():
        with open(discovery_path) as f:
            data = yaml.safe_load(f) or {}
    else:
        data = {}
    data["dpos"] = new_dpos
    discovery_path.write_text(yaml.dump(data, default_flow_style=False, allow_unicode=True))


def assert_mission_path(path: Path, mission_dir: Path) -> None:
    """Raise ValueError if path is not inside mission_dir.

    Prevents mission-specific files (execution-state.yaml, discovery YAML,
    MISSION-LEDGER.md, pre-flight.yaml, dpo-anchors.yaml) from being written
    to the cross-mission .mission-control/ directory.

    Cross-mission files (user-preferences.yaml, SESSION-HANDOFF.md, RESUME.md,
    installed_plugins.json) correctly live in .mission-control/ and should NOT
    be passed to this guard.
    """
    try:
        path.resolve().relative_to(mission_dir.resolve())
    except ValueError:
        raise ValueError(
            f"Path '{path}' is outside mission directory '{mission_dir}'. "
            "Mission-specific files must not be written to .mission-control/ — "
            "that directory is for cross-mission files only (user-preferences, "
            "SESSION-HANDOFF, RESUME, installed_plugins.json)."
        )
