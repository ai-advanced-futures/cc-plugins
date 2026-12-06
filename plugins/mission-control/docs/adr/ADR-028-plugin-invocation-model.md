# ADR-028: Plugin Invocation Model

**Status:** Accepted
**Date:** 2026-04-15
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.13.0
**Related:** ADR-014, ADR-021, ADR-023, ADR-026

---

## Context

ADR-014 (DPO Dispatcher — Structural Routing Enforcement) introduced the `dpo-dispatcher` agent to structurally enforce plugin routing. That agent resolved a `required_plugins` field in the DPO descriptor to determine which plugin to dispatch. However, two problems emerged at v3.13:

1. `required_plugins` is a flat list of plugin names, not skill references. A plugin may expose many skills; the dispatcher had no way to know *which* skill within the plugin to invoke.
2. The `dpo-dispatcher` agent added a hop between the orchestrator and the target plugin without adding meaningful routing judgment — its logic was mechanical and the extra dispatch added latency.

The v3.13 adaptive lifecycle spec (§5.14, F2) introduces a richer invocation model that replaces both `required_plugins` and the `dpo-dispatcher` intermediary with direct skill dispatch from the `dpo-worker` agent.

---

## Decision

**Replace the `dpo-dispatcher` / `required_plugins` dispatch model with direct skill invocation from `dpo-worker` via `plugin_skills_to_invoke`.**

### New field: `plugin_skills_to_invoke`

Each DPO descriptor carries two new fields:

```json
{
  "plugin_skills_to_invoke": [
    "mission-control:plan",
    "jtbd-market-discovery:discover"
  ],
  "plugin_skills_to_skip": [
    "product-finance:unit-economics"
  ]
}
```

`plugin_skills_to_invoke` is an **ordered list of fully-qualified skill references** (`<plugin>:<skill>`). The dpo-worker executes them in the order listed, subject to Tiered Priority Semantics (see below).

`plugin_skills_to_skip` is a list of skill references that must be bypassed with a recorded rationale. Skip-list hits are written to the DPO artifact bundle.

### Tiered Priority Semantics

The dpo-worker applies three tiers when building the execution queue:

| Tier | Condition | Behaviour |
|------|-----------|-----------|
| 1 — Critical path | pathway contains "architecture", "foundation", "schema", "contract" | Dispatch first; deferral not allowed |
| 2 — Specialized domain | Skill belongs to a non-mission-control namespace | Dispatch after Tier 1; skip-list hits recorded as `specialized_skipped` |
| 3 — Mission-control internal | Skill in `mission-control:*` namespace | Dispatch last; executed inline if no Tier 2 skills remain |

### Moment enum

The `moment` field on each skill reference (optional) specifies *when* in the DPO lifecycle the skill fires:

| Value | Semantics |
|-------|-----------|
| `before_stage` | Fires before the primary DPO stage begins |
| `after_stage` | Fires after the primary DPO stage completes (default) |
| `on_gap_fill` | Fires only during a gap-fill retry |
| `on_failure` | Fires only if the stage outcome is `failure` |

### dpo-worker as the execution layer

The `dpo-worker` agent replaces `dpo-dispatcher` as the dispatch boundary. It receives a single DPO descriptor and executes the full `plugin_skills_to_invoke` list. The orchestrator dispatches to `dpo-worker` via `Task(subagent_type="mission-control:dpo-worker")`.

The `dpo-dispatcher` agent is **retained but deprecated**. It will be removed in v3.14 once all in-flight missions using `required_plugins` have completed (see Consequences).

### Coverage gate

Before dispatching any skills, dpo-worker runs a pre-stage coverage gate:
- `plugin_skills_to_invoke` must be non-empty; empty list → REJECT signal.
- Coverage ratio (`covered_outcomes / declared_outcomes`) is computed and written to `coverage-gate.json`. Below `coverage_threshold` (default 0.8) → WARN but continue (advisory, not blocking).

---

## Supersedes

This ADR supersedes ADR-014 for the **plugin-dispatch dimension** only. ADR-014's structural enforcement rationale (thin-coordinator contract, handoff file creation) remains canonical. ADR-014's `dpo-dispatcher` agent is retained but deprecated — removal is tracked as a follow-up.

---

## Invariant

- **I-P1 (non-empty invoke list):** A DPO descriptor dispatched to dpo-worker must have a non-empty `plugin_skills_to_invoke` list. An empty list causes an immediate REJECT signal written to the DPO artifact directory; the orchestrator must treat this as a planning failure, not a retryable error.

---

## Rejected Alternatives

**Keep `dpo-dispatcher` with skill-level routing:** Add a skill-resolution step inside `dpo-dispatcher`. Rejected: the dispatcher's value was structural separation, not routing intelligence. Adding skill resolution would give it the same judgment the dpo-worker already has, with an extra hop.

**Skill references as a separate registry:** Maintain a `skill-registry.yaml` mapping DPO types to skill lists. Rejected: the mapping already lives in the DPO descriptor (written by the planner); a separate registry creates a sync hazard.

**Per-DPO specialist agent (one agent per plugin type):** Create a dispatcher variant per plugin category. Rejected: combinatorial explosion; the tiered priority model in dpo-worker handles ordering without requiring separate agents.

---

## Consequences

### Positive

- One fewer agent hop per DPO (orchestrator → dpo-worker → plugin; no dispatcher intermediary)
- Skill-level precision: the planner declares exactly which skills to run, not just which plugins
- `plugin_skills_to_skip` makes bypass decisions explicit and auditable
- Coverage gate surfaces under-specified DPOs at execution time, not at synthesis

### Negative

- `dpo-dispatcher` must be maintained in parallel until v3.14; legacy missions using `required_plugins` continue to use it
- The planner must now produce `plugin_skills_to_invoke` (not just `required_plugins`); planner prompts require update
- Coverage threshold tuning is deferred to post-v3.13 telemetry analysis

## Follow-ups

- **v3.14:** Remove `dpo-dispatcher` agent and `required_plugins` field from the DPO descriptor schema
- **v3.14:** Remove the legacy `required_plugins` dispatch branch from the orchestrator
- **v3.14 CI:** Add schema check that `plugin_skills_to_invoke` is present and non-empty in every DPO descriptor produced by the planner

## Files Introduced / Modified

| File | Change |
|------|--------|
| `agents/dpo-worker.md` | New execution contract: reads `plugin_skills_to_invoke`, applies tiered priority, runs coverage gate |
| `agents/dpo-dispatcher.md` | Deprecated (retained for legacy missions) |
| `lib/descriptor_validator.py` | Validates `plugin_skills_to_invoke` / `plugin_skills_to_skip` mutual exclusion |
| `lib/remediation_verifier.py` | Reads `plugin_skills_to_invoke` entries when verifying remediation coverage |
