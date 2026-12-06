"""Pure routing function for the synthesis-discipline lifecycle stage.

Decides PROCEED / LOOP_BACK / SKIP / MISSING from the 3 sub-discipline
results (consolidation, fact-coverage grounding, canonical promotion) plus
the current iteration count. Pure function — no I/O, no LLM judgment.

Architecture (ADR-046 §"Pure Routing Function"):
  - Python decision function (Layer 1 invariant: math/validation → Python).
  - automated_mode kwarg (default False) toggles interactive vs. non-interactive
    handling of promotion-conflict (in interactive mode the agent runs
    AskUserQuestion; this function returns LOOP_BACK so the agent re-enters).
  - At iteration cap (>= MAX_OUTER_ITERATIONS) we PROCEED with markers
    rather than LOOP_BACK forever — markers tell the synthesizer-agent which
    quality dimensions remained unresolved.

SKIP is emitted upstream by the pre-flight classifier (synthesis_producing),
NOT by this routing function. The function never returns SKIP.

Stdlib-only (no imports beyond the standard library).
"""
from __future__ import annotations

from enum import Enum

MAX_OUTER_ITERATIONS = 3


class SynthesisDisciplineDecision(str, Enum):
    """4-value enum for the routing decision.

    PROCEED   — synthesis-discipline complete; move to next lifecycle stage.
    LOOP_BACK — one sub-discipline needs another iteration; rewind to a
                target stage (typically execute).
    SKIP      — synthesis-discipline not applicable; emitted upstream by
                the pre-flight classifier (NEVER by this routing function).
    MISSING   — infrastructure failure (no handoff, malformed result,
                unknown status); upper-loop must ABORT.
    """
    PROCEED = "PROCEED"
    LOOP_BACK = "LOOP_BACK"
    SKIP = "SKIP"
    MISSING = "MISSING"


# Public status enums consumed from sub-discipline handoffs.
_CONSOLIDATION_PASS_STATUSES = frozenset({"ok", "skipped", "merged"})
_GROUNDING_OK_STATUSES = frozenset({"ok"})
_GROUNDING_SKIP_STATUSES = frozenset({"skipped"})
_PROMOTION_OK_STATUSES = frozenset({"ok", "promoted", "registered"})
_PROMOTION_MISSING_STATUSES = frozenset({"profile_contradiction"})
_PROMOTION_KNOWN_STATUSES = (
    _PROMOTION_OK_STATUSES
    | _PROMOTION_MISSING_STATUSES
    | frozenset({"conflict", "rule_missing", "skipped"})
)


def decide_synthesis_discipline_route(
    *,
    consolidation_result: dict | None,
    grounding_handoff: dict | None,
    promotion_result: dict | None,
    iteration: int,
    automated_mode: bool = False,
) -> tuple[str, dict]:
    """Decide the synthesis-discipline routing for a single iteration.

    Args:
        consolidation_result: dict with "status" key (or None if not run).
            Statuses: "ok" / "skipped" / "merged" pass through; "needs_executor_consolidation"
            triggers LOOP_BACK (or PROCEED-with-marker at cap).
        grounding_handoff: grounded-synthesis handoff dict (or None).
            None → MISSING (infrastructure failure). "failed" status → MISSING.
            "ok" with summary.facts_missing > 0 triggers LOOP_BACK (or PROCEED-with-marker at cap).
            "skipped" passes through (no fact-coverage to verify).
        promotion_result: dict with "status" key (or None if not run).
            Known statuses: ok/promoted/registered → PROCEED;
            profile_contradiction → MISSING;
            conflict → LOOP_BACK (interactive) or PROCEED-with-still_unplaced (automated);
            rule_missing → LOOP_BACK (or PROCEED-with-warning at cap);
            skipped → passes through;
            unknown status → MISSING (defensive — mirrors ADR-044 pattern).
        iteration: 1-based iteration counter for this DPO's synthesis-discipline cycle.
        automated_mode: when True, promotion-conflict resolves to PROCEED with
            still_unplaced flag (no AskUserQuestion fallback). Default False —
            interactive mode lets the stage agent run AskUserQuestion.

    Returns:
        Tuple of (decision_string, info_dict). Decision is one of
        "PROCEED", "LOOP_BACK", "MISSING" (never "SKIP" — emitted upstream).
        Info dict carries iteration, cap_reached, sub_step (when LOOP_BACK),
        and optional markers (still_missing_at_cap, still_unmerged_at_cap,
        still_unplaced, warning).
    """
    at_cap = iteration >= MAX_OUTER_ITERATIONS
    info: dict = {"iteration": iteration, "cap_reached": at_cap}

    # ── Sub-step 1: consolidation ─────────────────────────────────────────
    if consolidation_result is None:
        # Defensive: missing consolidation handoff is an infrastructure failure
        return (
            SynthesisDisciplineDecision.MISSING.value,
            {**info, "sub_step": "consolidation", "reason": "no_consolidation_result"},
        )

    cons_status = consolidation_result.get("status")
    if cons_status == "needs_executor_consolidation":
        if at_cap:
            # At cap: mark the gap, continue through other checks
            info["still_unmerged_at_cap"] = True
        else:
            return (
                SynthesisDisciplineDecision.LOOP_BACK.value,
                {**info, "sub_step": "consolidation"},
            )
    elif cons_status not in _CONSOLIDATION_PASS_STATUSES:
        # Unknown consolidation status → defensive MISSING
        return (
            SynthesisDisciplineDecision.MISSING.value,
            {**info, "sub_step": "consolidation", "reason": f"unknown_status:{cons_status}"},
        )

    # ── Sub-step 2: fact-coverage grounding ───────────────────────────────
    if grounding_handoff is None:
        return (
            SynthesisDisciplineDecision.MISSING.value,
            {**info, "sub_step": "fact_coverage", "reason": "no_grounding_handoff"},
        )

    g_status = grounding_handoff.get("status")
    if g_status == "failed":
        return (
            SynthesisDisciplineDecision.MISSING.value,
            {**info, "sub_step": "fact_coverage", "reason": "grounding_failed"},
        )

    if g_status in _GROUNDING_OK_STATUSES:
        summary = grounding_handoff.get("summary") or {}
        facts_missing = summary.get("facts_missing", 0)
        if facts_missing > 0:
            if at_cap:
                info["still_missing_at_cap"] = True
                # fall through to promotion check
            else:
                return (
                    SynthesisDisciplineDecision.LOOP_BACK.value,
                    {**info, "sub_step": "fact_coverage"},
                )
    elif g_status not in _GROUNDING_SKIP_STATUSES:
        # Unknown grounding status → defensive MISSING
        return (
            SynthesisDisciplineDecision.MISSING.value,
            {**info, "sub_step": "fact_coverage", "reason": f"unknown_status:{g_status}"},
        )

    # ── Sub-step 3: canonical promotion ───────────────────────────────────
    if promotion_result is None:
        # Promotion not run — earlier sub-steps passed/skipped; nothing to verify
        return (SynthesisDisciplineDecision.PROCEED.value, info)

    p_status = promotion_result.get("status")
    if p_status in _PROMOTION_OK_STATUSES:
        return (SynthesisDisciplineDecision.PROCEED.value, info)
    if p_status == "skipped":
        return (SynthesisDisciplineDecision.PROCEED.value, info)
    if p_status == "profile_contradiction":
        return (
            SynthesisDisciplineDecision.MISSING.value,
            {**info, "sub_step": "promotion", "reason": "profile_contradiction"},
        )
    if p_status == "conflict":
        if automated_mode:
            info["still_unplaced"] = True
            return (SynthesisDisciplineDecision.PROCEED.value, info)
        # Interactive: agent runs AskUserQuestion; LOOP_BACK so agent re-enters
        return (
            SynthesisDisciplineDecision.LOOP_BACK.value,
            {**info, "sub_step": "promotion"},
        )
    if p_status == "rule_missing":
        if at_cap:
            info["warning"] = "still_unplaced_at_cap"
            return (SynthesisDisciplineDecision.PROCEED.value, info)
        return (
            SynthesisDisciplineDecision.LOOP_BACK.value,
            {**info, "sub_step": "promotion"},
        )

    # Defensive: any other (unknown) status → MISSING
    return (
        SynthesisDisciplineDecision.MISSING.value,
        {**info, "sub_step": "promotion", "reason": f"unknown_status:{p_status}"},
    )
