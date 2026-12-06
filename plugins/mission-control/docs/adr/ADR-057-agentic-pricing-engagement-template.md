# ADR-057: Agentic-Pricing-Engagement Mission Template

**Status:** Accepted
**Date:** 2026-06-02

## Context

Charter sub-spec 8 (the last) makes mission-control the live producer of the
already-shipped `agentic-pricing-transition-phase-status` (§7.8) schema and the
terminal consumer of the agentic-pricing federation, as a 5-phase engagement template.

## Decision

1. **Skill + agent + deterministic lib + emitter**, not a planner-seeder or new
   `dpo_type` — self-contained; touches zero `DISPATCH_SENSITIVE_PATHS`, so no
   `CURRENT_SCHEMA_VERSION` bump and no Charter bump (§7.8 already ships).
   Files: `skills/agentic-pricing-engagement/SKILL.md`,
   `agents/agentic-pricing-engagement-agent.md`,
   `lib/agentic_pricing_engagement.py`,
   `scripts/agentic_pricing_engagement_emitter.py`,
   `scripts/_jsonschema_formats.py`.
2. **Phase-3 hard-block trusts gtm's `cliff_recommendation == "proceed"`** as the
   single source of truth (gtm folds the 5 preconditions + at-risk-pct into it —
   Charter §6.1, consume don't re-derive). The 5 `PHASE3_PRECONDITIONS` booleans
   populate `phase_gate_checks` audit entries via `evaluate_phase3_gate()` only.
   Block holds at `phase_2_pilot`.
3. **Engagement record at the cross-mission `.mission-control/` path**, not
   `.mission-NNN/` — an engagement spans many missions over 24–30 months.
4. **First `.charter-conforms`** for mission-control: produces
   `agentic-pricing-transition-phase-status` + consumes 7 (NOT
   `cost-amplifier-readout` — mc is not in its CHARTER_MATRIX entry).
5. **Round-1 inbound reads** are pinned only for the 3 producers with a canonical
   emit path (gtm/aiml/competitive-intelligence); the other 4 are unverified-by-design.
   Pinned paths are declared in `INBOUND_READ_PATHS` and read via `read_inbound_handoffs()`.

## Consequences

- No new schema, no dispatch-ABI change; pricing needs zero test edits (its dynamic
  conformance tests auto-react to the sentinel). aiml's F23 skip un-skips.
- The `build_transition_phase_status()` function assembles the exact 8 required fields
  declared in the `handoff_contract.required_fields` block added to
  `mission_control_integration` in `.claude-plugin/release.json`.
- The engagement is a durable, cross-session, human-gated program — carried by
  mission-control's persisted state, not an ephemeral in-session construct.
- `reversibility_for()` resolves the `PHASE_LADDER` anchors; `derive_competitive_monitoring_status()`
  maps p15-trigger-event severity to the `competitive_monitoring_trigger_status` enum.
