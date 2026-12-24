---
description: Run the full 10-phase JTBD market opportunity discovery. Use when the person wants to find, score and price the market opportunities of a product or market area, or when another plugin runs jtbd-market-discovery:discover.
argument-hint: "[--defaults] [market area]"
allowed-tools: Read, Edit(/.jtbd-market-discovery/**), Glob, Skill, AskUserQuestion, Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_state.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/survey_adapter.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_6.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_7.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_8.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_9.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/composite_scorer.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/report_exporter.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_graph.py *), Bash(git rev-parse *)
---

# /jtbd-market-discovery:discover

Run only this plugin's own scripts, as `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/NAME.py ...` (NAME is the script name), one command per Bash call. Also, do not add an `echo` of the exit code, because the Bash tool shows the exit code of a command that fails. Put each `<...>` placeholder of a `uv run` line in single quotes, because the shell reads an unquoted `<` as a redirect. A value that the person gave (the survey path, a column name, `run_id`, `case`) can hold a `'`: write each `'` in it as `'\''`, because inside single quotes the shell runs nothing, and a lone `'` ends the quotes. Run no inline code in any language (`python3 -c`, `python3 -`, `ruby -e`, `node -e`, a heredoc), write no script of your own, and write every file with the Write tool, because a file that a shell command writes is not a file that this run can account for.
Start each helper with the `Skill` tool, with its full name `jtbd-market-discovery:<helper>`, and wait for its reply. A helper is a forked skill of this plugin (`context: fork`, `background: false`): it runs as a subagent, and this turn waits for it. Start no helper as an agent, because an agent goes to the background in an interactive session, and the next script of this skill is then refused.
No helper has `Bash`. You run each script between two dispatches. A helper reads the file that the script wrote, and writes the next input file with the Write tool.
This plugin's root is `${CLAUDE_PLUGIN_ROOT}`; wherever a file you read writes `${CLAUDE_PLUGIN_ROOT}`, use that path.
Use `AskUserQuestion` [q: none] for every question to the person, including numbers and free text. Offer only options that are real values or actions; the person can enter another value through **Other**. Never offer a placeholder such as "Type amount", because selecting it gives no value.

## Plugin-run block

When the arguments of the skill hold a fenced block with the info string `plugin-run`, or are 1 line that is the path of a file that holds the block (read that file with the Read tool), this run is a plugin run of `jtbd-market-discovery:discover`. The block holds `command`, `automated`, `answers_path`, `case`, `run_id` and `inputs_from`.

- `automated: true` in the invocation block wins over any config file's automation setting. Ask the person nothing.
- In a plugin run, skip steps 1, 2 and 6 of `## Steps`, and give no `checkpoints` to any helper. The run goes to the end, and a checkpoint stops nothing.
- Read the answers file at `answers_path` and use its `jtbd-market-discovery:discover` section. A value it gives replaces the default for that input. Each answer has `settled_by`. A value with `settled_by: person` is a source of type `person`; a value with `settled_by: recommended` is a source of type `default`.
  An input that neither the answers file nor the run supplies keeps its default, or, for `labor_rate` and `average_error_cost`, takes the estimate of phase 4 (see the evc-calculator rule). The result file marks a default as a default, and an estimate with the source `model`.
- Take `market_area` from the answers file. It has no default (see PREFLIGHT).
- Give each helper the answers for its own inputs in its dispatch context, each as `{"value": ..., "settled_by": ...}`: `labor_rate` and `average_error_cost` to effort-quantifier and to evc-calculator, `average_revenue`, `revenue_margin` and `risk_tolerance` to evc-calculator, `segment_count` to segmentation-analyst. Use `ratings_source` and `survey_data_path` yourself in Phase 5.
  Pass nothing for an input the answers file does not give, because the helper applies its own default or the estimate of phase 4, and a value chosen here would hide that. Pass the `plugin-run` block itself to no helper, because each helper gets its inputs as dispatch fields.
- Pass `run_id` and `case` to `jtbd_state.py select` (see ORIENT). The result file puts `case` in `run.case`, and `run_id` in `run.run_id` and in the file name.
- This command builds on no earlier run, so `inputs_from` is `[]`. Read an earlier run's files only through `inputs_from`.
- End the run with the result file `result.json`, written to the session folder by `jtbd_state.py place-result` from the draft that `skills/output-assembler/SKILL.md` writes. A run that stops before Phase 10 ends that way too: start `jtbd-market-discovery:output-assembler` with `partial: true`.

## Purpose

Run the 10 phases with a fresh helper for each phase that has a helper, so the context of each helper stays small. A helper cannot ask the person anything, so you ask in this conversation. You hold the state of the run in `{session_dir}/state.json` and the phase files, never in your own memory, because a compaction of the context erases the memory. If Claude Code compacts the context, read `state.json` again and resume from the last complete phase.

## Steps

1. Take the market area from the arguments. With `--defaults`, ask nothing: use `market_area`, no `answers` and no `checkpoints`, and go to step 3. The arguments `continue` and `refine <text>` are the answer to a checkpoint, not a market area: go to step 3, and see CHECKPOINTS. If the arguments hold no market area, ask for it.
2. Ask the questions of `${CLAUDE_PLUGIN_ROOT}/questions/discover.json`. Ask not more than 4 questions in one `AskUserQuestion` call [q: none]. Offer the default of each question as the recommended option. A person can skip a question.
   - `AskUserQuestion`: the product or market area to analyze [q: market_area]
   - `AskUserQuestion`: where the importance and satisfaction ratings come from: a survey file, estimates, or ratings typed in by hand [q: ratings_source]
   - `AskUserQuestion`: the path of the survey file, only when the answer is a survey [q: survey_data_path]
   - `AskUserQuestion`: the hourly labor rate of the customer [q: labor_rate]
   - `AskUserQuestion`: the average cost of one error [q: average_error_cost]
   - `AskUserQuestion`: the average revenue of one sale [q: average_revenue]
   - `AskUserQuestion`: the revenue margin [q: revenue_margin]
   - `AskUserQuestion`: the risk tolerance of the customer [q: risk_tolerance]
   - `AskUserQuestion`: the number of segments to find [q: segment_count]
   Each answer has the form `{"value": ..., "settled_by": "person"}`; an answer that is the recommended option has `"settled_by": "recommended"`. A value that the person writes, in the arguments or in the chat, has `"settled_by": "person"`, also when it is equal to the default. Leave out an input that has no answer. A person's run has `checkpoints: true`. A request to not ask the questions of this step again (for example, "do not ask them again") does not change `checkpoints`: each checkpoint of `## Phases` still stops the run.
3. Run `## Phases` (below) with `market_area`, `answers` and `checkpoints`. A helper keeps no input of an earlier dispatch, so give them each time.
4. At a checkpoint, and when the reply of a helper ends with `QUESTIONS: <path>`, `## Phases` tells you to ask the person. Ask each item with the `AskUserQuestion` tool. For the item `manual_ratings`, ask for the importance and satisfaction ratings of the needs it lists [q: manual_ratings]. Ask any other item as its own input [q: none]. Write the answers to `{session_dir}/answers.json`, as `{"answers": {<input>: {"value": ..., "settled_by": ...}}}`. When the person does not answer (for example, the tool is refused in a run with no screen), end your reply with these 2 lines and stop: `Type /jtbd-market-discovery:discover continue to go on.`, then `QUESTIONS: {session_dir}/questions.json`. The next run of the skill resumes at that phase.
5. When Phase 10 is done, show the top 3 opportunities, the willingness-to-pay verdict, the `Run` page of the run in `docs/jtbd/`, and the path of the result file. When a `GRAPH: FAILED <exit code> <first error line>` line exists (see Phase 10), show it, and do not say that the graph holds the results. When the run stopped before the end, show why, and give the path of `{session_dir}/execution-log.md`.
6. With `--defaults`, ask nothing and go to step 7. Otherwise, ask one question: "Learn these results?" On yes, load the `jtbd-market-discovery:learn` skill with the Run page named in `run_page` of `{session_dir}/state.json`. On no, the pages stay `draft`.
7. Offer the next steps: `/product:explore` to turn the top opportunity into product requirements, `/gtm` to build a go-to-market strategy around the validated opportunity, `/pricing:price` to compute the right price from the value data, and `/jtbd-market-discovery:wtp-check` to test a price.

## Phases

Each phase that has a helper starts it with the `Skill` tool, as `jtbd-market-discovery:<helper>`. Give the dispatch fields in `args`, 1 line `key: value` for each field. Give a field whose value is an object (for example `answers`) as JSON on its line. Give it `session_dir`, `checkpoints` (the value of this run) and the fields the phase names. After the dispatch, wait for the phase file. When the file does not exist, go to ERROR HANDLING.
To mark a phase complete, read `{session_dir}/state.json`, set `phases.<phase>.status` to `complete` and `completed_at` to the time from `jtbd_state.py now`, set `current_phase`, and write the file with the Write tool. Keep every other key.

### Dispatch fields

| Field | Required | Description |
|---|---|---|
| `market_area` | Yes, except on a resume | The product or market to analyze |
| `survey_data_path` | No | Absolute path of a survey CSV; with no value, Phase 5 uses expert estimates |
| `run_id` | No | The id of a coach run. The session is the folder `.jtbd-market-discovery/{run_id}/`, and no other session is resumed |
| `case` | No | The case name; stored in `state.json` and in the result file |
| `session_dir` | No | The session folder that step 3 of the skill chose. With no value, run ORIENT |
| `answers` | No | The answers of the person: `{<input>: {"value": ..., "settled_by": "person" or "recommended"}}` |
| `checkpoints` | No | `true` for a person's run. Stop at each checkpoint (see CHECKPOINTS). With no value, the run goes to the end |

### 0. PREFLIGHT (a run with no `session_dir`)

1. Take `market_area` from the arguments, or in a plugin run from the answers file.
2. If it is absent or empty, halt. Never put any other value in its place, because a made-up area gives a made-up analysis.
3. Run `git rev-parse --show-toplevel` on its own (if it fails, use the working directory). Call the result `base`. Write "insufficient_data: market_area required for automated dispatch" to `<base>/.jtbd-market-discovery/execution-log.md`. Create no session.
4. Write the halt draft (see Halt draft) and stop.

### 1. ORIENT

1. With a `session_dir`, use it. Else run `git rev-parse --show-toplevel` as written, with no `-C` and no path, on its own (if it fails, use the working directory), call the result `base`, and run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_state.py select --base '<base>'`. Add `--run-id '<run_id>'` and `--case '<case>'` only when the run has them. The command prints the absolute session folder. Call it `session_dir`.
2. If the command exits non-zero, write its message to `<base>/.jtbd-market-discovery/execution-log.md`, write the halt draft with that message as the reason, and stop. Never pick another session.
3. When a script fails to import a package, stop and report a gap that names the missing package: write the halt draft with the package as the reason, and stop. Never make up its output, because a made-up number reaches the result file as a real one.
4. Read `{session_dir}/state.json` to find `current_phase`. If `{session_dir}/answers.json` exists, read it: it is the answers file of the session (not a `plugin-answers/1` file), and it holds the answers to the last `questions.json`. Take every other input (`market_area`, `labor_rate`, `average_error_cost`, `average_revenue`, `revenue_margin`, `risk_tolerance`, `segment_count`) from the run, or in a plugin run from the answers file at `answers_path`.

### 2. The phases

Find the first phase that is not complete, and run its branch.

**Phase 0 — start fresh.** Create `{session_dir}/execution-log.md` with the header "# Execution Log\nSession: {session_id}\nStarted: {timestamp}\n". Run Phase 1.

**Phase 1 — job identification.**
- Start `jtbd-market-discovery:job-identifier` with `session_dir` and `market_area`. Wait for `{session_dir}/p1.json`.
- CHECKPOINT: show the job statement. Offer: confirm or refine.
- On confirm: mark Phase 1 complete.
- On refine: start no helper, because a new start writes each part again. Change only the parts that the person named:
  1. Read `{session_dir}/p1.json`, and find the part that holds each change. A part is 1 field (for example `job_statement`, `context` or `trigger`), or 1 item of a list field (for example 1 situation). The helper does not write the same fields in each run, so take the field whose text holds the part that the person named. The people who do the job are usually in `context`.
  2. Change only the text of each such part with the Edit tool, and do not write the file again: keep each key, also a key that no script reads (for example `validation_note`). Write the new text of the person, or the smallest change of the old text that holds the change. When another field holds the same fact (for example, the minutes of each person), do not change it: step 3 names it.
  3. Go to the checkpoint again. Show each changed part, with its old and new text. When another part possibly no longer fits the change (for example, a job statement that names the old person, or the minutes of a person who no longer does the job), name it in 1 sentence and keep its text: only the person changes it.
  - When the answer names a part but gives no new text ("the trigger is too vague"), change nothing. Ask for the new text [q: none], with your own proposal as an option, and then do steps 1 to 3.
  - When the answer asks for a new job from a new market area, start the helper again with the answer text in its dispatch.

**Phase 2 — job decomposition.**
- Read `p1.json` and take the job statement. Start `jtbd-market-discovery:job-decomposer` with `session_dir` and the job statement. Wait for `p2.json`.
- CHECKPOINT: show the summary of the 12–15 job steps. Offer: confirm or refine.
- On confirm: mark Phase 2 complete.
- On refine: start no helper, because a new start writes each step again. Change only the steps that the person named:
  1. Read `{session_dir}/p2.json`. A part is 1 item of `job_steps`, with its `step_id`, `phase` and `description`.
  2. Change only the `description` or the `phase` of each named step with the Edit tool. To add a step, put it at its place, give each later step the next `step_id`, and set `total_steps`. To remove a step, do the same. Keep the text of each other step.
  3. Go to the checkpoint again. Show each changed step, with its old and new text. When another step or `validation_note` possibly no longer fits the change, name it in 1 sentence and keep its text: only the person changes it.
  - When the answer names a step but gives no new text ("step 4 is too vague"), change nothing. Ask for the new text [q: none], with your own proposal as an option, and then do steps 1 to 3.

**Phase 3 — need generation (4 helpers, one at a time).**
- Read `p2.json` and take the job steps (12–15). Group them into 4 batches (steps 1–3, 4–6, 7–9, 10 and later).
- Start 4 `jtbd-market-discovery:need-generator` helpers with 4 `Skill` calls, one at a time (wait for the reply before the next), each with the same `session_dir`, the job statement from `p1.json`, its step batch and its batch number `N`. Each writes `{session_dir}/p3-batch-{N}.json`. Start the next one only after the reply, because the next script needs all 4 files in this turn.
- Wait for all 4 batch files. Then run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_state.py merge-needs --session-dir '<session_dir>'`. It combines the batches, gives the ids `N001`, `N002`, and so on, and writes `p3.json`. When it exits 1, go to ERROR HANDLING.
- CHECKPOINT: report the number of needs (target: 80–100). Offer: confirm or adjust.
- On confirm: mark Phase 3 complete.

**Phase 4 — effort quantification.**
- Start `jtbd-market-discovery:effort-quantifier` with `session_dir`, `checkpoints` and the answers to `labor_rate` and `average_error_cost`, each as `{"value": ..., "settled_by": ...}`. For an input with no answer, give no field, because the helper then makes its own estimate. It reads `p1.json`, `p2.json` and the top 10 needs of `p3.json`. Wait for `p4.json`.
- CHECKPOINT: show the baseline cost calculation. Offer: confirm or refine.
- On confirm: mark Phase 4 complete.
- On refine: start no helper, because a new start estimates each figure again. Change only the estimates that the person named:
  1. Read `{session_dir}/p4.json`, and find the path of each estimate that the answer changes, for example `effort_baseline.hourly_rate`, `error_baseline.cost_per_error`, `error_baseline.error_rate_percent`, `time_baseline.total_minutes` (the minutes of all people together), `effort_baseline.people_involved`, `frequency.numeric` (the executions in 1 year) or `frequency.value` (`daily`, `weekly`, `monthly`, `quarterly` or `multiple times per day`).
  2. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_state.py refine-p4 --session-dir '<session_dir>' --set '<path>=<value>'`, with 1 `--set` for each change, in the order of the person. A value is a number, or a change of the old number: `+4`, `-4` or `*2`. When the minutes of 1 person change, set `time_baseline.total_minutes` with the difference, and also the number of that person when the file holds it. The script calculates the 4 costs again, so name no cost.
  3. Go to the checkpoint again. Show each `changed` line and the new costs. When another estimate possibly no longer fits the change (for example, the minutes after a new number of people), name it in 1 sentence and keep its value: only the person changes it.
  - When the answer names an estimate but gives no value ("the error rate looks too high"), change nothing. Ask for the value [q: none], with your own proposal as an option, and then do steps 1 to 3.
  - When the answer changes a text and no number (for example, the current value of 1 need), change only that text in `p4.json` with the Edit tool.

**Phase 5 — survey design (you do this phase; no helper runs).**
- Take `ratings_source` from `answers`, or from `{session_dir}/answers.json`. With `checkpoints: true` and no value, CHECKPOINT: write an item for `ratings_source` (options: survey, expert estimates, manual ratings) and stop.
  - **Survey** — go to Phase 5, survey flow.
  - **Expert estimates** — skip the survey. Read `p1.json` (job context) and `p3.json` (the full need list). For each need, estimate importance (1–10: how critical is it to complete the job?) and satisfaction (1–10: how well is the outcome served today?). Base the estimates on the job context, the action and variable of the need, and its job step. Write `p5.json` with `{ "source": "orchestrator_expert_estimates", "method": "expert", "needs": [{ "need_id": "...", "need": "...", "importance_estimate": N, "satisfaction_estimate": N }, ...] }`. Mark Phase 5 complete. Go to Phase 6.
  - **Manual ratings** — only when `checkpoints: true`. Write an item for `manual_ratings` that lists the top 40 needs (by `need_id` order in `p3.json`), and stop. On the answer, write `p5.json` with `{ "source": "manual_entry", "method": "manual", "needs": [...] }`. Mark Phase 5 complete. Go to Phase 6.
  - With no `ratings_source` and no `checkpoints` (a caller run), use `expert_estimates` unless the run gives `survey_data_path`. In a plugin run, an answered `ratings_source` or `survey_data_path` replaces that default.
  - Record how the choice was settled in `p5.json` as `"assumption_sources": {"ratings_source": "<how>"}`, one plain string: `person` or `recommended` (from the answers file, by its `settled_by`), `asked` (the person chose in this run) or `default`.
- **Phase 5, survey flow:**
  - If `survey_data_path` is `none` (the person has no survey file yet): write `p5.json` with a survey template of the top 40 needs of `p3.json` and the status `needs_fielding`, and tell the person: "Field your survey, then run the discover skill again to resume from Phase 6." Save the state and stop. Do not mark Phase 5 complete.
  - Else take `survey_data_path` from the run or the answers. With `checkpoints: true` and no value, write an item for `survey_data_path` and stop. With no value and no `checkpoints`, use expert estimates as above.
  - Write `p5.json` with the survey data location. Mark Phase 5 complete. Go to Phase 6.
  - On a resume with survey data: update `p5.json` with the data location, mark Phase 5 complete, and go to Phase 6.

**Phase 6 — opportunity scoring.**
- With a survey file (`ratings_source` is survey, and `survey_data_path` names a file), run these steps in order. Copy the survey file into the session folder first when it is outside the project. Every file goes into `{session_dir}`, never into `data/` of the working folder, because a later run reads only the session folder.
  1. `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/survey_adapter.py propose --input '<survey>' --output '<session_dir>/survey-proposal.json'`. Read the file. Keep `detected_format`, `format_description`, `mapping.importance.formula`, `mapping.satisfaction.formula`, `invariant_check.result` and `warnings` for the summary.
  2. The item `column_map`. With `checkpoints: true` and no `column_map` answer in `{session_dir}/answers.json`, write an item for `column_map` to `{session_dir}/questions.json` with the mapping summary and the options `approve` and `correct` (a correction names the columns). Ask it, and write the answer. With no `checkpoints`, approve the proposed mapping. When the answer corrects the mapping, note the override columns. When the format is `UNRESOLVABLE`: with `checkpoints: true`, ask for the column names; else write the error to `{session_dir}/execution-log.md` and stop the phase.
  3. `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/survey_adapter.py apply --input '<survey>' --output '<session_dir>/survey-odi.csv' --raw-output '<session_dir>/survey-raw.csv'`. Add `--importance-col '<column>'` and `--satisfaction-col '<column>'` when the answer overrides them. Check that both files exist.
  4. `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_6.py --input '<session_dir>/survey-odi.csv' --out '<session_dir>/p6-scores.json'`. It scores each need and writes `scored` and `top_opportunities`.
  5. Start `jtbd-market-discovery:opportunity-scorer` with `session_dir`, `checkpoints` and `scores_path` (`{session_dir}/p6-scores.json`). It writes `p6.json`. Wait for it.
  6. Set the categories, as the item below says.
  7. `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/report_exporter.py --output-dir '<session_dir>/reports' --session-id '<session_id>' opportunity --input '<session_dir>/p6.json'`. Put the options before the subcommand, because the other order exits 2.
  When `survey_adapter.py apply` of step 3 or `run_phase_6.py` of step 4 exits 1 (for example on a rating below 1, or on a blank or infinite rating), write its message to `execution-log.md`. After an exit 1 of step 3, do not run step 4. Start `jtbd-market-discovery:opportunity-scorer` with no `scores_path` and with the line `run_phase_6.py failed: <message>` (after step 3: `survey_adapter.py failed: <message>`), so that the helper records the gap and estimates the scores. Do not stop the phase.
  Then, at the CHECKPOINT of this phase, show the message first, and say that the scores are estimates, not scores from the survey. With no `checkpoints`, put the message and that sentence in your reply. The message of step 4 names the mapped columns `importance` and `satisfaction`. Also name the survey column of each: `mapping.importance.source_column` and `mapping.satisfaction.source_column` of `survey-proposal.json`, or the override columns of the `column_map` answer. To use the survey, the person corrects the named rating, or changes the scale of the named column, in the survey file and answers refine. On that refine, copy the survey file into the session folder again when it is outside the project, and then run steps 1 to 7 again.
- With no survey file, start `jtbd-market-discovery:opportunity-scorer` with `session_dir`, `checkpoints` and the needs. The helper works from `p5.json` and writes `p6.json`. Wait for it, then set the categories, as the next item says.
- Set the categories: after the helper wrote `p6.json`, and before you read it, run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_6.py --categories '<session_dir>/p6.json'`. It sets the category of each need from its score, so the same scores always give the same categories. When it exits 1, write its message to `execution-log.md`, and go on with the `p6.json` of the helper.
- CHECKPOINT: show the top 10 opportunities by ODI score. Offer: confirm or refine.
- On confirm: mark Phase 6 complete.

**Phase 7 — EVC calculation (2 dispatches and 1 script).**
1. Start `jtbd-market-discovery:evc-calculator` with `session_dir`, `checkpoints`, the EVC answers and `step: inputs`. For an input with no answer, give no value and no instruction, because the helper has the default of each input and the rule for the estimates of phase 4. It writes `{session_dir}/evc-input.json` and returns 1 line.
2. `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_7.py --input '<session_dir>/evc-input.json' --out '<session_dir>/evc-results.json' --p4 '<session_dir>/p4.json'`. When it exits 1, write its message to `execution-log.md`, do step 1 one more time with the message as `input_error`, and run the script again. When it exits 1 again, that is the second failure of ERROR HANDLING.
3. Start `jtbd-market-discovery:evc-calculator` with `session_dir`, `checkpoints` and `step: report`. It reads `evc-results.json` and `p1.json`, and writes `p7.json`.
4. When the reply of step 3 ends with `RERUN: evc-input.json`, the helper changed an input and wrote a new `evc-input.json`. Run step 2 and step 3 one more time. Do not run them a third time, because a loop that is not bounded does not end.
- Mark Phase 7 complete.

**Phase 8 — segmentation (after Phase 7).**
- Run this phase in sequence, after Phase 7 completes. It reads `p7.json` for the EVC overlay on segment economics, and an early run gives wrong segment data.
- With a survey file: run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_8.py --input '<survey>' --segment-count '<segment_count>' --id-col 'respondent_id' --out '<session_dir>/p8-clusters.json'`. Use `4` for `<segment_count>` when nobody gave a value. When it exits 1, write its message to `execution-log.md`, and start the helper with no `clusters_path`.
- Start `jtbd-market-discovery:segmentation-analyst` with `session_dir`, `segment_count` and, when the script ran, `clusters_path` (`{session_dir}/p8-clusters.json`). It writes `p8.json`.
- CHECKPOINT: show the EVC summary and the top segment profiles. Offer: confirm or refine.
- On confirm: mark Phase 8 complete.

**Phase 9 — WTP validation.**
- Only when the run has `wtp_survey_path` (an answer of a plugin run): read line 1 of the survey file with the Read tool (`limit: 1`), then run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_9.py --input '<wtp survey>' --p7 '<session_dir>/p7.json' --out '<session_dir>/wtp-results.json'`. When that line names the column `segment_id`, add `--p8 '<session_dir>/p8.json' --segment-column 'segment_id'`. When it exits 1 (for example, the file has no data), write its message to `execution-log.md`, and start the helper with no `wtp_results_path`; the helper works from estimates and records the gap.
- Start `jtbd-market-discovery:wtp-validator` with `session_dir` and, when the script ran, `wtp_results_path` (`{session_dir}/wtp-results.json`). Wait for `p9.json`.
- CHECKPOINT: show the PASS/CHALLENGED/FAIL verdict and the validated WTP by segment. Offer: confirm or refine.
- On confirm: mark Phase 9 complete.

**Phase 10 — output assembly.**
1. Not for `partial`: run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/composite_scorer.py --session-dir '<session_dir>' --out '<session_dir>/composite-scores.json'`. When it exits 1, keep its message as the `composite_gap` for the dispatch.
2. Start `jtbd-market-discovery:output-assembler` with this JSON object as `args`:
   ```json
   { "session_dir": "<session_dir>", "market_area": "<market_area, or null>",
     "answers_path": "<answers_path, or null>", "mode": "<automated when a plugin-run block is present, else interactive>",
     "partial": false, "composite_path": "<session_dir>/composite-scores.json", "composite_gap": "<the message, or null>" }
   ```
   It writes `final-output.json` and `{session_dir}/result-draft.json`.
3. Run `git rev-parse --show-toplevel` on its own, and call the result `base`. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_state.py place-result --draft '<session_dir>/result-draft.json' --base '<base>' --session-dir '<session_dir>'`. It sets `run.finished_at`, writes `result.json` in the session folder (`result-2.json` when the folder holds `result.json`: a resumed run) and prints its path. Call that path `result_file`.
4. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/jtbd_graph.py --root '<base>' write-run --session-dir '<session_dir>' --result-file '<result_file>'`. When it exits 1 or 2, keep the line `GRAPH: FAILED <exit code> <first error line>`, and do not say that the graph holds the results, because the next session trusts that report. The result file exists already, in the session folder.
5. Mark Phase 10 complete. The run is done.

### Halt draft

A halt has no session. Write `<base>/.jtbd-market-discovery/result-draft.json` with the Write tool:
```json
{ "schema": "plugin-result/1", "plugin": "jtbd-market-discovery", "plugin_version": "<version in ${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json>",
  "command": "jtbd-market-discovery:discover",
  "run": { "started_at": "<time from jtbd_state.py now>", "mode": "<automated or interactive>", "subject": "<market_area, or no market area given>" },
  "results": [], "gaps": [{ "kind": "job", "label": "Job", "why": "<the halt reason>" }] }
```
In a plugin run, add `case`, `run_id` and `answers` (the `answers_path`) to `run`. Then run `place-result` as Phase 10 step 3 does, but with no `--session-dir`: it writes the halt file in `.jtbd-market-discovery/`, removes the draft, and prints the path as `result_file`. Exit 3 means the name is taken by another run with the same `run_id`: write that to `execution-log.md` in `.jtbd-market-discovery/`, and stop. Then run `jtbd_graph.py --root '<base>' write-run --result-file '<result_file>'` with no `--session-dir`. After a clean write, the halt file is not in `.jtbd-market-discovery/`, and the output has a `removed` line, because the Run page holds its values.

### 3. CHECKPOINTS

- With no `checkpoints` field, a checkpoint stops nothing: mark the phase complete and go on.
- With `checkpoints: true`, a checkpoint stops the run until the person answers:
  1. Set the phase status in `state.json` to `awaiting`.
  2. Write `{session_dir}/questions.json`: `{"summary": "<what to show the person, short>", "questions": [<1 item for each open question>]}`. An item has the shape of an item in `${CLAUDE_PLUGIN_ROOT}/questions/discover.json` (`input`, `question`, `type`, and `options` or `default`), and for a phase checkpoint `"input": "checkpoint"` with the options `continue` and `refine`.
  3. Show the `summary`, ask each item (step 4 of `## Steps`), and write the answers to `{session_dir}/answers.json`. When the person answers in a later message of the chat, see "A message after the stop" below.
- This rule is for a turn with an answer of the `AskUserQuestion` tool [q: none] or with arguments of this skill, not for the turn of a plain reply. A `continue` answer marks the phase complete. A `refine` answer, or an answer that refines a phase, starts the same helper again with the answer text in its dispatch. In phase 4 it starts no helper: do the refine steps of Phase 4. In phases 1 and 2 it also starts no helper: do the refine steps of that phase. When the person typed more than 1 change before the answer, apply each of them; for the same figure, the last text wins. When the text gives a new `labor_rate` or `average_error_cost`, that value with `"settled_by": "person"` replaces the old answer in each later dispatch. Then go to the checkpoint again.
- When the reply of a helper ends with `QUESTIONS: <path>`, the helper needs an input its dispatch does not give. Read the file, ask each item, write `answers.json`, and start the same helper again with the answers.
- On a resume, read `{session_dir}/answers.json`. A phase with the status `awaiting` takes its answer from there.
- When the arguments of the skill are `continue`, or `refine` and a text, they are no market area. They are the answer to the checkpoint of the phase with the status `awaiting`: write the answer to `answers.json`, and go on from that phase with `checkpoints: true`. For `continue`, first read each text that the person typed in the chat after the last stop at that checkpoint. A text is a change when it asks for another result of that phase, or gives a new value for a figure in that result, for example the labor rate or the minutes in phase 4. A value that only a later phase uses is no change of that phase: it is an answer for the later phase. When the person did not take the change back, `continue` is a `refine` answer with that text, and the phase is not complete. In each other case, when `answers.json` already holds an answer to that checkpoint, `continue` keeps it. Take the answers of step 2, and each answer that the person typed in the chat, from this conversation, and ask only for the ones that it does not hold.

#### A message after the stop

The tool grants of this skill end with the turn that started it. The run also stops when the person closes the question of a checkpoint with Esc: the tool result then says that the person rejected the question, and the next message of the person is a message after the stop. So after the run stops at a checkpoint, a message of the person that is not the command `/jtbd-market-discovery:discover` gets a reply with no tool call: no write of `answers.json` or `state.json`, no script and no helper. The run is not lost, because the command takes the answer from its arguments and from this conversation, and does each write itself.

| Message of the person | Your full reply |
|---|---|
| `continue`, `yes`, `ok`, or an answer to a question of `questions.json` | `Type /jtbd-market-discovery:discover continue to go on.` |
| A change, for example `refine <text>` | `Type /jtbd-market-discovery:discover refine <the text of the person> to go on.` |
| A question about the results | The answer from this conversation, then the line of the first row |

Do not tell the person to change a permission or a settings file, because the command needs no change.

### 4. ERROR HANDLING

- If a helper or a script fails, log the error to `{session_dir}/execution-log.md`.
- Retry once with the same helper or script.
- If 2 consecutive failures and `checkpoints` is true: write the items for the failure to `questions.json`, ask them, and decide with the person.
- If 2 consecutive failures with no `checkpoints`, and in any plugin run: never wait for guidance, because a plugin run has no person to answer. Log the failure, start `jtbd-market-discovery:output-assembler` with `partial: true` and the other Phase 10 fields (with no `composite_path`), run `place-result` and the graph write as Phase 10 does, and stop.
- On resume: read `state.json`, find `current_phase`, and continue from there.

## Resuming a session

Run the skill again, with `continue` when a checkpoint waits for an answer. It finds the session with an unfinished `state.json` and continues from the next open phase. All earlier phase files stay in `.jtbd-market-discovery/{session}/`.

## The 10 phases

| Phase | Who runs it | Mode |
|-------|-------------|------|
| 1 — Job Identification | `job-identifier` | Sequential |
| 2 — Job Decomposition | `job-decomposer` | Sequential |
| 3 — Need Generation | `need-generator` ×4, then `jtbd_state.py merge-needs` | Sequential |
| 4 — Effort Quantification | `effort-quantifier` | Sequential |
| 5 — Survey Design | this skill | N/A |
| 6 — Opportunity Scoring | `survey_adapter.py`, `run_phase_6.py`, `opportunity-scorer` | Sequential |
| 7 — EVC Calculation | `evc-calculator` (`inputs`), `run_phase_7.py`, `evc-calculator` (`report`) | Sequential |
| 8 — Segmentation | `run_phase_8.py`, `segmentation-analyst` | Sequential, after Phase 7 |
| 9 — WTP Validation | `run_phase_9.py`, `wtp-validator` | Sequential |
| 10 — Output Assembly | `composite_scorer.py`, `output-assembler`, `jtbd_state.py place-result` | Sequential |

## Phase Dependencies

```
Phase 1 → required for all
Phase 2 → requires Phase 1
Phase 3 → requires Phase 2 (4 helpers, one at a time)
Phase 4 → requires Phase 3
Phase 5 → requires Phase 4 (survey design/fielding)
Phase 6 → requires Phase 5 data
Phase 7 → requires Phase 6
Phase 8 → requires Phase 7 (segmentation-analyst reads p7.json)
Phase 9 → requires Phase 7 + Phase 8
Phase 10 → requires Phase 9
```

## State Files

```
{session_dir}/
├── state.json            # Phase completion status, current_phase
├── execution-log.md      # Errors and decisions of the run
├── questions.json        # The open questions of a checkpoint (written when checkpoints is true)
├── answers.json          # The answers of the person to the last questions.json
├── p1.json … p9.json     # The output of each phase (p3.json is the merge of p3-batch-1.json to p3-batch-4.json)
├── survey-proposal.json, survey-odi.csv, survey-raw.csv   # Phase 6 survey files
├── p6-scores.json        # run_phase_6.py output
├── evc-input.json, evc-results.json                        # Phase 7 files
├── p8-clusters.json, p8-respondents.json                   # run_phase_8.py output
├── wtp-results.json      # run_phase_9.py output
├── composite-scores.json # composite_scorer.py output
├── final-output.json     # Phase 10 assembled final output
├── result-draft.json     # The result file before place-result sets finished_at and places it
└── result.json           # The result file (result-2.json, result-3.json for a resumed run); the save code reads it
```

## Deliverables

The output of a run is its pages in `docs/jtbd/` (the `jtbd` graph): the job, the steps, the needs, the scores, the segments, the willingness-to-pay check and one `Result` page for each result. The files of a session stay in `.jtbd-market-discovery/{session}/`, `result.json` included, as state files of the run.
