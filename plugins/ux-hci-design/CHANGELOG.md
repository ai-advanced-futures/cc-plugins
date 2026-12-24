# Changelog

This file records the changes of the ux-hci-design plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). The version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 1.10.21 - 2026-12-24

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.10.20 - 2026-12-24

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again. `ingest` needs the real folder of the run and the real `pages.json`, and the `.ux-artifacts` folder with its lock file must be real too: it stops and names the first one that is not. The output folder is a path with no `..`.

## 1.10.19 - 2026-12-24

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.10.18 - 2026-12-24

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place.

## 1.10.17 - 2026-12-24

- `/ux-hci-design:setup` no longer needs `bash` or `python3` on `PATH` to find the knowledge plugin, and the save of the design tokens no longer needs `bash` or `python3` on `PATH` to find the system-design plugin. It uses `scripts/plugin_finder.py` in place of `probe-plugin.sh` (PLAN-STORY-937). The setup starts `uv` in the folder of the plugin, so it runs no Python of your project. When it finds no plugin, the message names each place that it read and why that place gave no plugin. When it cannot read a place, the message says that the search is not complete, not that the plugin is not installed.

## 1.10.16 - 2026-12-23

- The ask skill can now run only the read commands of its graph script with no question. Before, it could also run a command that writes to the graph. 1 exception stays: `view --out` can save 1 file in the `inputs` folder of a run. `view --out` now stops with exit 2 when the `output_dir` of the Run page is outside the project, is empty or is in the graph. To continue, correct `output_dir` in that page.

## 1.10.15 - 2026-12-23

- Security: the ux-hci-design hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 1.10.14 - 2026-12-12

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a system `python3` with no `pyyaml` gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` older than 3.11 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 1.10.13 - 2026-12-10

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 1.10.12 - 2026-12-08

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Update ux-hci-design, then reload each session.

## 1.10.11 - 2026-12-07

### Changed

- ux-design, learn and setup give each command of `ux_graph.py` in full, so they work in zsh and with a git root that has a space (PLAN-STORY-891).
- The brain hook now runs after each save command of these skills. When a page of the UX brain has an error, the save command reports it with the page and the rule. Correct the page, then run the command again.

## 1.10.10 - 2026-12-06

### Security

- `verify` and `verify-run` stop with exit 2 when the login after `human:` ends in `[bot]` or `-bot` (letter case ignored). This also stops a person whose real login ends in `-bot`: such a person cannot confirm a page with these commands. This is a known limit of this release (STORY-423, issue 1839). What you change: a person confirms with the login of their own GitHub account.
- `verify` and `verify-run` stop with exit 2 in a team session, when `SOFA_SESSION_NAME`, `SOFA_GITHUB_APP` or `SOFA_STATE_DB` is set. What you change: a person runs `/ux-hci-design:learn` in their own session.
- Step 1 of `learn` also runs `gh api user --jq .type`. It stops before `verify-run` when the login ends in `[bot]` or the type is not `User`. What you change: run `learn` in your own session, logged in to `gh` as a person.
- The guard stops an honest mistake. It is not a security boundary: a caller that removes the 3 keys, or a resumed team session, can still write `human:<person>`.

## 1.10.9 - 2026-12-05

### Fixed

- The plugin finds the knowledge and system-design plugins that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 1.10.8 - 2026-12-05

### Fixed

- The `ask` skill allows only its own read commands: `git rev-parse --show-toplevel` and `ux_graph.py`, and no `Bash(uv run *)`. It finds linked pages with `grep -F` on `links.tsv`, and writes the git root in single quotes (STORY-152, D-10579).

## 1.10.7 - 2026-12-05

### Changed

- The brain hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/<save script>-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-18)

## 1.10.3 - 2026-12-04

### Fixed

- Use `AskUserQuestion` for interactive learn questions and accept a login through **Other**. Unattended callers return missing input without waiting.

## 1.10.2 - 2026-12-04

- Each command hook has a switch, `CC_PLUGINS_UX_HCI_DESIGN_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 1.10.1 - 2026-12-03

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 1.10.0 - 2026-12-03

- `docs/AGENTS.md` moves its evidence detail into `docs/AGENTS-evidence.md`. No behavior changes.

## 1.9.0 - 2026-11-15

- Use `knowledge:ask` as the normal evidence reader before domain page reads. Requires knowledge 2.0.0 or later; the manifest dependency remains `knowledge` because it has no version floor field. The shared reader takes a question only and searches local registered graphs. No plugin-specific ponder is added.
- Keep typed lists, findings, behavior results, diagram and journey links, and exact run files.
- Known single read queries leave the brain hook without regeneration; write commands retain regeneration and both checks.
- Live checks and speed or cost measurements remain separate; offline tests do not establish a performance gain.

## 1.8.0 - 2026-11-11

STORY-371.

- The 8 agents of `agents/` (`accessibility-reviewer`, `ai-hci-reviewer`, `usability-reviewer`, `ux-artifact-generator`, `ux-concept-designer`, `ux-evaluator`, `ux-prototype-builder`, `ux-researcher`) are now forked helper skills in `skills/<name>/SKILL.md`, and the agent files are removed. An `Agent` call with `subagent_type` `ux-hci-design:<name>` finds no agent now. Only `ux-design` starts the helpers.
- `ux-design` starts each helper with the `Skill` tool. In an interactive session, each helper runs in the foreground, so the person approves no write of a helper and no `ux_graph.py` command. Before this change, each `Agent` call ran in the background in an interactive session with fork mode on (the default). No setting of fork mode is necessary.
- The 3 reviewers of the test phase run one after the other, so the test phase takes longer.
- Each helper names each tool that it does not need (`disallowed-tools`, not `Edit`: the grant `Edit(/.ux-artifacts/**)` already limits `Write` and `Edit` to `.ux-artifacts/`), and has its own grants. Claude Code 2.1.322 still shows those tools to a forked helper, so the permission mode is the real limit (a call outside the grants is refused in `-p`, and asked in an interactive session). The deny list holds 7 names that the first list missed (`SendToProject`, `SendToProjectContext`, `CrossSessionMessage`, `ArtifactCheck`, `ListMcpResourcesTool`, `ReadMcpResourceTool`, `ReadMcpResourceDirTool`) and `EndConversation` (issue 1654).

## 1.7.1 - 2026-11-11

- The README section "Grants for a `-p` caller" says that a `-p` run can need the 4 rules, in a build that refuses a `Skill` call. It said that a `-p` run needs them. Claude Code 2.1.322 refused 0 calls with the 4 rules and without them (the verifier of PR 1665).
- The first sentence of "The behavior save" in the skill `learn` says that the save runs when the first `--check-prd` run exits 1 and 1 line or more is `missing` or `different`. Before, it said only "exits 1", and Step 2b item 2 starts the save only for a missing or different line.

## 1.7.0 - 2026-11-11

STORY-244 (FEATURE-31): the skill `learn` saves the behavior results of a run into the PRD and the design tokens into the system design.

- New Step 2b in the skill `learn`. After it confirms a run, it runs `ux_graph.py behavior --run <RUN ID> --check-prd`. For each result that is `missing` or `different`, it invokes the skill `product:learn` 1 time with the argument `experience` and 8 rules for the message. Then it runs the check again and shows each line that is not `present` or `rejected`. `ux-hci-design` writes no PRD page itself (ADR-0006).
- Step 2b starts the save only when 1 line or more is `missing` or `different`. When the check exits 1 with only `error` or `extra` lines, it shows them and says "Repair or remove the PRD pages that these lines name." Rule 2 of the message gives the `resource` as `ux-hci-design:<path>`, and the `<path>` starts with `/`, so the saved value is the value that `--check-prd` reads.
- Step 2b runs `ux_graph.py tokens --run <RUN ID> --save` for a project with a `system-design` entry. Step 4 checks the graph `system-design` after a write.
- Each missing graph gives 1 line. A project with a `prd` entry and no `system-design` entry gets the new line "The design tokens are in the UX brain. To add them to the system design, run /system-design:setup first." The skill `ux-design` says a line only when the skill `learn` did not run in the run.
- When the plugin `product` is not installed, Step 2b says how to install it. `ux-hci-design` still lists only `knowledge` in `dependencies`.
- The README lists the grants of a `-p` caller: `Skill(product:learn)`, `Skill(product:learn *)`, `Skill(knowledge:checking)` and `Skill(knowledge:checking *)`.
- Each item of the list of `ux_graph.py behavior` has 3 new keys: `brain_type`, `pattern_kind` and `hash`. The skill `learn` uses them to find the brain page of an item and to write the `hash` into the `sources` entry.
- `ux_graph.py behavior --check-prd` prints the new line `error <path>: <reason>` for a PRD page that it cannot read, and exits 1.
- The C4 diagram names the save of Step 2b.

## 1.6.7 - 2026-11-11

STORY-212.

- The schema `evaluation-report-schema.json` checks the form of each `finding_id` in a `findings` list inside `evaluation.framework_details`, with the pattern of `evaluation.findings` (`^[A-Z]+-\d+$`). Each other key and shape there stays valid. Before this change, `check_output.py` gave 0 errors for a report with an id such as `A11Y-003` there.
- The example `examples/consumer-web-app/evaluation/evaluation-report.json` has `WCAG-3` where it had `A11Y-003`.

## 1.6.6 - 2026-11-11

STORY-369.

- `ux-design` gives each phase agent the `output_dir` `<project>/.ux-artifacts` (a reviewer: `<project>/.ux-artifacts/reviews/<reviewer>`). The choice of another folder, in the text since 1.6.1, is removed, also when the request names one.
- `ux-design` does not pass an order to write, copy or export a file outside `.ux-artifacts/` to an agent, and does not do it in the main conversation. It says "This plugin writes only in .ux-artifacts/, so it did not write <the file>.", goes on with the phase, and says the line again in its last message. Before this change, the main conversation tried the writes (3 of 3 live runs), and Claude Code refused each call.

## 1.6.5 - 2026-11-11

STORY-370.

- `remove-questions` holds the folder open from the check to the delete, and deletes the file relative to the open folder. A swap of the folder for a link after the check does not change which file it deletes (the security review of PR 1562).
- `remove-questions` refuses each link in the output path below the project root, also a link `.ux-artifacts -> docs` after a save through it wrote `docs/pages.json`. The line names the link and its target, for example `.ux-artifacts is a link to docs: remove the file yourself`. A link to a folder outside the root, or to nothing, keeps exit 2 and its line, and the line now names the link.
- A path with `..` below the root exits 2.
- On a system where Python has no `dir_fd` for `open`, `stat` and `unlink` (Windows), the command refuses each link but deletes the file by its path, so a swap between the check and the delete is not stopped there.

## 1.6.4 - 2026-11-11

STORY-366.

- `remove-questions` removes the file only in a folder of a run: a folder with the name `.ux-artifacts`, or a folder that holds the `pages.json` of a run. For another folder, such as `docs/`, or a link `.ux-artifacts -> docs`, it removes nothing, exits 1, and names the folder (issue 1478).
- In a run with no person, the skill `ux-design` reads the open-questions file of an agent, removes it, and goes on with the defaults of the agent. It starts the agent 1 more time only when the agent wrote no output file. Its last message names the agents and gives each question. Before this change, the test phase stopped at the questions of the reviewers, and the files stayed.
- Before the first dispatch of each phase, the skill `ux-design` reads the open-questions file, and removes it only when it exists, because the file is from an earlier run.

## 1.6.3 - 2026-11-11

STORY-358.

- `ux-prototype-builder` writes only in `output_dir`, and only its output files: `wireframes.json`, `interaction_patterns.json`, `user_flows.mmd`, and the open-questions file when it needs an answer. It makes each file with the `Write` tool, because it has no tool that runs a script, so a helper script or a probe file does nothing. A write outside `.ux-artifacts/` makes no file, because the grants of the skill `ux-design` approve no write outside `.ux-artifacts/`. Before this change, the agent wrote a helper script outside the project in 2 of 55 dispatches, and each of those writes was refused.
- New test `tests/unit/test_builder_writes.py` (5 tests): the 3 sentences, the place of the paragraph, the 3 files that the save reads, the tools of the agent, and the 1 write rule of the skill.

## 1.6.2 - 2026-11-10

STORY-343.

- `ux_graph.py remove-questions <output_dir> [--reviewer <reviewer>]` removes the `open-questions.md` file of the run, or of 1 reviewer, and no other file. The skill `ux-design` runs it after it asks the questions of an agent, and before it starts the agent again. The grant of `ux_graph.py` approves it. Before this change, the skill ran `rm`, which no rule approves, so a run with no person stopped at that step: 2 of 3 test phase runs of the PR 1420 verifier stopped before the evaluator.
- The command refuses a folder outside the project, a reviewer that is not 1 of the 3 reviewers, a symbolic link, and a folder with the name of the file.

## 1.6.1 - 2026-11-10

STORY-333, STORY-336 and STORY-338 (the follow-ups of STORY-257).

- `ux_graph.py ingest` refuses a text that the general check reads as a link to a page: a text that starts with `/` and holds `.md`, a text in the form `<graph>:/<path>`, a Markdown link to a `.md` target, and a `<graph>:/<path>.md` in a longer text. It writes 1 `UX-link` line for each such text, with the file and the field, and exits 1 before the lock. It removes no file and changes no page. Before this change, the save removed the files and left a `K-link` error in the brain (STORY-333).
- Before each dispatch, the skill `ux-design` gets each input file from the brain with `view latest`, also when `pages.json` of this run does not list the file. Such a file is input only. The skill says that it can come from a draft run, and starts the agent without it when the brain does not hold it (STORY-336).
- The skill `ux-design` starts each agent in the foreground with `run_in_background: false`, and says what to do when Claude Code still starts one in the background (STORY-338).
- The skill `ux-design` lets a phase agent write its files in `.ux-artifacts/` and read its method and schema files (`Edit(/.ux-artifacts/**)`, `Read(//**/ux-hci-design/**/skills/**)`, `Read(//**/ux-hci-design/**/schemas/**)`). Before this change, a run in the default permission mode with no person refused each of these calls, so the phase saved nothing.
- The agents `ux-researcher`, `ux-artifact-generator`, `ux-concept-designer` and `ux-prototype-builder` write no such text, and the agent `ux-evaluator` gives the true reason of its rule: the save refuses a file with such a text.
- `uxlib/ingest.py` has a correct docstring for a new run, and a test of `test_ingest.py` that could not fail now checks the places of the first run.

## 1.6.0 - 2026-11-10

Part B of STORY-257: the skills and the write flow of the brain.

- Behavior change: after a save, `.ux-artifacts/` holds no output file. The save removes each file that it read, and `ux_graph.py view` prints the file again. If a save does not run ("No brain now"), the plain files stay.
- New skills `setup`, `learn` and `ask`. `setup` asks if git keeps the brain, makes the bundle, writes the router block in `CLAUDE.md`, and offers to save an earlier `.ux-artifacts/`. It needs the plugin `knowledge` 1.6.0 or later.
- The skill `ux-design` asks the git question before the first save (3 answers; a run with no person keeps the brain out of git and says so), runs `ingest` after each phase, runs `view --out` before each dispatch, asks "Learn these results?" at the end, and names `/product:setup` when the project has no PRD graph.
- New hook `hooks/brain-hook.sh` runs `ux_graph.py regen`, `ux_graph.py check` and `knowledge.py check` after a write. New router template `templates/claude-md-block.md`, and the copies `scripts/claude_md_router.py` and `scripts/probe-plugin.sh`.
- Text fixes: `user_flow.mmd` is `user_flows.mmd` in the agent `ux-prototype-builder`; ADR-002 names the real place of the Track 3 output, `implementation_handoff` of `research_findings.json`.
- The readers of `research_findings.json` (the skills `define` and `jtbd-bridge`, the agent `ux-artifact-generator`) name the research findings of the `inputs` list.
- `ux_graph.py upgrade` takes `--git yes|no`. Without it the first git answer stays. The skill `setup` passes the new answer, so "Run /ux-hci-design:setup to change this" works, and the exclude file of the clone follows the answer. The option works only for a folder that holds the `manifest.md` of this brain, because a cloned repository can set the folder in the registry (issue 1370). When the answer changes to "out of git", `setup` counts the files that git still tracks and names `git rm -r --cached`. A `setup` run with no person keeps the answer of an existing entry.
- A new run (`ingest --new-run`) makes its own Evaluation, EvalFinding, Journey and other pages, in each phase of the run, not only in the first. The later phases of the new run use only the places that an earlier phase of the same run saved, and `pages.json` holds only the places of the new run. Only the Persona, Screen, Concept and InteractionRule pages are reused across runs, found by key. `init --git no` prints the line "The UX brain is in docs/ux-hci-design/, and git does not keep it."
- `ux_graph.py ingest` joins the run of `pages.json` only while that run is a draft, and a run that a person confirmed keeps its status. The option `--new-run` starts a new Run page. The skill `ux-design` passes it on the first `ingest` of each run of the skill, so a second run is not joined to the first.
- The agent `ux-evaluator` writes no path that ends in `.md` in the report, because the brain check read such a path as a link and gave `K-link` errors in a live run.
- The live test `test_live_port.py` reads the report through `ux_graph.py view latest evaluation_report.json`.

## 1.5.0 - 2026-11-10

Part A of STORY-257: the save code and the schema of the brain. No skill calls the code yet (part B).

- `plugin.json` lists the plugin `knowledge` as a dependency. The plugin needs Claude Code 2.1.110 or later.
- New script `scripts/ux_graph.py` with the modules in `scripts/uxlib/`: `init` (with `--git yes|no`), `ingest`, `view`, `pages`, `behavior`, `check`, and the other save commands of a brain. It makes no network call.
- `init --git no` writes `"git": false` to the registry entry and adds the folder to `info/exclude` of the clone, so git does not keep it.
- `ingest` saves the output files of one phase as pages in `docs/ux-hci-design/`. After the checks pass, it removes the plain files that it read. A failed check changes no page and removes no file. A `.mmd` file is kept as the text of a Diagram page; its line ends become new lines.
- New LinkML schema `schema/ux-hci-design.yaml` for the 14 page types, with the generated `ux-hci-design.schema.json` and `ux-hci-design.slots.json`. `scripts/gen-schema.sh` makes them again.
- New schema `schemas/outputs/research-findings-schema.json` for `research_findings.json`.
- `requirements-dev.txt` needs `linkml`, `linkml-runtime` and `pyyaml` (pinned).

## 1.4.0 - 2026-11-06

- `ux-evaluator` and the skill `ux-evaluate` name the schema `schemas/outputs/evaluation-report-schema.json` and tell the agent to read it before it writes the report. The dispatch of the evaluator has the field `schema_file`.
- The report examples of the 2 files, and the 3 example reports in `examples/`, agree with the schema. The evaluator writes `severity` as `critical`, `major`, `moderate` or `minor`, `priority` as the normalized level, and the tag `provisional` for a finding that rests on an assumption.
- New script `scripts/check_output.py FILE --schema NAME`: it prints 1 line for each schema error. The skill `ux-design` runs it after the evaluator (Step 3) and starts the evaluator 1 more time with the error lines; the skill `ux-evaluate` runs it after a report that it writes itself. A report with errors is not called complete. The check needs `uv`.
- `requirements-dev.txt` needs `jsonschema>=4.17.0`.

## 1.3.2 - 2026-11-06

This version closes the 7 follow-up items of the port review (STORY-136).

- The skill `ux-design` and the skill `prd-bridge` name 1 PRD format, a PRD Markdown file. The skill `prd-bridge` maps it to its JSON structure.
- The skill `ux-design` deletes `<output_dir>/open-questions.md` (also the file of a reviewer) after it asks the questions, so an old file does not start the same questions again. The delete is 1 `rm -f --` command with 1 path, and the person approves it.
- The script `detect_context.py` writes `project_context.has_ai_features` (true when `ai_intensity` is not `none`), and the schema `project-context-schema.json` has this optional key. The skill `ux-design` and the agent `ux-evaluator` say where the key is. Before this version a saved config had no `has_ai_features`, so the skill did not start `ai-hci-reviewer`. To fix a config that version 1.3.1 or earlier saved, run `scripts/detect_context.py --save` again, or add `has_ai_features: true` to it.
- `docs/AGENTS.md` names the file `mental_models.mmd` (it was `mental_model.json`).
- The script `detect_context.py` prints `/ux-hci-design:ux-design` (it printed `/ux-design`).
- `docs/SCHEMAS.md` says 31 Level A criteria (it said 32).
- When a config has no `has_ai_features` key, the skill `ux-design` does not start `ai-hci-reviewer` and tells the person in 1 line.
- The skill `accessibility-audit` and the agent `accessibility-reviewer` say 31 Level A criteria and 55 total at AA, the counts of the schema (they said 25 and 49).
- 3 tests no longer pass when their file scan is empty: `test_no_text_of_the_source_repository_stack_remains`, `test_schema_and_skill_paths_start_with_the_plugin_root_variable` and `test_actual_schemas`.

## 1.3.1 - 2026-11-06

- The skill `ux-design` runs the reviewers in the foreground, waits for each of them, and checks each findings file before it starts `ux-evaluator`.
- Each reviewer writes `<output_dir>/reviews/<reviewer>/findings.json` with the list under the key `findings` (the usability reviewer used another key before).
- `ux-evaluator` stops with `MISSING_REVIEW: <reviewer> <path>` and writes no report when a findings file is missing. The skill shows the line and stops.

## 1.3.0 - 2026-11-05

This version is the port of the plugin to the cc-plugins marketplace (STORY-73).

### Changed

- Each skill name is now the name of its folder. The plugin adds the prefix, so the commands are `/ux-hci-design:<skill>`. The fields `invocation`, `invocation_legacy`, and `version` are removed from the skill files.
- The skill `evaluate` is now `ux-evaluate`. The marketplace has another plugin with a skill `evaluate`.
- The skill `ux-design` asks its questions with AskUserQuestion. It starts each agent as `ux-hci-design:<agent>` with the fields `project_context`, `inputs`, `output_dir`, and `method_file`. An agent writes its open questions to `<output_dir>/open-questions.md` and the skill asks them.
- No agent has the tool Agent, because Claude Code ignores a type list inside `Agent(...)` in an agent file. The skill `ux-design` starts the reviewers `accessibility-reviewer`, `usability-reviewer`, and `ai-hci-reviewer` in the main conversation, each with its `method_file`. Then it starts `ux-evaluator`, which merges their findings. Only `ux-prototype-builder` has the tool Skill, for the optional plugin tailwind-plus.
- Each path to a schema or a skill in an agent or a skill file starts with `${CLAUDE_PLUGIN_ROOT}/`.
- The plugin `tailwind-plus` is optional. It is a paid plugin and is not in this marketplace. Without it, the agents use the fallback `raw_tailwind_fallback`.
- The tests are in `tests/unit/` only. The tests find no silent skip. The new file `tests/unit/test_port_rules.py` pins the rules of the port. The file `requirements-dev.txt` replaces `requirements.txt`.
- All documents are in ASD-STE100 Simplified Technical English. The text of the root `SKILL.md` is now in the README.

### Removed

- The file `.claude-plugin/release.json` and each mention of the mission-control system.
- Each mention of the `firework` plugin and of `plan-execution`.
- The root `SKILL.md`, the build plan, the build report, and the design document from before the build.

### Added

- The file `NOTICE` with the MIT License of the original plugin.

## Versions before the port

The versions 1.0.0 to 1.2.0 came before the port. They are in commit `c2a329f` of a private repository, the source of this plugin. This file does not repeat them.
