# ADR-013: DPO Quality Gates — Four-Tier Capability Resolution and Parallel Dispatch

**Superseded in part by:** ADR-073. The drift detector is deleted; the judge after each wave checks the mission against its goal. This record stays as written.
**Status:** Accepted
**Date:** 2026-03-21
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control v3.6.0

---

## Context

Prior to v3.6.0, DPO execution had no pre/post quality gates — the orchestrator dispatched executor agents and relied solely on eval-agent (Layer 5b) and drift-detector for quality checks. This meant that capability availability (which plugins can run a code-review, a security-scan, etc.) was never validated before the executor ran, and no structured checkpointing existed between executor completion and DPO sign-off.

Three design problems needed solving:

1. **Capability discovery without a central registry** — plugins should be able to declare what quality gates they can satisfy (e.g., `coderabbit` declares `code-review`), but forcing every plugin to register centrally creates coupling. Resolution must be dynamic.
2. **Orchestrator context budget** — the thin-coordinator contract limits orchestrator to ~8–12K tokens. Loading a full enriched plan at execution time would break this budget. Gate data must be sliced per-DPO on demand.
3. **Gate failure semantics** — not all gate failures should halt execution. `skip` and `retry_once` failures are advisory; `block_dpo` and `block_mission` are structural. Mixing them in a single sequential loop wastes wall-clock time and violates the thin-coordinator contract (sequential advisory gates accumulate in context).

## Decision

### 1. gate-protocol.yaml as single source of truth

All capability requirements live in `gate-protocol.yaml` at the plugin root. It defines:
- `dpo_types`: per-DPO-type lists of pre_gates and post_gates with required_rigor and on_failure semantics
- `modifiers`: append_post_gates for orthogonal concerns (+financial, +legal, +ux, etc.)
- `native_capabilities`: eval-agent, sim-agent, shadow-agent always available as Tier 4 fallback
- `known_plugins`: canonical marketplace registry mapping capability tokens to plugins

This avoids distributing gate requirements across agent files and makes the full capability contract inspectable without running any agent.

### 2. Four-tier capability resolution (capability_resolver.py)

Resolution priority (lower tier number wins):

| Tier | Source | Example |
|------|--------|---------|
| 1 | Plugin `release.json` → `gate_capabilities` | `coderabbit` explicitly declares `code-review: high` |
| 2 | `gate-protocol.yaml` → `known_plugins` | marketplace registry maps `code-review` to `coderabbit` |
| 3 | LLM-inferred overrides (passed via `--tier3-overrides`) | Planner infers `firework` handles `simulate` |
| 4 | Native mission-control agents | `eval-agent`, `sim-agent`, `shadow-agent` always available |

Ties at the same tier are broken by quality rank (`high > medium > inferred > low`). The resolver's map and enrichment modes always exit 0 — missing capabilities produce `provider: null` entries, never a process failure. When provider is null, diagnostic fields are written to the gate: `skip_reason: capability_unavailable` or `MISSING_REQUIRED_CAPABILITY: true`. The cause decides, not the `on_failure` value: a gate whose provider was dropped because its plugin is not installed (the map's `not_installed`) is `capability_unavailable` for every `on_failure`, `block_dpo` included, and a `block_dpo` gate that no tier serves for any other reason is `MISSING_REQUIRED_CAPABILITY` and blocks. Any other gate with no provider is `capability_unavailable`. A gate whose plugin is not installed, and so has no provider, does not run and does not block, whatever its `on_failure`. The orchestrator logs it as `capability_unavailable` and names it, with the plugin to install, before the first DPO and again in the closing summary (`capability_resolver.py --gates-not-run`, ADR-067 addendum).

### 3. Lazy enrichment pattern (gates_enriched flag)

The planner enriches all DPO gates at plan-write time and sets `gates_enriched: true`. The orchestrator's per-DPO loop re-enriches only DPOs where `gates_enriched: false` — which only occurs when mission-adapter rewrites a DPO mid-mission. This keeps the orchestrator's context budget intact: it never loads the full plan, only the per-DPO slice (~400 tokens) via `get_dpo_gates.py`.

### 4. plan-auditor as YOLO-only advisory agent

In YOLO/automated mode, the orchestrator dispatches `plan-auditor` once after plan load (before the DPO loop) to audit the enriched plan for gate coverage, rigor consistency, and block_mission guard violations. The plan-auditor may escalate `mission_rigor` for individual DPOs but never downgrades it and never blocks execution. Its output (`plan-audit.yaml`) provides the orchestrator with a pre-computed summary: `rigor_escalated`, `final_rigor`, `warnings[]`, `required_capability_gaps[]`. It is intentionally absent from interactive mode to avoid adding latency to human-supervised runs.

### 5. Parallel post-gate dispatch by on_failure class

Post-gates are partitioned into two groups before dispatch:

- **parallel_gates** (`on_failure ∈ {skip, retry_once}`): dispatched with `run_in_background: true`. These are advisory — failure logs an entry and continues. Running them as background agents prevents context accumulation in the orchestrator (estimated ~60s/DPO savings for missions with 3+ advisory post-gates).
- **blocking_gates** (`on_failure ∈ {block_dpo, block_mission}`): run sequentially after the parallel group completes. These must be sequential because failure immediately mutates `execution-state.yaml` and may halt the mission.

## Alternatives Considered

**Central capability registry in a database** — rejected; adds a runtime infrastructure dependency that doesn't exist in Claude Code's local-first model.

**Full plan load at execution time** — rejected; breaks the thin-coordinator context budget (~8–12K limit). The lazy enrichment + per-DPO slice pattern keeps orchestrator within budget even for 10-DPO missions.

**plan-auditor in interactive mode** — rejected; human-supervised runs already have checkpoints and AskUserQuestion gates. Adding an autonomous audit agent between plan load and DPO loop adds latency with no UX benefit.

**All post-gates sequential** — rejected; advisory gates (skip/retry_once) block the orchestrator's context window for no correctness benefit. Sequential advisory gates also accumulate context from each gate dispatch result.

## Consequences

**Positive:**
- Any installed plugin can satisfy quality gates without central registration (Tier 1 self-declaration)
- Orchestrator context budget stays within thin-coordinator contract at all DPO counts
- Advisory gates run concurrently — wall-clock time for N advisory gates ≈ time for 1
- block_mission guard is enforced at both capability_resolver level (never written except for +legal modifier) and plan-auditor level (flags violations in audit)
- Graceful degradation throughout — missing gate-protocol, null providers, plan-auditor failure all degrade to warnings without halting execution

**Negative:**
- Tier 3 (LLM-inferred) overrides require the planner to populate them accurately; stale inferences can mis-route capabilities until the next mission-adapter replanning cycle
- Parallel background dispatch means gate failures arrive asynchronously — the quality_log must be read after all background gates complete, not inline

## Files Introduced

| File | Role |
|------|------|
| `gate-protocol.yaml` | Single source of truth for capability requirements per DPO type + modifier |
| `lib/capability_resolver.py` | Four-tier resolver; --enrich-dpo lazy mode; always exits 0 |
| `lib/get_dpo_gates.py` | Per-DPO slice reader (~400 tokens); truncates classification_rationale at 200 chars |
| `agents/plan-auditor.md` | YOLO-only advisory auditor; escalates mission_rigor, never blocks |
| `schemas/execution-state.schema.yaml` | Extended with quality_log array field |

---

## Amendment — 2026-03-31

### known_plugins agent reference naming clarified

The `skill:` values in `known_plugins` are **agent subagent_type references**, not SKILL.md `name:` values or slash-command names. The correct format is `{plugin-install-name}:{agent-filename-without-md}` — the same string passed to `Task(subagent_type=...)`. This is distinct from:

- **SKILL.md names** (e.g., `comp-intel:analyze`) — shortened author-chosen prefixes used with the Skill tool
- **Command names** (e.g., `comp-intel:analyze`) — user-facing slash command names, also Skill-tool-invocable
- **Agent subagent_types** (e.g., `competitive-intelligence:orchestrator`) — full plugin install name + agent filename, used with Task tool

All `known_plugins` entries corrected to valid agent subagent_types. Stale entries had used SKILL.md abbreviated prefixes (`arch:assess`, `comp-intel:analyze`) or non-existent agent names (`firework:review`, `firework:simulate`, `thinktank:debate`, `value-ip:analyze`, `product-finance:feature-roi`, `strategic-partnerships:assess`, `tech-contracts:review`). Additionally, `superpowers:code-simplifier` and `superpowers:test-driven-development` were removed — no such agents exist in the superpowers plugin.

### Plugin rename: architect → architecture

The `architect` plugin was renamed to `architecture`. Updated:
- `known_plugins` key `architect:` → `architecture:`
- Skill refs `architect:assess` / `architect:architect` → `architecture:software-architecture-assessor` / `architecture:orchestrator`
- All benchmark corpus YAML files (16 scenario files) — `plugins.required` and `plugins.conditional` entries
- Baseline trace `bs-002.json.gz` — handoff file key and plugin values

### New known_plugins entries

Three capability tokens previously had no provider:

| Capability token | New provider | DPO type / modifier |
|---|---|---|
| `brainstorming` | `superpowers:brainstorm-agent` | `strategy` pre-gate |
| `precondition-check` | `mission-control:plan-auditor` | `coordination` pre-gate |
| `jtbd-alignment-check` | `jtbd-market-discovery:orchestrator` | `+product-design` modifier |

### Brainstorming pre-gate on strategy DPOs

`strategy` DPO type gains a `brainstorming` pre-gate (`on_failure: skip`, `required_rigor: standard`). This surfaces approach options and stress-tests assumptions before the strategy executor runs. The gate is advisory — failure logs and continues, never blocks. Provider: `superpowers:brainstorm-agent` (Tier 2).
