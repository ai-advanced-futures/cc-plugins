---
name: mission-control:resume
description: Resume an active mission from where it left off
agent: orchestrator
allowed-tools: Task(*), Read(*), Write(*), Bash(*), AskUserQuestion(*), Skill(*)
---

## Resume Mission

You have been invoked via `/mission-control:resume`. Your job is to resume an existing active mission. Do not start a new mission via pre-flight, because the user invoked resume to continue the active one.

## Pre-ADR-023 Legacy Mission Migration

When `.mission-NNN/execution-state.yaml` exists without `dpo-{N}/dpo-lifecycle-state.json` companions:

1. Read `execution-state.yaml` metadata. If `plugin_version` is unset or `< 3.10.0`, refuse with:
   > Mission was started with mission-control <3.10.0. Resume is not supported across this architectural break. Start a fresh mission.

2. For DPOs with `status: complete`: treat as lifecycle-complete; do not backfill, because a backfill sets `current_stage = validate` (step 3), which would re-run validate on a complete DPO.
3. For the `current_dpo` with status `in_progress` or `pending`: write its descriptor from the plan, then call `init-state` with the path `materialize` prints. `<dpo folder>` is the folder of that path:
   ```
   uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/dpo_descriptor.py" materialize --plan <plan file> --mission-dir <path> --dpo <N>
   uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/lifecycle_runner.py" init-state --dpo-index <N> --dpo-descriptor <printed path> --mission-dir <path> --state <dpo folder>/dpo-lifecycle-state.json --backfill-from-legacy
   ```
   This marks stages `brainstorm → execute` as skipped with rationale `"pre-ADR-023 legacy execution"` and sets `current_stage = validate`. Resume proceeds at `validate`.
4. For pending DPOs not yet started: no backfill — `init-state` runs normally when they dispatch.
5. Print a migration notice to the user:
   > Legacy mission detected. DPO {N} backfilled to universal lifecycle at validate stage. Previous stages marked skipped.

## Crash-Recovery Claim (`.remediation-pending`)

When `.mission-NNN/.remediation-pending` exists, the previous session crashed between `plan.yaml` write and `execution-state.yaml` write during `append-remediation-dpo`. Resume must reconcile:

1. Invoke `lifecycle_runner._acquire_remediation_lock(mission_dir)` → fd.
2. Read `.remediation-pending` JSON payload (contains the pending exec-state entry).
3. Add `{status: pending, source: remediation}` under `dpos` of `execution-state.yaml`, keyed by the entry's `id` (use the same ruamel round-trip helper as `append-remediation-dpo`).
4. `os.unlink(.mission-NNN/.remediation-pending)`.
5. `os.close(fd)`. Keep `.remediation-pending.lock`, because a waiter can hold it.

On `TimeoutError` from lock acquisition: refuse resume with:
> Another process is reconciling `.remediation-pending`. Wait for it to finish or check for stuck runs.

## Automated-Mode Auto-Accept

When `automated: true` AND the backfilled DPO has no eval-agent evidence (missing `dod_eval.json`, empty `stages/validate/stage-signal.json`):

- Mark `validate` stage as SKIP with rationale `"pre-ADR-023 legacy — insufficient evidence, auto-accepted"`.
- Append `escalation_record` entry to lifecycle state with severity WARN.
- Proceed to `devils-advocate` stage.

Interactive mode: surface the missing evidence to the user via `AskUserQuestion` and let them decide Accept / Re-run validate / Abort.

## Steps

1. **Scan for active missions**: List the `.mission-[0-9][0-9][0-9]/` folders in the CWD with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash.

2. **If no active mission found**: Tell the user clearly:
   > No active mission found in this directory. To start a new mission, run `/mission-control:start`.
   Then stop.

3. **If active mission found**: Read `execution-state.yaml` from the most recent `.mission-NNN/` directory. Present a brief summary:
   - Mission goal
   - Current status
   - DPOs completed / total

4. **Validate state (fast-path)**: Before resuming, scan for GHOST or ORPHAN DPOs:
   - For each DPO with `status=complete`: check (a) `completion_flags/dpo{N}.done` exists AND (b) `dpo-{N}/summaries/dpo{N}-summary.md` exists. Both must be present — missing either is GHOST.
   - For each DPO with `status=incomplete`: check whether `completion_flags/dpo{N}.done` exists. If yes — that's ORPHAN.
   - **Fast-path**: No GHOST or ORPHAN DPOs detected → skip validate, proceed to step 5.
   - **Reconciliation needed**: Any GHOST or ORPHAN DPOs detected → call `Skill("mission-control:validate", args='invocation_source=resume')` before proceeding to step 5. Wait for validate to complete.

5. **Resume execution**: Execute runs `dpo_step.py begin`, then `next_wave.py next`, then `step --reissue` for each DPO under `running` or `owed`. Invoke `Skill("mission-control:execute")` to resume the mission from the current checkpoint.
