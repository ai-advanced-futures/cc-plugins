# plugins/mission-control/lib/validation_gate_config.py
"""Loader for mission-config.yaml::validation_gates.

Returns dict[str, ValidationGateStrength]. Tolerates missing/malformed files
fail-safe to {} so caller applies BLOCK_ALWAYS defaults.

Unknown strength → fall back to WARN_ALWAYS + log warning.
Unknown gate name → silent-skip + INFO log naming the unknown key and the
registered gates this version (forward-compat-friendly for v3.25.1+ gates but
surfaces typos today). See spec A-5 + Flow C4.

Reuse note (Round 1 simulator finding): considered reusing the existing
`_read_mission_config_flag` helper in lib/lifecycle_runner.py for the
missing-file / malformed-YAML short-circuit. Rejected because the existing
helper returns `bool` for a single keyed boolean flag, while this loader
returns `dict[str, ValidationGateStrength]` for a dict-valued block. The
two share only the missing-file fallback shape, which would not justify
introducing a generic reader helper.
"""
from __future__ import annotations

import logging
from pathlib import Path

import yaml

# /simplify FIX 2 follow-up: dual-path import. Bare `from validation_gate_router`
# matches sibling lib/ modules at runtime (e.g., lifecycle_runner.py loads via
# `lib/` on sys.path). The qualified `lib.validation_gate_router` is the path
# tests use (`from lib.validation_gate_router import ValidationGateStrength`).
# Without the dual-path, _DEFAULT_GATE_STRENGTHS's enum-class identity diverges
# from the test-loaded class identity — and `decide_validation_gate_action`'s
# `isinstance(gate_strength, ValidationGateStrength)` check fails with the
# notorious "got ValidationGateStrength" error (same enum name, different
# module object → distinct class identity). Mirrors the pattern documented in
# pretool_back_stop.py lines 26-32.
try:
    from lib.validation_gate_router import ValidationGateStrength
except ImportError:  # pragma: no cover - sibling-lib fallback
    from validation_gate_router import ValidationGateStrength

logger = logging.getLogger(__name__)

# Runtime registry of gate names this version recognizes. v3.25.0 ships ONE
# gate: i17_outputs_declaration (the pre-existing I-17 outputs gate). v3.25.1
# will append additional entries (e.g., "rc4_universal_backstop").
REGISTERED_GATE_NAMES: frozenset[str] = frozenset({
    "i17_outputs_declaration",
    "direct_dispatch_back_stop",  # v3.25.1 — Theme 1 PreToolUse universal back-stop
})

# v3.25.1 — single source of truth for default strengths per gate.
# Callers (lib/pretool_back_stop.py shell handler, lib/lifecycle_runner.py
# _check_dpo_outputs_gate) read from this dict for the default when
# mission-config.yaml doesn't override.
_DEFAULT_GATE_STRENGTHS: dict[str, ValidationGateStrength] = {
    "i17_outputs_declaration": ValidationGateStrength.BLOCK_ALWAYS,
    "direct_dispatch_back_stop": ValidationGateStrength.WARN_INTERACTIVE_BLOCK_YOLO,
}


def load_validation_gate_strengths(
    mission_path: Path | None,
) -> dict[str, ValidationGateStrength]:
    """Read <mission_path>/mission-config.yaml::validation_gates and return a
    dict mapping registered gate name → strength enum.

    Fail-safe contract:
    - mission_path is None → return {} (caller applies BLOCK_ALWAYS defaults).
    - mission-config.yaml absent → return {}.
    - YAML malformed → log warning, return {}.
    - validation_gates absent or null → return {}.
    - Unknown strength string → log warning, fall back to WARN_ALWAYS.
    - Unknown gate name → INFO log, drop entry from result.
    """
    if mission_path is None:
        return {}
    mission_path = Path(mission_path)
    config_path = mission_path / "mission-config.yaml"
    if not config_path.is_file():
        return {}
    try:
        data = yaml.safe_load(config_path.read_text()) or {}
    except yaml.YAMLError as e:
        logger.warning("mission-config.yaml malformed at %s: %s", config_path, e)
        return {}
    if not isinstance(data, dict):
        return {}
    gates = data.get("validation_gates") or {}
    if not isinstance(gates, dict):
        return {}

    result: dict[str, ValidationGateStrength] = {}
    for key, raw_value in gates.items():
        if key not in REGISTERED_GATE_NAMES:
            logger.info(
                "INFO: configured gate '%s' not registered (typo? or v3.25.1+ gate?) — "
                "entry ignored. Registered gates this version: %s.",
                key,
                ", ".join(sorted(REGISTERED_GATE_NAMES)),
            )
            continue
        try:
            strength = ValidationGateStrength(raw_value)
        except (ValueError, TypeError):
            logger.warning(
                "unknown ValidationGateStrength value %r for gate '%s' — "
                "falling back to WARN_ALWAYS",
                raw_value,
                key,
            )
            strength = ValidationGateStrength.WARN_ALWAYS
        result[key] = strength
    return result
