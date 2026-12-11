# ADR-072: The session is the only dispatcher

**Status:** Accepted
**Date:** 2026-12-06
**Amended:** 2026-12-11 (decision 11: the list of parent → child pairs)
**Decides:** which actor starts each agent of a mission, how the loop of one DPO runs, and what evidence shows that a start began and ended
**Related:** ADR-021 (Python owns the stage sequence), ADR-025, ADR-030 (dispatch transparency), ADR-041 (`lifecycle_dispatch_verified`), ADR-067, ADR-070, ADR-071, ADR-073 (plan revalidation after each wave)
**Replaces:** the lifecycle agent of ADR-021 (Python still owns the sequence); of ADR-025, the rule that the worker picks the tool; ADR-067 decision 10 (the lifecycle agent runs dispatch and completion, and forwards `destructive_op_policy` to each stage); ADR-070 decisions 4 to 6; of ADR-071, the "stuck" rule, `--resume` of decision 9, the lifecycle agent as appender and materializer, the NATIVE verdict without a mark of decision 10, and the team-mode sentences

---

## Context

Agents that start other agents do not work in a live session. Only the top-level session can start an agent, and the host allows three layers below it.

Up to 3.34.0, the session started `dpo-lifecycle-agent` for each DPO. That agent started the stage agents, and the stage agents started the agents of other plugins. A named agent of another plugin then ran on layer 3, and its own subagents had no layer left. The wave orchestrator and team mode added one more layer.

A probe walk of the new loop, run while this ADR was written, found that the I-17 outputs gate (issue #4055) never ran under it. No live trial has run the new loop. Execute is not a checkpoint stage, so `current_stage` moved on before the gate was called. And `stages.execute.entered_at` was never written, so the gate could not tell a stale log from a fresh one.

## Decision

1. **The session starts every agent.** The session follows `commands/execute.md` and Phase A and Phase B of `agents/orchestrator.md`. Each stage agent of this plugin runs on layer 1 and starts nothing. A named agent of another plugin (a route of kind `agent`) also runs on layer 1, so layers 2 and 3 stay free for its subagents. A skill route needs three layers: the session, `dpo-worker` on layer 1, and the agents that the skill starts on layer 2.

2. **Two scripts split the loop.** `lib/next_wave.py next` says which DPOs run now. It also lists the DPOs that are `running`, `owed` a step, or waiting for `revalidate`. `lib/dpo_step.py step` runs the loop of one DPO and answers `start`, `ask`, `wait`, `revalidate` or `done`. `dpo_step.py` takes over the dispatch and completion work of the deleted lifecycle agent. It calls `lifecycle_runner.py` for each next action, so Python still owns the stage sequence.

3. **The kind of a route picks the tool.** Each item of `plugin_skills_to_invoke` has `kind`: `agent` or `skill`. Phase A checks it with `route_kind.py check`, and checks the depth setting with `route_kind.py layers`. An old plan without `kind` gets the kind of the installed plugin. A name that is both an agent and a skill stops Phase A until the plan sets `kind`. A DPO with no route runs only when the plan marks it native.

4. **The start event is written at PostToolUse.** The host runs matching hooks in parallel. So a PreToolUse record cannot know whether another hook refused the start. PostToolUse fires only for a start that launched. Each prompt that `step` gives starts with an `mc-dispatch:` line. `record-subagent-start.sh` writes a `start` event, and `record-subagent-stop.sh` writes a `stop` event. The two events are joined by `start_id`, not by their order in `subagent-events.jsonl`. Only session starts carry a dispatch line, and each session start of this plugin must (decision 16). `step` gives a start out once. When a start has no start event, `step` answers `wait`, and its note names the switch `CC_PLUGINS_MISSION_CONTROL_RECORD_SUBAGENT_START_ENABLED`, `--returned <start_id>=failed:<cause>` and `--reissue`. Only `--reissue` gives a start out again. The `ERROR:` lines of `--returned` and the lines of `status` name the switches of both hooks.

5. **"In flight" means a start event.** A DPO that Phase A marked but never started is not in flight. `next_wave.py`, `dpo_step.py` and the plan revalidation guard use the one rule.

6. **A sent-back stop is not an end.** SubagentStop hooks run in parallel. So when `require-completion-artifact` sends back a sim-agent or eval-agent, a stop event is still written. The hook then also writes a `sent_back` event with the `start_id`. `_start_ended` reads a start as ended when it has more stop events than `sent_back` events. With the hook off, or failing, one stop ends the start, and the completion check of `dpo_step` decides. The hook is a second line. A start that never stops ends only on the person's word. There is no timer: `dpo_step.py status` shows how long each start has run.

7. **Bounds.** `MAX_OPEN_STARTS` caps the open starts of the mission, over all its DPOs. `MAX_REISSUES` caps `step --reissue` for one start. `STAGE_ALLOWED_STARTS` lists the routes of another plugin that a stage agent may ask for, besides the DPO's own agents.

8. **Only the session asks.** An agent that needs an answer or a start writes `stages/<stage>/request.json` and stops. `step` turns it into an `ask` or a `start`, then starts the agent again. The planner asks nothing. It takes the default and records each open question under the plan's assumptions. Phase A decision files live under `<mission_dir>/phase-a/`, because the lifecycle write hook blocks `dpo-N/` before `init-state`.

9. **The checkpoint wait rule.** A DPO waits on another DPO's open checkpoint only when its next start is not its own decision-agent. This holds in every mode, because the checkpoint guard refuses every other start of the mission while a checkpoint is open. The guard checks a start only while the session dispatches an active mission (`dispatch_events.session_mission`), and only when the start is of a mission agent (`dispatch_events.MISSION_AGENTS`, decision 16) or carries a dispatch line. So a finished mission blocks nothing. A start with no line of another plugin's agent, or of an agent of `OUTSIDE_A_MISSION`, is not held. So `recover-agent` can run while a stopped mission waits on a checkpoint. The guard in `write-heartbeat.sh` refuses with exit 2 and the reason on stderr; the top-level `{"allow": false}` it printed before is not a form the host reads. A DPO that has ended holds no start, even with a checkpoint left open.

10. **The worker result guard is partial.** A skill route with no entry in `worker-result.json`, or no file at all, is a failed start in `_worker_failures`. The full `skill_invoke_start` event check of the design is not built. See Not done.

11. **The layer rule.** While a mission runs, `session-only-dispatch.sh` refuses an agent start from inside an agent of this plugin. `dpo-worker` may start an agent of another plugin. The refusal has 1 exception: a fixed list of parent → child pairs in `lib/dispatch_events.py`, and the rule allows a start that is on the list:
    - `dpo-worker` → `agentic-pricing-engagement-agent`;
    - `discoverer` → `discovery-scanner`.

    The reason for the list: the pricing route and the discover route each start 1 child, and that child starts no agent. So a pair on the list adds 1 layer and no agent that starts agents. A test asserts for each pair that the child starts no agent, so a later child that starts agents fails the suite. A pair that is not on the list gets the refusal. When `dpo-worker` tries to start another agent of this plugin, its message says to write the route as failed in `worker-result.json`, because the worker has no request section. The rule accepts a bare and a plugin-prefixed `agent_type` for the parent and for the child. The switch is `CC_PLUGINS_MISSION_CONTROL_SESSION_ONLY_DISPATCH_ENABLED`.

12. **Repairs to `lifecycle_runner.py`.** The loop could not reach `complete_dpo` without them:
    - the `dpos` of the execution state are keyed by id, with a fallback to the recorded `lifecycle_mode`;
    - a SKIP answer advances the stage;
    - a PARTIAL result merges its `outcome_gaps` and completes the DPO;
    - brainstorm is in the skip set;
    - the synthesis-discipline stage passes when the mission turns it off;
    - `lifecycle_dispatch_verified` is kept across the outer-loop reset.
    - `reset-to-stage --clear-lifecycle-verified`, the reset of a re-dispatch, also clears the DPO's completion flag and the `ended_at`, `result`, `reason` and `revalidation` of its entry. Without that, `step` answers `done` for a DPO the person asked to run again.

13. **The outputs gate runs under `dpo_step`.** When execute begins, `dpo_step` writes `stages.execute.entered_at`. When execute ends, it records the files that came back with `dpo_descriptor.add_outputs`: the files of `worker-result.json`, and the staging file of a workflow result. Then it calls `_check_dpo_outputs_gate`. A refusal ends the DPO with REJECT. Each agent start of the execute stage gets one line that names `dpo_descriptor.py add-outputs`. If the prompt is too long, the line moves to the context file. Two repairs come with it. The write tracker skips the loop's own files (`LOOP_FILES` in `i17_write_tracker.py`). And `materialize` drops an `outputs` item that is a name and not a file path, with a warning. This closes #4055.

14. **Deleted.** `dpo-lifecycle-agent` and the wave orchestrator. Team mode is off; its `lib/` code stays, and removing it is a separate change. A mission with `orchestration_style: team` takes the standard path, and the person sees one notice. `next_wave.py next --resume` and `next-wave-resumed.json` are retired: the stop events do their job.

15. **Resume.** `/mission-control:resume` and `/mission-control:execute --resume` run `dpo_step.py begin`, then `next_wave.py next`, then `step --reissue` for each DPO under `running` or `owed`. The `--resume` flag of the execute command stays. A compaction is not a resume: the agents still run, and `--reissue` would give each open start out again. After a compaction, `session-start.sh` tells the session to run `dpo_step.py status` and `next_wave.py next`, and to go on.

16. **Every start of this plugin carries a line.** While a mission of the session is active (status active, `dispatch_model: session`), `write-heartbeat.sh` (`line_rule`) refuses a start of a mission agent that has no dispatch line, or whose line names another mission. A mission agent is one that a mission start can carry: `dispatch_events.MISSION_AGENTS` lists them. The other agents of this plugin, such as `discovery-scanner` and the pricing engagement agent, are in `OUTSIDE_A_MISSION` with a reason, and need no line. A test puts every file in `agents/` in exactly one of the two sets. Its message names the commands that give a line. A line of no DPO must name a start of `revalidation/starts.json`, with the same stage and agent. `prepare` and `prepare-replan` write that book. So does `plan_revalidation.py line`, for the starts the session makes outside a DPO: `phase-a` (the decision-agent of Phase A), `mission-end` (synthesizer-agent and brain-contribution-agent), `reconcile` (validate-agent and its decision-agent) and `plan-audit` (plan-auditor). A test scans every start in `agents/`, `commands/` and `skills/` and needs a verdict for each. A start outside an active mission, or of an agent of another plugin, is not checked.

17. **The scripts own `execution-state.yaml`.** The file holds `revalidation.pending`, the counters, the revalidation stamps, the clock and the end of each DPO. A rewrite by a model can drop a pending decision and so release a guard. So the session never writes or edits it. `dpo_step.py begin` writes the first state from the plan when there is none, with `--workflow-delegation` when the session was started with it. The session writes one file of the mission's state, `MISSION-LEDGER.md`, with its notes of each DPO. A test scans the prompts of the session for an instruction to write the state file.

## Consequences

- A named agent of another plugin gets two layers for its own subagents.
- Each start has evidence on disk. `dpo_step.py status` shows what is out, and for how long.
- The session's context holds one short answer per step. No stage agent holds another agent's output.
- More DPOs are rejected for undeclared writes until people learn `add-outputs`.
- A worker that writes a false "done" entry in `worker-result.json` still passes, until the full event check is built.
- No timer stops a hung agent. A person must notice it.
- Missions made by 3.34.0 and earlier resume on the new path. `begin` writes the missing flags, the schema version and the clock, and leaves the old state files in place.

## Rejected

The reasons are the design's (part 1.6, part 3 and part 7).

- **`dpo_step` absorbs `next_wave`.** One command for the session. Rejected: the wave rule is a pure function with its own tests, and the loop of one DPO is a different question. One file for both would be the largest file of the plugin.
- **A layer-1 coordinator per DPO, and the session starts only the named agents it asks for.** It keeps the session's context small. Rejected: it brings back the "owed dispatch" round trip, and it keeps a prompt that can do a route's work itself.
- **Skills run in the session, not in a layer-1 worker.** A skill's agents would start on layer 1, and the skill could ask the person. Rejected: the skill's whole work would land in the session's context, and the session would do a route's work. The cost: a skill's own agents get layers 2 and 3 only.
- **Keep the lifecycle agent as a text the session reads.** Less test churn. Rejected: a file in `agents/` can be started by name, and a long procedure in the session's context is what the script replaces.
- **Read the `agents:` block of the plan at dispatch, and drop `plugin_skills_to_invoke`.** One list in place of two. Rejected for now: the worker queue, the skip list, the telemetry and ADR-038 all read the second list. That is a larger change than this decision needs.
- **Put `kind` in the plugin map.** No plan change. Rejected: the map covers only mapped plugins, so a `generic` route would have no kind.
- **Remove the layer rule for `dpo-worker` and `discoverer`, or scope it to the mission of the session.** The pricing route and the discover route would work with no list. Rejected: each then lets an own agent start any agent of this plugin, also one that starts agents. A fixed list of pairs opens only the 2 routes that need a child, and a test holds each child to no start.
- **Keep team mode.** Rejected: it starts `general-purpose` teammates and skips Phase A, the lifecycle, the hooks' DPO state and every check of the loop. It would also skip the plan revalidation of ADR-073, which must not be skippable. The session already runs the DPOs of a wave in parallel.

## Host facts

Seen in probes:

- A start uses the tool `Agent`. Its `tool_input` holds only `description`, `prompt` and `subagent_type`.
- A background start makes PostToolUse fire at launch.
- SubagentStop carries `agent_transcript_path`.
- Hook input from inside a subagent carries `agent_id` and `agent_type`.
- Nesting to layer 2 was seen.
- Two starts give two events each.
- A plugin agent has only the scoped name `<plugin>:<agent>`: at PreToolUse (`subagent_type`), at SubagentStart and SubagentStop (`agent_type`), and in hook input from inside the child (PLAN-STORY-1054, H2).
- SubagentStop does not fire for a background agent that TaskStop stops. `dpo_step.py status` shows the open start and its age, and its note names `--returned <start_id>=failed:<cause>` (PLAN-STORY-1054, H1).
- At SubagentStop, `last_assistant_message` holds the full final reply of an agent of another plugin: 15201 characters for a long report, with an agent transcript of 60729 bytes. No hook reads it (PLAN-STORY-1054, H4).

Not seen:

- A Skill call inside a subagent.
- What the host does at the depth limit.

## Not done

- The full `skill_invoke_start` check: a skill route counts as run only when an event shows the Skill call. Today the guard reads `worker-result.json` only.
- A timer for a hung start.
- The live hand tests H1 to H15 of the design.
