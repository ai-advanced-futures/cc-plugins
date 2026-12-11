"""Pure routing function for the v3.25.1 PreToolUse universal back-stop hook.

Closes L-108 RC4 (direct-dispatch passivity): when a watched subagent is
dispatched OUTSIDE the current DPO's `agents:` block, the back-stop routes
the request through v3.25.0's `decide_validation_gate_action()` with the
`direct_dispatch_back_stop` gate (default strength
`WARN_INTERACTIVE_BLOCK_YOLO`) and emits one of:
- PROCEED — exit 0 empty stdout
- WARN    — `permissionDecision: "allow"` + `additionalContext` banner
- DENY    — `permissionDecision: "deny"` + `permissionDecisionReason`

The shell handler at `hooks-handlers/pretool-back-stop.sh` is responsible for
translating the Python snake_case attributes (`additional_context`,
`permission_decision_reason`) to Anthropic's documented camelCase JSON keys
(`additionalContext`, `permissionDecisionReason`).

See ADR-052 for design rationale.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal

# Dual-path import: must resolve to whichever module object the caller already
# loaded (either `lib.validation_gate_router` or bare `validation_gate_router`).
# Picking only one path produces a duplicate enum-class identity bug where
# isinstance() fails in decide_validation_gate_action even though == compares
# equal (Enum value equality). The qualified path (`lib.`) is preferred because
# tests import via `from lib.validation_gate_router import ...`, which keeps the
# class object consistent across the test ↔ implementation boundary; the bare
# fallback covers shell-handler runtime where only `lib/` is on sys.path.
try:
    from lib.validation_gate_router import (
        ValidationGateStrength,
        decide_validation_gate_action,
    )
except ImportError:  # pragma: no cover - sibling-lib fallback when `lib/` is on sys.path directly
    from validation_gate_router import (  # type: ignore[no-redef]
        ValidationGateStrength,
        decide_validation_gate_action,
    )

# /simplify FIX 2 (E-IMPORTANT — convergent across 3 reviewers): import
# _DEFAULT_GATE_STRENGTHS so Rule 7's gate-strength default reads from the
# single source of truth in validation_gate_config rather than hardcoding
# WARN_INTERACTIVE_BLOCK_YOLO here. Anti-regression test:
# tests/unit/test_validation_gate_config.py::test_callers_actually_read_defaults_constant_not_hardcode.
try:
    from lib.validation_gate_config import _DEFAULT_GATE_STRENGTHS
except ImportError:  # pragma: no cover - sibling-lib fallback
    from validation_gate_config import _DEFAULT_GATE_STRENGTHS  # type: ignore[no-redef]

logger = logging.getLogger(__name__)

# Default watched subagent prefixes: each plugin of this marketplace that ships an agent, except the
# orchestration plugins (mission-control, relay), which dispatch agents of their own (ADR-052, ADR-067).
# tests/unit/test_dispatch_contract.py holds this tuple equal to .claude-plugin/marketplace.json.
_DEFAULT_WATCHED_SUBAGENT_PREFIXES: tuple[str, ...] = (
    "architecture-assess:",
    "business-case:",
    "competitive-intelligence:",
    "corporate-development:",
    "grounded-synthesis:",
    "gtm:",
    "jtbd-market-discovery:",
    "knowledge:",
    "plan:",
    "pricing:",
    "product:",
    "product-finance:",
    "strategic-partnerships:",
    "tech-contracts:",
    "thinktank:",
    "value-ip:",
)

# Ad-hoc helpers that are always allowed (never gated).
_AD_HOC_ALLOWLIST: frozenset[str] = frozenset({"Explore", "general-purpose", "claude"})


@dataclass(frozen=True)
class BackStopDecision:
    """Result of evaluating a Task dispatch through the back-stop.

    - action: PROCEED → no JSON emission; WARN → permissionDecision:"allow" +
      additionalContext banner; DENY → permissionDecision:"deny" +
      permissionDecisionReason.
    - permission_decision_reason: populated ONLY on DENY (drives Claude's feedback).
    - additional_context: populated ONLY on WARN (banner injected into Claude's context).

    Python attributes use snake_case; the shell handler translates to Anthropic's
    documented camelCase keys (additionalContext, permissionDecisionReason).
    """
    action: Literal["PROCEED", "WARN", "DENY"]
    permission_decision_reason: str
    additional_context: str


# Module-level singleton for the most-common return value (6+ return sites).
# Safe to share because BackStopDecision is @dataclass(frozen=True).
_PROCEED_DECISION = BackStopDecision(
    action="PROCEED", permission_decision_reason="", additional_context="",
)


def should_back_stop_dispatch(
    *,
    tool_name: str,
    tool_input: dict,
    mission_state: dict | None,
    gate_strengths: dict[str, ValidationGateStrength],
    watched_subagent_prefixes: list[str],
    mode: Literal["interactive", "yolo"],
) -> BackStopDecision:
    """Pure routing function — no I/O, no side effects.

    Returns BackStopDecision per the 7-rule semantic contract in spec Components
    Theme 1 §"should_back_stop_dispatch semantic contract" (lines 67-78).

    Mode parameter is Literal["interactive", "yolo"] — "automated" is NOT a valid
    value (per v3.25.0 R1-T1-A trap closure; the shell handler's mode-detection
    layer normalizes control_mode → mode before this function is called).

    Type-narrowing for `mode` / `gate_strengths` / `watched_subagent_prefixes`
    is delegated to the shell-handler boundary; only `tool_input` is defensively
    narrowed because it's caller-controlled and may arrive malformed from the
    hook payload. (Sibling `decide_validation_gate_action` raises TypeError on
    non-bool / non-enum inputs — this back-stop trusts annotations instead.)
    """
    # Rule 1: not an agent start → PROCEED. The host names the tool Agent; Task is its alias (ADR-072).
    if tool_name not in ("Task", "Agent"):
        return _PROCEED_DECISION

    # Rule 2: no mission_state → PROCEED (no DPO context = no back-stop)
    if mission_state is None:
        return _PROCEED_DECISION

    subagent_type = tool_input.get("subagent_type") if isinstance(tool_input, dict) else None
    if not isinstance(subagent_type, str):
        # Malformed tool_input — be conservative, PROCEED (fail-open per Theme 1 deviation).
        return _PROCEED_DECISION

    # Rule 3: ad-hoc allowlist → PROCEED
    if subagent_type in _AD_HOC_ALLOWLIST:
        return _PROCEED_DECISION

    # Rule 4: not in watched prefixes → PROCEED
    if not any(subagent_type.startswith(p) for p in watched_subagent_prefixes):
        return _PROCEED_DECISION

    # Rule 5: resolve current DPO agents block (dict access — mission_state is plain dict)
    agents_list = mission_state.get("current_dpo", {}).get("agents", []) or []

    # Rule 6: subagent IS in agents block → PROCEED (planned dispatch)
    if subagent_type in agents_list:
        return _PROCEED_DECISION

    # Rule 7: off-plan dispatch — route via decide_validation_gate_action.
    # Default read from _DEFAULT_GATE_STRENGTHS (single source of truth) per
    # /simplify FIX 2 convergent finding across 3 reviewers.
    strength = gate_strengths.get(
        "direct_dispatch_back_stop",
        _DEFAULT_GATE_STRENGTHS["direct_dispatch_back_stop"],
    )
    routing = decide_validation_gate_action(
        gate_result_ok=False,
        gate_strength=strength,
        automated_mode=(mode == "yolo"),
    )

    if routing.action == "PROCEED":
        return _PROCEED_DECISION

    # Construct the back-stop's own diagnostic from its parameters (decision.diagnostic
    # is always "" for WARN; non-empty for BLOCK with router-decision string).
    back_stop_context = (
        f"subagent_type={subagent_type!r} is not in DPO agents block "
        f"{agents_list!r}; back-stop strength={strength.name}"
    )
    problem = mission_state.get("current_dpo", {}).get("descriptor_problem")
    if problem:
        back_stop_context += f"; {problem}"  # ADR-071: name the missing descriptor

    if routing.action == "WARN":
        return BackStopDecision(
            action="WARN",
            permission_decision_reason="",
            additional_context=back_stop_context,
        )

    # routing.action == "BLOCK" → emit DENY
    # decision.diagnostic for BLOCK names (strength, mode) routing decision
    # (verified at validation_gate_router.py:78-107).
    full_reason = f"{back_stop_context}; routing={routing.diagnostic}"
    return BackStopDecision(
        action="DENY",
        permission_decision_reason=full_reason,
        additional_context="",
    )
