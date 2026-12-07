---
name: mission-control:execute
description: Execute a plan by orchestrating plugins, verifying outcomes, and tracking progress
agent: orchestrator
allowed-tools: Task(*), Read(*), Write(*), Bash(*), AskUserQuestion(*), Skill(*), TeamCreate(*), SendMessage(*), TaskCreate(*), TaskList(*), TaskUpdate(*), TaskGet(*), Workflow(*)
---

## Execution Instructions

### Step 0: Determine Execution Mode (internal — no output)

Check for an existing `.mission-NNN/` directory containing `execution-state.yaml`:

- **New execution**: No state file found → proceed to Step 1
- **Mode**: the run is automated when its arguments hold `automated=true` or its dispatch context holds `automated: true`. Else it is interactive.
- **Resuming** (`--resume` flag OR continuation session): State file found → read it silently, skip already-completed DPOs, resume from `current_dpo`

**If resuming:** Read `execution-state.yaml` now. Do not re-execute any DPO whose status is `complete`, because its work is already done and recorded. Announce the resume point to the user (e.g., "Resuming from DPO 3 — DPOs 1 and 2 already complete.").

**If resuming a TEAM_MODE execution** (check for `team_mode: true` in execution-state.yaml): In-process teammates are not restored after session resumption — they no longer exist. For any DPO that was `in_progress` when the session ended: re-create the team (TeamCreate), create new tasks (TaskCreate), and spawn new teammates for those DPOs only. Announce: "Resuming team mission — re-spawning teammates for incomplete DPOs: [list]."

---

### Step 1: Initialize Mission State (Write tool — silent, no narration)

**Do this before executing any DPO.**

1. **Read the plan YAML** from `.mission-control/plans/` to extract all DPO names, estimates, and the plan ID.

2. **Write `execution-state.yaml`** with initial state:
   ```yaml
   plan_id: "[plan-id]"
   status: "executing_dpo"
   started_at: "[ISO 8601 timestamp]"
   current_dpo: 1
   current_step: null
   progress:
     dpos_completed: 0
     dpos_total: [N]
     steps_completed: 0
     steps_total: [M]
     checkpoints_passed: 0
     checkpoints_total: [C]
   metrics:
     time_started: "[ISO 8601 timestamp]"
     time_spent_minutes: 0
     cost_spent_usd: 0
   dpo_assessments: []
   artifacts:
     created: []
   failures:
     count: 0
     history: []
   checkpoint_answers: []
   workflow_delegation_opt_in: [true if this session was started with `--workflow-delegation`, otherwise false]
   ```

3. **Write `MISSION-LEDGER.md`** with initial state — all DPOs showing ⏳ Pending:
   ```markdown
   # MISSION LEDGER
   ## [Goal from plan]
   **Status:** executing | **Started:** [timestamp] | **Version:** 1

   ### DPO Progress
   | # | DPO | Status | Est. Duration | Actual | Est. Cost | Actual | Variance |
   |---|-----|--------|--------------|--------|-----------|--------|----------|
   | 1 | [DPO 1 name] | ⏳ Pending | [est] hrs | — | $[est] | — | — |
   | 2 | [DPO 2 name] | ⏳ Pending | [est] hrs | — | $[est] | — | — |
   [one row per DPO]

   ### Overall Progress
   - DPOs: 0/[N] (0%)
   - Time: 0 hrs / [total] hrs
   - Cost: $0 / $[total]

   ### Timeline
   *(No DPOs complete yet)*

   ### Key Insights & Deliverables
   *(None yet)*
   ```

4. **Read `mission_directory` from the plan YAML and create the directory:**
   - The plan YAML contains `mission_directory: ".mission-NNN"` (assigned at discovery)
   - Create it: `Bash("mkdir -p .mission-NNN")`
   - All DPO artifact outputs must use `.mission-NNN/dpo-N/` as their base path (canonical per ADR-030)
   - If `mission_directory` is absent from the plan YAML (legacy plan from < v1.6.0), skip this step silently

Do not narrate these writes, because they are silent bookkeeping.

---

## Startup Safety Check

Before dispatching any DPO, check for `{mission_dir}/.remediation-pending`. If present, halt with:

> Crash-recovery marker found. Run `/mission-control:resume` first to reconcile the interrupted remediation append.

This marker indicates `lifecycle_runner.py append-remediation-dpo` crashed between writing the plan YAML and the execution-state YAML; resume handles the recovery.

---

### Step 1.5: Determine Wave Dispatch Strategy (internal — no output)

**0. Check for stored orchestration style from discovery:**
Read the most recent `.mission-control/discovery-*.yaml` file (sort by timestamp, take latest). If `orchestration_style` is present:
- `orchestration_style: sequential` → proceed with sequential wave dispatch below
- `orchestration_style: yolo` → proceed with sequential wave dispatch below (no checkpoints at DPO boundaries)
- `orchestration_style: team` → proceed to Team Execution Mode
- `orchestration_style: worktrees` → show the Worktrees Execution Guide below, then proceed with sequential wave dispatch
- If no discovery file or no `orchestration_style` field → continue with auto-detect below

**1. Take the first wave from `next_wave.py next`**, the command of the **Next wave** rule below. One rule builds each wave, the first one too.

**2. Dispatch each wave that `next` gives:**

For each wave:
- First, run the mode-review checkpoint for each DPO of this wave. Do this before each wave: the first wave, each later wave, and each wave of remediation DPOs. Read the section **Phase A — Per-DPO mode-review checkpoint** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md` and do its steps. Phase A writes the DPO's descriptor with `dpo_descriptor.py materialize`, records its `lifecycle_mode` with `lifecycle_router.py record-user-override`, and then runs `mark-lifecycle-dispatched`. Without these records, the wave orchestrator halts. In automated mode, follow **YOLO Mode — Decision Agent Delegation** of the same file: `mission-control:decision-agent` answers in place of `AskUserQuestion`, and you record the answer with `--source decision-agent`. On resume, follow the **Resume semantics** paragraph of the same file.
- If `wave_size == 1`: dispatch `mission-control:dpo-lifecycle-agent` directly.
- If `wave_size >= 2`: dispatch `mission-control:wave-orchestrator`, which fans out to N concurrent `dpo-lifecycle-agent` instances.
- After each wave, choose the next wave by the **Next wave** rule below.

**Next wave.** After each wave, run this command. It reads the plan's `dpos` again and the folder of each DPO.

```bash
uv run --quiet "${CLAUDE_PLUGIN_ROOT}/lib/next_wave.py" next --plan <plan file> --mission-dir {mission_dir}
```

On resume, add `--resume` to the first call only. A DPO that the last session dispatched and that has no completion flag was interrupted, so with `--resume` it joins the wave again and is not reported as stuck.

It prints one JSON object. `wave` holds the DPOs of the next wave. `blocked` holds each DPO that cannot run, with the DPOs it waits for (`waits_for`) and a `reason`. `summary` is the Mission Summary DPO. `done` is true when no DPO is left to run. When `done` is true, run **End-of-Mission Synthesis** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`. On an `ERROR:` line, for example for two folders of one DPO, stop and show the line. The command applies these rules:

- DPO N has ended when its folder, `dpo-N` or `dpo-N-<slug>`, holds `completion_flags/dpo{N}.done`. A DPO with no folder yet has not ended. It has ended well when it has ended and its folder holds neither `rejected.json` nor `escalated.json`, which the lifecycle agent writes when it rejects or escalates the DPO.
- A DPO runs when it has not ended and its `depends_on` DPOs have all ended well. A `WARN:` line names an entry that holds the older key in place of `depends_on`: show the line and go on. A DPO is blocked when one of its `depends_on` DPOs has ended but not ended well, or is blocked.
- A remediation DPO names the DPO it repairs in `remediates`. It does not wait on the DPO it repairs: its `depends_on` holds only the other DPOs that one depended on. When a remediation DPO for DPO A has ended well, each DPO that depends on A counts A as ended well, and until then it waits. When A has more than one remediation DPO, the latest one decides.
- A DPO is stuck when it was dispatched and its wave ended with no completion flag. Phase A records the dispatch as `dpos.<N>.lifecycle_dispatch_verified` in `execution-state.yaml`. A stuck DPO joins no later wave and is in `blocked` with the reason "no completion flag". To run a stuck DPO again, the Mission Summary DPO too, follow the **Re-dispatch Protocol** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`.
- The Mission Summary DPO is the plan entry whose `objective` holds the words "Mission Summary", else whose `name` or `title` holds them, else the summary that the planner injects with `source: standard_injection`. When no entry matches, `next` prints a `WARN:` line: show it. It is never blocked and does not wait on its own `depends_on`. It is always last: it is the wave only when every other DPO has ended and no DPO is blocked, so a remediation DPO that a lifecycle agent appended during the last planned wave runs before it.

When `stalled` is true, no DPO can run and at least one is blocked. Act at once, because a blocked DPO never starts on its own.

- Interactive: before the Mission Summary DPO runs, tell the person each blocked DPO and its `reason`, then ask with `AskUserQuestion`: add a remediation DPO, run the waiting DPOs anyway, or end the mission. After the first or the second choice, run the `next` command again.
- Add a remediation DPO: `<A>` is the DPO that did not end well. Run `uv run --quiet "${CLAUDE_PLUGIN_ROOT}/lib/lifecycle_runner.py" append-remediation-dpo --plan <plan file> --mission-dir {mission_dir} --after-dpo <A> --unmet-criteria <what is missing>`
- Run the waiting DPOs anyway: run `uv run --quiet "${CLAUDE_PLUGIN_ROOT}/lib/next_wave.py" run-anyway --plan <plan file> --mission-dir {mission_dir}`
  It writes `run-anyway.json` in the folder of each DPO that holds the others back. Each DPO that depends on one of them then counts it as ended well, so the question does not come again for the same cause. To go past some of them only, add `--dpo <id>` for each. It does not go past the Mission Summary DPO: when only a stuck summary blocks, it prints an `ERROR:` line, and you re-dispatch the summary by the Re-dispatch Protocol.
- Automated: do not run them, because the work they need is missing. Append a Timeline line for each blocked DPO to `MISSION-LEDGER.md` with its `reason`, then end the mission.
- To end the mission, run the DPO that `summary` names, through Phase A as a wave of one, and then **End-of-Mission Synthesis** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`, and name the blocked DPOs in the summary you show the person.

**Dispatch context forwarding (required):** Forward `automated`, `permission_mode`, and `destructive_op_policy` from the incoming dispatch context on every lifecycle-agent and wave-orchestrator dispatch. A sub-agent dispatched without these fields defaults to interactive mode and blocks on `AskUserQuestion`, stalling the pipeline.

Every DPO traverses the 10-stage lifecycle (brainstorm → design → spec → plan → simulate → execute → validate → devils-advocate → deliver → feedback); `synthesis-discipline` is added after `execute` when the mission sets `auto_synthesis_discipline`. Parallelism is a performance optimization, not a correctness gate.

---

### Step 1.6: Workflow Stage Delegation (opt-in only)

*Active only when the session was started with `--workflow-delegation` (setting `workflow_delegation_opt_in: true` in `execution-state.yaml`) **and** the mode is exactly `interactive`. Any other mode skips this entire section — no probe runs, no subprocess launches, and no telemetry is written. `interactive` is an allowlist of one, not a denylist of `automated` and `yolo`: a mode this section has never heard of is refused, not permitted. `uv run --quiet "${CLAUDE_PLUGIN_ROOT}/lib/workflow_eligibility.py" --gate` applies that same rule and is the authority; the sentence here only saves the call. Nothing in a plan or a descriptor can turn this on; only the session flag can.*

This section runs once per wave, after Step 1.5 assigns DPOs to waves and before that wave's DPOs are dispatched. It changes nothing about Step 1.5 itself — it is a pre-dispatch offer layered in front of the unchanged wave-dispatch rules above.

1. **Gate.** Read `workflow_delegation_opt_in` from `execution-state.yaml` for this session. If it is not `true`, stop here — touch nothing, and proceed straight to wave dispatch as Step 1.5 already describes it. Pass the value you read straight through to the gate in step 2, as the opt-in argument of its command, so the gate refuses on the same value you did rather than on a constant. Reading it here only saves the call when it is already `false`.
2. **Run the gate and obey its exit code.** Run this through `Bash`:

   ```bash
   uv run --quiet "${CLAUDE_PLUGIN_ROOT}/lib/workflow_eligibility.py" --gate \
     --plan .mission-control/plans/{goal-slug}-plan.yaml \
     --mission-dir {mission_dir} --mode {mode} \
     --opt-in {workflow_delegation_opt_in} \
     --wave-dpos {comma-separated DPO indices in THIS wave}
   ```

   `--wave-dpos` carries the one thing the gate cannot work out for itself: which DPOs belong to the wave about to be dispatched. Step 1.5 assigned them and you are holding that assignment; the gate is not, and deciding it would mean reading execution state this gate never touches. Pass only the current wave's indices. A stage from a later wave offered here is dispatched through `Workflow` before its own dependency has run. The flag is required — omitting it exits 2 rather than silently meaning "the whole plan".

   It reads the plan — never a descriptor file; the descriptor has no canonical path this early — keeps only the stages in this wave, and applies every eligibility rule to them: the mode allowlist, the descriptor filter, ownership, the ledger scan, the per-mission budget, the `max_items` range, the cost ceiling, and the work-list probe. Do not re-derive any of them here, and do not run the `--ledger` command of `${CLAUDE_PLUGIN_ROOT}/lib/workflow_staging.py`, or `${CLAUDE_PLUGIN_ROOT}/lib/work_list_probe.py`, yourself — the gate runs both internally and never lets a work list's bytes reach this session.

   **The payload.** Exit 0 and exit 1 both return this object — `offers` is non-empty on one and empty on the other, and `disqualified` and `probes_spent` vary with the wave — so read these fields on either:

   - `short_circuit` — the reason the whole wave was refused before any stage was weighed, or `null`.
   - `probes_spent` — how many probes this call issued, the spend an auditor checks against the offers raised. It counts probes, not work lists read: a probe against a missing artifact is spent too.
   - `disqualified` — the refusals the gate DIAGNOSED, each with a reason. It has already written a `workflow_stage_disqualified` event for every row — unless `telemetry_errors` below says a write FAILED, in which case those events reached no file. Either way this is your readout, not a write instruction: do not record them again, because the gate owns these events.
   - `telemetry_errors` — present only when a write FAILED. Those events reached no file, so report its contents and treat that wave's telemetry as lost.

   **`disqualified` is not a census of what was checked.** FOUR kinds of stage leave no row at all:

   - **Not a candidate.** The shape filter drops it before the gate weighs anything.
   - **An identity no wave can name.** `--wave-dpos` accepts only non-padded ASCII non-negative integers. ANY plan identity outside that form is dropped by the wave filter, on every wave, for the mission's whole life — an absent id, a non-numeric one, a zero-padded `03`, a YAML float `1.0`. Read the rule, not the examples: the list is illustrative and the form is the test. This is a SILENT drop only while the wave still names at least one identity the plan has. If NONE of them resolve, the gate refuses the whole call with exit 2 rather than reporting an empty wave — so a plan whose every identity is unnameable stops the section, and does not quietly offer nothing.
   - **Already settled in the ledger.** Declined in an earlier wave, or spent. Dropped silently, so a wave that re-offers nothing looks identical to a wave that had no candidates.
   - **Past the per-mission budget.** Once the budget fills, the candidates after it are dropped unprobed. This lands on exit 0, never on exit 1, because filling the budget means an offer was raised.

   A FIFTH leaves a row you cannot act on: when the mission budget was already full before the wave began, the gate records one wave-level refusal whose `dpo_index` and `stage` are both `null`, so the array is non-empty and still names no stage.

   An empty array therefore means "nothing was diagnosed" — not "nothing was checked", and not "nothing here was a candidate". A DPO is a candidate only when its `stage_execution` is a mapping whose `strategy` is `workflow`, whose `workflow` is a mapping, and whose `stage` is `execute` or absent — an omitted `stage` counts as `execute`, which is also the stage the decline is then recorded under — AND its identity is one this wave can name; anything else — including a stage that declares `strategy: workflow` under a different `stage`, or a `workflow` written as a list — is dropped with no row.

   Then obey the exit code:

   - **exit 0** — at least one stage may be offered. `offers` is non-empty. Each offer carries `dpo_index`, `stage`, `record_count`, `estimated_tokens`, `fan_out_over`, `pattern` and `max_items`, and nothing else. Continue to step 3.
   - **exit 1** — nothing may be offered. This is the normal outcome for most waves, not an error, and `stderr` is empty for it. Skip to wave dispatch.
   - **exit 2** — the gate could not run, and the reason is on `stderr`. **Stop this section for the whole wave**: raise no offer, and let every stage take the normal path. A gate that could not read the plan or the ledger has not told you the wave is empty.

3. **Offer.** Raise a single question via `AskUserQuestion` naming every eligible stage's item count and estimated token cost, and let the user accept or decline **each stage** within that one exchange. One question for the whole wave; the answer resolves each stage on its own, because the number being weighed is that stage's spend. Quote the count the probe measured, not `max_items`: a stage capped at 40 whose artifact holds six records costs six items' worth, and quoting the cap overstates it.
4. **Decline.** A decline is a first-class outcome: record `strategy: declined` for every offered stage and continue to wave dispatch.
5. **Re-check.** On accept, re-read each accepted stage's `fan_out_over` path and confirm it still exists, still parses, still holds at least one record, still holds no more than `max_items` records, and still holds no more than `max_items` x 320 bytes — the same five checks the probe made, run once more immediately before the call. The emptiness check matters as much here as at step 2: `0` is not more than `max_items`, so the count clause cannot catch an artifact that SHRANK to nothing since the offer, and a fan-out over an empty record set returns a payload rather than a null, which `dpo-worker` Step 0b consumes as the stage's output — the stage then reports complete having invoked no skill. The byte check here cannot unread an artifact that grew since step 2, but it still refuses the spend.
6. **Assemble, mark, and call.** Build `args` from the record set that step 5's re-check already validated — do not read the file a second time — using `assemble_args` of `${CLAUDE_PLUGIN_ROOT}/lib/workflow_args.py`. A `MalformedWorkList` here means the artifact parsed as an array but its records are not records: record `strategy: disqualified`, `reason: artifact_unparseable`, and move on.
   Then, **before** the call, call `record_decision` of `${CLAUDE_PLUGIN_ROOT}/lib/workflow_staging.py` to write the staging file with `strategy: workflow` and `result: null` — never a raw `Write`, which omits `recorded_at` and loses both the atomicity and the write-once refusal that make the ordering guarantee real. The call is the moment spend becomes irreversible, and nothing recorded before it means a crash between the call returning and step 9's write is indistinguishable from a stage that never ran — so the resume offers and bills it a second time. A record with a null result says the run started; step 9 fills it in. On resume, a stage whose record carries `strategy: workflow` and `result: null` is treated as billed and is not re-offered.
   Run each library call of steps 6 to 9 inline, for example `uv run --quiet --no-project --with pyyaml python -c "import sys; sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/lib'); from workflow_staging import record_decision; record_decision('<mission_dir>', dpo_index=<N>, stage='<stage>', strategy='workflow')"`.
   Then call `Workflow(scriptPath: "${CLAUDE_PLUGIN_ROOT}/workflows/dpo-stage-fanout.js", args: args)`.
7. **The script measures and refuses.** `dpo-stage-fanout.js` shapes and returns each item's result; if the combined result exceeds its byte ceiling it returns `{oversized: true, bytes: N}` instead of the payload.
8. **Oversized.** When the script returns `oversized`, call `finalize_decision` of `${CLAUDE_PLUGIN_ROOT}/lib/workflow_staging.py` on the record step 6 staged — `strategy: disqualified`, `reason: result_oversized`, `spent: true` — and move on — the run already billed, so the verdict is remembered rather than re-derived.
9. **Otherwise, complete the staged record.** Call `finalize_decision` of `${CLAUDE_PLUGIN_ROOT}/lib/workflow_staging.py` on `{mission_dir}/workflow-staging/dpo-{N}/{stage}.json` with `strategy: workflow` and the script's result, leaving `consumed_at: null`. Step 6 already wrote this file, so `record_decision` would refuse it — it is write-once by design, and `finalize_decision` is the function that completes what it staged. A record left at `result: null` means the run billed and produced nothing; `dpo-worker` Step 0b takes the normal path on it.
10. **Dispatch.** The wave then dispatches exactly as Step 1.5 already describes — this section changes nothing about how DPOs are handed to `dpo-lifecycle-agent` or `wave-orchestrator`.

---
### Team Execution Mode

*Active only when Step 1.5 sets TEAM_MODE.*

Take each wave, the first one too, from the **Next wave** command above. Within each wave, all DPOs run in parallel via dedicated specialist teammates.

#### Wave Protocol

**For Wave 1 only — Create the mission team and discover your own name:**
```
TeamCreate(
  team_name: "mission-[plan-id-slug]",
  description: "[mission goal]",
  agent_type: "orchestrator"
)
```
After creating the team, immediately read `~/.claude/teams/mission-[plan-id-slug]/config.json`. Find your own entry in the `members` array (the entry where `agentType` is `"orchestrator"`). Store the `name` field as `[lead-name]` — you will pass this to every teammate in their spawn prompt. Also write `team_mode: true` and `team_name: "mission-[plan-id-slug]"` into execution-state.yaml.

**File conflict check before each wave:**
Review the `outputs` fields of all DPOs in this wave. If any two DPOs declare overlapping output files or operate on the same source paths, **do not run them in parallel** — move the conflicting DPO to the next wave instead, because two teammates editing the same file overwrite each other's work.

**For each wave:**

1. **Create a task per DPO** in this wave:
```
TaskCreate(
  subject: "DPO [N]: [DPO name]",
  description: "[DPO pathway and outcome from plan YAML]",
  activeForm: "Executing DPO [N]: [DPO name]"
)
```
**For DPOs with `depends_on` entries**, immediately after creating the task, set blocking dependencies:
```
TaskUpdate(
  taskId: "[new-task-id]",
  addBlockedBy: ["[task-id of each DPO in depends_on list]"]
)
```
The task system will automatically prevent teammates from claiming blocked tasks until all dependencies are resolved.

2. **Spawn one specialist teammate per DPO** using the Expert Spawn Prompt Template. For high-risk DPOs (modifying database schema, production configuration, or shared infrastructure), add `mode: "plan"` so the teammate must propose its approach before executing:
```
Task(
  subagent_type: "general-purpose",
  name: "dpo-[N]-expert",
  mode: "plan",  # omit for standard DPOs; add only for high-risk DPOs
  team_name: "mission-[plan-id-slug]",
  prompt: [Expert Spawn Prompt with all DPO context filled in — see template below]
)
```
```
Task(
  subagent_type: "general-purpose",
  name: "dpo-[N]-expert",
  mode: "acceptEdits",
  team_name: "mission-[plan-id-slug]",
  prompt: [Expert Spawn Prompt with all DPO context filled in — see template below]
)
```
Note: Teammates inherit the lead's session permission mode. For smooth execution, run this session in acceptEdits mode before spawning teammates. The `mode: "acceptEdits"` parameter requests this but may not override session-level settings.

3. **Swarm View Setup (Wave 1 only — run immediately after all Wave 1 teammates are spawned):**

   Open the swarm visualization so the user can watch all teammate panes in real time.

   **a. Discover the active swarm socket:**
   ```bash
   SWARM_SOCKET=$(ls /tmp/tmux-$(id -u)/claude-swarm-* 2>/dev/null | sort | tail -1 | xargs basename 2>/dev/null || echo "")
   ```
   If `SWARM_SOCKET` is empty, skip b–e and proceed to step 4.

   **b. Collect mission and repo context:**
   ```bash
   REPO_NAME=$(basename "$(git rev-parse --show-toplevel 2>/dev/null)" 2>/dev/null || basename "$PWD")
   ```
   Use the first 60 characters of the mission goal as `MISSION_DISPLAY`.

   **c. Apply tiled layout so all panes are visible at once:**
   ```bash
   tmux -L "$SWARM_SOCKET" select-layout -t "claude-swarm:0" tiled 2>/dev/null || true
   PANE_COUNT=$(tmux -L "$SWARM_SOCKET" list-panes -a 2>/dev/null | wc -l | xargs || echo "?")
   ```

   **d. Open a new Terminal window (macOS) titled with mission + repo:**
   ```bash
   ATTACH_CMD="tmux -L ${SWARM_SOCKET} attach"
   osascript -e "tell application \"Terminal\" to do script \"${ATTACH_CMD}\"" 2>/dev/null
   osascript -e "tell application \"Terminal\" to set custom title of front window to \"Swarm: ${MISSION_DISPLAY} | ${REPO_NAME}\"" 2>/dev/null \
     || echo "  → To view swarm in a new terminal: ${ATTACH_CMD}"
   ```

   **e. If running inside tmux, also add a 'swarm' window to this session:**
   ```bash
   if [ -n "${TMUX:-}" ]; then
     CURRENT_SESSION=$(tmux display-message -p '#S' 2>/dev/null || echo "")
     if [ -n "$CURRENT_SESSION" ]; then
       tmux new-window -t "${CURRENT_SESSION}:" -n "swarm" "${ATTACH_CMD}" 2>/dev/null || true
     fi
   fi
   ```

   **f. Mute clux in the swarm session to suppress per-DPO toast noise:**

   ```bash
   tmux -L "$SWARM_SOCKET" set-option -g @clux_muted 1 2>/dev/null || true
   ```

   This prevents each specialist agent's `Stop` event from generating a clux toast in the
   user's main status bar. Orchestrator-level toasts (wave done, mission done) are
   emitted explicitly below and are unaffected.

   **g. Announce to the user:**
   ```
   🖥️  Swarm View
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   New terminal window: "Swarm: [mission] | [repo]"
   [N] teammate panes — tiled layout applied

   Options:
   • Keep open     — live view of all agent outputs
   • Minimize      — teammates keep working; reattach: tmux -L [SWARM_SOCKET] attach
   • Close window  — safe; teammates keep working; window won't reopen
   [if inside tmux] • Press Ctrl-b n to switch to the 'swarm' window here
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   ```

   Store `SWARM_SOCKET` in your working context — you will need it at mission completion.

4. **Monitor wave completion; leave the tasks to the teammates:** Poll `TaskList()` at regular intervals. Your role during a wave is orchestrator only, so leave the DPO steps to the teammates while they are running. Handle incoming messages (blockers, check-ins) via SendMessage.

   **Idle notification handling:** Teammates go idle after every turn — this is completely normal. An idle notification does not mean a teammate has completed or abandoned their task. Check `TaskList()` to see actual task status. Only intervene if a task remains `in_progress` beyond its estimated DPO duration × 1.5.

   **Stuck task handling:** If any task has not completed after its estimated DPO duration × 1.5, send a check-in:
   ```
   SendMessage(type: "message", recipient: "dpo-[N]-expert", content: "Check-in: DPO [N] status? Any blockers?", summary: "DPO [N] check-in")
   ```
   If the work appears done but the teammate failed to call TaskUpdate, manually mark it:
   ```
   TaskUpdate(taskId: "[task-id]", status: "completed")
   ```
   When a task completes, write the empty file `{mission_dir}/dpo-{N}/completion_flags/dpo{N}.done`, as `dpo-lifecycle-agent` does. When a teammate reports a blocker that ends its DPO, first write `{mission_dir}/dpo-{N}/rejected.json` with its `reason`, as the `reject_dpo` handler does, then the flag. Team mode skips Phase A, so `next` reads only the plan and these two files: it needs no descriptor and no dispatch record. Then update execution-state.yaml and MISSION-LEDGER.md by the After Each DPO Completes protocol below.

5. **Wave checkpoint:** Once all DPOs in the wave are complete, run the standard checkpoint AskUserQuestion (Continue / Revise / Pivot / Abort).

   **Emit wave-complete clux notification:**

   ```bash
   NOTIFY_FILE="${CLUX_NOTIFY_FILE:-$HOME/.config/tmux/claude_notification}"
   _INFO=$(tmux display-message -p '#{session_name}|||#{window_name}|||#{session_id}|||#{window_id}' 2>/dev/null)
   _S="${_INFO%%|||*}"; _R="${_INFO#*|||}"
   _W="${_R%%|||*}"; _R="${_R#*|||}"
   _SID="${_R%%|||*}"; _WID="${_R#*|||}"
   printf '%s:%s wave [N] done ([completed]/[total] DPOs)|||%s:%s\n' \
       "$_S" "$_W" "$_SID" "$_WID" >> "$NOTIFY_FILE"
   tmux refresh-client -S 2>/dev/null || true
   ```

6. **Proceed to next wave** — run the **Next wave** command and repeat from step 1 for the DPOs of its `wave`. When `stalled` is true, follow that rule.

**Swarm Lifecycle Check (before shutting down the team):**

Check for active swarm sessions and give the user the chance to clean them up. Use the `SWARM_SOCKET` stored at Wave 1 spawn time, or re-scan if unavailable.

1. **Verify the swarm is still alive:**
   ```bash
   tmux -L "$SWARM_SOCKET" ls 2>&1 | head -2
   ```

2. **If alive, call AskUserQuestion — required, non-negotiable:**
   ```json
   {
     "questions": [{
       "question": "All DPOs complete. Active swarm session found: [SWARM_SOCKET] ([N] panes). Kill the agent swarm to free resources?",
       "header": "Swarm Lifecycle",
       "multiSelect": false,
       "options": [
         {
           "label": "Kill swarm (recommended)",
           "description": "Terminates all teammate sessions — frees CPU, memory, and API connections"
         },
         {
           "label": "Keep swarm alive",
           "description": "Leave teammate terminals running — kill manually later: tmux -L [SWARM_SOCKET] kill-server"
         }
       ]
     }]
   }
   ```

3. **If "Kill swarm":** Run:
   ```bash
   tmux -L "$SWARM_SOCKET" kill-server
   ```
   Verify: `tmux -L "$SWARM_SOCKET" ls 2>&1` — should error (no server running).
   Report: `✓ Swarm terminated — all [N] teammate sessions closed.`

4. **If "Keep swarm alive":**
   Report: `ℹ️  Swarm running at [SWARM_SOCKET]. Kill manually: tmux -L [SWARM_SOCKET] kill-server`

5. **If swarm socket not found or already dead:** Skip silently — no user prompt needed.

---

**When all waves complete:**

   **Clear progress file and emit mission-complete toast:**

   ```python  # REAL CODE — execute this (do not modify)
   import sys; sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/lib')
   from mission_progress_writer import MissionProgressWriter
   MissionProgressWriter().clear()
   ```

   ```bash
   printf '%s:%s Mission complete ([total]/[total] DPOs)|||%s:%s\n' \
       "$_S" "$_W" "$_SID" "$_WID" >> "$NOTIFY_FILE"
   tmux refresh-client -S 2>/dev/null || true
   ```

```
SendMessage(type: "shutdown_request", recipient: "[each teammate name]", content: "Mission complete — shutting down team.")
TeamDelete()
```
Then generate the final execution report (same as sequential mode).

---

### Expert Spawn Prompt Template

**Before filling in this template:** Teammates receive no conversation history from you — they start fresh. The spawn prompt is the only context they get beyond CLAUDE.md, MCP servers, and skills. Make every prompt self-contained. Do not say "as discussed" or reference earlier context that only you have, because the teammate cannot see it. Include the specific file paths, technology context, and deliverable format directly in the prompt — a teammate who cannot ask you follow-up questions must be able to start immediately.

**Template quality checklist (verify before spawning each teammate):**
- [ ] Specific file paths and directories listed (not just "the auth module" — use `src/auth/`)
- [ ] Tech context included (frameworks, versions, patterns the app uses)
- [ ] Clear deliverable format specified (what files to create, what format to report in)
- [ ] Out-of-scope files explicitly listed (prevent conflicts with other DPOs)

Fill in all bracketed values from the plan YAML before spawning each teammate:

```
You are a DPO specialist — a dedicated expert executing one specific phase of a larger mission.
You do not have access to the lead's conversation history. This prompt is your complete briefing.

## Mission Context
Overall Goal: [mission goal from plan]
Plan ID: [plan_id]
Team name: mission-[plan-id-slug]
Your DPO: DPO [N] — [DPO name]
Wave: [wave number] of [total waves]
Your task ID: [task-id from TaskCreate]
Your team lead's name: [lead-name — read from ~/.claude/teams/mission-[plan-id-slug]/config.json if not provided]

## Start Protocol
IMMEDIATELY when you receive this prompt, before doing anything else:
1. Call `TaskUpdate(taskId: "[task-id]", status: "in_progress")` to mark your task active.
2. Read `.mission-control/plans/[plan-id]-plan.yaml` for full plan context if needed.
Do NOT start executing steps until step 1 is done.

## Your Working Area
Files and directories you own for this DPO:
- [List each specific file or directory from the plan's outputs, e.g. "src/auth/AuthService.ts"]
- [e.g. "src/auth/interfaces/IAuthService.ts"]

Do NOT modify files outside this list — other teammates own the rest.

## Project Context
[Include everything a teammate needs without asking — this is the only context they have:]
- Tech stack: [e.g. "TypeScript, Express.js, PostgreSQL"]
- Relevant patterns in use: [e.g. "JWT tokens stored in httpOnly cookies, bcrypt for password hashing"]
- Key dependencies: [e.g. "uses passport.js for auth strategy, jest for testing"]
- Current state: [e.g. "tests pass at 72% coverage, auth is tightly coupled to UserService"]

## Your Role
Your focus: [DPO pathway — be specific about what to investigate or build]
You must produce: [DPO outcome — name the exact deliverable, e.g. "IAuthService.ts interface file"]
Plugin/capability to use: [plugin from plan, e.g. "superpowers:brainstorm"]

## Plugin Invocation
To invoke a plugin skill, use the `Skill` tool:
```
Skill("[plugin-name]:[skill-name]", args="[relevant goal context with file paths]")
```
Example: `Skill("superpowers:brainstorm", args="Design DI architecture for src/auth/AuthService.ts")`
If a plugin is not available as a Skill, use direct tools (Read, Edit, Bash, Task, etc.) instead.

## Team Tools Available
- `TaskUpdate(taskId, status)` — Mark your task `in_progress` or `completed`
- `TaskList()` — Check what teammates are working on
- `TaskGet(taskId)` — Get full details of a specific task
- `SendMessage(type, recipient, content, summary)` — Message your lead or teammates

## Steps
[Expand each step from the plan with specifics — include exact file paths, not just descriptions:]
Step 1: [Action — e.g. "Read src/auth/AuthService.ts and map all external dependencies"]
  Verify: [e.g. "dependency list created as auth-deps.md"]
  Estimated cost: [from plan]

Step 2: [Action — e.g. "Write IAuthService interface to src/auth/interfaces/IAuthService.ts"]
  Verify: [e.g. "interface compiles with tsc --noEmit"]
  Estimated cost: [from plan]

[Continue for all steps]

## Completion Protocol
When all steps are verified and the outcome is achieved:
0. Record each file you wrote or changed. The mission's checks read this list:
   uv run --quiet "${CLAUDE_PLUGIN_ROOT}/lib/dpo_descriptor.py" add-outputs --mission-dir [mission_dir] --dpo [N] --plan .mission-control/plans/[plan-id]-plan.yaml --path <file> [--path <file> ...]
1. TaskUpdate(taskId: "[task-id]", status: "completed")
2. SendMessage(
     type: "message",
     recipient: "[lead-name]",
     content: "DPO [N] complete. Outcome: [outcome]. Files created: [list]. Notes: [anything the lead should know].",
     summary: "DPO [N] [DPO name] complete"
   )

## Rules
- Scope: This DPO only. Do not attempt other DPOs or modify out-of-scope files.
- No nested teams: You cannot use TeamCreate or spawn teammates. Only the mission lead can.
- Autonomy: Work independently. Only escalate for genuine blockers.
- Blocker protocol: SendMessage(type: "message", recipient: "[lead-name]", content: "BLOCKER: [description and what you tried]", summary: "DPO [N] blocked")
- Lead name: Use the lead's actual name from the team config, never "orchestrator" or "lead".
```

---

### Worktrees Execution Guide

*Display this block when `orchestration_style: worktrees` is detected:*

```
🌿 Parallel Git Worktrees — Setup Guide

You selected Git Worktrees execution. Each independent DPO runs in an
isolated worktree (separate filesystem copy of the repo on its own branch).

Independent DPOs (can run in parallel worktrees):
  [List the DPOs of the first `wave` that `next_wave.py next` gives]

Sequential DPOs (must wait for prior waves):
  [List the other DPOs; each later wave comes from the **Next wave** rule]

Setup steps:
1. Create a worktree for each independent DPO:
   git worktree add .worktrees/dpo-[N]-[slug] -b mission/dpo-[N]-[slug]

2. Open separate Claude Code sessions (or terminals) — one per worktree.
   Run each DPO in its worktree by executing its steps there.

3. When all parallel DPOs are complete, merge their branches back:
   git checkout main
   git merge mission/dpo-1-[slug]
   git merge mission/dpo-2-[slug]

4. Then continue sequential DPOs in the main working directory.

→ Proceeding with sequential execution in this session.
   Run steps above to parallelize in separate terminals.
```

---

### Agent Teams Onboarding Guide

*Display this block when parallel DPOs are detected but agent teams are not enabled:*

```
⚡ Parallel DPOs Detected — Agent Teams Not Enabled

[N] DPOs in Wave 1 can run in parallel (estimated [X]% faster):
  [List each DPO name in the wave]

To enable Claude Code Agent Teams:
1. Open ~/.claude/settings.json (global) or .claude/settings.json (project-local)
2. Add this configuration:
   {
     "env": {
       "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
     }
   }
3. Restart Claude Code and re-run /mission-control:execute

⚠️  Note: Agent Teams is an experimental Claude Code feature.
→ Continuing with sequential execution...
```

---

### After Each DPO Completes: Update State (Write/Edit tool — silent, no narration)

**Do this immediately after a DPO's final step is verified and before calling AskUserQuestion for the checkpoint.**

1. **Update `execution-state.yaml`**:
   - Increment `progress.dpos_completed`
   - Update `current_dpo` to next DPO number
   - Append a `dpo_assessments` entry with actual duration, cost, artifacts, and velocity factor
   - Update `metrics.time_spent_minutes` and `metrics.cost_spent_usd`
   - Add all created artifacts to `artifacts.created`

2. **Update the tmux progress state file:**

   ```python  # REAL CODE — execute this (do not modify)
   import sys; sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/lib')
   from mission_progress_writer import MissionProgressWriter
   MissionProgressWriter().write(
       plan_id="[plan-id-slug]",
       completed=[dpos_completed count],
       total=[dpos_total count],
       wave=[current wave number],
       status="executing",
   )
   ```

   The tmux status bar reads this file every second — progress updates immediately.

3. **Regenerate `MISSION-LEDGER.md`** from the updated state:
   - Update the completed DPO's row to ✅ Complete with actual duration, cost, and variance
   - Update the next DPO's row to ⚡ In Progress
   - Update Overall Progress totals
   - Append a Timeline entry: `**[timestamp]** — DPO [N] complete. Checkpoint: [decision].`
   - Add a Key Insights & Deliverables section for the completed DPO

Do not narrate these writes, because the user sees the checkpoint table (Step B), not raw file diffs.

---

### Special DPO Handling: Devil's Advocate Debate DPO

When the current DPO **pathway or name contains the keywords "devil" and "advocate"** (case-insensitive; a partial match is enough), apply this execution protocol instead of the standard DPO steps:

1. **Collect all prior DPO artifacts** from `.mission-NNN/` and `.mission-control/artifacts/`:
   - List all files created by preceding DPOs
   - Include any reports, analyses, or deliverables in `.mission-control/` from this mission

2. **Invoke the debate plugin** (use whichever is available, in priority order):
   - `thinktank:debate` — preferred; structured multi-agent adversarial review
   - `value-ip:analyze` — alternative multi-framework analysis
   - `Claude Code (direct)` — fallback: challenge all assumptions yourself using devil's advocate reasoning

3. **Required outputs** (write to `.mission-NNN/debate-dpo/`):
   - `devils-advocate-report.md` — Full adversarial review: what could go wrong, hidden assumptions, risks not addressed, alternative approaches that might be superior
   - `debate-findings-brief.md` — 1-page executive summary: top 3 critical findings the final DPO must address

4. **Announce to user before starting:**
   ```
   ⚖️  Devil's Advocate Debate & Peer Review
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   Challenging all prior work before the final DPO.
   Reviewing [N] artifacts from DPOs 1–[N-2].
   Plugin: [thinktank:debate | value-ip:analyze | Claude Code (direct)]
   ```

5. **Required ⚠️ review checkpoint** after this DPO — the user must review `debate-findings-brief.md` before the final DPO proceeds.

   **YOLO MODE EXCEPTION:** YOLO mode suppresses all regular milestone checkpoints. The Devil's Advocate DPO is the one exception — it is architecturally mandatory in all modes because its purpose (adversarial peer review) cannot be auto-continued without defeating its value. This checkpoint cannot be skipped regardless of orchestration style (including YOLO mode).

---

### Special DPO Handling: Final Deliverable DPO

The Mission Summary DPO of Mandatory DPO Rule 2 (`skills/dpo-framework/SKILL.md`) is the last DPO to run, also when a remediation DPO comes after it in the plan. It runs through `dpo-lifecycle-agent` like every other DPO, and its outcome is `.mission-NNN/mission-summary.md`. Leave that file to the two writers, because `synthesizer-agent` writes `mission-summary.md` after the last DPO (End-of-Mission Synthesis in `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`, ADR-015), and its file replaces the one the final DPO wrote. When the turn budget is too small to dispatch `synthesizer-agent`, that step writes a stub in its place.

---

# /mission-control:execute

Executes a plan by orchestrating plugin invocations, verifying outcomes, managing checkpoints, and tracking progress in real-time.

## Usage

```bash
# Execute most recent plan
/mission-control:execute

# Execute specific plan
/mission-control:execute --plan refactor-auth-di-20260122-183045

# Resume interrupted execution
/mission-control:execute --resume

# Start from specific DPO
/mission-control:execute --from-dpo 2

# Dry run (show what would execute, don't actually execute)
/mission-control:execute --dry-run

# Auto-continue through checkpoints (YOLO mode)
/mission-control:execute --auto-continue
```

## What This Command Does

The `/mission-control:execute` command orchestrates execution of your plan:

1. **Loads Plan**: Reads the plan YAML from Phase 2
2. **Initializes State**: Creates execution tracking directory
3. **Executes DPOs**: Runs each wave that the **Next wave** rule gives
4. **Executes Steps**: Within each DPO, runs steps and verifies outcomes
5. **Invokes Plugins**: Calls plugins via commands, skills, or bash
6. **Manages Checkpoints**: Pauses for user review at milestones
7. **Tracks Progress**: Real-time tracking of completion, time, and cost
8. **Handles Failures**: Retries failed steps, offers rollback
9. **Generates Report**: Creates execution summary on completion

### Files Created During Execution

- `.mission-NNN/` — Mission working directory (from `mission_directory` in plan YAML; created in Step 1)
- `.mission-NNN/execution-state.yaml` — Machine-readable execution state (canonical source of truth)
- `.mission-NNN/MISSION-LEDGER.md` — Human-readable progress report, auto-generated from execution-state.yaml after each DPO
- `.mission-control/reports/{plan-id}-execution-report.md` — Final execution report on completion
- `.mission-control/artifacts/{plan-id}/` — Copies of created artifacts
- `.mission-control/logs/{plan-id}/` — Execution logs
- `.mission-NNN/deferred.md` — Deferred scope items

### State Write Protocol (Applies to All Execution)

**State updates are SILENT — they must not produce user-facing output:**

- Write/Edit `execution-state.yaml` using the Write or Edit tool **without any surrounding narration**
- Output no text such as "Now updating execution state..." or "Saving progress..." around a state write, because state writes are silent bookkeeping
- **Batch state writes**: One write per DPO completion (after each DPO), not after every step
- State files are internal bookkeeping only — the user sees DPO progress summaries, not raw YAML diffs

## Execution Flow

### Step 1: Load Plan

```markdown
📋 Loading Plan...

Plan ID: refactor-auth-di-20260122-183045
Goal: Refactor authentication module with dependency injection
Approach: Milestone Review

Plan Summary:
- 4 DPOs
- 24 steps
- 4 checkpoints
- Estimated: 8.4 hours, $2.44
```

### Step 2: Initialize Execution

```markdown
🚀 Initializing Execution...

Created directories:
- .mission-NNN/
- .mission-control/artifacts/{plan-id}/
- .mission-control/logs/{plan-id}/

Execution state initialized.
Starting execution at: 2026-01-22 19:00:00
```

### Step 3: Execute DPOs

For each DPO:

```markdown
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📍 DPO 1 of 4: Analyze Auth Module
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Plugin: feature-dev:code-explorer
Estimated: 1.2 hours, $0.25
Steps: 3

  ▶ Step 1.1: Identify auth entry points (15 min)
    Action: grep -r 'auth' src/ --include='*.ts'
    ✓ Verified: 8 auth files found
    Duration: 15 min | Cost: $0

  ▶ Step 1.2: Map dependencies (30 min, $0.20)
    Action: /feature-dev:code-explorer
    ✓ Verified: architecture_diagram.md created
    Duration: 28 min | Cost: $0.19

  ▶ Step 1.3: Assess test coverage (20 min, $0.05)
    Action: npm run test:coverage -- src/auth
    ✓ Verified: 72% coverage baseline
    Duration: 18 min | Cost: $0.05

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ DPO 1 Complete
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Duration: 1.0 hours (estimated 1.2) - 17% faster
Cost: $0.24 (estimated $0.25) - 4% under budget
Steps: 3/3 completed

🛑 Checkpoint: Milestone Review

Review Questions:
1. Is the architecture analysis complete? ✓
2. Are coupling points clearly identified? ✓
3. Do we understand the refactoring scope? ✓

Artifacts Created:
- architecture_diagram.md
- coupling_points.md
- test_coverage_report.md

Continue to DPO 2? [Continue / Revise / Pivot / Abort]
> Continue

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### Step 4: Track Progress

Real-time progress display:

```markdown
📊 Execution Progress

DPOs:     [██████░░░░░░░░] 2/4 (50%)
Steps:    [████████████░░] 12/24 (50%)
Checkpoints: [████████░░░░] 2/4 (50%)

Time:     3.5 / 8.4 hours (42%)
Cost:     $0.60 / $2.44 (25%)

Current: DPO 3, Step 3.2 - Implement AuthService with DI
Status: ⚡ Executing...
```

### Step 5: Handle Failures

When a step fails:

```markdown
❌ Step 3.2: Implement AuthService with DI - FAILED

Reason: Tests failing after implementation
Retry: 1/3

Verification failed:
- Expected: All tests passing
- Actual: 2 tests failing

Error:
  TypeError: Cannot read property 'getUser' of undefined
  at AuthService.authenticate (src/auth/AuthService.ts:45)

⚙️ Retrying step 3.2 (attempt 2/3)...
```

If max retries reached:

```markdown
❌ Step 3.2 failed after 3 retries

What should we do?

1. Retry with adjustments (Recommended)
   - I'll provide guidance for the retry

2. Skip this step
   - Continue without this step (risky)

3. Rollback DPO 3
   - Revert changes and re-plan

4. Abort execution
   - Stop and save current state

> [User selects option]
```

### Worktrees Lifecycle Check (runs before Step 6 — only when `orchestration_style: worktrees`)

> **No overlap with Swarm Lifecycle Check:** The swarm cleanup only runs during Team Execution Mode (for `orchestration_style: team`). This section only runs for `orchestration_style: worktrees`. The two are mutually exclusive — skip this block entirely for any other style.

**1. Scan for mission worktrees:**
```bash
git worktree list | grep "mission/dpo-"
```

**2. If mission worktrees are found, call AskUserQuestion — required, non-negotiable:**
```json
{
  "questions": [{
    "question": "All DPOs complete. Mission worktrees found ([N] branches). Remove them to free resources?",
    "header": "Worktrees Cleanup",
    "multiSelect": false,
    "options": [
      {
        "label": "Remove worktrees and branches (recommended)",
        "description": "Runs git worktree remove + git branch -d for each mission/dpo-* worktree"
      },
      {
        "label": "Keep worktrees",
        "description": "Leave in place — remove manually: git worktree remove <path> && git branch -d mission/dpo-[N]-[slug]"
      }
    ]
  }]
}
```

**3. If "Remove worktrees and branches":** For each worktree matching `mission/dpo-*`:
```bash
git worktree remove .worktrees/dpo-[N]-[slug] --force
git branch -d mission/dpo-[N]-[slug]
```
Verify with `git worktree list`. Report: `✓ Worktrees removed — [N] worktrees and branches cleaned up.`

**4. If "Keep worktrees":**
Report: `ℹ️  Worktrees kept. Remove manually when ready: git worktree list`

**5. If no mission worktrees found:** Skip silently — no user prompt needed.

---

### Step 6: Complete Execution

After the last DPO completes, dispatch `synthesizer-agent` as the End-of-Mission Synthesis step of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md` says (ADR-015). The same step then dispatches `brain-contribution-agent` once for the mission, which queues the outputs as proposals for the brains in `brain-proposals.json`, saves the mission to the `mission` graph with the `automated` value of the run, and asks no question (ADR-068, ADR-069). Then report:

```markdown
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎉 Execution Completed Successfully!
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Goal: Refactor authentication module with dependency injection

Summary:
- Duration: 8.4 hours (estimated 8.4 hours) - 100% accurate
- Cost: $2.35 (estimated $2.44) - 4% under budget
- DPOs: 4/4 completed (100%)
- Steps: 24/24 completed (100%)
- Checkpoints: 4/4 passed (100%)
- Failures: 2 (both recovered)

Quality Metrics:
- Test Coverage: 85% (was 72%)
- Tests Passing: 72/72 (100%)
- Integration Tests: 12/12 (100%)

Artifacts Created: 14 files
Report: .mission-control/reports/{plan-id}-execution-report.md

Next Steps:
1. Review execution report
2. Create pull request: /commit
3. Request team code review
4. Decide the brain proposals: /mission-control:learn --queue <mission dir>
```

Write step 4 only when `<mission dir>/brain-proposals.json` holds a proposal with `status: pending`. The person starts that skill in their own session, because each `learn` skill of an owner needs the tools of that session.

## MISSION-LEDGER.md Example (Mid-Execution)

After completing 2 of 4 DPOs, the auto-generated `.mission-NNN/MISSION-LEDGER.md` looks like:

```markdown
# MISSION LEDGER
## Refactor authentication module with dependency injection
**Status:** executing_dpo | **Started:** 2026-01-22T19:00:00Z | **Version:** 3

### Mission Overview
Refactor authentication module with dependency injection

### DPO Progress
| # | DPO | Status | Est. Duration | Actual | Est. Cost | Actual | Variance |
|---|-----|--------|--------------|--------|-----------|--------|----------|
| 1 | Analyze Auth Module | Complete | 1.2 hrs | 1.0 hrs | $0.25 | $0.24 | -17% time, -4% cost |
| 2 | Design DI Architecture | Complete | 2.4 hrs | 2.5 hrs | $0.38 | $0.40 | +4% time, +5% cost |
| 3 | Implement with TDD | In Progress | 3.6 hrs | — | $1.30 | — | — |
| 4 | Integration Testing | Pending | 1.2 hrs | — | $0.51 | — | — |

### Overall Progress
- DPOs: 2/4 (50%)
- Time: 3.5 hrs / 8.4 hrs
- Cost: $0.64 / $2.44

### Timeline
- **2026-01-22 20:00** — DPO 1 complete. Checkpoint: Continue.
- **2026-01-22 22:30** — DPO 2 complete. Checkpoint: Continue.

### Key Insights & Deliverables

#### DPO 1: Analyze Auth Module
Auth module has 8 entry points with tight coupling to 3 shared services. Test coverage baseline is 72%.
**Deliverables:**
- architecture_diagram.md — Full dependency map of auth module
- coupling_points.md — 12 coupling points identified
- test_coverage_report.md — 72% baseline coverage
**Plan adjustments:** None

#### DPO 2: Design DI Architecture
Constructor injection selected over setter/interface injection for clarity and testability. Design took slightly longer due to circular dependency discovery.
**Deliverables:**
- di_pattern_selection.md — Constructor injection pattern with justification
- src/auth/interfaces/ — 3 interface files (IAuthService, IAuthMiddleware, IAuthUtils)
- container_structure.md — DI container design
**Plan adjustments:** None

### Next Steps
- Execute DPO 3: Implement with TDD (3.6 hrs estimated)
- Execute DPO 4: Integration Testing (1.2 hrs estimated)
```

## Execution Modes

### Default Mode (Milestone Review)

Pauses at each checkpoint for user review:

```bash
/mission-control:execute
# Pauses after each DPO
# User reviews artifacts and decides: Continue/Revise/Pivot/Abort
```

### Auto-Continue Mode (YOLO)

Executes without pausing at checkpoints:

```bash
/mission-control:execute --auto-continue
# Only pauses on failures that require user decision
# Checkpoints are logged but not blocking
```

### Step-by-Step Mode

Pauses after every step:

```bash
/mission-control:execute --step-by-step
# Maximum control
# User confirms each step before proceeding
```

### Dry Run Mode

Shows what would execute without actually executing:

```bash
/mission-control:execute --dry-run
# Displays plan execution flow
# Shows plugin invocations
# Estimates time and cost
# Does not modify anything
```

## Command Options

### `--plan <plan-id>`

Execute specific plan by ID.

```bash
/mission-control:execute --plan refactor-auth-di-20260122-183045
```

### `--resume`

Resume interrupted execution from last saved state.

```bash
/mission-control:execute --resume
# Loads execution-state.yaml
# Continues from last completed step
```

### `--workflow-delegation`

Opt in to dynamic `Workflow`-tool delegation for eligible `execute` stages (Step 1.6). Sets `workflow_delegation_opt_in: true` in `execution-state.yaml` for this session. Interactive mode only: automated and yolo sessions get no offer, with the flag or without it. No plan field, descriptor field, or other surface can turn this on; the session flag is the only switch.

```bash
/mission-control:execute --workflow-delegation
# Session opt-in only; see Step 1.6: Workflow Stage Delegation
```

### `--from-dpo <dpo-number>`

Start execution from specific DPO.

```bash
/mission-control:execute --from-dpo 3
# Skips DPO 1 and 2
# Assumes their artifacts exist
```

### `--from-step <step-id>`

Start execution from specific step.

```bash
/mission-control:execute --from-step 2.3
# Skips to DPO 2, Step 3
# Assumes prior steps completed
```

### `--auto-continue`

Execute without pausing at checkpoints (YOLO mode).

```bash
/mission-control:execute --auto-continue
# Only pauses on failures
# Logs checkpoints but doesn't block
```

### `--step-by-step`

Pause and confirm after every step.

```bash
/mission-control:execute --step-by-step
# Maximum control mode
# User confirms each step
```

### `--dry-run`

Show execution flow without actually executing.

```bash
/mission-control:execute --dry-run
# Displays what would happen
# No actual execution
# No modifications
```

### `--max-retries <count>`

Override default retry count for failed steps.

```bash
/mission-control:execute --max-retries 5
# Default is 3
# Higher for unstable operations
```

### `--parallel`

Enable parallel execution where possible.

```bash
/mission-control:execute --parallel
# Activates Agent Team Mode for independent DPOs
# Spawns specialist teammates — one per DPO in each wave
# Requires CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1 in settings.json
# Falls back to sequential with onboarding guide if not enabled
```

## Progress Tracking

### Real-Time Progress Display

```markdown
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 Execution Progress
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Plan: refactor-auth-di-20260122-183045
Started: 2026-01-22 19:00:00
Status: Executing DPO 3

DPOs:        [██████░░░░░░] 2/4 (50%)
Steps:       [████████████░] 12/24 (50%)
Checkpoints: [████████░░░░] 2/4 (50%)

Time:  3.5 / 8.4 hours (42%) [████░░░░░░░░]
Cost:  $0.60 / $2.44 (25%)  [██░░░░░░░░░░]

Current:
  DPO: 3 - Implement with TDD
  Step: 3.2 - Implement AuthService with DI
  Status: ⚡ Executing...
  Started: 2026-01-22 21:42:00 (13 minutes ago)
  Estimated: 45 minutes, $0.40

Recent:
  ✓ 3.1: Write tests for AuthService (35 min, $0.30)
  ⚡ 3.2: Implement AuthService (in progress)

Next:
  3.3: Write tests for AuthMiddleware
  3.4: Implement AuthMiddleware
  3.5: Write tests for AuthUtils

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### Execution State File

Saved continuously at `.mission-NNN/execution-state.yaml`:

```yaml
plan_id: "refactor-auth-di-20260122-183045"
status: "executing_step"
started_at: "2026-01-22T19:00:00Z"
last_updated: "2026-01-22T21:55:00Z"

current_dpo: 3
current_step: "3.2"

progress:
  dpos_completed: 2
  dpos_total: 4
  steps_completed: 12
  steps_total: 24
  checkpoints_passed: 2
  checkpoints_total: 4

metrics:
  time_started: "2026-01-22T19:00:00Z"
  time_spent_minutes: 210  # 3.5 hours
  cost_spent_usd: 0.60
  estimated_remaining_minutes: 294  # 4.9 hours
  estimated_remaining_cost_usd: 1.84

artifacts:
  created:
    - architecture_diagram.md
    - coupling_points.md
    - test_coverage_report.md
    - di_pattern_selection.md
    - src/auth/interfaces/IAuthService.ts
    - src/auth/interfaces/IAuthMiddleware.ts
    - src/auth/interfaces/IAuthUtils.ts
    - container_structure.md
    - tests/auth/AuthService.test.ts

failures:
  count: 1
  history:
    - step_id: "3.2"
      timestamp: "2026-01-22T21:55:00Z"
      reason: "Tests failing"
      retry_count: 1
      resolved: false

dpo_assessments:
  - dpo_id: 1
    estimated_duration_minutes: 72
    actual_duration_minutes: 60
    duration_variance_pct: -16.7
    estimated_cost_usd: 0.25
    actual_cost_usd: 0.24
    cost_variance_pct: -4.0
    velocity_factor: 1.2
    remaining_adjusted: true
    notes: "Completed faster than estimated"
  - dpo_id: 2
    estimated_duration_minutes: 144
    actual_duration_minutes: 150
    duration_variance_pct: 4.2
    estimated_cost_usd: 0.38
    actual_cost_usd: 0.40
    cost_variance_pct: 5.3
    velocity_factor: 0.96
    remaining_adjusted: true
    notes: "Slight overrun, within tolerance"
```

## Checkpoint Behavior

### Milestone Review Checkpoint

```markdown
🛑 Checkpoint: Milestone Review

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DPO 2 Complete: Design DI Architecture
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Duration: 2.5 hours (estimated 2.4 hours)
Cost: $0.40 (estimated $0.38)
Steps: 6/6 completed

Outcome Verification:
✓ DI pattern selected and justified
✓ 3 interfaces defined in code
✓ Container structure documented
✓ Design reviewed and approved

Artifacts:
- di_pattern_selection.md (Constructor injection selected)
- src/auth/interfaces/IAuthService.ts
- src/auth/interfaces/IAuthMiddleware.ts
- src/auth/interfaces/IAuthUtils.ts
- container_structure.md

DPO Assessment:
- Duration: 2.5 hrs actual vs 2.4 hrs estimated (4.2% over)
- Cost: $0.40 actual vs $0.38 estimated (5.3% over)
- Velocity factor: 0.96x
- Remaining estimate adjusted: 5.0 hrs → 5.2 hrs

Review Questions:
1. Is the DI pattern appropriate? ✓
2. Are interfaces complete? ✓
3. Is container structure sound? ✓
```

**At every milestone checkpoint, execute this exact sequence in full:**

**Step A: Re-read plan state and re-scan installed plugins (Read tool — no output):**

1. Read `.mission-NNN/execution-state.yaml` — get the latest progress and re-calculate remaining DPO estimates using actual velocity from completed DPOs.

2. Re-read `~/.claude/plugins/installed_plugins.json` — re-scan the installed plugin registry to check for changes since the mission started:
   - If a remaining DPO's assigned plugin is **no longer installed**, flag it: surface this in Step C as a reason to use the **Pivot** option
   - If a **better-matched plugin** for a remaining DPO is now installed (newly installed since discovery), note the upgrade suggestion in the checkpoint output before Step B

**Step B: Display the updated DPO progress table:**

```
## DPO Progress — [Goal Name]

| # | DPO | Status | Est. Duration | Actual | Est. Cost | Actual | Variance |
|---|-----|--------|--------------|--------|-----------|--------|----------|
| 1 | Analyze Auth Module | ✅ Complete | 1.2 hrs | 1.0 hrs | $0.25 | $0.24 | -17% |
| 2 | Design DI Architecture | ✅ Complete | 2.4 hrs | 2.5 hrs | $0.38 | $0.40 | +4% |
| 3 | Implement with TDD | ⚡ Just done | 3.6 hrs | — | $1.30 | — | — |
| 4 | Integration Testing | ⏳ Pending | 1.2 hrs | — | $0.51 | — | — |

**Progress:** 3/4 DPOs | **Time:** 5.5 / 8.4 hrs | **Cost:** $0.64 / $2.44
```

Show ✅ for completed, ⚡ for just-completed DPO, ⏳ for pending.

**Step C: call AskUserQuestion now. Output no text between the table and the call:**

```json
{
  "questions": [{
    "question": "DPO [N] complete: [DPO Name]. How would you like to proceed?",
    "header": "Checkpoint",
    "multiSelect": false,
    "options": [
      {
        "label": "Continue (Recommended)",
        "description": "Proceed to DPO [N+1]: [next DPO name]"
      },
      {
        "label": "Revise",
        "description": "Adjust the outputs of this DPO before continuing"
      },
      {
        "label": "Pivot",
        "description": "Change the approach for remaining DPOs"
      },
      {
        "label": "Abort",
        "description": "Stop execution and save current state for later"
      }
    ]
  }]
}
```

**Execute this AskUserQuestion tool call now. Append a checkpoint answer object to `checkpoint_answers` in `execution-state.yaml` with fields: `dpo_id` (integer), `answer` (one of: continue/revise/pivot/abort), `timestamp` (ISO 8601), and optional `notes`. Proceed only after writing the entry.**

### Decision Point Checkpoint

When multiple paths exist:

```markdown
🛑 Checkpoint: Decision Point

Step 2.3: DI Pattern Selection

Three viable patterns identified:
1. Constructor Injection (Recommended)
   - Pro: Clear dependencies, testable
   - Con: Large constructors for complex services

2. Setter Injection
   - Pro: Flexible, optional dependencies
   - Con: Mutable, unclear requirements

3. Interface Injection
   - Pro: Decoupled, flexible
   - Con: More complex, higher learning curve

Which pattern should we use?

> [User selects pattern]
```

### Quality Gate Checkpoint

Before critical operations:

```markdown
🛑 Checkpoint: Quality Gate

About to execute: DPO 3 - Implement with TDD

This will modify 15+ source files.

Pre-flight checks:
✓ All tests currently passing
✓ Git working tree clean
✓ Design approved
✓ Interfaces defined

Are you ready to proceed?

> [Yes / No / Review design again]
```

## Failure Handling

### Retry Strategy

```markdown
❌ Step Failed: 3.2 - Implement AuthService with DI

Verification: Tests failing
Expected: All tests passing
Actual: 2/72 tests failing

Failures:
  1. AuthService.test.ts:45
     TypeError: Cannot read property 'getUser' of undefined

  2. AuthService.test.ts:67
     AssertionError: Expected constructor to accept IAuthService

Retry Strategy:
- Attempt: 1/3
- Wait: 5 seconds
- Adjustments: None

⚙️ Retrying in 5 seconds...

[After retry fails twice more]

❌ Step 3.2 failed after 3 retries

Root cause analysis:
- Circular dependency detected
- IAuthService not properly injected
- Constructor signature mismatch

Suggested fixes:
1. Review interface definitions
2. Check DI container configuration
3. Verify import statements

What should we do?

1. Retry with my guidance (Recommended)
2. Skip this step (risky)
3. Rollback to DPO 2
4. Abort execution

> [User selects option]
```

### Rollback Strategy

If user chooses "Rollback to DPO 2":

```markdown
🔄 Rolling back to DPO 2...

Rollback strategy:
1. Revert code changes from DPO 3
2. Re-verify DPO 2 artifacts
3. Re-plan DPO 3 with adjustments

Executing rollback:
- git checkout src/auth/  ✓
- Verify interfaces exist  ✓
- Verify design doc exists  ✓

Rollback complete.

Current state: DPO 2 complete, ready to re-attempt DPO 3

Would you like to:
1. Re-plan DPO 3 with adjustments
2. Continue with original plan
3. Abort execution

> [User selects option]
```

## Integration with Other Commands

### From Previous Phases

```bash
# Phase 1: Discovery
/mission-control:discover "Refactor auth with DI"

# Phase 2: Planning
/mission-control:plan --approach recommended

# Phase 3: Execution (THIS COMMAND)
/mission-control:execute

# Or chain them:
/mission-control:discover "Goal" && /mission-control:plan && /mission-control:execute --auto-continue
```

### After Execution

```bash
# View execution report
cat .mission-control/reports/{plan-id}-execution-report.md

# Create commit and PR
/commit "Refactor auth with DI"
gh pr create --fill

# Resume if interrupted
/mission-control:execute --resume
```

## When to Use This Command

**Use `/mission-control:execute` when:**
- You have a plan from `/mission-control:plan` ready to execute
- You want automated orchestration of multiple plugins
- You want progress tracking and verification
- You want checkpoint reviews at milestones
- You want failure recovery and rollback

**Don't use `/mission-control:execute` when:**
- No plan exists yet (run `/mission-control:plan` first)
- The task is simple enough to do manually
- You want full manual control over every decision
- You're still experimenting with approaches

## Execution Log Format

Mission Control uses consistent glyphs for execution logging:

> **CANONICAL GLYPH TABLE** — This is the authoritative list of execution glyphs used by all agents.

| Glyph | Meaning | Example |
|-------|---------|---------|
| `▷` | Agent/plugin invocation | `▷ firework:run starting DPO 2` |
| `→` | Decision with rationale | `→ decision: proceeding to step 3` |
| `✓` | Success/verification passed | `✓ all tests passing` |
| `✗` | Failure/verification failed | `✗ test coverage below 80%` |
| `/` | Commit or checkpoint | `/ checkpoint: DPO 2 complete` |
| `⊙` | Assessment/observation | `⊙ cost: $0.45 spent` |
| `▶` | Step execution | `▶ Step 1.1: Identify auth entry points` |

**Example Log:**
```
▷ mission-control:execute starting plan refactor-auth-di-20260122-183045
→ decision: beginning DPO 1 - Analyze Auth Module
▶ Step 1.1: Identify auth entry points (15 min)
✓ verified: 8 auth files found
▶ Step 1.2: Map dependencies (30 min, $0.20)
▷ feature-dev:code-explorer
✓ verified: architecture_diagram.md created
⊙ cost: $0.24 spent, $2.20 remaining
/ checkpoint: DPO 1 complete, awaiting review
```

## Deferral System

When scope creep is detected during execution, use deferral signals:

```
[DEFER:{type}] description -> when

Types: feature, test, refactor, security, performance, docs
When: v2, before-merge, before-production, next-sprint, someday
```

Deferrals are tracked in `.mission-NNN/deferred.md`

**Examples:**
```
[DEFER:feature] Additional error handling for edge cases -> v2
[DEFER:refactor] Extract common validation to shared module -> someday
[DEFER:security] Add rate limiting to auth endpoints -> before-production
[DEFER:docs] Add architecture diagram to README -> before-merge
[CONSIDERED]: Caching layer for performance -> YAGNI, not in original scope
```

**Deferral Rules:**
- Capture nice-to-haves without bloating execution scope
- Log all deferrals for future reference
- Include `[CONSIDERED]` for items explicitly evaluated and rejected
- Keep core verification criteria in scope; defer only what goes beyond them

### DPO Execution

Each DPO runs through `dpo-lifecycle-agent` (Step 1.5); the orchestrator does not write DPO content inline.

## Philosophy

Mission Control execution believes in:

- **Automation**: Orchestrate plugins automatically where possible
- **Verification**: Always verify outcomes before proceeding
- **Transparency**: Show progress, costs, and decisions clearly
- **Resilience**: Handle failures gracefully with retries and rollback
- **Adaptability**: Pause, resume, adjust at any time
- **Quality**: Verify every outcome, even under time pressure
- **Minimal scope**: Defer enhancements, deliver core value

---

**Ready to execute?** Run `/mission-control:execute` to bring your plan to life!
