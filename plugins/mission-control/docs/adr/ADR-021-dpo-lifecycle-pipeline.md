# ADR-021: DPO Lifecycle Pipeline — Universal 10-Stage Execution Model

**Superseded in part by:** ADR-072. The lifecycle agent is deleted; `dpo_step.py` runs the loop, and Python still owns the stage sequence. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-10
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Branch:** feature/mission-control-dpo-lifecycle

---

## Context

Prior to this ADR, each DPO was dispatched as an atomic unit: `dpo-dispatcher` received
a DPO descriptor, routed to a single plugin, and wrote a one-paragraph summary. The
execution quality of any DPO depended entirely on whatever the called plugin happened
to do internally. There was no systematic lifecycle, no structured loop-back from failed
simulation or validation, and no consistent execution strategy selection.

Three compounding problems drove this change:

**1. No structured pre-execution phase**
Research DPOs, strategy DPOs, and build DPOs were dispatched identically. A "research"
DPO could be executed by a single agent with no brainstorming, no planning, no simulation
of approach. The output quality was non-deterministic and depended on the called plugin's
internal discipline.

**2. No guided loop-back mechanism**
If `eval-agent` found the DPO output insufficient, recovery required human intervention
at the mission level and a full re-plan. There was no in-DPO mechanism to loop back to
the plan stage, re-simulate, or re-execute with a corrected strategy.

**3. Execution strategy decided ad hoc**
Whether to run parallel sub-agents, a team, or a single sequential executor was decided
by the called plugin or left implicit. There was no stage that read the capability map,
analyzed the DPO work breakdown, and proposed an optimal strategy before execution began.

---

## Decision

### Universal 10-stage lifecycle for every DPO

Every DPO — regardless of type, complexity, or risk score — executes through a fixed
lifecycle: brainstorm → design → spec → plan → simulate → execute → validate →
devils-advocate → deliver → feedback.

Simpler DPOs do not skip stages. Even a "research" DPO benefits from the full pipeline:
brainstorming identifies the right research approach, planning decides which parallel
sub-agents to dispatch, simulation identifies gaps, validation checks completeness,
devil's advocate challenges the findings, deliver packages the output. The lifecycle
is the mental model; every DPO is an instantiation of it.

Bug fixes and small corrections are **tasks within a DPO stage**, not DPOs themselves.
The DPO is the unit that gets the lifecycle; tasks are sub-units within stages.

### Two execution paths — threshold is 4 DPOs

The orchestrator chooses between two paths at plan time based on DPO count:

**Direct path (≤ 3 DPOs):** orchestrator dispatches `dpo-dispatcher` for each DPO directly
— no lifecycle stages, no `dpo-lifecycle-agent`. `mission-adapter` runs after **each individual DPO**.

**Wave path (≥ 4 DPOs):** orchestrator dispatches `wave-orchestrator`, which groups DPOs
into waves of 2–3 and dispatches `dpo-lifecycle-agent` for each. `mission-adapter` runs
**between waves** (not after each DPO).

```
Direct path:  orchestrator → dpo-dispatcher → plugin(s)
Wave path:    orchestrator → wave-orchestrator → dpo-lifecycle-agent → [10 stages] → dpo-dispatcher → plugin(s)
```

### Architecture: new `dpo-lifecycle-agent` wraps `dpo-dispatcher` (wave path only)

A new `dpo-lifecycle-agent` (sonnet) owns the 10-stage pipeline on the wave path. At the
execute stage it delegates to the existing `dpo-dispatcher`, which remains unchanged.
Wave-orchestrator dispatches `dpo-lifecycle-agent` instead of `dpo-dispatcher` — a one-line change.

The orchestrator is untouched. The dpo-dispatcher is untouched. The execution model now
has five nested layers — Mission → Wave → DPO → Stage → Task — each layer blind to the
one below it. Wave and Stage layers only exist on the wave path.

### Python controls the lifecycle — the LLM executes

`lifecycle_runner.py` is the sole authority on what the lifecycle-agent does next.
The lifecycle-agent calls it to get a next-action descriptor and executes exactly that.
`CHECKPOINT_STAGES` is a Python constant — not configurable by the agent, not in prompts.

A second enforcement layer — extending `write-heartbeat.sh` with `lifecycle_checkpoint_guard.py`
— blocks Task dispatch at the Claude Code hook level if a required checkpoint has not been
satisfied. Both layers must fail simultaneously for a checkpoint to be skipped.

### Stage capabilities resolved via existing four-tier resolver (ADR-013)

No new stage agents are created. Each stage has a capability token (brainstorm, design,
spec, plan, simulate, validate, devils-advocate, deliver). The existing capability resolver
finds the best installed marketplace plugin for each token:

- brainstorm: `superpowers:brainstorm-agent`
- design: `ux-hci-design:ux-concept-designer` + `architecture:software-architecture-assessor` + `prd:prd-analyst` (one or many)
- spec: `prd:prd-analyst`, `superpowers:write-spec`
- plan: `superpowers:writing-plans`
- simulate: `firework:simulator`
- validate: `firework:tester`, `coderabbit:code-reviewer`
- devils-advocate: `thinktank:debate-coordinator`
- deliver: plugin-specific per execution_strategy
- feedback: always `mission-control:synthesizer-agent` (native)

Mission-control's own agents (brainstorm-agent, sim-agent, eval-agent, planner,
synthesizer-agent) serve as Tier 4 fallbacks. `gate-protocol.yaml` and
`capability_resolver.py` are extended with the 8 new lifecycle stage tokens.

### Guided loop-backs with retry caps enforced by Python

Stage agents emit `stage-signal.json` with `decision: LOOP_BACK | PROCEED | REJECT`
and, when looping, `target_stage`. `lifecycle_runner.py` enforces retry caps (defined
as Python constants per valid back-edge). When a cap is exceeded, Python returns
`reject_dpo` regardless of what the stage signal requests.

Valid loop-back edges and caps:

| From | To | Max retries |
|---|---|---|
| design | brainstorm | 2 |
| spec | design | 2 |
| plan | spec | 2 |
| simulate | plan | 2 |
| simulate | spec | 1 |
| validate | execute | 2 |
| validate | plan | 1 |
| execute | simulate | 1 |
| devils-advocate | validate | 1 |
| devils-advocate | execute | 1 |

### Automated mode routes checkpoints to `decision-agent` — does not skip them

The standard `automated: true → skip AskUserQuestion` pattern does not apply to the
lifecycle-agent. In automated mode, checkpoint questions are dispatched to `decision-agent`
via Task, which reads the DPO context files and answers on behalf of a human. This ensures
benchmark tests exercise identical code paths to human-supervised runs.

The only exception: YOLO mode + `yolo_safe: true` suppresses the simulate checkpoint.
All other checkpoints always occur and are answered by human or decision-agent.

### Mission-control is agnostic about deliverable output structure

Deliverable artifacts (code, strategy docs, diagrams, spreadsheets) live in user-defined
project locations. Mission-control requires only that the plan stage declares output paths
before execution (`declared_output_paths` in `execution_strategy.json`) and that stage
agents record what was written (`artifacts_written` in `stage-signal.json`). No location
requirements, no structural opinions. The `.mission-NNN/` directory contains only
working/coordination files — never deliverables.

### Discovery reuses existing discoverer output — no new logic

`lifecycle_runner.py` checks `capability-map.yaml` and `discovery-{timestamp}.yaml`
freshness using the existing `discovery_triggers.py` TTL logic (30 min). If stale,
it dispatches `mission-control:discoverer` to refresh — the same discoverer, not a
new one. Zero new discovery code. The plan stage reads `capability-map.yaml` to propose
an informed `execution_strategy.json`.

---

## Alternatives Considered

### Evolve `dpo-dispatcher` into a lifecycle orchestrator

Rejected. The dispatcher is intentionally haiku/thin (ADR-014). Upgrading it to own a
10-stage lifecycle would break its thin-dispatcher contract, invalidate all tests that
mock it, and mix routing responsibility with lifecycle orchestration in one agent.

### Wave-orchestrator becomes lifecycle-aware

Rejected. Each DPO slot in a wave running 10 stages would multiply the wave-orchestrator's
context budget by 10× per DPO. Three DPOs × 10 stages = 30 stage dispatches inside one
agent. Violates the thin-coordinator contract and makes the wave-orchestrator impossible
to test independently of lifecycle logic.

### Per-DPO-type lifecycle (some DPOs skip stages)

Rejected. "This DPO type doesn't need brainstorming" is the same reasoning that leads to
under-specified execution. The universal lifecycle is the mental model precisely because
it applies to everything. Stage agents that have nothing meaningful to output produce a
one-line PROCEED — the overhead is negligible.

### All post-gates as lifecycle stages

Rejected. The existing quality gates system (ADR-013) handles orthogonal concerns
(+legal, +ux, +financial modifiers) that apply conditionally per DPO. These are not
lifecycle stages — they are capability gates applied on top of the lifecycle. The two
systems coexist: lifecycle stages are structural, quality gates are conditional.

---

## Consequences

### Positive

- Every DPO (wave path) benefits from structured pre-execution (brainstorm → spec → plan) regardless of type
- Direct path preserved unchanged for small missions (≤ 3 DPOs) — no overhead when lifecycle is unnecessary
- `mission-adapter` cadence adapts to path: runs after each DPO (direct) or between waves (wave), ensuring plans stay current without reading DPO artifact content
- Guided loop-back mechanism enables in-DPO recovery without mission-level re-planning
- Execution strategy (parallel/sequential/team/YOLO) is decided from the capability map before execution — not ad hoc
- Benchmark tests exercise identical code paths to human use (decision-agent answers checkpoints)
- Checkpoints are deterministically enforced at the hook level — LLM cannot bypass
- Minimal surface area: one new agent, two Python scripts, additive changes to seven existing files
- Plugin portability: works across software development, strategy consulting, research, design
- Existing dpo-dispatcher, sim-agent, eval-agent, planner, synthesizer-agent all reused unchanged

### Negative / Trade-offs

- Every DPO now runs 10 stages minimum — wall-clock time increases per DPO (offset by parallel multi-plugin dispatch and better first-pass quality reducing rework)
- `lifecycle_runner.py` is a new critical-path Python module — requires thorough unit tests and careful retry cap tuning
- `dpo-dispatcher` requires a small extension to support multi-plugin stream dispatch per `execution_strategy.json`; this is the only non-additive change to an existing agent

### Risks

- **Stage provider availability**: if no marketplace plugin satisfies a capability token and the Tier 4 fallback is weak for the domain, stage quality degrades. Mitigated by: capability-map.yaml freshness check, graceful degradation to native fallbacks, capability gap surfaced in plan stage.
- **Retry cap miscalibration**: caps set too low → legitimate loop-backs rejected; too high → infinite loops possible. Mitigated by: Python constants are easy to tune, loop-back history recorded for post-mission analysis.
- **Context budget in `dpo-lifecycle-agent`**: agent dispatches 10 stages sequentially and must hold the lifecycle loop state. Mitigated by: thin coordinator contract — agent reads only signal files (< 200 tokens each), never stage artifact content.

---

## Files Introduced / Modified

### New files

| File | Role |
|---|---|
| `agents/dpo-lifecycle-agent.md` | Thin coordinator for lifecycle loop |
| `lib/lifecycle_runner.py` | Control plane: next-action, checkpoint gate, loop-back routing |
| `lib/lifecycle_checkpoint_guard.py` | Hook-called checkpoint validator |
| `schemas/dpo-lifecycle-state.schema.yaml` | Working state schema |
| `schemas/stage-signal.schema.yaml` | Stage output contract schema |
| `schemas/execution-strategy.schema.yaml` | Execution plan schema |
| `tests/unit/test_lifecycle_runner.py` | Unit tests |
| `tests/unit/test_lifecycle_checkpoint_guard.py` | Unit tests |
| `tests/integration/test_lifecycle_pipeline.py` | Integration tests |

### Modified files (additive only)

| File | Change |
|---|---|
| `agents/wave-orchestrator.md` | Dispatches `dpo-lifecycle-agent` instead of `dpo-dispatcher` |
| `hooks-handlers/write-heartbeat.sh` | Add lifecycle_checkpoint_guard.py call |
| `hooks-handlers/write-checkpoint.sh` | Add stage-signal.json and execution_strategy.json validation cases |
| `hooks-handlers/stop-handler.sh` | Add .stage-interrupted detection |
| `lib/capability_resolver.py` | Add 8 lifecycle stage capability tokens |
| `gate-protocol.yaml` | Add lifecycle_stages section |
| `docs/discovery-schema.yaml` | Append gate_capabilities field |

### Updated during implementation (tracked in plan, not this ADR)

- `README.md`, `.claude-plugin/plugin.json`, `marketplace.json`, `.claude-plugin/release.json`, `docs/diagrams/mission-control-c4.md`

## Amendment (2026-04-30): lifecycle_dispatch_verified flag

Each DPO entry in `execution-state.yaml["dpos"][str(dpo_index)]` gains a
`lifecycle_dispatch_verified: bool` field (default absent = bootstrap state = allow).
The orchestrator sets it to `true` via `lifecycle_router.py mark-lifecycle-dispatched`
after Phase A completes and before Phase B dispatch. The Fix 3e heredoc guard in
`write-heartbeat.sh` blocks any Task dispatch to `dpo-lifecycle-agent` when this flag
is explicitly `False` for the target DPO.

The re-dispatch protocol (orchestrator `## Re-dispatch Protocol` section) resets this
flag to `false` via `lifecycle_runner.py reset-to-stage --clear-lifecycle-verified`
before running Phase A again, ensuring re-dispatches go through the full lifecycle path.
See ADR-041 for the full decision record.
