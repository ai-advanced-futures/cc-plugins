# plugins/mission-control/lib/validation_gate_router.py
"""ValidationGateStrength enum + decide_validation_gate_action pure routing function.

Replaces today's mission-wide `automated` boolean with per-gate granularity.
Five strength values map (gate_result_ok × strength × automated_mode) → PROCEED|WARN|BLOCK.

Truth table (gate_result_ok=False; ok=True always returns PROCEED for every strength):

| Strength                       | Interactive | Automated |
|--------------------------------|-------------|-----------|
| BLOCK_ALWAYS                   | BLOCK       | BLOCK     |
| BLOCK_INTERACTIVE              | BLOCK       | WARN      |
| WARN_INTERACTIVE_BLOCK_YOLO    | WARN        | BLOCK     |
| WARN_ALWAYS                    | WARN        | WARN      |
| OFF                            | PROCEED     | PROCEED   |

See ADR-051 for design rationale.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal


class ValidationGateStrength(str, Enum):
    BLOCK_ALWAYS = "block-always"
    BLOCK_INTERACTIVE = "block-interactive"
    WARN_INTERACTIVE_BLOCK_YOLO = "warn-interactive-block-yolo"
    WARN_ALWAYS = "warn-always"
    OFF = "off"


@dataclass(frozen=True)
class ValidationGateDecision:
    """Result of routing a gate evaluation.

    - action: one of PROCEED, WARN, BLOCK
    - diagnostic: "" on PROCEED; non-empty short string on WARN/BLOCK explaining
      which (strength, mode) combination produced this routing decision. The
      caller (lifecycle_runner) appends its own honor+tracker reason text on top.
    """
    action: Literal["PROCEED", "WARN", "BLOCK"]
    diagnostic: str


def decide_validation_gate_action(
    *,
    gate_result_ok: bool,
    gate_strength: ValidationGateStrength,
    automated_mode: bool,
) -> ValidationGateDecision:
    """Pure routing function — no I/O, no side effects.

    Symmetric pass-path: when gate_result_ok=True, returns PROCEED with empty
    diagnostic for ALL strength values (spec §Components Part 2 row 1).
    """
    if not isinstance(gate_result_ok, bool):
        raise TypeError(
            f"gate_result_ok must be bool, got {type(gate_result_ok).__name__}"
        )
    if not isinstance(gate_strength, ValidationGateStrength):
        raise TypeError(
            f"gate_strength must be ValidationGateStrength, "
            f"got {type(gate_strength).__name__}"
        )
    if not isinstance(automated_mode, bool):
        raise TypeError(
            f"automated_mode must be bool, got {type(automated_mode).__name__}"
        )

    if gate_result_ok:
        return ValidationGateDecision(action="PROCEED", diagnostic="")

    # Failure path — strength × automated_mode routes
    if gate_strength is ValidationGateStrength.OFF:
        return ValidationGateDecision(action="PROCEED", diagnostic="")
    if gate_strength is ValidationGateStrength.BLOCK_ALWAYS:
        return ValidationGateDecision(
            action="BLOCK",
            diagnostic="strength=block-always; blocks in both interactive and automated modes",
        )
    if gate_strength is ValidationGateStrength.WARN_ALWAYS:
        return ValidationGateDecision(
            action="WARN",
            diagnostic="strength=warn-always; warns in both interactive and automated modes",
        )
    if gate_strength is ValidationGateStrength.BLOCK_INTERACTIVE:
        if automated_mode:
            return ValidationGateDecision(
                action="WARN",
                diagnostic="strength=block-interactive; automated mode → WARN (no human to block)",
            )
        return ValidationGateDecision(
            action="BLOCK",
            diagnostic="strength=block-interactive; interactive mode → BLOCK (human present)",
        )
    if gate_strength is ValidationGateStrength.WARN_INTERACTIVE_BLOCK_YOLO:
        if automated_mode:
            return ValidationGateDecision(
                action="BLOCK",
                diagnostic="strength=warn-interactive-block-yolo; automated mode → BLOCK (no human to acknowledge warn)",
            )
        return ValidationGateDecision(
            action="WARN",
            diagnostic="strength=warn-interactive-block-yolo; interactive mode → WARN (human will see)",
        )
    # Unreachable — all enum values handled above
    raise TypeError(f"Unhandled ValidationGateStrength: {gate_strength!r}")
