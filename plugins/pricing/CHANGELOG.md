# Changelog

All notable changes to the pricing plugin will be documented in this file.

The first heading is the version in `.claude-plugin/plugin.json`. A test checks that they agree.

## 1.13.19

Plugin scripts start in the plugin folder and work in the project folder.

- The commands of this plugin have a new form. If you copied the rules of `caller-grants.json` into your settings, copy them again. An old rule does not permit the new command.
- A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.13.18

Plugin scripts start in the plugin folder and work in the project folder.
A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.13.17

The plugin no longer needs `bash` or `python3` on `PATH` to find the plugins jtbd-market-discovery and competitive-intelligence. It uses `scripts/plugin_finder.py` in place of `probe-plugin.sh` (PLAN-STORY-937). When it finds no plugin, the message names each place that it read and why that place gave no plugin. When it cannot read a place, the message says that the search is not complete, not that the plugin is not installed.

## 1.13.16

The `new-offering-pricer` agent checks the numbers of its price path before it starts a skill. A dispatch with a missing number now stops with `.pricing/open-questions.json`, which has 1 question for each missing number, and ends with `DONE: pricing OPEN: .pricing/open-questions.json`. Before, such a dispatch could give a recommendation with an empty price. Add the missing numbers to the dispatch: `bargain_price` and `expensive_price` for Path B; `hours_per_task`, `hourly_cost` and `wtp_max` for an `autonomous` offering; `annual_salary`, `automation_rate` and `wtp_max` for a `fully_agentic` offering, and with an `automation_rate` below 0.8 also `hours_per_task` and `hourly_cost`.

## 1.13.15

### Fixed

- The plugin finder runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 1.13.14

### Fixed

- The `new-offering-pricer` and `pricing-auditor` agents start their skills (`price`, `package`, `audit`, `value-metric`) in the default mode when the caller also gives the new list `agent_routes` of `caller-grants.json` (8 `Skill` rules). The README names the rules. Before, the default mode refused each Skill call of the 2 agents. The `pricing-auditor` runs no `mkdir` before it writes its files (STORY-331).

## 1.13.13

### Fixed

- The plugin finds the jtbd-market-discovery and competitive-intelligence plugins that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 1.13.12

### Fixed

- Use `AskUserQuestion` for interactive pricing inputs and confirmations. Accept exact values through **Other**; automated runs still ask nothing.

## 1.13.11

- Each command hook has a switch, `CC_PLUGINS_PRICING_SESSION_START_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 1.13.10

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 1.13.9

- **fix:** The 4 agentic skills (`cost-amplifier-diagnostic`, `value-metric-tree-walk`, `pattern-selection-agentic`, `sensitivity-stress`) run their library call and write their file in a headless run in the default mode. Each skill writes an input file in `.pricing` with the Write tool and runs 1 new script (`amplifier_readout.py`, `tree_walk.py`, `pattern_selection.py`, `sensitivity_stress.py`). The script calls the library, checks the result against the Charter schema, and writes the output file. Each skill has an `allowed-tools` line with the 2 quote forms of the `Bash` rule of its script and `Edit(/.pricing/**)`, and the `tools:` line goes. Before, the 4 skills had no grant and no command for the library call, and 4 of 4 headless runs wrote no file. The 3 files of 1 project folder have 1 `engagement_id`. The `pattern-selection-agentic` text now gives the output that its schema accepts (`pattern_id`, `acv_band`, `rationale`). The `sensitivity-stress` file has the 6 keys of `S1S5Result`, and the text no longer names a schema file that does not exist. A number that is not finite in an input file gives 1 error line (STORY-325).
- **fix:** `pricing:price` and the `new-offering-pricer` agent do the Campbell check in the run and do not call the `value-metric` skill with the Skill tool, because the `price` skill has no grant for it and the default mode refuses the call.
- **fix:** The `agentic-pricing-strategist` agent says that each skill writes its own file, and it starts the tree walk skill again for step 3b N.5, so the script sets the confidence for the new `bounded_vs_unbounded`.
- **feat:** `caller-grants.json` has a new list `skill_routes` (14 rules) and the README has the same list: the rules that a caller gives with `--allowedTools` so that the strategist agent route and a prompt with no slash reach each of the 4 skills in a headless run. The `grants` list of the runner route does not change.

## 1.13.8

- **fix:** A headless `pricing:price` run in the default mode reads no plugin file outside its skill folder. The skill gets the plugin version from the new command `result_name.py version`, and the values of `config/defaults.json` from the new command `pricing_calculator.py defaults`. `allowed-tools` of `price` has `Read(//**/agents/new-offering-pricer.md)` for the rules of the result file. A refused `version` call stops the run with `BLOCKED: result_name.py version: <reason>`. Before, the 3 reads were refused, and the run wrote no result file and used rates from the skill text. ADR-001 of the plugin says that only the command-line entry of the calculator reads the config file. The new test `test_plugin_file_read.py` lists each plugin file that a skill names outside its folder, and the 4 agentic skills hold an entry with a reason until STORY-325 (STORY-321).

## 1.13.7

- **fix:** The skills `audit`, `package` and `value-metric` have 2 `Bash` rules for `brain_read.py` (the path in double quotes, and with no quotes), and their procedure files say how to write the call: `<git root>` from `git rev-parse --show-toplevel` run on its own, and 1 command with no `$(...)`, shell variable, pipe or second command. Each of the 3 skills names the plugin root in a line of its `SKILL.md`. Before, each standalone run had 2 refused `brain_read.py` calls and went on with no jtbd or competitor data. `value-metric/SKILL.md` names `brain_read.py outcomes`, the call that its procedure file runs (STORY-290).

## 1.13.6

- **fix:** The skills `audit`, `package`, `price` and `value-metric` name their procedure file as `${CLAUDE_SKILL_DIR}/<file>` and have a `Read` grant for that one file. Before, a run with `claude -p` in the default mode refused the `Read` of the procedure file, and the skill went on with no procedure file (STORY-280).

## 1.13.5

- Each skill names each script that it runs in its Bash grant (`scripts/<file> *`). Before, the grant `scripts/*` also permitted `uv run` of a file outside the scripts folder through a path with `..`, also a file of the project (STORY-283).

## 1.13.4

- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 1.13.3

- The skills `audit`, `package` and `value-metric` have the grant `Edit(/.pricing/**)`, because each of them writes a file in the output folder. The test `tests/unit/test_output_grant.py` now looks for the path `.pricing/` in each skill, and not for the word `Write` (STORY-168, found in the review of PR 1103).

## 1.13.2

- The file `caller-grants.json` and a block in the README name the grants that the session which dispatches `price-runner` must give: the 3 scripts, the output folder, the plugin files, and the answers file. `tests/unit/test_caller_grants.py` checks the list (STORY-168).
- The `price` skill has the grant `Edit(/.pricing/**)`, so a run can write its output folder.

## 1.13.1

- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).

## 1.13.0

- Pricing reads the jtbd graph and the competitive-intelligence graph. The new script `scripts/brain_read.py` has the operations `wtp`, `outcomes`, `moats` and `status`. It calls the save script of the writer plugin and reads the JSON that it prints. It reads no page file, and it never runs a save script that the opened project holds. A writer plugin that is installed only in the project folder (`.claude/plugins/<name>`) is not found (STORY-90, ADR-011).
- The Path A gate reads the run that `inputs_from` names with `brain_read.py wtp --run-id --case`. A person's run takes the newest run that holds a willingness to pay and asks the person to confirm it. A price cites a snapshot that `wtp --out` writes under `.pricing/`.
- When a graph is not there, pricing shows a plain message and goes on with no input (Path B, or no moat context). The gap texts are `jtbd run_id or case not in the jtbd graph` and `jtbd graph missing or unreadable`.
- The session-start hook runs `brain_read.py status`. It prints a note only for a graph that holds usable data.
- The reads of the value-metric and package skills, the auditor, and the moats step use `brain_read.py`. The files that the writer plugins wrote before the graphs are not read any more. The script that found the newest jtbd result is removed.
- New file `scripts/probe-plugin.sh`, a copy of the file in the other plugins.
- `automated: true` skips only a question. A run of `/pricing:price` with no block still runs `brain_read.py wtp` (Step 2) and `brain_read.py moats` (Step 5), also when the inputs already give the competitors. A live run showed that a skill with `automated: true` ran neither call.

## 1.12.2

- The `run-id` form of `scripts/result_name.py` and the `run_id` of a file name use the `_RUN_ID` pattern of the result-file checker: 4 to 64 of a-z, 0-9 and `-`, with a-z or 0-9 first and last. A value such as `Run_1`, `ab` or `a..b` now exits 2, as the checker refuses it (STORY-164). The command part keeps the plain-name rule.
- A new test compares the pattern of the script with the pattern of the checker, and compares the answers of the 2 for 5 values.

## 1.12.1

- A person's run of pricing states no confirmation that the person did not give. The session-start hook only says that a jtbd result exists. A confirmation in a dispatch prompt changes nothing: the pricer reads the file, names it in its reply, and uses Path B (STORY-171).
- The pricer run as itself writes no result file. Only a run of `pricing:price` writes one.

## 1.12.0

- The pricing commands quote `run_id` and the JSON arguments. The pricer checks the `run_id` as the runner does, and `price-runner.md` quotes the plugin path. Each JSON argument has the rule to write each `'` as `'\''` (STORY-160).
- The session-start hook says that a jtbd result exists. It prints no file name.
- When the calculator cannot run, the run stops. It computes no figure, writes no price file, writes the result file with the gap `Pricing calculator`, and ends with `BLOCKED: pricing calculator <function>: <reason>`. The old rule to work the figure out by hand is gone (STORY-157).
- A new script finds the newest jtbd result in the main conversation. A dispatched agent reads only the file that `inputs_from` or the new dispatch field `jtbd_result` names, and lists no folder. It takes `jtbd_result` only as a plain name in that folder, with no `..`; else it records a gap and uses Path B.

## 1.11.0

- This plugin now lives in the marketplace `cc-plugins`. It ports the private plugin at version 1.10.1.
- The agents run without a person. Only the skills ask questions. When an agent has no value for a required input, it writes `.pricing/open-questions.json` and ends with `DONE: pricing OPEN: .pricing/open-questions.json`.
- Scripts run with `uv run`. Each script holds its own list of packages.
- The files that the plugin needs from the old repository root now live in the plugin: the schemas in `schemas/agentic-pricing/`, the vocabulary checker in `vocabulary_linter/`, and the result-file check in `tests/support/`.
- The plugin writes no handoff file for another system. Each agent writes its own files in `.pricing/`.
- The agents and skills pass `/prompt:revise`: 0 findings and 222 instructions in the 16 files (before the review: 234 instructions and 39 findings).

## v1.6.0 — 2026-05-30

- **Charter §17 publication gate.** New `pricing/lib/charter_publication_gate.py` scanner and a test that runs in CI. Forbidden patterns: `multiplicative score`, `pricing power index`, `pricing risk index`, `single numeric pricing risk` (literal, not case-sensitive).
- **`check42-allow:` directive.** A match on the same line or the line before is allowed when the directive gives a reason. A directive with no reason is a violation. A 4-step parser handles trailing comment-close markers (`-->`, `*/`, `"""`).
- **ADR-008.** 8 numbered decisions: the gate belongs to the pricing plugin, the parser for Contract A, and why the patterns are long.
- **Charter v1.1.0 to v1.2.0.** New §17, a clearer §15.1, and a §15.5 entry for v1.2.0.
- **pyproject.toml.** A test (`test_pricing_v1_6_0_lockstep`) checks that the version in `pyproject.toml` agrees with `plugin.json`.
- `test_charter_contracts.py` expects 8 schemas. `CHARTER_MATRIX` has `amplifier-telemetry-input`, as Charter v1.1.0 says.
