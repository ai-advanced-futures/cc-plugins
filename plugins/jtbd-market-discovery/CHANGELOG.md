# Changelog

## 1.12.43

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - The commands of this plugin have a new form. If you copied the rules of `caller-grants.json` into your settings, copy them again. An old rule does not permit the new command.
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.12.42

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 1.12.41

- Plugin scripts start in the plugin folder and work in the project folder.
  The router command of `/jtbd-market-discovery:setup` has a new form.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.12.40

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place. When the bundle folder is the project root, this holds for the full project: put the real file or folder in place, or move the bundle to a folder below the root.

## 1.12.39

- Removed `scripts/jtbdlib/knowledge_client.py`, because no code used it (PLAN-STORY-937). No command changes.

## 1.12.38

- The ask skill can now run only the read commands of its graph script with no question. Before, it could also run a command that writes to the graph. It can run only 1 `git rev-parse` command, the one that finds the root of the project.

## 1.12.37

- Security: the jtbd hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 1.12.36

- When no person can answer, `jtbd-market-discovery:learn` asks no question about a GitHub issue and opens no issue. When the run wrote a Report entry, the skill ends its last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change.

## 1.12.35

- A survey file with a rating below 1 or above 10 (for example `0`, `11` or `1e308`) now stops `run_phase_6.py --input` with exit 1 and 1 line. The line names the column, the need, the value and the range 1 to 10. Before, phase 6 gave a wrong or empty score with no message. A refused run writes no `--out` file, and a file that is already there keeps its bytes. This stop is for a survey file that you give to `--input` with no adapter. A survey that goes through `survey_adapter.py` stops there first. To use the survey, correct the named rating, or change the scale of the column, in the survey file, and answer refine. A rating that is not a whole number, such as 7.5, is in range.

## 1.12.34

- A survey with a rating below 1 (for example a 0-to-5 or a 0-to-10 scale, or a blank that the export wrote as `0`) now stops `survey_adapter.py apply` with exit 1 and 1 line. The line names the source column, the need and the value, and gives the rescale: `x × 0.8 + 1` for 0 to 5 (it gives 1 to 5), `x × 0.9 + 1` for 0 to 10 (it gives 1 to 10). Before, the adapter wrote a value such as `-1.25` with no message, and phase 6 gave wrong scores. A rating above the top of its scale (for example `11` on a 1-to-10 scale) stops it the same way. A refused `apply` writes no file. `propose` shows the same line as a warning in the column map. `discover` writes the line to `execution-log.md`, gives estimated scores, and shows the line at the checkpoint. To use the survey, change the scale of the named column, or correct the named rating, in the survey file, and answer refine.

## 1.12.33

- A survey file with a blank, NaN or infinite rating, or a rating that is text, now stops `run_phase_6.py` with 1 line that names the column and the need. Before, phase 6 gave scores with a gap and no message.
  Phase 6 then shows that line and says that the scores are estimates. To use the survey, correct the named rating in the survey file and answer refine.
  A score of about 1.8e302 or more now gets a category, not `nan`.

## 1.12.32

- ### Fixed
  
  - The plugin writes its session files more safely. The content of the files does not change.

## 1.12.31

- ### Fixed
  
  - `discover`: a refine at the checkpoint of phase 1 or phase 2 changes only the parts that you name, for example the person who does the job or 1 job step. The run no longer writes the job statement, the trigger, the situations or the other steps again. When your change makes another part doubtful, the checkpoint names that part and keeps its text.

## 1.12.30

- ### Fixed
  
  - A refine at the checkpoint of phase 4 of `/jtbd-market-discovery:discover` changes only the estimates that you name. The run starts no helper for it. The new command `jtbd_state.py refine-p4` writes the new values to `p4.json` and calculates the costs again. Before, the helper started again and could also change the error rate, the frequency or the minutes.
  - When you refine an estimate and give no value, the run changes nothing and asks for the value.

## 1.12.29

- A typed `/jtbd-market-discovery:discover continue` now applies a change that you typed in the chat before it. The run starts the same phase again with your change, and stops at the same checkpoint. Before, the run could go on with the old result.

## 1.12.28

- `run_phase_6.py --categories` stops with 1 error line and the exit code 1 when a score is not a finite number, for example `Infinity` or `1e999`, and `p6.json` does not change. Before, such a need got the category `nan` and no count in `distribution`. If `p6.json` has such a score, correct the score and run the command again.
  - When the command cannot write the file, it leaves no `p6.json.part` in the session folder.

## 1.12.27

- Phase 6 sets the category of each need from its score with a script, so the same scores always give the same categories. Before, with no survey, the model wrote the category, and the texts gave it different cuts. The cuts are 15 or more "Severely Underserved", 12 or more "Underserved", 10 or more "Appropriately Served", and less than 10 "Overserved".
  - `run_phase_6.py --categories '<session_dir>/p6.json'` is new. `discover` runs it after the helper, with a survey and with no survey. It changes no score.
  - A score on a cut always gets the higher category. Before, a score of 15.0 could get "Underserved" because of a rounding error.
  - The texts, the templates and the example of the plugin give the same 4 cuts and the same 4 labels.

## 1.12.26

- Phase 4 now uses the labor rate and the cost of 1 error that you give. Before, the helper could write its own estimates to `p4.json`, and phase 7 then calculated with different numbers. `p4.json` has 2 new keys, `effort_baseline.hourly_rate_source` and `error_baseline.cost_per_error_source`. Each one says where the number comes from: `person`, `recommended` for a default that you accepted, or `estimate`. When you give no figure, the helper makes its estimates as before.

## 1.12.25

- The README now says that `/jtbd-market-discovery:discover continue` needs no new allow rule. After Esc at a checkpoint of `discover`, a reply can tell you to add one to your settings. Do not add it.

## 1.12.24

- When you close the question of a `discover` checkpoint with Esc and then type a plain reply, the run now replies with the command to type more often. Before, the run often called a script, a helper or a write that Claude Code refused or asked you to permit. In the permission mode `acceptEdits`, a plain `continue` can still make the run go on by itself and pass the checkpoint, so type `/jtbd-market-discovery:discover continue`.

## 1.12.23

- Two sentences of the `discover` skill said that each phase has a helper. They now say "each phase that has a helper", because the skill does phase 5 itself. The steps of the run do not change.

## 1.12.22

- The README and the architecture diagram now say that phase 5, the survey design, has no helper. The `discover` skill does that phase itself. The behavior does not change.

## 1.12.21

- When you type a plain reply such as `continue` at a checkpoint of `discover`, the run now replies only with the command to type. It starts no script and no helper, and it does not save the reply to a file. The command `/jtbd-market-discovery:discover continue` reads your reply from the conversation. Before, the run could ask for a permission or call a script that Claude Code refused.

## 1.12.20

- ### Fixed
  - Phase 4 calculates its costs with the same formulas in the phase 4 skill and in `effort-quantifier`. The old text of the skill added the labor cost of 1 month to the error cost of 1 execution. The old text of the helper multiplied by 365 (or 52, or 12) a second time, because `frequency.numeric` of `p4.json` is already the number of executions in 1 year.
  - `time_baseline.total_minutes` of `p4.json` is the time of all people in 1 execution, not the elapsed time. The labor cost does not multiply by `people_involved` again. A risk cost of 1 execution still goes into the total cost.

## 1.12.19

- `write-run` finds the step of a need when its step text starts with the step number and ends with the full title of that step, for example `1 - Check the invoice` or `4 PLAN: Check the invoice`. Before, such a text stopped the run with "names no step of p2.json", and the run wrote no graph page.

## 1.12.18

- The `p4.json` example of the skill `phase-4-time-task-analysis` has `effort_baseline.hourly_rate` and `error_baseline.cost_per_error`, the 2 keys that phase 7 reads, and the other keys that phase 4 writes.

## 1.12.17

- The 9 helpers of `discover` are forked skills, and the plugin has no `agents/` folder (D-1064). The skill starts each helper with the `Skill` tool, so a helper runs in the foreground in an interactive session too, and the next script of the skill starts only when the helper is done. A helper cannot run a command, start another helper or use a web tool. A setting or a script that names an agent such as `jtbd-market-discovery:job-identifier` in the `Agent` tool must use the `Skill` tool with the same name. When a run stops at a checkpoint and its turn is over, type `/jtbd-market-discovery:discover continue` to go on: a plain reply in the chat is saved, but it starts no phase.

## 1.12.16

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a system `python3` with no `pyyaml` gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` older than 3.11 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 1.12.15

- Phase 7 uses the estimates of Phase 4 when nobody gave a value: `labor_rate` is `effort_baseline.hourly_rate` of `p4.json`, and `average_error_cost` is `error_baseline.cost_per_error`. The source of each is `model`, and the result file gives no default marker for it. A value of a person still wins. When `p4.json` has no number more than 0, the default (75 or 50) stays, with the source `default`. So the customer value of a run with no answer can be different from the value of an earlier run (STORY-310).
- `run_phase_7.py` has the option `--p4`. It refuses a `model` value that is not the estimate, and a `default` for an input that has an estimate.
- New stop: `write-run` stops on a session whose `p7.json` has `labor_rate` or `average_error_cost` as a default (or with no source) while its `p4.json` has an estimate. This can occur for a session of an earlier version whose pages are not written yet. A `wtp-check` whose input session is in this state, with no pages yet, stops too. It writes no page, and its message names the session folder, the input and the estimate. Run `/jtbd-market-discovery:discover` again to make a new session. For a `wtp-check`, run `/jtbd-market-discovery:wtp-check` again after that.

## 1.12.14

Security: only a person confirms a run (STORY-309).
- `verify-run` stops with exit 2 when the login after `human:` ends in `[bot]` or `-bot`, letter case ignored. A person whose real login ends in `-bot` is also refused: this is a known limit.
- `verify-run` stops with exit 2 in a team session, when `SOFA_SESSION_NAME`, `SOFA_GITHUB_APP` or `SOFA_STATE_DB` has a value. A person runs `/jtbd-market-discovery:learn` in their own session.
- When `gh` is signed in as a GitHub App, the learn skill asks the person for the login, and does not pass the `[bot]` login on.

## 1.12.13

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 1.12.12

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Update jtbd-market-discovery, then reload each session.

## 1.12.11

### Fixed

- The usage example of `scripts/wtp_validator.py` and the WTP example of `skills/phase-8-segmentation/segmentation-methods.md` accept a null `validated_wtp_range`. Before, the first failed with a `TypeError` and the second printed `$None` (STORY-237 follow-up).

## 1.12.10

### Fixed

- The WTP check gives no validated range when the survey interval (clean median ±10%) and the value-economics interval (10%-30% of the EVC) do not overlap. `validated_wtp_range` is `null`, 1 warning names the 2 intervals, and the recommendation gives no range. Before, the check gave a range whose low value was more than its high value, for example `[2160, 443]`, also on a check that passed. The summary CSV of `export_wtp_report` has empty `validated_wtp_min` and `validated_wtp_max` cells for such a run (STORY-237, D-10904).

## 1.12.9

### Fixed

- The plugin finds the knowledge plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 1.12.8

### Changed

- The brain hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/<save script>-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-18)

## 1.12.7

### Changed

- A discover run with no survey now scores each opportunity on 2 parts, ODI and financial: a segment with no measured size (`size_percent` `null` or missing, or no segment) does not count as 0 any more. Each row of `composite-scores.json` gets `segment_basis` (`measured` or `unknown`). With `unknown`, `segment_score` is `null`, and the composite is `(ODI × 0.40 + Financial × 0.35) / 0.75`. The `method` of each `opportunity_score` result says that the rank uses 2 parts. The composite scores of such a run do not compare with the scores of older runs (STORY-293, D-10594).

## 1.12.5

### Fixed

- Each scored Outcome page of a discover run gets its opportunity category again. The phase 6 helpers write the category under `category`, with 1 of the 4 labels `Overserved`, `Appropriately Served`, `Underserved` or `Severely Underserved`. `write-run` also reads the old keys `level` and `status` and maps the old values (for example `extremely_underserved` becomes `Severely Underserved`). An unknown value gives a warning, and the page has no category (STORY-292).

## 1.12.3

### Fixed

- Use `AskUserQuestion` for interactive discovery, price checks, and learn questions, including numbers and login input through **Other**. Automated runs still ask nothing.

## 1.12.2

- Each command hook has a switch, `CC_PLUGINS_JTBD_MARKET_DISCOVERY_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 1.12.1

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 1.12.0

- Use `knowledge:ask` as the normal evidence reader before domain page reads. Requires knowledge 2.0.0 or later; the manifest dependency remains `knowledge` because it has no version floor field. The shared reader takes a question only and searches local registered graphs. No plugin-specific ponder is added.
- Add typed pages filters for Segment.top_outcomes and WtpValidation.segment. Keep latest scores, run comparisons, and default-dependent results in the jtbd graph.
- Known single read queries leave the brain hook without regeneration; write commands retain regeneration and both checks.
- Live checks and speed or cost measurements remain separate; offline tests do not establish a performance gain.

## 1.11.10

- **fix:** the skills `discover` and `wtp-check` grant `Edit(/.jtbd-market-discovery/**)` in place of `Write`, so a plugin run writes files with the file tools only in `.jtbd-market-discovery/`, and each other file tool write asks. Before, the bare `Write` let a route write any path in the project with no question. The skills `learn` and `quick-validate` keep `Write`, and the bare `Skill` of the 2 routes stays (issue 1598, STORY-378).

## 1.11.9

- **fix:** a very long whole number (about 310 digits or more) in an EVC input gives 1 line that names the field, with exit 1 and no file. This holds for `run_phase_7.py` and for `write-run`. Before, `float()` of the number raised `OverflowError`, and the run ended with a traceback. `is_default` compares the number with `==` and calls no `float()`, and `_number` of `run_phase_7.py` says `<field> is too large for a number`.

## 1.11.8

- **fix:** `write-run` finds the step of a need whose `step` text is a number, a space and text, with no mark after the number (for example `7 Reconcile invoice details with order and receipt records`). The text must agree with the title of that step: one is the start of the other, and the shorter one ends at the end of a word. A text with a number and other text (for example `9 hours to check each invoice`) names no step. Before, a run with this form ended with `GRAPH: FAILED 1 ERROR: the need 'N001' names no step of p2.json` and wrote no page (STORY-320).

## 1.11.7

- **fix:** Phase 7 uses the default of an assumption when nobody gave a value, and takes no rate from `p4.json`. `run_phase_7.py` refuses an assumption that is marked `default` and does not have the default value, and `write-run` stops on a `p7.json` or a `customer_value` result with that fault. Before, a run could use an estimate of Phase 4 (for example a labor rate of 35.5) and name it a default rate in the result file (STORY-287).

## 1.11.6

- Each skill names each script that it runs in its Bash grant (`scripts/<file> *`). Before, the grant `scripts/*` also permitted `uv run` of a file outside the scripts folder through a path with `..`, also a file of the project (STORY-283).

## 1.11.5

- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 1.11.4

- `setup`, `learn` and `ask` grant only the commands of their steps: the graph script and the router script by their paths, `git rev-parse`, and the `gh` commands of `learn`. `setup` had the whole shell, and `learn` and `ask` had each program that `uv run` can start. `ask` runs no `knowledge.py` command and has no `Agent` grant, because `knowledge:ask` runs them under its own grant (STORY-263, #1044).
- The router command of `setup` is on 1 line, with the template path and the router path in no quotes, because the grants name them with no quotes. The grant of the `sed` part names the default folder `docs/jtbd`: a `setup` with another folder asks the person to approve that command. A `Read` grant of the template lets `sed` take it on standard input, also in an install, where the plugin folder has a version folder.

## 1.11.3

- `write-run` gives a score to each scored need of `p6.json`. It reads each list of `p6.json` whose items have a need and a score field. Before, it read 6 fixed keys, and an agent run that gave its full list as `scored`, `all_scored_needs` or `additional_high_opportunity_needs` got a score on the Outcome pages of its top list only. When 2 lists give a field of the same need, the value of the later list is kept. The shapes of `opportunity-scorer` and `phase-6-opportunity-scoring` give the full list as `scored` (STORY-288).

## 1.11.2

- `setup` gives the template of the router block to `sed` on standard input. Before, the `sed` command named the template file, and Claude Code refused it as an edit of a sensitive file, because the file is in a loaded plugin. So setup made the graph and wrote no router block (STORY-261).

## 1.11.1

- `composite_scorer.py` reads `opportunity_score` from each opportunity of `p6.json`, and `odi_score` when `opportunity_score` is absent. Before, the agent `opportunity-scorer` wrote `odi_score`, so the ODI part (40%) of the composite score was 0 in each real run, and no error showed. `write-run` reads the same two keys for the score of an Outcome page (STORY-279).
- The `p6.json` examples of `opportunity-scorer`, `phase-6-opportunity-scoring`, `quick-validate`, `phase-10-output-integration` and `output-assembler` give `opportunity_score`. The `final-output.json` example of the README gives `odi_score_normalized` (STORY-279).

## 1.11.0

The plugin writes no old output file. The graph in `docs/jtbd/` is the only output of a run (STORY-113, D-056).

- The 4 files `customer-needs.json`, `opportunity-scores.json`, `evc-analysis.json` and `wtp-validation.json` at the top of `.jtbd-market-discovery/` are not written any more. The agent `output-assembler` has the section `## No file beside the graph` in place of `## Promised files`, and the skill `discover` names the graph as its output.
- The result file is `result.json` in the session folder, and not a file in `.jtbd-market-discovery/results/`. It is a state file of the session: the save code reads it, and it stays. A resumed run writes `result-2.json`, then `result-3.json`.
- `jtbd_state.py place-result` has the option `--session-dir`. With it, the command writes `result.json` (or the next number) in that folder. With no option, for a halt before a session folder, it writes the halt file in `.jtbd-market-discovery/` with the name that `result_name.py` gives, and it removes the draft that is in that folder.
- `write-run` with no `--session-dir` removes a result file when the file is at the top of `.jtbd-market-discovery/` and the write is clean. It prints `removed <path>`. After a failed write, the file stays. A result file in another place is never removed.
- `write-run` reads the upstream result file of a `wtp-check` run from the session folder of that run: `result.json`, `result-2.json`, and so on, in number order, and the last file that matches. It does not read `results/` any more. A discover session of an earlier version has its file in `results/`: the `wtp-check` of such a session stops with `no result file of the discover run ... is in its session folder`. Run discover again, or move that file into the session as `result.json`.
- The files of an earlier version (the `results/` folder and the 4 root files) are not removed and not read. A person can delete them.
- The conformance copy `tests/plugin_result_conformance.py` checks for the file name `result.json` in place of the folder `.jtbd-market-discovery/results/`.

## 1.10.5

- `learn`, Step 6, shows the full issue body in a fenced block after the first yes. It then asks a second question that says the repository `ai-advanced-futures/cc-plugins` is public. It opens the issue only after a yes to the second question, because the first yes is to the offer and not to the text (STORY-264).

## 1.10.4

- `write-run` reads a step text that starts with its number, in the forms "7. Check ...", "7) Check ...", "7: Check ..." and "Step 7: Check ...". The text after the number is matched to a step title first. The number is the last choice, so a text that equals a title wins over a different number. A need that names no step still stops the run. Before, each saved live session with such a need (`v1111-disc-0001`, `close-assistant-0001`, `s168-jtbd-0001`) stopped with "names no step of p2.json" (STORY-278).
- `write-run` writes the graph of a `wtp-check` with no upstream run. When the run has no Segment page and reads no input run, the WtpValidation page has no `segment` link, and `write-run` prints 1 warning for each segment. An input run that has Segment pages and no page of the segment name still stops the run (STORY-278).
- The `segment` link of a WtpValidation page is not required: `schema/jtbd.yaml`, `schema/jtbd.schema.json` and `REQUIRED_LINKS` change. `write-run` runs `upgrade` first, so the manifest of a graph that an older version made takes the new list (STORY-278).

## 1.10.2

- `jtbd_graph.py set` and `new --set` keep a value that YAML reads as a date or a time as the text that the person gave. Before, `set RUN-01 finished_at=2026-11-06T22:21:48Z` exited 1, because the schema wants a string, so the Run page got no `finished_at` and `verify-run` refused it (STORY-186).
- `learn`, Step 3, sets `finished_at` of a quick validation from `date` and confirms the run. It names the form of the `run` field and the schema file that lists the fields of each type (STORY-186).

## 1.10.1

- The file `caller-grants.json` and a block in the README name the grants that the session which starts a plugin run must give: the 9 scripts, the output folder, the plugin files, and the answers file. `tests/unit/test_caller_grants.py` checks the list (STORY-168).
- The README says that a person's command can write any path in the project, because its grant is `Write`.

## 1.10.0

- `run_phase_9.py --segment-column <column> [--p8 <p8.json>]` writes the survey numbers of each segment: the row count, the outlier layer, the `wtp_analysis` block of `p9.json`, the layer validation and the Van Westendorp points (PMC, OPP, IPP, PME and the acceptable range). wtp-check and discover pass the option when the survey has the column `segment_id`, and wtp-validator copies the numbers. Before, the model split the survey or estimated the numbers, and some of its commands were refused (STORY-224, STORY-193).
- `write-run` refuses a `p9.json` with no survey value when the session has a survey, and `verify-run` refuses a Run page with a survey count (the new slot `wtp_sample_size`) and no WtpValidation page with a survey value (STORY-193).
- `learn`, `ask` and `setup` run `git rev-parse --show-toplevel` on its own and write the path in each command, because Claude Code refuses a command with a command substitution or a shell variable. `learn` and `ask` say to run one command per Bash call (STORY-175).

## 1.9.2

- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).

## 1.9.1

The commands that read the graph stop on a page or a folder that they cannot read (STORY-214, FEATURE-26).

- `results`, `pages`, `resolve`, `verify-run`, `set`, `body`, `link`, `unlink` and `remove` exit 1 with 1 line on stderr that names the file, when a page of the graph does not parse, has no type or cannot be read, or when a folder of the graph cannot be listed. Before, they skipped such a page or folder and gave a wrong answer with exit 0, and a page file with no read access gave a traceback.
- `check` names a folder that it cannot list as `J-schema`, and it gives no traceback for a file that it cannot read.

## 1.9.0

No agent runs code that the model writes, and each agent has a narrow `tools:` line (STORY-121, FEATURE-26).

- No agent has the `Bash` tool. The skills `discover` and `wtp-check` run the scripts with `uv run` between the agent starts, and the agents read the result files.
- The agents `orchestrator` and `wtp-check-runner` are removed. The `discover` skill runs the 10 phases, and the `wtp-check` skill runs the price check and writes its result file.
- The grants are `Read, Write` for seven agents, and `Read, Write, Glob` for `output-assembler` and `wtp-validator`.
- The skill starts the 4 `need-generator` agents one at a time, in the foreground, because an agent that runs in the background returns in a new turn that has no tool grant from the skill. A run of Phase 3 is slower than before.
- New scripts: `run_phase_6.py` to `run_phase_9.py`, `jtbd_state.py merge-needs` and `jtbd_state.py place-result`. `composite_scorer.py` has `--out`.
- `evc-calculator` has two steps, `inputs` and `report`. It writes `evc-input.json`, the skill runs `run_phase_7.py`, and the agent reads `evc-results.json`. When the agent changes an input, it ends with `RERUN: evc-input.json` and the skill runs the script one more time.
- The agents no longer write the Excel and PNG secondary files. The skill writes the CSV reports with `report_exporter.py`.
- The skill writes the pages of the graph (`jtbd_graph.py write-run`) after `place-result` has written the result file.
- A value that the person gave (the survey path, a column name, `run_id`, `case`) goes into a command in single quotes, and each `'` in it is written as `'\''` (issue #742).
- Tests: `tests/unit/test_agent_grants.py` fails when an agent has `Bash`, `Agent`, `Skill`, an `mcp__` tool or `general-purpose`, and when a `uv run` line of a skill has an unquoted `<...>` placeholder.
- `composite_scorer.py` counts a segment with `"size_percent": null` as 0, and no longer stops with a `TypeError`.
- The skill `discover` says that a request to not ask the questions of step 2 again does not change `checkpoints`, and that a reply the person types in the chat is written to `answers.json` before the next phase.
- The live tier loads the `knowledge` plugin that `plugin.json` depends on (`--plugin-dir` and `--add-dir`). The Phase 8 live test agrees with the skill: with no survey file, no `run_phase_8.py` runs and the dispatch of `segmentation-analyst` holds the segment count of the person.

## 1.8.0

A run writes its output as the `jtbd` graph. This version has the hook, the three skills and the write flow of the agents.

- The agents `output-assembler` and `wtp-validator` call `jtbd_graph.py write-run` at the end of a run. When it fails, the agent writes the line `GRAPH: FAILED <exit code> <first error line>`.
- New skills: `setup` adds the router block to `CLAUDE.md`, `ask` answers a question from the graph, and `learn` confirms a run or saves other results.
- `jtbd_graph.py verify-run` sets `status: stable` and a `verified` entry on a run and its pages.
- The skills `discover`, `wtp-check` and `quick-validate` end with the question "Learn these results?".
- A hook runs `regen` and both checks after a write. `hooks/brain-hook.sh` is a copy of the file in `system-design`.
- Four files are not written at the root of `.jtbd-market-discovery/` any more: `job-statement.json`, `job-steps.json`, `customer-segments.json` and `final-output.json`. Four stay, because other plugins read them.
- `remove` stops when a page that stays links to a page that goes. It matches the run with `==` and not with `in`.
- The input session of a `wtp-check` run must be a folder beside the session folder. The registry path must stay in the project.
- The folder name of the graph may hold only letters, digits, and the characters `.`, `_`, `/` and `-` (at most 100). The skills `setup` and `learn` test each text before they put it in a command.
- ADR-004 records the decision.

## 1.7.0

The plugin has a brain of the knowledge standard: one graph in `docs/jtbd/`. This version has the schema, the save code and the brain check. The skills `setup`, `learn` and `ask`, the hook, and the write flow of the agents come in the next version.

- `schema/jtbd.yaml` has 7 page types: `Run`, `Job`, `JobStep`, `Outcome`, `Segment`, `WtpValidation` and `Result`. `scripts/gen-schema.sh` makes the JSON files from it.
- `scripts/jtbd_graph.py` is the save code. The operations of the standard are `init`, `upgrade`, `new`, `set`, `body`, `link`, `unlink`, `remove`, `resolve`, `regen`, `check` and `log`.
- `write-run` writes all pages of one run from the session folder and the result file. It runs `init` when the project has no graph. A `wtp-check` run links to the `discover` run that it read. A halt before a session writes one `Run` page.
- `results` prints the `Result` pages of one run in the shape of a result file. `pages` prints the pages of one type.
- The brain check has the rules `J-schema`, `J-run`, `J-tree`, `J-score`, `J-rank`, `J-finished`, `J-result` and `J-once`.
- `plugin.json` names the plugin `knowledge` as a dependency. `scripts/probe-plugin.sh` is a copy of the file in `system-design`.

## 1.6.0

First version in this repository. Versions 1.0.0 to 1.5.1 came before it, from commit c2a329f of a private repository.

- Three skills replace the three commands: `discover`, `wtp-check` and `quick-validate`. The skills ask the questions. An agent of the plugin cannot ask the person anything, because Claude Code removes `AskUserQuestion` from each subagent.
- The orchestrator stops at each checkpoint when the dispatch has `checkpoints: true`. It writes `questions.json` and ends with a `QUESTIONS:` line. The `discover` skill asks the items, writes `answers.json`, and dispatches the orchestrator again. A dispatch with no `checkpoints` field never stops.
- Scripts run with `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/<file>.py`. Each script has a PEP 723 block with its packages. `uv` must be on the path of the person.
- Agents are dispatched as `jtbd-market-discovery:<agent>` with the `Agent` tool. Each agent has a `tools:` line that names only the tools it needs.
- The plugin result standard, its checker and its conformance test are now inside the plugin folder. The result file registry `result-file.json` lists seven defaults.
- The blocks for the team tool of the source repository, and the hand-off file for other plugins, are removed.
- The end of a run offers `/product:explore`, `/gtm` and `/pricing:price`, and `/jtbd-market-discovery:wtp-check`.
- The author, the homepage and the repository in `plugin.json` name this repository. The plugin has a `NOTICE` file with the MIT notice of the source plugin.
