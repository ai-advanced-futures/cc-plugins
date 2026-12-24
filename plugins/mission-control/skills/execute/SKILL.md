---
name: mission-control:execute
description: Execute a plan by orchestrating plugins, verifying outcomes, and tracking progress through DPO milestones
---

# /mission-control:execute

## Purpose

Orchestrate multi-phase execution of a DPO plan with plugin dispatch, quality gates, a plan revalidation after each wave, and checkpoint reviews because unguided execution without verification produces low-confidence outcomes.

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
2. **Initialize state** — `dpo_step.py begin` writes `execution-state.yaml`; you write `MISSION-LEDGER.md` at mission start (before any DPO)
3. **Dispatch per wave** — For each wave that the **Next wave** rule gives, the first one too, first run the mode-review checkpoint for each of its DPOs. Do this before each wave: the first wave, each later wave, and each wave of remediation DPOs. Follow **Phase A — Per-DPO mode-review checkpoint** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`. It writes the descriptor with `dpo_descriptor.py materialize`, records `lifecycle_mode` with `lifecycle_router.py record-user-override`, then runs `mark-lifecycle-dispatched`. The run is automated when its arguments hold `automated=true` or its dispatch context holds `automated: true`. When the run is automated, follow **YOLO Mode — Decision Agent Delegation** of the same file: `mission-control:decision-agent` answers, and you record the answer with `--source decision-agent`. Otherwise ask the person with `AskUserQuestion` and record `--source user`. On resume, follow the **Resume semantics** paragraph of the same file. Then run each DPO of the wave by **Phase B — Run each DPO of the wave** of the same file: it calls `dpo_step.py step` and starts what the answer lists. After each wave, choose the next wave by the **Next wave** rule of `${CLAUDE_PLUGIN_ROOT}/commands/execute.md`, which runs `${CLAUDE_PLUGIN_ROOT}/lib/next_wave.py`: a remediation DPO, which `plan_revalidation.py apply-gap-fill` adds, does not wait on the DPO it repairs, and when it has ended well the DPOs behind that DPO can run.
4. **For each DPO** — `dpo_step.py` drives the 10-stage lifecycle (brainstorm → design → spec → plan → simulate → execute → validate → devils-advocate → deliver → feedback); `synthesis-discipline` is added after `execute` when the mission sets `auto_synthesis_discipline`. The context file of each start holds `automated`, `permission_mode`, and `destructive_op_policy`.
5. **Per-DPO gates** — `simulate`, `validate`, and `devils-advocate` stages write `stage-signal.json` files. `validate` aggregates sim/exec/eval via `confidence_scorer.from_stage_signals` into `outer_loop_decision` (PROCEED / GAP_FILL / FULL_REPLAN / ABORT).
6. **Plan revalidation** — after each wave, `mission-adapter` checks the rest of the plan against the mission's WHY, WHAT and WHEN, and `plan_revalidation.py` acts on its verdict. Follow **After each wave: revalidate the plan** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`.
7. **Update the ledger** — write `MISSION-LEDGER.md` after each DPO. Never write or edit `execution-state.yaml`, because the scripts own it
8. **Checkpoint reviews** — `AskUserQuestion` at milestones (unless YOLO mode)
9. **Mission summary** — final DPO always produces `mission-summary.md`

## Pre-Advancement Checkpoint Guard

Before advancing to or dispatching any DPO (whether on initial execution or
resume), read `pending_checkpoints` from `execution-state.yaml`:

```bash
uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" --no-project --with pyyaml python -I -c "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/lib'); import caller_folder; caller_folder.enter()
import yaml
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
`execution-state.yaml` by the lifecycle runner before every checkpoint and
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

The session is the wave. Phase B of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md` calls `dpo_step.py step` for each DPO of the wave and sends all starts in one message. They run in the background. When each DPO of the wave is `done`, the **Next wave** rule gives the next wave.

`mission-snapshot.json` (8 fields) remains the orchestrator-level snapshot for context hygiene.

## Headless / Autonomous Execution

Mission Control supports two independent headless layers that can be combined for fully autonomous operation:

**Layer 1 — Tool permission bypass (`--dangerously-skip-permissions`)**

```bash
claude --dangerously-skip-permissions /mission-control:execute --yolo
```

Bypasses Claude Code's tool execution permission prompts (file writes, bash commands, Task dispatch). All tools run without "Allow?" dialogs. `write-checkpoint.sh` always returns `{"allow": true}`. Four hooks still block a tool call under this layer. `session-only-dispatch.sh` exits 2 on an agent start from inside an agent of this plugin. `write-heartbeat.sh` exits 2 on a start for a DPO until `lifecycle_dispatch_verified` is true. `enforce-lifecycle-state.sh` exits 2 on a write under `.mission-NNN/dpo-N/` that has no signed `dpo-lifecycle-state.json`. `pretool-back-stop.sh` returns `permissionDecision: "deny"` for an off-plan agent start when its gate policy blocks; the default policy, `WARN_INTERACTIVE_BLOCK_YOLO`, blocks in YOLO mode.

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
- `.mission-NNN/revalidation/after-{ids}.json` — the judge's record after each wave; `revalidation/log.jsonl` holds each decision
- `.mission-NNN/mission-summary.md` — final DPO required artifact

## Resumption

Session resumption is fully supported:
- Reads `execution-state.yaml` to find `current_dpo`
- Skips DPOs with status `complete`
- Calls `dpo_step.py step --reissue` for each DPO that was running or owed, by the **Resume semantics** paragraph of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`
- Announces resume point to user before continuing

## Philosophy

<verify_before_proceed>
Advance a DPO only after its quality gates pass.
Confidence below 0.5 in YOLO mode is a hard stop.
State files are the source of truth, not conversation memory.
</verify_before_proceed>

<minimal_context_accumulation>
The session reads only the answers of `dpo_step.py` and `next_wave.py`.
Each agent writes its content to a file; the session reads one line of it.
Context hygiene is what makes long missions possible.
</minimal_context_accumulation>
