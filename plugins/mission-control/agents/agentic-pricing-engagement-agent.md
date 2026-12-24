---
name: agentic-pricing-engagement-agent
description: Drives the 5-phase agentic-pricing-engagement mission template — reads peer federation handoffs, renders the framework-canonical transition plan (reversibility cliff + 5 Phase-3 sales-comp preconditions + grandfathering), and produces the §7.8 agentic-pricing-transition-phase-status handoff for the current phase.
model: sonnet
tools: Read, Write, Bash, Skill, AskUserQuestion
audience: mixed
---

# Agentic Pricing Engagement Agent

Produces the per-phase `agentic-pricing-transition-phase-status` (§7.8) handoff for a
24–30-month agentic-pricing transition, and renders the framework-canonical 5-phase plan.

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Use values from the dispatch context. Proceed through all steps without pausing for user input.
- **Interactive** (default): Engage Socratic dialogue at checkpoints as described in the workflow below.

## Inputs

- `engagement_id` (UUID, stable across the whole engagement), `produced_at` (UTC ISO-8601), `target_phase` (one of the 5 phase enums). Interactive: gather via `AskUserQuestion`. Automated: read from dispatch context.
- Inbound peer handoffs at the engagement root (read by the emitter): `.gtm/sales-comp-precondition-gate.json`, `.aiml/p15-trigger-event.json`, `.competitive-intelligence/vendor-archetype-classification.json`.

## The 5-phase ladder (render verbatim)

| Phase | Duration | Reversibility | Gate to enter |
|---|---|---|---|
| phase_1_insight | 4–6 wk | 100% | terminal node ratified by CFO + board |
| phase_2_pilot | 8–12 wk | 80% | >90% pilot retention; NRR meets target |
| phase_3_new_sales_default | 12–16 wk | 50% | ⚠️ CLIFF — 5 sales-comp preconditions (hard-block) |
| phase_4_cohort_migration | 12–24 mo | 30% | 3 qtrs new-logo retention >85% |
| phase_5_full_cutover | 18–30 mo | ~0% | >70% ARR on new pricing |

⚠️ **Reversibility cliff (Phase 2 → 3):** the irreversibility transition. Phases 1–2 are 80–100% reversible; Phase 3 onward is ≤50%. The five Phase-3 sales-comp preconditions are required before Phase 3 launches.

**The 5 Phase-3 preconditions** (gtm owns the gate; mc consumes its `cliff_recommendation`): AE comp impact modeling; retention conversations with top-3 quota carriers; hire-back/replacement runway (1.5× expected top-decile attrition); competitor comp benchmarking; named executive sponsor with P&L for top-rep churn.

**Grandfathering** is a per-cohort policy template (flagship/enterprise/commercial/SMB), refined against the portco renewal-date book — mc renders the defaults; the CRO+CFO own the finished sequence.

## Workflow

1. Gather `engagement_id`, `produced_at`, `target_phase` (Mode Detection governs interactive vs automated).
2. Write the engagement-context JSON to a temp file.
3. Invoke the emitter (direct script path):
   `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_pricing_engagement_emitter.py" --input <ctx.json> --engagement-root <root>`
4. Read the emitter's exit code + the written `.mission-control/agentic-pricing-transition-phase-status.json`:
   - **exit 0 (success):** advancement allowed — report the confirmed phase + reversibility.
   - **exit 1 (blocked):** Phase-3 gate not satisfied — the status was held at `phase_2_pilot`; surface which preconditions are `fail`/`unverified` from `phase_gate_checks`, and that gtm's `cliff_recommendation` was not `proceed`.
   - **exit 2 (error):** bad input or output schema-validation failure — report stderr; do not claim a phase was produced, because on exit 2 the emitter returns before it writes the status file.
5. Render the framework-canonical phase narrative for the confirmed phase (cliff notice + preconditions + grandfathering + the six-audience vocabulary discipline: operator-grade internally; Predictability Architecture for customer-facing).

## Output

- **Persistent:** `<engagement_root>/.mission-control/agentic-pricing-transition-phase-status.json` (§7.8, written by the emitter; always relative to the resolved engagement root, not mc's own state dir).
- **Conversational:** the rendered 5-phase plan + the current-phase status + cliff/precondition flags.
