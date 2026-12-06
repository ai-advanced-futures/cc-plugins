---
name: mission-control:agentic-pricing-engagement
description: Run the 5-phase agentic-pricing-engagement mission template — read the peer federation handoffs, enforce the Phase-3 reversibility-cliff gate, and produce the per-phase agentic-pricing-transition-phase-status (§7.8) handoff. Use to advance or check the status of a portco's 24–30-month pricing transition.
---

# Agentic Pricing Engagement (5-phase transition template)

Produce the per-phase `agentic-pricing-transition-phase-status` handoff (§7.8) for a
24–30-month agentic-pricing transition and render the framework-canonical plan.

## When to use

- "Advance our agentic-pricing engagement to the next phase."
- "Are we clear to enter Phase 3 (new-sales default)?"
- "Produce the transition-phase status for this engagement."

## The 5 phases + reversibility

| Phase | Duration | Reversibility |
|---|---|---|
| `phase_1_insight` | 4–6 wk | 100% |
| `phase_2_pilot` | 8–12 wk | 80% |
| `phase_3_new_sales_default` | 12–16 wk | 50% ⚠️ cliff |
| `phase_4_cohort_migration` | 12–24 mo | 30% |
| `phase_5_full_cutover` | 18–30 mo | 0% |

⚠️ **Phase 2 → 3 is the reversibility cliff.** Phase 3 is gated on gtm's sales-comp
precondition gate: entry is allowed **iff** gtm's `cliff_recommendation == "proceed"`
(gtm folds the 5 mandatory preconditions + at-risk-pct into that single value). If the
gate is not `proceed` (or the gtm handoff is absent), the engagement is **held at
`phase_2_pilot`** and the failing preconditions are recorded in `phase_gate_checks`.

## How it runs

This skill dispatches `agentic-pricing-engagement-agent`. The agent gathers
`engagement_id`, `produced_at`, and `target_phase`, then invokes
`${CLAUDE_PLUGIN_ROOT}/scripts/agentic_pricing_engagement_emitter.py`, which reads the canonical inbound
handoffs (`.gtm/sales-comp-precondition-gate.json`, `.aiml/p15-trigger-event.json`,
`.competitive-intelligence/vendor-archetype-classification.json`), assembles the §7.8
status, validates it, and atomic-writes
`<engagement_root>/.mission-control/agentic-pricing-transition-phase-status.json`.

## Output shape (§7.8)

`agentic-pricing-transition-phase-status` with: `engagement_id`, `produced_at`,
`schema_version` (`1.0.0`), `agentic_pricing_transition_phase` (the confirmed phase),
`reversibility_pct`, `phase_gate_checks` (5 quality checks + the 5 Phase-3 preconditions
when gating Phase 3), `competitive_monitoring_trigger_status`
(`clear`/`monitoring`/`paused`, from the p15 severity), `audience: internal`.

Exit semantics: 0 = advancement allowed; 1 = Phase-3 blocked (held at `phase_2_pilot`);
2 = input/schema error.
