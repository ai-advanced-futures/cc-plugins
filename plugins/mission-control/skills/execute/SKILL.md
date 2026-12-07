---
name: mission-control:execute
description: Execute a plan by orchestrating plugins, verifying outcomes, and tracking progress through DPO milestones
---

# /mission-control:execute

## Purpose

Orchestrate multi-phase execution of a DPO plan with plugin dispatch, quality gates, drift detection, and checkpoint reviews because unguided execution without verification produces low-confidence outcomes.

## Usage

```
/mission-control:execute
/mission-control:execute --plan plan-20260122-183000.yaml   # specific plan
/mission-control:execute --resume                           # resume interrupted mission
/mission-control:execute --yolo                             # autonomous mode, minimal gates
```

## When to Use

- After `/mission-control:plan` creates and approves a DPO plan
- Resuming a mission that was interrupted mid-execution
- Running a complete mission end-to-end after discovery and planning

## Process Overview

1. **Determine mode** — new execution vs resume (read `execution-state.yaml`)
2. **Initialize state** — write `execution-state.yaml` + `MISSION-LEDGER.md` at mission start (before any DPO)
3. **Dispatch per wave** — For each wave that the **Next wave** rule gives, the first one too, first run the mode-review checkpoint for each of its DPOs. Do this before each wave: the first wave, each later wave, and each wave of remediation DPOs. Follow **Phase A — Per-DPO mode-review checkpoint** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`. It writes the descriptor with `dpo_descriptor.py materialize`, records `lifecycle_mode` with `lifecycle_router.py record-user-override`, then runs `mark-lifecycle-dispatched`. The run is automated when its arguments hold `automated=true` or its dispatch context holds `automated: true`. When the run is automated, follow **YOLO Mode — Decision Agent Delegation** of the same file: `mission-control:decision-agent` answers, and you record the answer with `--source decision-agent`. Otherwise ask the person with `AskUserQuestion` and record `--source user`. On resume, follow the **Resume semantics** paragraph of the same file. Then dispatch the wave: `wave_size == 1` → dispatch `mission-control:dpo-lifecycle-agent` directly via `Task(subagent_type="mission-control:dpo-lifecycle-agent", ...)`; `wave_size >= 2` → dispatch `mission-control:wave-orchestrator` which fans out to N concurrent `dpo-lifecycle-agent` instances. After each wave, choose the next wave by the **Next wave** rule of `${CLAUDE_PLUGIN_ROOT}/commands/execute.md`, which runs `${CLAUDE_PLUGIN_ROOT}/lib/next_wave.py` (on resume, its first call takes `--resume`): a remediation DPO, which `append-remediation-dpo` adds, does not wait on the DPO it repairs, and when it has ended well the DPOs behind that DPO can run. Agent-based plugins use `Task(subagent_type="<plugin>:<agent>", ...)`; skill-based plugins use `Skill("<plugin>:<command>", args="...")`.
4. **For each DPO** — `dpo-lifecycle-agent` drives the 10-stage lifecycle (brainstorm → design → spec → plan → simulate → execute → validate → devils-advocate → deliver → feedback); `synthesis-discipline` is added after `execute` when the mission sets `auto_synthesis_discipline`. Always forward `automated`, `permission_mode`, and `destructive_op_policy` in dispatch context.
5. **Per-DPO gates** — `simulate`, `validate`, and `devils-advocate` stages write `stage-signal.json` files. `validate` aggregates sim/exec/eval via `confidence_scorer.from_stage_signals` into `outer_loop_decision` (PROCEED / GAP_FILL / FULL_REPLAN / ABORT).
6. **Drift detection** — background haiku agent after each DPO≥2; coherence score ≥0.7 continue / ≥0.5 replan / <0.5 escalate
7. **Update state** — write `execution-state.yaml` + append `MISSION-LEDGER.md` after each DPO
8. **Checkpoint reviews** — `AskUserQuestion` at milestones (unless YOLO mode)
9. **Mission summary** — final DPO always produces `mission-summary.md`

## Pre-Advancement Checkpoint Guard

Before advancing to or dispatching any DPO (whether on initial execution or
resume), read `pending_checkpoints` from `execution-state.yaml`:

```bash
uv run --quiet --no-project --with pyyaml python -c "
import yaml, sys
state = yaml.safe_load(open(sys.argv[1]))
pending = state.get('pending_checkpoints') or []
if pending:
    print('PENDING_CHECKPOINTS_EXIST')
    for cp in pending:
        print(f\"  DPO {cp['dpo_index']} stage={cp['stage']}: {cp['checkpoint_question'][:80]}\")
" {mission_dir}/execution-state.yaml
```

If `PENDING_CHECKPOINTS_EXIST` is printed, surface the pending checkpoints to
the user immediately and ask for PROCEED or REJECT before dispatching the next
DPO. Do not silently skip open checkpoints.

This guard exists because a context compaction mid-checkpoint can drop the
in-flight `AskUserQuestion`. The pending entry is written to
`execution-state.yaml` by `dpo-lifecycle-agent` before every checkpoint and
cleared after the user answers; the PreCompact hook surfaces any open entries
in the COMPACT SNAPSHOT, but this guard provides defence-in-depth at the
advancement boundary.

## Per-DPO Confidence Aggregation

Within each DPO's `validate` stage:

- `simulate/stage-signal.json` → sim_confidence (35% weight)
- `execute/stage-signal.json` → exec_confidence (35% weight, incorporates shadow if run)
- `validate/stage-signal.json` (eval-agent) → eval_confidence (30% weight)

`confidence_scorer.from_stage_signals` aggregates into `overall_confidence` + `outer_loop_decision`:
- `≥ 0.70` → PROCEED (lifecycle completes)
- `≥ 0.50` → GAP_FILL (re-enter at execute)
- `≥ 0.30` → FULL_REPLAN (re-enter at plan)
- `< 0.30` → ABORT (escalate)

Any `critical_failures` or `overall_pass == False` forces ABORT regardless of score.

## Wave Orchestration

Every DPO traverses the lifecycle regardless of mission size. Parallelism is a performance optimization, not a correctness gate.

- `wave_size == 1` → orchestrator dispatches `mission-control:dpo-lifecycle-agent` directly.
- `wave_size >= 2` → orchestrator dispatches `mission-control:wave-orchestrator`, which fans out to N concurrent `dpo-lifecycle-agent` instances and polls their `completion_flags/dpoN.done` files. Each child `dpo-lifecycle-agent` handles its own PARTIAL path (including the `append-remediation-dpo` call per ADR-024) before emitting its completion flag. Plan YAML mutation is serialized by the lock inside `append-remediation-dpo` (called by the child), not by wave-orchestrator.

`mission-snapshot.json` (8 fields) remains the orchestrator-level snapshot for context hygiene.

## Headless / Autonomous Execution

Mission Control supports two independent headless layers that can be combined for fully autonomous operation:

**Layer 1 — Tool permission bypass (`--dangerously-skip-permissions`)**

```bash
claude --dangerously-skip-permissions /mission-control:execute --yolo
```

Bypasses Claude Code's tool execution permission prompts (file writes, bash commands, Task dispatch). All tools run without "Allow?" dialogs. `write-checkpoint.sh` always returns `{"allow": true}`. Three hooks still block a tool call under this layer. `write-heartbeat.sh` exits 2 on a `dpo-lifecycle-agent` dispatch until `lifecycle_dispatch_verified` is true. `enforce-lifecycle-state.sh` exits 2 on a write under `.mission-NNN/dpo-N/` that has no signed `dpo-lifecycle-state.json`. `pretool-back-stop.sh` returns `permissionDecision: "deny"` for an off-plan Task dispatch when its gate policy blocks; the default policy, `WARN_INTERACTIVE_BLOCK_YOLO`, blocks in YOLO mode.

**Layer 2 — AskUserQuestion bypass (`permission_mode: yolo`)**

Activated by `--yolo` flag or by passing `permission_mode: yolo` in the dispatch context. Routes all `AskUserQuestion` calls to the **decision-agent** (haiku), which resolves them autonomously using prior context and mission state.

**Combined: fully autonomous execution**

```bash
claude --dangerously-skip-permissions /mission-control:execute --yolo
# OR dispatch with: {"permission_mode": "yolo", "automated": true}
```

Both layers active = zero human interrupts. The only hardcoded exception is the Devil's Advocate DPO (non-negotiable human gate).

## YOLO Mode (v3.0)

When `permission_mode: yolo`:
- All `AskUserQuestion` checkpoints skipped (except Devil's Advocate DPO)
- Skipped questions are routed to decision-agent (haiku) for autonomous resolution
- Risk gate: `overall_confidence < 0.5` breaks YOLO and escalates to user
- Devil's Advocate DPO **always** breaks YOLO — cannot be skipped

## Output Artifacts

- `.mission-NNN/execution-state.yaml` — live execution state, DPO statuses, metrics
- `.mission-NNN/discovery-{timestamp}.yaml` — full DPO plan, plugin assignments, approach, constraints (written by discoverer.md, read by execute.md for session context)
- `.mission-NNN/MISSION-LEDGER.md` — human-readable mission log, updated after each DPO
- `.mission-NNN/dpo-{N}/stages/simulate/failure_analysis.json` — sim-agent quality gate output
- `.mission-NNN/dpo{N}-sim/test_results.json` — shadow-agent quality gate output
- `.mission-NNN/dpo-{N}/stages/validate/dod_eval.json` — eval-agent definition-of-done output
- `.mission-NNN/dpo{N}-sim/coherence-check.json` — drift detector output (DPO≥2); path matches `DriftDetectorDispatcher.build_dispatch_context` (${CLAUDE_PLUGIN_ROOT}/lib/drift_detector_dispatcher.py)
- `.mission-NNN/mission-summary.md` — final DPO required artifact

## Resumption

Session resumption is fully supported:
- Reads `execution-state.yaml` to find `current_dpo`
- Skips DPOs with status `complete`
- For TEAM_MODE: re-spawns teammates for any DPO that was `in_progress` at session end
- Announces resume point to user before continuing

## Philosophy

<verify_before_proceed>
Advance a DPO only after its quality gates pass.
Confidence below 0.5 in YOLO mode is a hard stop.
State files are the source of truth, not conversation memory.
</verify_before_proceed>

<minimal_context_accumulation>
Orchestrator reads only snapshots and completion flags.
Wave-orchestrator accumulates DPO content, not the parent.
Context hygiene is what makes long missions possible.
</minimal_context_accumulation>
