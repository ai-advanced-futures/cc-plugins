# Changelog

## 3.35.12

- The back-stop hook no longer watches the agents of `corporate-development`, because that plugin ships no agent now: its helpers are forked skills. The hook reads agent starts only, so it gives no warning or stop for these skills. With an older `corporate-development` that still has agents, the hook no longer warns about, or stops, a start of one of them outside the mission plan.

## 3.35.11

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - The commands of this plugin have a new form. If you copied the rules of `caller-grants.json` into your settings, copy them again. An old rule does not permit the new command.
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 3.35.10

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 3.35.9

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 3.35.8

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place.

## 3.35.7

- The plugin no longer needs `bash` or `python3` on `PATH` to find the plugins knowledge and architecture. It uses `scripts/plugin_finder.py` in place of `probe-plugin.sh` (PLAN-STORY-937). When it finds no plugin, the message names each place that it read and why that place gave no plugin. When it cannot read a place, the message says that the search is not complete, not that the plugin is not installed. The cause `no-bash` of `scripts/brain_read.py` is gone.

## 3.35.6

- The ask skill can now run only the read commands of its graph script with no question. Before, it could also run a command that writes to the graph.

## 3.35.5

- ### Security
  
  - The hooks run no program of the project. Before, a hook could run the Python of a `.venv`, a `.python-version` or a `uv.toml` of the session folder or of a folder above it, or import a `json.py` of the session folder. Now each hook starts Python in the plugin folder, also with `MISSION_CONTROL_PYTHON` and with `python3`.
  - A relative path in a hook input still names a file of the session folder.

## 3.35.4

- Security: the mission hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 3.35.3

- The back-stop hook no longer watches the agents of `jtbd-market-discovery`, because that plugin ships no agent now: its helpers are forked skills. The hook reads agent starts only, so it gives no warning or stop for these skills. With an older `jtbd-market-discovery` that still has agents, the hook no longer warns about, or stops, a start of one of them outside the mission plan.

## 3.35.2

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a system `python3` with no `pyyaml` gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` older than 3.11 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 3.35.1

- A save of a mission no longer reports `[MC-stale]` when another save writes the graph at the same time.

## 3.35.0

- The session starts every agent of a mission (ADR-072). A named agent of another plugin now runs on layer 1, so its own subagents have layers 2 and 3. Before, it ran on layer 3 and could start nothing.
- The session runs two commands: `lib/next_wave.py next` says which DPOs run now, and `lib/dpo_step.py step` says what one DPO needs: start, ask, wait, revalidate or done. `dpo_step.py status` shows each start that is out, and how long it has run.
- Each route of a plan has `kind`: `agent` or `skill`. An old plan without it gets the kind of the installed plugin. A name that is both stops Phase A and asks you to set `kind`.
- Only the session asks you a question. An agent that needs an answer writes `request.json` and stops, and the session asks.
- Two hooks write a start event and a stop event for each agent start. A DPO goes on only when both are there.
- The outputs gate (I-17) runs again. Each file that a route writes with Write or Edit inside the DPO folder must be recorded with `dpo_descriptor.py add-outputs`, or the DPO ends with REJECT. A file written by a shell command, or outside the DPO folder, is not tracked. The loop's own files do not count, and a plan output that is a name and not a path is left out with a warning (#4055).
- After each wave, the judge `mission-adapter` checks the rest of the plan against the WHY, the WHAT and the WHEN of the mission (ADR-073). It answers go on, add a gap-fill DPO, replan, or stop. You see each new plan as a difference, and choose Approve, Keep the current plan, or Abort the mission.
- Pre-flight asks once for an optional `deadline`. When the mission runs past it, or past its planned hours, you choose whether to go on.
- The drift detector is gone, and so is the quality scoring that `mission-adapter` did after each DPO. The judge after each wave does that work.
- Team mode is off. A mission set to team mode runs the standard path, and you see one notice. The session runs the DPOs of a wave in parallel.
- Resume runs `dpo_step.py begin`, then `next_wave.py next`, then `step --reissue` for each DPO that was running or owed a step. A mission started by an older version resumes on this path.
- The lifecycle agent and the wave orchestrator are deleted. The schema version moves from 3.33.0 to 3.34.0.
- While a mission runs, each start of a mission-control agent that a mission runs must carry a dispatch line, or the start hook refuses it. Discover and pricing still start their agents freely. `plan_revalidation.py line` gives the line for the starts the session makes outside a DPO, so the end of the mission waits for the last revalidation.
- The scripts own `execution-state.yaml`: `dpo_step.py begin` writes the first one, and the session writes only `MISSION-LEDGER.md`.
- After a compaction the session reads `dpo_step.py status` and `next_wave.py next` and goes on. It does not resume, because the agents it started still run.
- The guards of a mission now hold only the session that runs it. `dpo_step.py begin` records the session, so a new session in the same project can plan or run another mission while an old mission waits at a checkpoint. Run `/mission-control:resume` in the new session to take the old mission back.
- After you abort a mission with `end-mission`, no DPO owes a revalidation record, so the end of the mission is not held. `plan_revalidation.py prepare` and `record` now refuse with "the mission is ending".
- Discover runs again as the `discoverer` subagent: it may start `discovery-scanner`, and the pricing skill of a DPO may start the pricing agent. Every other start below the session is still refused. A session started with `claude --agent` counts as the session.

## 3.34.2

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 3.34.1

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Update mission-control, then reload each session.

## 3.34.0

- `/mission-control:execute` runs the mode-review checkpoint (Phase A) before each wave, in both modes and on resume. Before, the first wave always halted (ADR-071).
- Phase A writes each DPO's `descriptor.yaml` with `lib/dpo_descriptor.py materialize`. Every reader uses that one file name, and a script reader stops with an `ERROR:` line when it is missing.
- `materialize` takes every DPO the planner writes. It stops only on a bad id, or on a type, `agents` block or skill list that a reader cannot use. Any other problem is a `WARN:` line.
- A second `materialize` run writes the plan entry again and keeps only the `outputs`, and only for the same DPO. The actor that does a DPO's work adds each file it writes with `dpo_descriptor.py add-outputs`, so the I-17 gate no longer rejects each DPO for an empty list. The plan owns `outputs_allowlist`.
- `append-remediation-dpo` works on a live mission. It takes `--mission-dir`, prints the new id, and holds its lock for the whole change, so parallel appends lose nothing. A lock timeout is one `ERROR:` line.
- After each wave the session runs `lib/next_wave.py next`, which builds the next wave from the plan: a DPO runs when each DPO it depends on has ended well. A DPO behind a rejected or escalated DPO is blocked, and so is a DPO that was dispatched and wrote no completion flag. The session says so and asks the person before the Mission Summary DPO runs, which is last. `next` finds the summary by `objective`, else by `name` or `title`, else as the summary the planner injects, so an older plan runs it last too; it prints a `WARN:` line when it finds none.
- A remediation DPO names the DPO it repairs in `remediates` and does not depend on it, so it runs when that DPO ended badly. When it has ended well, the DPOs behind the repaired DPO run. `next_wave.py run-anyway` records the choice to go on without a repair.
- The dependencies of a DPO are in `depends_on`, in the planner's examples too. A plan that holds the older key `dependencies` still runs: each script reads it as `depends_on`, reads an item such as `DPO 1 (requires …)` as id 1, and `next_wave.py` prints a `WARN:` line. The first wave and each wave of team mode come from `next_wave.py next`; team mode writes the same completion flag as the lifecycle agent.
- `init-state` no longer crashes on a word risk score or on `required_inputs` objects. `explain-mode` reads a `.json` descriptor.

## 3.33.3

### Fixed

- The brain hook passes the project folders to the probe as `--project` options, so it finds the plugin version that this project installed (PLAN-STORY-832).

## 3.33.2

- The `ask` skill allows only its own read commands: `git rev-parse --show-toplevel`, and `uv run --quiet` of `scripts/brain_read.py` and `scripts/mission_graph.py`. Before, it allowed each `uv run --quiet` command. The commands and the answers do not change (STORY-152, D-10929).

## 3.33.1

- Each hook command in `hooks/hooks.json` puts the handler path in double quotes. Before, a hook failed when the path of the plugin folder held a space. The hooks do the same work as before (PLAN-STORY-828).

## 3.33.0

- `brain_read.py constraints` answers. It runs `adr.py pages --lifecycle accepted` of the `architecture` plugin (1.4.0 or later), which it finds with `probe-plugin.sh`, and gives the `id`, `title`, `lifecycle`, `description`, `summary` and `file` of each accepted ADR. It still reads no page file: `file` is the path that `adr.py` gives, made absolute, and null when it is not under the root. The causes stay honest: `no-registry` and `no-graph` when the project has no `adr` graph, `no-plugin` when the `architecture` plugin is not installed, `unavailable` when its `adr.py` has no `pages` query, `no-match` when the graph holds no accepted ADR, and `failed` with the message of `adr.py` for an error. It prints at most 60 ADRs, with `total` as the true count and `capped` true when it dropped some, and at most 300 characters of each title, description and summary (a cut text ends with `...`), because the answer goes into the context of an agent.
- The plan auditor (check 9) and the devil's advocate (step 4) judge each accepted ADR from its `title`, `description` and `summary`, and read its `file` only when those do not settle it. For a cut list, the auditor appends one `warnings` line, and the devil's advocate checks only the listed ADRs. The schema version stays 3.32.0: the prompts change, and no field read at dispatch changes.

## 3.32.0

- Mission-control has a graph of its own, `mission` (default folder `docs/missions`, ADR-069). Its page types are Run, Mission, Dpo, Decision, Lesson and Outcome. `scripts/mission_graph.py` is its save script and its only writer. It also answers the read queries `pages`, `results` and `view`.
- The plugin depends on `knowledge`. The `knowledge` plugin knows `mission-control` with `scripts/mission_graph.py` as a brain, so its general check accepts the manifest of the graph.
- A `PostToolUse` hook, `hooks/brain-hook.sh`, runs after a Write or an Edit of a file in the bundle, or after a Bash command that runs `mission_graph.py`. It runs `mission_graph.py regen`, then `mission_graph.py check`, then the general check of `knowledge`. A single read query does not start it. It is a byte copy of the hook of the other brains. The switch `CC_PLUGINS_MISSION_CONTROL_BRAIN_HOOK_ENABLED` turns it off.
- A finished mission saves itself to the `mission` graph. `brain-contribution-agent` runs `lib/mission_to_graph.py`, which reads the mission folder and writes one Mission page for each mission (found by `mission_id`, `mission-NNN-YYYYMMDDTHHMMSSZ`, from the `mission-id` file of the mission folder. The first save writes the file when it is missing, and the id then stays. A new mission in a reused folder name gets its own page. When the file is wrong or cannot be written, the save skips the mission pages with one note and exits 0), one Run page for each run (found by `run_id`), a Dpo page for each DPO (found by its mission and `dpo_index`; a rerun adds its run to the `run` list), Decision pages from the checkpoint answers, Lesson pages from the remediation register and the routing telemetry, and Outcome pages. The pages are draft pages. After it writes pages, the script runs `mission_graph.py check` and the general check of `knowledge` itself. It shows the findings with paths from the root, also when `--root` is a relative path. Its own error lines also name paths from the root. When it cannot find `knowledge`, one note says the general check did not run. Nothing in this step runs `verify-run`. A later save writes a page only when it changes the page, and a changed page is a draft again, also when a person accepted it: its `verified` entries stay as history. The line of the step counts the pages made, the pages changed, and the changed pages that were accepted before.
- The orchestrator passes the `automated` value of the run to the step, and the agent passes it to the script. Only the value `false`, in any case, writes pages. Any other value, or none, adds the pages to `brain-proposals.json` and changes no file of the graph. A proposal for the `mission` graph can have `source_dpo: null`. With `false` and no `mission` graph in the project, the script writes no file but the `mission-id` file of the mission folder, and names `/mission-control:setup`. An error of the queue build does not stop the save, and the last message of the agent gives its lines in one fixed order.
- The scrub of a title or a description takes the whole value after a secret key word and `=` or `:`: the quoted value, or every character up to the next space. It also finds the key word inside a name such as `AWS_SECRET_ACCESS_KEY` or as a key in JSON (only as the whole key or its last part, so `token_count` stays), and the password of a URL. A private-key block is replaced whole, through its END line, or to the end of the text without one. A key word followed by an ordinary word and more prose is a sentence, and stays.
- `/mission-control:setup` sets up the `mission` graph. It runs `mission_graph.py init` (or `upgrade`), which writes the bundle and the registry entry, then `mission_graph.py router`, which writes the router block into `CLAUDE.md` from `templates/claude-md-block.md`. `scripts/claude_md_router.py` is a byte copy of the router of the `knowledge` plugin.
- `/mission-control:learn <RUN ID>` confirms the pages of a run with `verify-run`. `/mission-control:learn <fact>` saves a fact with `new`, `set` or `link`. Both then run the `knowledge:checking` skill, and never report success while it returns `CHECKS: FAILED`.
- `/mission-control:learn --queue <mission dir>` decides the pending proposals of a mission, one question each, in the session of the person. A No runs `brain_proposals.py decide --status rejected`. A Yes for the `mission` graph runs `brain_proposals.py apply-mission`, which plans the pages again from the mission folder, writes the page and the pages it links to (its Mission, Run and Dpo), and then records `accepted` for the page and for each pending proposal of a page it wrote, in one write. When a person rejected one of those linked pages, it refuses with `needs-rejected` and writes nothing. For an `architecture` owner, the text tells `architecture:learn` to read the evidence file and record only a decision that the file states. A Yes for another graph calls the `learn` skill of the owner, as the owner table of the skill says, and records `accepted` only after that save succeeds. An owner with no fitting `learn`, an unknown owner, or an owner that is not installed leaves the proposal `pending`. `decided_by` is `git config user.name`, or `human`.
- `/mission-control:ask` answers from the `mission` graph: the ranked search of `brain_read.py`, which runs `kq.py` of the `knowledge` plugin, and the read queries `pages`, `results` and `view`. With no `knowledge` plugin, the ranked search gives one `SKIP:` line and the read queries still answer.
- The last report of `/mission-control:execute` names `/mission-control:learn --queue <mission dir>` as a next step when a proposal is pending.
- The README has the sections "What it reads", "What it writes", `brain-proposals.json` and "Settings". "Settings" names `MISSION_CONTROL_PYTHON` and `MISSION_CONTROL_GRAPH_PYTHON`. The marketplace entry has the tags of a brain-writer.
- The scrub also catches `password is X`, `Authorization: Basic X` and a JSON value with an escaped quote, and it keeps an ordinary word after a quoted key. Every text field of a page goes through it, `plugins` too; an output path that holds a secret is left out, and a time that is not ISO 8601 is refused. The scrub is best effort: read the pages before you commit them.
- The end of a mission reads the descriptor of a DPO as `descriptor.yaml`, `dpo-descriptor.yaml` or `dpo-descriptor.json`, and names each DPO folder with none.
- The save refuses a `--mission-dir` that is not a `.mission-` folder with an execution state inside the root, before it writes the `mission-id` file. A goal that starts with `-` saves. `init` and `upgrade` stop with one `ERROR:` line on a broken registry.
- `/mission-control:learn --queue` in a project with no mission graph says once to run `/mission-control:setup`, and leaves the `mission` proposals pending without a question.
- The planner states the rule of the code for a gate whose plugin is not installed: the gate does not run and does not block, for every `on_failure`. The prompts name only agents of plugins here or of other public marketplaces.
- This plugin version is not the plan-format schema version in `lib/schema_version.py`. That version does not change.

## 3.31.3

- At the end of a mission, `brain-contribution-agent` queues the outputs of the mission as proposals for the brains of the project, in `.mission-NNN/brain-proposals.json` (ADR-068). It runs once for each mission, after `synthesizer-agent`, and not for each DPO. It is not a lifecycle stage: the stages and the schema version do not change.
- When the project registers no graph, the step stops with one line: `Brain proposals: skipped, the project registers no graph.`
- In both modes it writes the queue only. It asks no question, calls no `learn` skill and writes to no graph. It puts one line in `mission-summary.md`: `Brain proposals: N pending in brain-proposals.json`. A person decides the proposals later, in the top-level session, with `/mission-control:learn --queue <mission dir>` (3.32.0).
- `lib/brain_proposals.py list --root <root>` gives `owner` for each proposal: the `plugin:` of the manifest of its graph, or null with a note. `lib/mission_progress_writer.py brain-proposals-line` writes the summary line. It replaces an earlier line of its own and keeps each other line that the synthesizer wrote.

## 3.31.2

- Planning reads the brains of the project, through `scripts/brain_read.py`, which writes nothing. The planner runs `find` for each topic of the goal, puts the page ids in a fourth `sources.yaml` category, `brains`, and reads at most 5 of the pages by their `file`. When a page states a decision or a constraint that a DPO must respect, the planner states it in that DPO's `context`, which the DPO worker reads, and names the page id. The discoverer writes `brains` empty.
- A DPO does not read the brains while it runs. A DPO gets the ids only when its `sources.use` names `brains`, and the synthesis dispatcher leaves them out of the paths it gives grounded synthesis, because those are read as files.
- The plan auditor and the devil's advocate run `constraints` and name each accepted ADR that the plan or the work breaks: the auditor in `warnings`, the devil's advocate as a finding with `severity: important`. Until the knowledge plugin says which ADRs are accepted, `constraints` answers "not found", and both go on as before.
- `/mission-control:pre-flight` shows the `brains` item: one line with its status and cause. `ok` when the knowledge plugin can read the registered graphs, `missing` with no `.claude/knowledge.json`, `wrong` for any other answer (for example `no-plugin` or `failed`). It never blocks a mission, and it stops the reader after 15 seconds. `lib/pre_flight.py brains --root <root>` prints it.

## 3.31.1

- Ported from the private plugin repository, at version 3.31.1. The behavior is the same, with these parts left out: the harness features (harness check, harness-aware planning, canonical promotion, harness suggestions), the `semantic-review` stage, both of which need a plugin this marketplace does not have (ADR-066), the TDD hook, the benchmark, the examples, and the user guides.
- The release data of `release.json` moves into this file and `plugin.json`.
- Dispatch reads mission-control's own plugin map (`plugin-map/plugin-map-1.0.0.json`, ADR-067) in place of the `release.json` of a target plugin. A dispatched plugin is done when its result file (or its graph run) passes the plugin-result check, not when it prints `DONE: <plugin>`.
- A stage, or the `simulate` gate, whose provider comes from a plugin that is not installed runs its native agent, and the capability map names the provider it left out (ADR-067). `lib/installed_plugins.py` decides what is installed: user-scope plugins, and project-scope plugins of the current project, less any plugin a settings file disables. A native provider is dispatched as `mission-control:<agent>`, where the source passed the file path `agents/<agent>.md`.
- Completion is the artifact (ADR-070). No agent prints or waits for a `DONE:` line. `lib/completion_artifact.py` checks the stage signal and `mission-summary.md`, a `SubagentStop` hook sends `sim-agent`, `dpo-worker` or `eval-agent` back once when its signal is missing, and the stop hook marks a mission complete from its summary.
- `tech-contracts` is a plugin here. It has a plugin-map entry, the back-stop watches its agents, and the `compliance-review` gate dispatches its `review-agent` (ADR-067).
- The back-stop does not watch `aiml:`, `data-strategy:` or `prose-authenticity:`. Those plugins ship skills that run as forked helpers, and no agent files. A `Task` dispatch to an agent of those names has nothing to match.
- A gate with no native agent drops a provider from a plugin here that is not installed; it rests on tier 3 or has no provider. A gate whose plugin is not installed, and so has no provider, does not run and does not block, whatever its `on_failure`. The orchestrator logs it as `capability_unavailable` and names it, with the plugin to install, before the first DPO and again in the closing summary (`capability_resolver.py --gates-not-run`). Every gate dispatch passes `mission_dir`, `dpo_id`, `dpo_artifacts_dir`, `artifacts_written` and `automated: true` (ADR-067 addendum).
