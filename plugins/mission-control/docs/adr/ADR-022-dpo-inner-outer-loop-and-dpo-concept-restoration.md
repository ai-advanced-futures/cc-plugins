# ADR-022: DPO Inner/Outer Loop — Restoring Duration, Pathway, and Outcome as Operational Concepts

**Superseded in part by:** ADR-072. The lifecycle agent is deleted; `dpo_step.py` runs the inner and outer loop. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-12
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Branch:** feature/mc-dpo-inner-outer-loops

---

## Context

### The D/P/O Abstraction and Its Drift

Every DPO is defined by three concepts:

- **Duration** — estimated wall-clock investment required to achieve the outcome
- **Pathway** — the approach, strategy, or method the DPO will follow
- **Outcome** — the measurable deliverable that defines completion

These are not cosmetic labels. They encode *what a DPO is* (Outcome), *how to achieve it* (Pathway), and *what it will cost* (Duration). Together they are sufficient to reason about whether a DPO should proceed, how it should execute, and whether it succeeded.

An audit of the current implementation reveals that two of the three concepts have degraded to cosmetic labels:

**Duration** is collected by the planner and converted to `duration_hours`, but is structurally dropped before dispatch — it does not appear in `dpo-descriptor.schema.yaml` and therefore cannot influence any downstream agent. Wave grouping uses a flat count threshold (≤3 / ≥4), not duration-aware scheduling. No agent uses duration to make any decision.

**Pathway** is the only concept doing real operational work: it appears in `dpo-descriptor.schema.yaml`, drives dispatch routing (structural DPO vs. specialist plugin), and is parsed by the planner for signal detection (specificity injection for discovery-phase DPOs). Pathway is healthy.

**Outcome** is in the schema and flows to `dod-generator` and `eval-agent`. However, it does not gate DPO completion. `lifecycle_runner.py` — the control plane — completes a DPO using a pure stage-completion criterion:

```python
# lib/lifecycle_runner.py
if set(LIFECYCLE_STAGES).issubset(completed):
    return {"action": "complete_dpo"}
```

`lifecycle_runner.py` has no access to `outcome`, `pathway`, or `duration`. A DPO is marked complete the moment all 10 stages are checked off — regardless of what `eval-agent` concluded about whether the outcome was achieved. The eval verdict is written to a signal file that the control plane never reads.

### The Consequence

DPOs have become structurally equivalent to task checklists. A DPO "completes" when its stages are done, not when its outcome is achieved. This is the exact problem the D/P/O abstraction was designed to prevent.

### The Pattern That Fixes It

The MagenticOne orchestration paper (which inspired AutoGen) describes nested inner/outer loops:

- **Inner loop** — an agent (or pipeline) executes a subtask and reports a result
- **Outer loop** — an orchestrator reads the result, checks evidence of progress toward the *goal* (not task completion), and decides: done, retry with same approach, or re-plan with different approach

The outer loop is the **goal judge**. The inner loop is the **execution engine**. Completion is determined by the outer loop checking goal evidence, not by the inner loop finishing its stages.

This maps directly onto the DPO architecture:

- **Inner loop** = the 10-stage `lifecycle_runner.py` state machine (unchanged)
- **Outer loop** = `dpo-lifecycle-agent`, which already wraps the lifecycle, gains the role of outcome gate and re-plan authority

Duration becomes the **outer loop's budget** — how many iterations and how much wall-clock time before escalating.
Pathway becomes the **outer loop's re-plan strategy** — which alternative approach to try if the inner loop fails.
Outcome becomes the **outer loop's exit condition** — the DPO is done only when evidence shows the outcome was achieved.

---

## Decision

### 1. Restore `duration_hours` to `dpo-descriptor.schema.yaml`

`duration_hours` (float) is added back to the descriptor schema as an optional field with a default of `null`. This makes duration available to every downstream agent that receives the descriptor: dispatcher, lifecycle-agent, sim-agent, dod-generator.

Duration is **additive** — it does not replace any existing routing or scheduling logic. It provides two new capabilities:

**Dispatcher hint**: The dispatcher surface a duration annotation in the dispatch summary. High-duration DPOs (≥ 4h) are flagged as candidates for execution strategy review (parallel sub-agents, team dispatch) before the inner loop begins. This is advisory — the dispatcher does not change its routing logic based on duration alone.

**Outer loop observability**: The lifecycle-agent tracks `duration_elapsed_hours` in its working state. When elapsed time exceeds `duration_hours × 1.0`, a warning is surfaced to the mission orchestrator. Duration does **not** force escalation — the iteration cap (MAX_OUTER_ITERATIONS = 3) is the sole hard stop. This model acknowledges that duration estimates are calibrated for human work and are systematically inflated relative to AI agent wall-clock time; using them as a hard cap would either never trigger or incorrectly abort recoverable DPOs.

### 2. `dpo-lifecycle-agent` becomes the outer loop

`dpo-lifecycle-agent` is extended from a thin pass-through coordinator into a **goal-gated outer loop**. It continues to call `lifecycle_runner.py` to get next-action descriptors (the inner loop); the change is what happens *after* the inner loop returns `complete_dpo`.

**Current behavior:**
```
lifecycle_runner.py → complete_dpo
dpo-lifecycle-agent → accepts, emits DONE
```

**New behavior:**
```
lifecycle_runner.py → complete_dpo
dpo-lifecycle-agent (outer loop):
  1. Read eval-agent stage signal (thin: outcome_achieved + retry_strategy + outcome_gaps)
  2. If outcome_achieved == true → emit DONE (DPO complete)
  3. If outcome_achieved == false:
     a. Check outer_loop_iterations < MAX_OUTER_ITERATIONS (cap: 3)
     b. If iterations < cap:
        - retry_strategy == "gap_fill"  → re-enter at execute stage with outcome_gaps context
        - retry_strategy == "full_replan" → re-enter at plan stage with failure context
        - Emit duration warning if elapsed > duration_hours × 1.0
     c. If iterations >= cap → escalate to mission orchestrator with full retry record
```

The thin coordinator contract is preserved: the lifecycle-agent reads only the eval stage signal file (<200 tokens), not the full eval report or any stage artifact content.

### 3. Eval-agent dual invocation context and new `stage-signal.json` output

`eval-agent.md` serves two distinct invocation contexts:

| Context | Invoked by | Current outputs |
|---|---|---|
| `eval-agent-validate` — **validate-stage provider** (stage 7, inside lifecycle) | `dpo-lifecycle-agent` via `lifecycle_runner.py` capability resolution | `eval_memo.md`, `dod_eval.json` — **missing `stage-signal.json`** |
| `eval-agent` — **Layer 5b post-hoc evaluator** (outside lifecycle) | `orchestrator.md` directly after executor completes | `eval_memo.md`, `dod_eval.json` |

Both invocation contexts execute the same `agents/eval-agent.md` file. `eval-agent-validate` is the `native_key` registered in `gate-protocol.yaml` for the validate lifecycle stage (Tier 4 fallback via `capability_resolver.py`).

When running as the validate-stage provider, every other stage provider writes a `stage-signal.json` — eval-agent-validate was missing this output. This ADR adds it as a third output for the validate-stage invocation context. The post-hoc (`eval-agent`) context is unchanged.

This ADR adds `stage-signal.json` written to the path tracked in `state["stage_signal_paths"]["validate"]`. The signal contains:

```json
{
  "stage": "validate",
  "decision": "PROCEED",
  "artifacts_written": ["<path to eval_memo.md>", "<path to dod_eval.json>"],
  "outcome_achieved": true,          // bool — true only on PASS
  "retry_strategy": null,            // null (PASS) | "gap_fill" (PARTIAL) | "full_replan" (FAIL)
  "outcome_gaps": null               // null (PASS/FAIL) | list of strings (PARTIAL only)
}
```

`decision` in the stage signal is always `PROCEED` — the inner loop's loop-back logic (ADR-021 back-edges) is not triggered by this signal. Loop-back decisions are the outer loop's responsibility. `retry_strategy` and `outcome_gaps` are the outer loop's inputs.

Eval-agent determines `retry_strategy` because it has direct knowledge of what was and was not delivered. The outer loop applies it mechanically without re-evaluating.

**Backward compatibility:** `outcome_achieved: null` (field absent — pre-ADR-022 eval-agent output) is treated by the outer loop as `true`, preserving existing behavior.

### 4. Outer loop re-entry strategy: targeted stage reset

When the outer loop decides to retry (outcome not achieved, iteration cap not exceeded), it resets the lifecycle state to a target stage rather than restarting from brainstorm. The re-entry target is determined mechanically from the eval signal's `retry_strategy` field (defined in Section 3):

| `retry_strategy` value | Failure mode | Re-entry target |
|---|---|---|
| `"gap_fill"` (PARTIAL verdict) | Some outcome achieved; execution incomplete | `execute` stage |
| `"full_replan"` (FAIL verdict) | Outcome not achieved at all; approach may be wrong | `plan` stage |

The outer loop reads `retry_strategy` from the path already tracked in `state["stage_signal_paths"]["validate"]` — the validate stage signal path recorded by `lifecycle_runner.py` when eval-agent-validate completes. Using the tracked path avoids re-computing it and stays consistent with how all other stage signals are accessed. No judgment call is required in the outer loop; the strategy is pre-determined by eval-agent.

Re-entry is implemented by mutating `dpo-lifecycle-state.json` in-place: setting `current_stage` to the target and removing all `completed_stages` entries for stages at or after the target. `lifecycle_runner.py` is not changed — it reads the state file and continues from wherever `current_stage` points. The outer loop manipulates state; the inner loop executes state.

### 5. Pathway informs outer loop re-plan, not just dispatch

When the outer loop decides to re-enter the inner loop, it appends an entry to `pathway_context_history` in the lifecycle state and passes it as context to the plan/execute stage agent. Each entry has the structure:

```json
{
  "outer_loop_iteration": 1,
  "pathway": "<original pathway string>",
  "retry_strategy": "full_replan",
  "outcome_gaps": null,
  "failure_summary": "<reason from eval_memo.md recommended checkpoint note>"
}
```

The plan-stage agent receives the full `pathway_context_history` array as context, giving it explicit evidence that prior pathways were tried and failed. This enables a genuinely different approach rather than repeating the same one.

When MAX_OUTER_ITERATIONS is reached without `outcome_achieved: true`, the outer loop writes an `escalation_record` to the lifecycle state AND writes a separate `escalated.json` file (distinct from `rejected.json` which signals an inner-loop REJECT). Wave-orchestrator checks for `escalated.json` to apply escalation semantics rather than REJECT semantics — escalation surfaces to human for a decision; REJECT is a hard stop. Both trigger the `.done` completion flag so the wave does not hang.

```json
{
  "escalated_at": "<ISO 8601 UTC>",
  "outer_loop_iterations": 3,
  "duration_elapsed_hours": 1.4,
  "final_retry_strategy": "full_replan",
  "final_outcome_gaps": null,
  "reason": "MAX_OUTER_ITERATIONS reached without outcome_achieved"
}
```

This is additive to pathway's existing dispatch-routing role.

### 6. `lifecycle_runner.py` gains one new subcommand: `reset-to-stage`

The outer loop's re-entry logic (OL-4b) requires resetting lifecycle state to a target stage: setting `current_stage`, pruning `completed_stages`, and — critically — nulling out `stage_signal_paths` and `stage_artifact_paths` for all stages at and after the target. Without clearing these, `lifecycle_runner.next_action` would re-read the old PROCEED signal and short-circuit past the stages that need to re-run.

This state mutation is mechanical (not judgment) and belongs in Python, not in agent prose. A new `reset-to-stage` subcommand is added to `lifecycle_runner.py`:

```bash
uv run python3 lifecycle_runner.py reset-to-stage \
  --state {dpo_state_path} \
  --target {execute|plan|brainstorm} \
  --outer-loop-iterations {n}
```

The subcommand atomically:
1. Sets `current_stage` to target
2. Sets `completed_stages` to all stages before target
3. Nulls `stage_signal_paths` and `stage_artifact_paths` for target and all subsequent stages
4. Updates `outer_loop_iterations` to the provided value
5. Updates `updated_at` timestamp

The agent layer (outer loop) calls this subcommand and receives a DONE confirmation. It then passes `pathway_context_history` and `outcome_gaps` in the re-entry dispatch context — judgment that belongs in the agent. Python owns state mechanics; the agent owns goal reasoning.

---

## Design Decisions

### Q1: Outer loop iteration cap — 3 retries (4 total passes)

**Decision:** MAX_OUTER_ITERATIONS = 3. A DPO gets at most 4 inner loop passes (1 original + 3 retries) before the outer loop escalates to the mission orchestrator.

**Rationale:** Informed by the observed pattern that assessor agents typically require 3 passes before all issues are surfaced and resolved. A cap of 3 retries gives the outer loop the same opportunity to converge that human-supervised assessments naturally take.

### Q2: Duration as observability signal, not hard cap

**Decision:** Duration budget is a **soft warning**, not a hard stop. The iteration cap (Q1) is the only hard stop.

When elapsed time exceeds `duration_hours × 1.0`, the outer loop surfaces a warning to the mission orchestrator: "this DPO has exceeded its estimated duration" — but does NOT force escalation. The DPO continues until the iteration cap is reached.

**Rationale:** Duration estimates in planning are calibrated for human work (meetings, context-switching, review cycles). AI agents complete the same work significantly faster, making duration estimates systematically inflated. Using inflated estimates as a hard cap would either (a) never trigger if the threshold is too high, or (b) incorrectly abort a DPO still making progress if the threshold is too low. The iteration cap (3 retries) is reliable and estimate-independent. Duration tracking remains valuable as an observability signal — it tells the mission orchestrator that a DPO is taking longer than anticipated, without preemptively stopping autonomous recovery.

### Q3: PARTIAL verdict — retry with differentiated re-entry strategy

**Decision:** PARTIAL triggers a retry (same as FAIL), but with a different re-entry target. The retry semantics are differentiated by failure mode:

| Verdict | Failure mode | Re-entry target | Retry type |
|---|---|---|---|
| **FAIL** | Outcome not achieved at all; approach may be wrong | `plan` stage | Full re-plan with failure context |
| **PARTIAL** | Some outcome achieved; execution incomplete | `execute` stage | Gap-fill — existing artifacts kept, only gaps delivered |

For PARTIAL retries, the outer loop passes eval-agent's `outcome_gaps` list as explicit context into the execute stage. The execute stage receives: "these parts of the outcome are complete, these gaps remain — deliver only what is missing." This avoids discarding work that was correctly done.

**Eval-agent extended signal for PARTIAL/FAIL:**

```json
{
  "outcome_achieved": false,
  "retry_strategy": "gap_fill",      // "gap_fill" (PARTIAL) | "full_replan" (FAIL)
  "outcome_gaps": [                  // populated only on PARTIAL
    "Section 3 of the report is missing",
    "Financial model not included"
  ]
}
```

The outer loop reads `retry_strategy` to select the re-entry target. Eval-agent makes this determination since it has direct knowledge of what was and was not delivered. No judgment call required in the outer loop itself.

---

## Alternatives Considered

### Embed outcome-gating in `lifecycle_runner.py`

Rejected. `lifecycle_runner.py` is a Python state machine that has no access to LLM judgment. Outcome achievement is a semantic determination (did the deliverable actually achieve the stated outcome?) that requires agent-level reasoning, not Python logic. Embedding it in the Python layer would require the runner to parse natural-language outcomes and compare them to artifact content — this is exactly what eval-agent exists to do.

### New `outcome-gate-agent` between lifecycle and mission orchestrator

Rejected. `dpo-lifecycle-agent` already wraps the lifecycle and is the natural home for goal-gating logic. Adding a fourth layer (lifecycle-agent → outcome-gate → orchestrator) increases dispatch depth and agent count with no architectural benefit. The outer loop role belongs to the agent that already owns the lifecycle loop.

### Make wave-orchestrator the outer loop

Rejected. The wave-orchestrator manages multiple DPOs across waves. If it became the outcome gate for each DPO, it would need to re-dispatch individual DPOs and track their retry state — collapsing the wave and DPO layers into one agent. This violates the layer isolation established in ADR-021 and would make the wave-orchestrator impossible to test independently.

### Duration-based wave grouping (replace count-based threshold)

Rejected as the primary change. The current count-based threshold (≤3 direct, ≥4 wave) is simple, predictable, and well-tested. Duration-based wave grouping would require estimating parallelization schedules and comparing DPO duration sums — adding complexity for marginal benefit. Duration is more useful as a per-DPO budget in the outer loop than as a wave-grouping criterion.

---

## Consequences

### Positive

- DPO completion is now gated on outcome achievement, not stage completion — the core D/P/O abstraction is restored
- Duration flows through the descriptor and is used additively at dispatch and in the outer loop budget — no existing logic is replaced
- Pathway gains a new role in re-plan strategy selection, extending its existing dispatch-routing use
- `lifecycle_runner.py` is unchanged — all existing unit tests remain valid, no regression risk to the inner loop
- Outer loop logic lives entirely in the agent layer — it is inspectable, promptable, and testable via the existing agent structure test pattern
- Failing DPOs surface to the mission orchestrator with a structured escalation record (reason, iterations attempted, duration consumed) instead of silently "completing" with an unmet outcome
- PARTIAL retries are gap-fills, not full re-runs — work already correctly completed is preserved and not discarded
- Duration becomes an observability signal: mission orchestrator receives a warning when a DPO exceeds its estimated duration, without the system preemptively aborting autonomous recovery
- Thin coordinator contract preserved — outer loop reads only the eval stage signal (~100 tokens), not artifact content

### Negative / Trade-offs

- Every DPO on the wave path that fails its outcome check now runs additional inner loop iterations before completing — wall-clock time increases for failing DPOs
- `eval-agent` requires a minor change to add `outcome_achieved` to its stage signal output
- `dpo-lifecycle-agent` grows from a thin pass-through to a goal-gated outer loop — its context budget must be re-verified under the pipeline review
- `dpo-lifecycle-state.schema.yaml` gains new outer-loop tracking fields: `outer_loop_iterations`, `duration_elapsed_hours`, `pathway_context_history`, `escalation_record`

### Risks

- **Outcome-gating false negatives**: If eval-agent sets `outcome_achieved: false` for a DPO where the outcome was substantively met, the outer loop retries unnecessarily. Mitigated by: differentiated PARTIAL vs FAIL retry strategy — a PARTIAL gap-fill is low-cost, and eval-agent's `outcome_gaps` list constrains the retry scope.
- **Infinite outer loop**: If re-entry always produces FAIL, the outer loop consumes its iteration cap before escalating. Mitigated by: Python-enforced MAX_OUTER_ITERATIONS = 3 constant; hard escalation when cap is reached.
- **Context budget growth in `dpo-lifecycle-agent`**: Each outer loop iteration accumulates the eval stage signal from the previous pass. Mitigated by: signals are thin (~100 tokens each); at MAX_OUTER_ITERATIONS=3, total accumulated signal context is ~400 tokens — well within budget.
- **Duration estimate inflation**: Duration estimates assume human work cadence and are systematically higher than AI agent wall-clock time. Mitigated by: duration is a soft warning signal only; the iteration cap is the hard stop and is estimate-independent.

---

## Files to Introduce / Modify

### Modified files (additive only unless noted)

| File | Change |
|---|---|
| `schemas/dpo-descriptor.schema.yaml` | Add `duration_hours: float, nullable, optional` field |
| `schemas/dpo-lifecycle-state.schema.yaml` | Add `outer_loop_iterations`, `duration_elapsed_hours`, `pathway_context_history`, `escalation_record` fields |
| `schemas/stage-signal.schema.yaml` | Add `outcome_achieved: bool`, `retry_strategy: enum`, `outcome_gaps: list[str]` fields (eval stage only) |
| `agents/dpo-lifecycle-agent.md` | Add outer loop logic: read eval signal via `state["stage_signal_paths"]["validate"]`, gate on `outcome_achieved`, call `reset-to-stage`, manage escalation |
| `agents/eval-agent.md` | Add new output (validate-stage invocation only): `stage-signal.json` with `outcome_achieved`, `retry_strategy`, `outcome_gaps` fields (in addition to existing `eval_memo.md` and `dod_eval.json`) |
| `agents/dpo-dispatcher.md` | Add duration annotation to dispatch summary (advisory hint only) |
| `lib/lifecycle_runner.py` | Add `reset-to-stage` subcommand: atomically resets current_stage, completed_stages, stage_signal_paths, stage_artifact_paths, outer_loop_iterations |

### New files

| File | Role |
|---|---|
| `tests/unit/test_dpo_outer_loop.py` | Unit tests for outer loop state transitions, re-entry logic, iteration cap, duration budget enforcement |
| `tests/integration/test_outcome_gating.py` | Integration tests for full inner+outer loop cycle with PASS/PARTIAL/FAIL eval verdicts |

### Unchanged files

| File | Why unchanged |
|---|---|
| `agents/wave-orchestrator.md` | Wave layer is unchanged; outer loop is per-DPO, not per-wave |
| `agents/orchestrator.md` | Mission layer is unchanged; escalation surfaces through existing mission-adapter protocol |
| `lib/capability_resolver.py` | No new capability tokens introduced |
| `gate-protocol.yaml` | No new quality gates introduced |

---

## Implementation Sequence

1. Update `dpo-descriptor.schema.yaml` — add `duration_hours`
2. Update `schemas/stage-signal.schema.yaml` — add `outcome_achieved`, `retry_strategy` (`["string", "null"]`), `outcome_gaps`
3. Update `schemas/dpo-lifecycle-state.schema.yaml` — add outer loop tracking fields
4. Update `agents/eval-agent.md` — add `stage-signal.json` output for validate-stage invocation context
5. Update `agents/dpo-dispatcher.md` — surface duration annotation additively
6. Add `reset-to-stage` subcommand to `lib/lifecycle_runner.py`
7. Update `agents/dpo-lifecycle-agent.md` — implement outer loop: read validate signal via `stage_signal_paths`, call `reset-to-stage`, manage escalation via `escalated.json`
8. Write `tests/unit/test_lifecycle_reset.py` — unit tests for `reset-to-stage`
9. Write `tests/unit/test_dpo_outer_loop.py` — outer loop state logic tests
10. Write `tests/integration/test_outcome_gating.py` — schema contract tests
11. Update `plugin.json` version (minor bump — new behavior, backward compatible)
12. Update `README.md` and C4 diagram

---

## Version Impact

This is a **minor version bump** (v3.x.0 → v3.(x+1).0). The change is backward compatible:
- New schema fields are optional/nullable — existing DPO descriptors without `duration_hours` continue to work
- Existing DPOs where eval-agent does not emit `outcome_achieved` degrade gracefully: outer loop reads `outcome_achieved: null` → treats as `true` (passes through, existing behavior preserved)
- Direct path (≤3 DPOs) is unchanged — no lifecycle-agent, no outer loop
