# ADR-038: Multi-Agent DPO Assignment Intelligence

**Status:** Accepted
**Date:** 2026-04-29
**Deciders:** LFA team
**Implements:** v3.18.0
**Supersedes:** [ADR-009](ADR-009-subproject-b-runtime-plugin-routing-intelligence.md) (`plugins:` list schema in discovery YAML + `dpo_execution_graph.py`)
**Related:** [ADR-028](ADR-028-plugin-invocation-model.md) (plugin invocation model)

---

## Context

The mission-control discoverer assigned a single plugin per DPO, presenting plans like:

```
| 2 | Platform Repo Analysis | ... | 3 hrs | architecture@ai-advanced-futures | ⚠️ Review |
```

Two problems with this:
1. **Wrong granularity:** Plugin-level assignment obscures which agent within the plugin executes. `architecture:orchestrator` vs `architecture:software-architecture-assessor` vs `architecture:cicd-assessor` do very different things.
2. **Wrong cardinality:** Only one plugin per DPO; the discoverer had the agent catalog to recommend 3–4 agents per DPO but no instruction required it to do so by default.

**ADR-009 was the prior attempt at multi-plugin assignment.** It introduced `dpo_execution_graph.py` to read a `plugins:` list (flat list of `{role, name, trigger}`) from discovery YAML. However:
- The discoverer wrote `plugin:` (singular string), not `plugins:` (list) — the key never matched
- `dpo_execution_graph.py` defaulted to `native` for every DPO in every discovery since it was written
- The module was never called by any agent or script in the execution path

**ADR-028 is the canonical execution model.** `plugin_skills_to_invoke` (authored by the planner into plan YAML) + `dpo-worker` (reads and dispatches it) is what actually runs. The new `agents:` schema integrates with this model by having the planner derive `plugin_skills_to_invoke` from the discovery `agents:` block.

---

## Decision

1. Replace `plugin:` (singular string) in discovery YAML DPO entries with an `agents:` block (primary/sequential/conditional) + `plugins_involved:` summary list.
2. Update the planner to carry the `agents:` block forward into plan YAML and derive `plugin_skills_to_invoke` entries from it:
   - `agents.primary[]` → `priority: 2`, `stage: execute`, `moment: during_stage`
   - `agents.sequential[]` → `priority: 3`, `stage: execute`, `moment: post_stage`
   - `agents.conditional[]` → `priority: 3`, `stage: execute`, `moment: during_stage`, `trigger: <condition>`
3. Delete `lib/dpo_execution_graph.py` and `tests/unit/test_dpo_execution_graph.py` — dormant infrastructure.
4. Remove the `plugins:` array from `schemas/execution-state.schema.yaml` (referenced the deleted module).
5. Formally supersede ADR-009.

---

## Schema

### Discovery YAML (`agents:` block written by discoverer):

```yaml
dpos:
  - id: 1
    name: "Assessment & Gap Analysis"
    agents:
      primary:
        - ref: "thinktank:debate-coordinator"
          plugin: "thinktank"
          type: "agent"
          rationale: "Primary executor — adversarial analysis domain"
      sequential:
        - ref: "value-ip:synthesizer"
          plugin: "value-ip"
          type: "agent"
          rationale: "Augments with 7 Powers + Blue Ocean lenses post-debate"
      conditional:
        - ref: "competitive-intelligence:intelligence-gatherer"
          plugin: "competitive-intelligence"
          type: "agent"
          condition: "if external market data needed"
          rationale: "Validates moat claims against external sources"
    plugins_involved: ["thinktank", "value-ip", "competitive-intelligence"]
    agent_count: 3
    plugin_count: 3
    primary_fallback: "direct execution (Claude)"
```

**Field rename:** Discovery YAML uses `condition:` for conditional trigger text. Plan YAML uses `trigger:` for the same value (the planner reads `condition` from discovery and writes `trigger` in `plugin_skills_to_invoke`). This rename is intentional — `trigger` is the established field name in the plan schema; `condition` is more natural in discovery context.

### Plan YAML (`plugin_skills_to_invoke` derived by planner from `agents:` block):

```yaml
plugin_skills_to_invoke:
  - skill: "thinktank:debate-coordinator"
    priority: 2
    stage: execute
    moment: during_stage
    rationale: "Primary executor — adversarial analysis domain"
  - skill: "value-ip:synthesizer"
    priority: 3
    stage: execute
    moment: post_stage
    rationale: "Augments with 7 Powers + Blue Ocean lenses post-debate"
  - skill: "competitive-intelligence:intelligence-gatherer"
    priority: 3
    stage: execute
    moment: during_stage
    trigger: "if external market data needed"
    rationale: "Validates moat claims against external sources"
```

---

## Data Flow

```
discoverer Phase 3 (Plugin-to-DPO Mapping) → agents: block in discovery YAML
    ↓ planner reads
planner Phase 7 → carries agents: block into plan YAML
    ↓ planner derives
plugin_skills_to_invoke in plan YAML (ADR-028 field)
    ↓ dpo-worker reads (UNCHANGED — ADR-028)
execution
```

---

## Consequences

**Positive:**
- Agent-level granularity: users see exactly which agent executes per DPO
- Multi-agent analysis is mandatory (primary → sequential → conditional chain)
- Clean data flow: discovery → plan → execution fully traceable
- Dormant infrastructure removed — codebase is clean

**Negative:**
- Discovery YAML schema change: `plugin:` field no longer written
  - Discovery YAMLs are ephemeral planning artifacts; existing ones are not re-executed
- `dpo_execution_graph.py` is deleted — ADR-009's Python graph model is superseded

## Execution Model

ADR-028 (`plugin_skills_to_invoke` + `dpo-worker`) remains unchanged and authoritative.
The `agents:` block is the planning-time source of truth. `plugin_skills_to_invoke` is
its execution-time materialization.
