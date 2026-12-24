# mission-control

Runs a goal as a mission. The plugin finds the plugins that fit the goal, plans the work as DPOs (duration, pathway, outcome), runs each DPO through a checked lifecycle, and writes a summary. A mission is done when its goal is met, not when its steps are done.

Needs `uv` ([install it](https://docs.astral.sh/uv/)). The agents and the skills run each Python script with `uv run`, which installs the packages that the script names in its header.

## How a mission runs

The top-level session starts every agent of a mission (ADR-072). The host allows three layers below the session. So a named agent of another plugin starts on layer 1, and layers 2 and 3 are free for its own subagents.

| Layer | Actor | Starts what |
|---|---|---|
| 0 | The session. It follows `commands/execute.md`, then Phase A and Phase B of `agents/orchestrator.md`. | Every agent of the mission. It asks every question. |
| 1 | A stage agent of this plugin: `mission-control:brainstorm-agent`, `mission-control:planner`, `mission-control:sim-agent`, `mission-control:eval-agent`, `mission-control:dod-generator`, `mission-control:discoverer`, `mission-control:discovery-scanner`, `mission-control:decision-agent`, `mission-control:mission-adapter`, `mission-control:plan-auditor`, `mission-control:synthesizer-agent`, `mission-control:brain-contribution-agent`, `mission-control:dpo-dispatcher` | Nothing. |
| 1 | A named agent of another plugin: a route of kind `agent` | Its own subagents, on layers 2 and 3. |
| 1 | `mission-control:dpo-worker`: it runs the skill routes of a DPO, or does the work of a planned native DPO | Nothing by its own choice. A skill that it runs can start agents on layer 2. |
| 2, 3 | The subagents of a named agent or of a skill | Their own work. |

Two commands split the loop. The session runs them and does what they print.

- `lib/next_wave.py next` says which DPOs run now. It also lists the DPOs that are `running`, the DPOs that are `owed` a step, and the DPOs whose wave must be revalidated.
- `lib/dpo_step.py step` says what one DPO needs now: `start`, `ask`, `wait`, `revalidate` or `done`. The session starts each agent in `starts`, then calls `step` again. `dpo_step.py begin` marks the mission once. `dpo_step.py status` shows each start that is out, and its age.

**The kind of a route.** Each item of `plugin_skills_to_invoke` has `kind`: `agent` or `skill`. The kind picks the tool. The session starts an agent with the Agent tool, and `dpo-worker` runs a skill with the Skill tool. Phase A checks each kind against the installed plugins with `lib/route_kind.py check`, and checks the depth setting with `route_kind.py layers`. A route of an old plan with no `kind` gets the kind of the installed plugin. A route that is both an agent and a skill stops Phase A until the plan sets `kind`. A DPO that names no route runs only when the plan marks it native.

**Questions.** Only the session asks. A stage agent that needs an answer, or an agent start, writes `dpo-N/stages/<stage>/request.json` and stops. `step` turns the file into a question or a start. Then it starts the stage agent again, and the agent reads the answer.

**Evidence of a start and of its end.** Each prompt that `step` gives starts with one `mc-dispatch:` line. The `PostToolUse` hook writes a `start` event for each start that launched. The `SubagentStop` hook writes a `stop` event with the same `start_id`. Both go to `dpo-N/subagent-events.jsonl`. `step` accepts a return only when both events are there. A start that never stops ends only on the person's word.

**The layer rule.** While a mission runs, the `session-only-dispatch` hook refuses an agent start from inside an agent of this plugin. `dpo-worker` may start an agent of another plugin, because a skill may need one. Its switch is in the list of hook switches below.

**The outputs record.** A route records each file it writes with `lib/dpo_descriptor.py add-outputs`. `step` also records the result file of each `block` run, the files that `worker-result.json` names, and the record of a workflow result. Then the I-17 gate runs. A tracked write in the DPO folder that is not recorded, and is not a file of the loop, ends the DPO with REJECT.

**Plan revalidation (ADR-073).** After each wave, the session runs `lib/plan_revalidation.py prepare`, starts the judge `mission-control:mission-adapter`, and runs `record`. The judge checks the rest of the plan against the WHY, the WHAT and the WHEN of the mission. It answers PROCEED, GAP_FILL, REPLAN or ABORT. The script computes the time numbers, and the judge never does. A new plan and an abort need a person in interactive and in yolo mode. Three guards hold the next DPO until the record exists.

**The deadline.** Pre-flight asks once for an optional date. It writes the `deadline` key of `pre-flight.yaml`. The WHEN check compares the projected hours with it, and with the plan hours that `begin` froze.

**Team mode is off.** A discovery with `orchestration_style: team` takes the standard path, and the person sees one notice. The session runs the DPOs of a wave in parallel.

**Resume.** `/mission-control:resume` and `/mission-control:execute --resume` run `dpo_step.py begin`, then `next_wave.py next`, then `step --reissue` for each DPO under `running` or `owed`. A start that was out when the session stopped is given again as a new attempt.

## What it reads

Planning reads the brains of the project (the graphs in `.claude/knowledge.json`, read through the `knowledge` plugin). Examples are the `adr` graph of `architecture` and the graph of `knowledge`. The planner searches the brains for each topic of the goal and names, in a DPO's `context`, each page whose decision or constraint the DPO must respect. It reads at most 5 of the pages it finds. `scripts/brain_read.py` does each search and writes nothing. It runs `kq.py` of the `knowledge` plugin.

The plan auditor and the devil's advocate also check against the accepted ADRs. They run `brain_read.py constraints`, which calls `adr.py pages` of the `architecture` plugin (1.4.0 or later) and gives the id, title, description, register summary and file of each accepted ADR. With no `adr` graph, no `architecture` plugin, or an `architecture` plugin with no `pages` query (cause `unavailable`), the answer says so, and both agents go on. `/mission-control:pre-flight` shows the `brains` item: `ok`, `missing` or `wrong`, with its cause. It never blocks. A DPO does not read the brains while it runs.

`/mission-control:ask` answers a question from the `mission` graph. Its ranked search runs `scripts/brain_read.py`. When the `knowledge` plugin is not there, the ranked search gives one `SKIP:` line, and the exact read queries of `mission_graph.py` still answer.

## What it writes

Mission-control has one graph of its own, `mission` (default folder `docs/missions`, ADR-069). Its page types are Run, Mission, Dpo, Decision, Lesson and Outcome. `scripts/mission_graph.py` is its only writer. The plugin depends on `knowledge`, which runs the general check of the graph: the checks that every brain shares. `/mission-control:setup` makes the graph: its folder, its entry in `.claude/knowledge.json`, and a short block in `CLAUDE.md` that tells Claude where the graph is.

After a Write or an Edit of a file in the folder of the graph, the hook `hooks/brain-hook.sh` runs `mission_graph.py regen`, then `mission_graph.py check`, then the general check of `knowledge`. The hook does not start after a command of this plugin, so the save script and the learn skill run the checks themselves. On an error, the hook shows the finding to Claude. It does not undo the change.

At the end of a mission, `brain-contribution-agent` runs two steps. It asks no question.

1. It builds the queue of proposals, `.mission-NNN/brain-proposals.json` (see below).
2. It saves the mission to the `mission` graph with `lib/mission_to_graph.py`.

The save makes one Mission page for each mission, one Run page for each run, a Dpo page for each DPO, and the Decision, Lesson and Outcome pages of the run. The orchestrator passes the `automated` value of the run. With `false` (an interactive run), the script writes the pages as draft pages, and a person accepts the run later with `/mission-control:learn <RUN ID>`. That command makes the Run page and each page of the run `stable`. The Mission page stays `draft`, because a later run can change it. A later save writes a page only when the page changes. A changed page is a draft again, even when a person accepted it. With any other value of `automated`, the pages go to `brain-proposals.json` and no file of the graph changes.

After it writes pages, the script runs `mission_graph.py check` and the general check of `knowledge` itself. Each finding names its file by its path in the project. When it cannot find `knowledge`, one note says the general check did not run. With `false` and no `mission` graph in the project, the script writes no file but the `mission-id` file of the mission folder, and names `/mission-control:setup`, which sets the graph up.

Mission-control writes no page of the graph of another plugin (ADR-068).

### The files of a running mission

In `.mission-NNN/`:

- `revalidation/`: the input file of each judge run, its record `after-<ids>.json`, and `log.jsonl`. The judge also writes `mission-assessment.md` in the mission folder, for the person.
- `dpo-N/starts.json`: each start that `step` gave out, and how it came back.
- `dpo-N/subagent-events.jsonl`: the `start` and `stop` events that the hooks write.
- `dpo-N/stages/<stage>/worker-result.json`: what `dpo-worker` ran, and the files it wrote.
- `dpo-N/descriptor.yaml`: the plan entry of the DPO, and its recorded `outputs`.

### `brain-proposals.json`

At the end of a mission, `brain-contribution-agent` queues the outputs of the mission as proposals for the brains, in `.mission-NNN/brain-proposals.json`. In both modes it writes this queue, and `mission-summary.md` gets the line `Brain proposals: N pending in brain-proposals.json`. When the project registers no graph, the agent skips the build of the queue. The schema is `schemas/brain-proposals.schema.yaml`.

- The type of a DPO picks the brain of its outputs. An `architecture` DPO proposes an ADR for the `adr` graph. A `research`, `analysis`, `synthesis`, `cataloging` or `strategy` DPO proposes a Synthesis page for the `knowledge` graph. The table is in [docs/brain-mapping.md](docs/brain-mapping.md).
- An output makes no proposal when the project has no graph of that brain, when the file is gone or is not a `.md` file, or when it is a page of a graph already. A note says why.
- In an automated run, the pages of the `mission` graph are proposals too.
- Each proposal has a title, a one-line description, and the paths of its evidence. It never holds the body of an output. In a proposal and on a page of the `mission` graph, secrets, home paths and email addresses become `[secret]`, `[path]` and `[email]`. The scrub is best effort: a pattern list cannot know every secret. Read the pages before you commit them.
- Each proposal starts as `pending`. A new build keeps each decision.

A person decides each proposal later, in the top-level session, and the `learn` skill of the plugin that owns the graph writes an accepted one. The person runs `/mission-control:learn --queue <mission dir>` for that. It asks one question for each pending proposal: Yes, No or Later. A Yes for the `mission` graph writes the page, and the pages it links to, as `draft` with `lib/brain_proposals.py apply-mission`. The person then accepts the run with `/mission-control:learn <RUN ID>`. A Yes for another graph calls the `learn` skill of its owner, for example `architecture:learn` or `knowledge:learn`. A proposal stays `pending` when its owner has no fitting `learn` skill or is not installed: [skills/learn/SKILL.md](skills/learn/SKILL.md) lists those owners. Each decision is written into the file with the name of the person.

## Settings

The agents and the skills always run a script with `uv run`, so `uv` is required. Two variables pick the Python for the other runs:

- `MISSION_CONTROL_PYTHON`: the Python for each run that a hook starts, and for a script of this plugin that another script of this plugin starts. A hook starts it in the folder of this plugin, not in the folder of the session.
- `MISSION_CONTROL_GRAPH_PYTHON`: the Python for a script of the `knowledge` plugin that a script of this plugin starts.

When a variable is not set, these runs use `uv run`, or `python3` when `uv` is not there.

## Commands

| Command | What it does |
|---|---|
| `/mission-control:start` | Starts a new mission. It is another name for `pre-flight`. |
| `/mission-control:pre-flight` | Checks for an active mission and asks for a clear goal before a new mission opens. |
| `/mission-control:discover` | Asks for your preferences and finds the plugins that can reach the goal. |
| `/mission-control:plan` | Makes the plan from the discovery result. |
| `/mission-control:execute` | Runs the plan: calls the plugins, checks each outcome, and tracks progress. |
| `/mission-control:validate` | Finds DPOs that the state file and the disk disagree on, and fixes the state file. |
| `/mission-control:resume` | Continues an active mission where it stopped. |
| `/mission-control:recover` | Finds mission drift and grounds the session in the goal again. |
| `/mission-control:cleanup` | Finds broken mission state and archives stale missions. |
| `/mission-control:setup` | Sets up the `mission` graph: its folder, its entry in `.claude/knowledge.json`, and a short block in `CLAUDE.md`. |
| `/mission-control:learn` | Confirms the pages of a run, saves a fact, or, with `--queue <mission dir>`, decides the brain proposals of a mission. |
| `/mission-control:ask` | Answers a question from the `mission` graph and cites each page. |

## Hook switches

Each hook has one switch. All switches are on by default. Set a switch to `0` to turn its hook off.

- `CC_PLUGINS_MISSION_CONTROL_MISSION_DETECT_ENABLED`: the `UserPromptSubmit` hook that looks for mission wording in your prompt.
- `CC_PLUGINS_MISSION_CONTROL_SESSION_START_ENABLED`: the `SessionStart` hook that reports active missions.
- `CC_PLUGINS_MISSION_CONTROL_I17_SESSION_START_MARKER_ENABLED`: the `SessionStart` hook that records the I-17 hook marker.
- `CC_PLUGINS_MISSION_CONTROL_SESSION_ONLY_DISPATCH_ENABLED`: the `PreToolUse` hook that refuses an agent start from inside an agent of this plugin while a mission runs (ADR-072).
- `CC_PLUGINS_MISSION_CONTROL_WRITE_HEARTBEAT_ENABLED`: the `PreToolUse` hook that records a heartbeat when a task starts.
- `CC_PLUGINS_MISSION_CONTROL_PRETOOL_BACK_STOP_ENABLED`: the `PreToolUse` hook that checks direct dispatch.
- `CC_PLUGINS_MISSION_CONTROL_ENFORCE_LIFECYCLE_STATE_ENABLED`: the lifecycle check, used by the `PreToolUse` and `PostToolUse` events.
- `CC_PLUGINS_MISSION_CONTROL_WRITE_CHECKPOINT_ENABLED`: the `PostToolUse` hook that checks the state file after a write.
- `CC_PLUGINS_MISSION_CONTROL_I17_WRITE_TRACKER_ENABLED`: the `PostToolUse` hook that records each write and edit for the I-17 tracker.
- `CC_PLUGINS_MISSION_CONTROL_PRE_COMPACT_ENABLED`: the `PreCompact` hook that saves mission state before compaction.
- `CC_PLUGINS_MISSION_CONTROL_RECORD_SUBAGENT_START_ENABLED`: the `PostToolUse` hook that records each agent start that launched (ADR-072).
- `CC_PLUGINS_MISSION_CONTROL_RECORD_SUBAGENT_STOP_ENABLED`: the `SubagentStop` hook that records the stop of each agent start (ADR-072).
- `CC_PLUGINS_MISSION_CONTROL_REQUIRE_COMPLETION_ARTIFACT_ENABLED`: set it to `0` to turn off the `SubagentStop` hook that sends `sim-agent` or `eval-agent` back once when its stage signal is missing (ADR-070).
- `CC_PLUGINS_MISSION_CONTROL_STOP_HANDLER_ENABLED`: the `Stop` hook that checks the mission is complete.
- `CC_PLUGINS_MISSION_CONTROL_BRAIN_HOOK_ENABLED`: the `PostToolUse` hook that runs `regen` and the 2 checks of the `mission` graph after a change to the graph.

## Grants that a caller must give

A run that another session starts gets no permission from the tools list of this plugin. In the default mode, Claude Code refuses each call that no rule of the session allows. The session that starts a mission must give these grants. `<plugin root>` is the absolute path of the install folder of this plugin, so a rule has 2 slashes, for example `Read(//srv/plugins/mission-control/**)`. Each `Bash` rule names 1 script, in the form that the agents run it. The list does not cover the inline Python calls (`python -I -c`) or the `find` calls of the agents, so a headless caller must give its own rules for them or accept that those steps are refused. A rule for either allows any code or any file search. `caller-grants.json` holds the same list.

<!-- caller-grants:start -->
```
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/agentic_pricing_engagement_emitter.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/brain_read.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/cleanup_missions.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/mission_graph.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/brain_proposals.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/capability_resolver.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/completion_artifact.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/consolidation_detector.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/consolidation_merger.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/dod_severity.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/dpo_descriptor.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/dpo_step.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/get_dpo_gates.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/installed_plugins.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/lifecycle_router.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/lifecycle_runner.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/mission_claude_md_writer.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/mission_history_writer.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/mission_progress_writer.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/mission_to_graph.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/next_wave.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/plan_pattern_validator.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/plan_revalidation.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/pre_flight.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/remediation_check.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/route_kind.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/scan_cli.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/second_pass_scorer.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/synthesis_discipline_rollup.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/lib/workflow_eligibility.py*)
Edit(/.mission-*/**)
Read(/<plugin root>/**)
```
<!-- caller-grants:end -->

A session that starts a skill of this plugin with the Skill tool gives these rules. A slash command needs none. `caller-grants.json` holds the same list as `skill_routes`.

<!-- skill-routes:start -->
```
Skill(mission-control:agentic-pricing-engagement)
Skill(mission-control:agentic-pricing-engagement *)
Skill(mission-control:ask)
Skill(mission-control:ask *)
Skill(mission-control:cleanup)
Skill(mission-control:cleanup *)
Skill(mission-control:discover)
Skill(mission-control:discover *)
Skill(mission-control:explain-dpo)
Skill(mission-control:explain-dpo *)
Skill(mission-control:execute)
Skill(mission-control:execute *)
Skill(mission-control:learn)
Skill(mission-control:learn *)
Skill(mission-control:plan)
Skill(mission-control:plan *)
Skill(mission-control:pre-flight)
Skill(mission-control:pre-flight *)
Skill(mission-control:recover)
Skill(mission-control:recover *)
Skill(mission-control:resume)
Skill(mission-control:resume *)
Skill(mission-control:setup)
Skill(mission-control:setup *)
Skill(mission-control:start)
Skill(mission-control:start *)
Skill(mission-control:validate)
Skill(mission-control:validate *)
```
<!-- skill-routes:end -->

## Install the mission-control statusline

The statusline shows the active mission and its current DPO stage in the Claude Code status bar. When no mission runs, it shows nothing. It works on macOS and Linux only (POSIX shell).

The script is `${CLAUDE_PLUGIN_ROOT}/hooks-handlers/mission-statusline.sh`. Settings do not expand `${CLAUDE_PLUGIN_ROOT}`, so put the full path of the installed plugin in its place. Add this to your `settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "/full/path/to/mission-control/hooks-handlers/mission-statusline.sh"
  }
}
```

Restart Claude Code.

## Port

This plugin was ported from the private plugin repository, at version 3.31.1. The port left out the features that need a plugin this marketplace does not have (the harness features and the `semantic-review` stage), the TDD hook, the benchmark, the examples, and the user guides. The [porting inventory](docs/porting-inventory.md) lists each file, and [ADR-066](docs/adr/ADR-066-port-to-cc-plugins.md) gives the reasons.
