"""Deterministic core for the agentic-pricing-engagement mission template (Charter
sub-spec 8). Produces the §7.8 agentic-pricing-transition-phase-status dict and
makes every deterministic decision: phase ladder, reversibility, the Phase-3 gate
(trusting gtm's cliff_recommendation), competitive-monitoring derivation, inbound
read. NO cross-plugin imports (Charter §6.1); bare lib imports only (ADR-056).
"""
from __future__ import annotations

import json
from pathlib import Path

# Ordered 5-phase ladder anchored to the framework transition playbook (PR #107).
PHASE_LADDER = [
    {"phase": "phase_1_insight", "reversibility_pct": 100},
    {"phase": "phase_2_pilot", "reversibility_pct": 80},
    {"phase": "phase_3_new_sales_default", "reversibility_pct": 50},
    {"phase": "phase_4_cohort_migration", "reversibility_pct": 30},
    {"phase": "phase_5_full_cutover", "reversibility_pct": 0},
]

_REVERSIBILITY = {p["phase"]: p["reversibility_pct"] for p in PHASE_LADDER}


def reversibility_for(phase: str) -> int:
    """Return the reversibility_pct anchor for a phase enum value."""
    return _REVERSIBILITY[phase]


PHASE3_PRECONDITIONS = (
    "ae_comp_impact_modeled", "top_3_quota_retention_completed",
    "hire_back_runway_filled", "competitor_comp_benchmarked", "executive_sponsor_named",
)


def evaluate_phase3_gate(gate_artifact: dict | None) -> dict:
    """Decide whether phase_3 entry is allowed.

    Trusts gtm's `cliff_recommendation == "proceed"` as the single source of truth
    (gtm's emitter returns "proceed" only when all 5 preconditions are met AND
    top_quintile_at_risk_pct <= 15 — Charter §6.1, do NOT re-derive). The 5
    `preconditions_met` booleans are read ONLY to populate per-precondition audit
    entries, never as an independent gate. Missing/unreadable artifact => blocked,
    all checks unverified (safe-by-default).
    """
    if not isinstance(gate_artifact, dict):
        return {"allowed": False,
                "precondition_checks": {k: "unverified" for k in PHASE3_PRECONDITIONS}}
    met = gate_artifact.get("preconditions_met", {})
    checks = {}
    for k in PHASE3_PRECONDITIONS:
        if k not in met:
            checks[k] = "unverified"
        else:
            checks[k] = "pass" if met[k] else "fail"
    allowed = gate_artifact.get("cliff_recommendation") == "proceed"
    return {"allowed": allowed, "precondition_checks": checks}


_SEVERITY_RANK = {"minor": 1, "major": 2, "critical": 3}


def derive_competitive_monitoring_status(p15_artifact: dict | None) -> str:
    """Map p15-trigger-event severity to the competitive_monitoring_trigger_status enum.

    Absent artifact or empty events => "clear". Otherwise the maximum severity across
    events wins: "critical" => "paused"; "major"/"minor" => "monitoring".
    """
    if not isinstance(p15_artifact, dict):
        return "clear"
    events = p15_artifact.get("events") or []
    top = max(
        (_SEVERITY_RANK.get(e.get("severity", "minor"), 1) for e in events if isinstance(e, dict)),
        default=0,
    )
    return "paused" if top == 3 else ("monitoring" if top > 0 else "clear")


# Canonical inbound read paths (§6.3). Only producers with a pinned emit path are read.
INBOUND_READ_PATHS = {
    "sales-comp-precondition-gate": ".gtm/sales-comp-precondition-gate.json",
    "p15-trigger-event": ".aiml/p15-trigger-event.json",
    "vendor-archetype-classification": ".competitive-intelligence/vendor-archetype-classification.json",
}


def read_inbound_handoffs(engagement_root) -> dict:
    """Read the canonically-pinned inbound handoff JSONs. Missing/malformed => None
    (graceful — never raises). The 4 producers without a canonical emit path
    (diagnosis, pattern-selection, clause-package, cost-coverage-readout) are NOT
    read in Round 1 (unverified-by-design; no invented paths)."""
    root = Path(engagement_root)
    out = {}
    for name, rel in INBOUND_READ_PATHS.items():
        p = root / rel
        try:
            val = json.loads(p.read_text())
            out[name] = val if isinstance(val, dict) else None
        except (FileNotFoundError, ValueError, OSError):
            out[name] = None
    return out


SCHEMA_VERSION = "1.0.0"
QUALITY_CHECKS = (
    "cost_coverage", "quality_sla", "retention",
    "sales_comp_realization", "board_narrative_defensibility",
)


def build_transition_phase_status(*, engagement_id, produced_at, target_phase, inbound) -> dict:
    """Assemble the §7.8 agentic-pricing-transition-phase-status dict (exactly 8 keys).

    Phase-3 hold rule: if target is phase_3 and gtm's gate is not allowed, the
    confirmed phase is held at phase_2_pilot (reversibility 80) and the 5
    precondition audit entries are merged into phase_gate_checks. The 5 quality
    checks default to "unverified" in Round 1.
    """
    phase_gate_checks = {q: "unverified" for q in QUALITY_CHECKS}

    confirmed = target_phase
    if target_phase == "phase_3_new_sales_default":
        gate = evaluate_phase3_gate(inbound.get("sales-comp-precondition-gate"))
        phase_gate_checks.update(gate["precondition_checks"])
        if not gate["allowed"]:
            confirmed = "phase_2_pilot"

    return {
        "engagement_id": engagement_id,
        "produced_at": produced_at,
        "schema_version": SCHEMA_VERSION,
        "agentic_pricing_transition_phase": confirmed,
        "reversibility_pct": reversibility_for(confirmed),
        "phase_gate_checks": phase_gate_checks,
        "competitive_monitoring_trigger_status":
            derive_competitive_monitoring_status(inbound.get("p15-trigger-event")),
        "audience": "internal",
    }
