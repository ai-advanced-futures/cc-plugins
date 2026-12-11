# ADR-023: Universal DPO Lifecycle Enforcement

**Superseded in part by:** ADR-072 and ADR-073. The session starts every agent, and the plan is revalidated after each wave. This record stays as written.
**Status:** Accepted (v3.13.0 — enforcement layer landed)
**Date:** 2026-04-14
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Branch:** feat/mc-lifecycle-optimize
**Supersedes (partially):** orchestrator.md inline 6-layer quality gate protocol
**Related:** ADR-021 (DPO Lifecycle Pipeline), ADR-022 (DPO Inner/Outer Loop)

---

## Context

ADR-021 introduced the universal 10-stage DPO lifecycle driven by `lifecycle_runner.py` and the `dpo-lifecycle-agent`. ADR-022 restored Duration/Pathway/Outcome and wired the inner/outer loop. Both ADRs specify the 10-stage lifecycle as *the* per-DPO execution contract.

Implementation did not match the spec. Two independent documents gate lifecycle enforcement on conditions that skip it for the most common mission shape:

**1. `plugins/mission-control/agents/orchestrator.md:25`**
> "Wave orchestration: If total DPOs ≥ 4, dispatch `wave-orchestrator` agent"

**2. `plugins/mission-control/skills/execute/SKILL.md:31, 60`**
> "sequential (default) or wave (≥4 DPOs **with `depends_on` graph**)"
> "Plans with ≥4 DPOs **and a `depends_on` graph** trigger wave mode"

`wave-orchestrator.md` is the **only** agent in the codebase that runs `lifecycle_runner.py init-state` and dispatches `dpo-lifecycle-agent` (see `wave-orchestrator.md:19–30`). Therefore the 10-stage lifecycle runs **only** when both conditions are true:

> **v3.14.0 Amendment (ADR-030):** This claim describes the state at ADR-023 authoring time. In v3.14.0, the orchestrator's Phase A step also runs `lifecycle_runner.py init-state` directly as part of the per-DPO mode-review checkpoint (`explain-mode → AskUserQuestion → record-user-override → init-state`). `wave-orchestrator` remains a parallelism wrapper; orchestrator Phase A is now a second init-state path. Invariant I-3 still holds — `wave-orchestrator` is never the *sole* path to lifecycle enforcement.
- Total DPOs ≥ 4
- Topological sort of `depends_on` produces at least one wave with ≥2 DPOs (i.e., real parallelism exists)

When either condition fails, orchestrator.md falls through to its own inline **6-layer quality gate protocol** (orchestrator.md:47–186), which is a pre-ADR-021 pattern that predates the 10-stage lifecycle and produces a *different* set of stage artifacts and signals.

### Observed Drift

A 9-DPO mission with a linear dependency chain (each DPO depends on the previous one) executed without lifecycle enforcement. Topological sort produced 9 waves of 1 DPO each → no parallelism → SEQUENTIAL_MODE → `wave-orchestrator` never dispatched → `dpo-lifecycle-agent` never dispatched → no `dpo-lifecycle-state.json`, no per-stage signal files, no checkpoint enforcement at `brainstorm`/`spec`/`simulate`/`validate`/`feedback`.

The user reached DPO 3 (implementation) and asked why no brainstorm checkpoint had fired. The honest answer: the lifecycle was never initialized for this mission, because the dispatch gate treated sequential missions as a special case.

### Root Cause

Lifecycle enforcement was coupled to the parallelism optimization (`wave-orchestrator`). Parallelism is orthogonal to lifecycle — a single DPO running alone should still traverse `brainstorm → design → spec → plan → simulate → execute → validate → devils-advocate → deliver → feedback`. The 10-stage contract is a **per-DPO** discipline; parallelism is a **cross-DPO** scheduling concern.

## Decision

**`dpo-lifecycle-agent` is the universal DPO execution entry point, regardless of DPO count or dependency graph shape.** `wave-orchestrator` becomes a pure parallelism fan-out over `dpo-lifecycle-agent` instances.

### Specifically

1. **Remove** the `≥4 DPOs` threshold in `orchestrator.md:25` and the `≥4 DPOs with depends_on graph` condition in `skills/execute/SKILL.md:31, 60`.

2. **Replace** the execution dispatch logic with a two-mode model:
   - **Sequential mode** (default, any wave with 1 DPO): orchestrator dispatches `dpo-lifecycle-agent` directly per DPO.
   - **Parallel mode** (any wave with ≥2 DPOs, agent teams enabled): orchestrator dispatches `wave-orchestrator` per wave; `wave-orchestrator` fans out to N concurrent `dpo-lifecycle-agent` instances.

3. **Delete** the inline 6-layer quality gate protocol in `orchestrator.md:47–186`. All per-DPO quality-gate logic lives inside `lifecycle_runner.py` and the stage agents. Features with no 10-stage equivalent are absorbed per ADR-024.

4. **Preserve** mission-scope cross-DPO concerns in the orchestrator:
   - `mission-adapter` (post-DPO replan, between DPOs)
   - `drift-detector` (post-DPO ≥2, background)
   - Mission checkpoint UI (Continue/Revise/Pivot/Abort at mission-assessment review)
   - State file writes (`execution-state.yaml`, `MISSION-LEDGER.md`)

5. **Update** `commands/execute.md` Step 1.5 — remove the "sequential vs. wave" decision tree. Replace with: "For each wave in topological order, if wave size = 1 → direct `dpo-lifecycle-agent` dispatch; if wave size ≥ 2 and agent teams enabled → `wave-orchestrator` dispatch; if wave size ≥ 2 and agent teams disabled → sequential `dpo-lifecycle-agent` dispatches for DPOs in the wave."

### Invariants After This Change

- **I-1:** Every DPO in every mission traverses the 10-stage lifecycle. No exceptions.
- **I-2:** `dpo-lifecycle-state.json` exists on disk for every DPO before execution begins.
- **I-3:** `wave-orchestrator` is never the sole path to lifecycle enforcement — it is only a parallelism wrapper.
- **I-4:** The phrase "legacy path" has no referent in the mission-control codebase.

## Consequences

### Positive

- **Lifecycle contract matches reality.** Users can rely on the 10-stage loop for every DPO; no hidden branches.
- **Context window reduction.** orchestrator.md drops ~140 lines of inline gate logic; the orchestrator becomes a truly thin coordinator (~6K target context vs. ~12K today).
- **Simpler mental model.** One DPO path. Parallelism is a performance optimization, not a correctness gate.
- **Test surface shrinks.** No more "what if DPO count is 3 vs 4" test branches for the gate logic itself.

### Negative

- **Breaking change for interactive missions <4 DPOs.** These missions previously skipped brainstorm/design/spec/plan/simulate checkpoints. After this ADR they hit every checkpoint stage. Runtime increases — a 1-DPO mission that used to execute inline now goes through 5 checkpoint stages.
- **Feature absorption risk.** The 6-layer protocol has features with no direct 10-stage equivalent (shadow execution, PARTIAL+remediation DPO, confidence scoring, risk-gated skips). ADR-024 handles absorption; without it, those features are lost.
- **Resume semantics change.** Missions started on v3.10.0 with `<4` DPOs have no `dpo-lifecycle-state.json` — resume on v3.11.0 must detect this and backfill.

### Neutral

- `sim_agent_dispatcher.py` and `confidence_scorer.py` remain — they are called from within the `simulate` and `validate` stages (see ADR-024).

## Migration Plan

### Pre-Resume State Detection (for missions started pre-ADR-023)

When `/mission-control:resume` is invoked and `execution-state.yaml` exists without corresponding `dpo-{N}/dpo-lifecycle-state.json` files:

1. For DPOs with `status: complete`: treat as lifecycle-complete; do not backfill stage artifacts.
2. For the `current_dpo` (in_progress or pending): call `lifecycle_runner.py init-state` with `--backfill-from-legacy` to construct a minimal state marking stages up to `execute` as skipped-with-reason `"pre-ADR-023 legacy execution"`. Resume at `validate`.
3. For pending DPOs not yet started: initialize normally via `lifecycle_runner.py init-state`.

This preserves in-flight mission integrity without requiring users to restart.

### Documentation Updates

- `README.md`: "10-stage lifecycle runs for every DPO. Parallelism is a performance optimization."
- `plugin.json` description: replace "wave mode for ≥4 DPOs" language.
- `SKILL.md` for `execute`: rewrite Process Overview and Wave Orchestration sections.
- `orchestrator.md`: delete Quality Gate Protocol section; replace with "Dispatch `dpo-lifecycle-agent` per DPO."

### Version Bump

**Minor:** `v3.10.0 → v3.11.0`. The lifecycle contract is already semantically v3.10.0's promise; this is enforcement catching up to spec. New checkpoint stages for small missions is a behavior change but not a contract break.

## Rejected Alternatives

**A. Keep the threshold, backfill lifecycle in orchestrator.** Dual implementation — `lifecycle_runner.py` for large missions and orchestrator-inline for small. Doubles the test matrix and guarantees future drift. Rejected.

**B. Lower threshold to ≥2 DPOs.** Still arbitrary. Still leaves 1-DPO missions on the legacy path. Rejected.

**C. Make `wave-orchestrator` universal (size-1 waves allowed).** Wave-orchestrator is designed for concurrent dispatch with completion-flag polling. Forcing it to handle N=1 adds overhead without benefit and conflates parallelism with lifecycle. Rejected.

**D. Absorb ADR-023 and ADR-024 into one doc.** The enforcement fix is mechanical (~30 lines of orchestrator logic + SKILL.md); feature absorption is a multi-surface change to `lifecycle_runner.py` + stage agents. Different risk profiles; different review scopes. Rejected in favor of the two-ADR split.

## References

- ADR-021 — DPO Lifecycle Pipeline (the contract this ADR is enforcing)
- ADR-022 — DPO Inner/Outer Loop (the outer-loop gate that depends on lifecycle state existing)
- ADR-024 (forthcoming) — 6-Layer Feature Absorption into 10-Stage Lifecycle
- `plugins/mission-control/agents/orchestrator.md:25` (threshold to remove)
- `plugins/mission-control/skills/execute/SKILL.md:31, 60` (threshold to remove)
- `plugins/mission-control/agents/wave-orchestrator.md` (becomes parallelism wrapper only)
- `plugins/mission-control/lib/lifecycle_runner.py` (universal entry point)

---

## Implementation (v3.13.0)

The structural enforcement that makes invariants I-1 through I-4 load-bearing landed in v3.13.0. Key implementations:

- **I-1 (structural enforcement):** `hooks-handlers/enforce-lifecycle-state.sh` (Layer A hook) blocks Write of `completion_flags/dpoN.done` without valid `dpo-lifecycle-state.json`.
- **I-2 (dpo-lifecycle-state on disk):** `lib/lifecycle_runner.init_signed_state()` writes signed state file with `integrity_marker` on every DPO init.
- **I-3 (wave-orchestrator is not sole path):** `agents/orchestrator.md` now dispatches to `dpo-lifecycle-agent` for every wave (wave_size=1 → direct lifecycle-agent; wave_size≥2 → wave-orchestrator → N lifecycle-agents).
- **I-4 ("legacy path" has no referent):** The `wave_size ≤ 3 → direct dispatch` shortcut was removed. Schema-versioned runtime branching (spec §5.12) is the only mechanism that preserves pre-3.13 behavior for in-flight missions, not a legacy code path.

See ADR-026 for the adaptive-routing work that builds on these invariants.

## Update (v3.14.0)

ADR-030 extends init-state responsibility to the parent `orchestrator` as well. Prior to v3.14.0, `wave-orchestrator.md` was the only agent invoking `lifecycle_runner.py init-state` (for wave-size ≥ 2 fan-out). The v3.14.0 per-DPO checkpoint flow (`orchestrator.md` Phase A step 6) adds an `init-state` call to the orchestrator so `wave_size == 1` dispatches also get signed state. The wave-orchestrator's call remains as idempotent backward-compat.

Invariant I-2 (`dpo-lifecycle-state.json` exists on disk for every DPO before execution begins) is preserved — there are now two callers, both respecting the same contract.
