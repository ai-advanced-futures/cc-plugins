# JTBD Market Discovery

Find market opportunities with Jobs To Be Done (JTBD) and numbers. The plugin guides you from one job statement to ranked opportunities, customer segments and a validated price.

**Version:** 1.12.43
**Author:** ai-advanced-futures
**License:** MIT (see `NOTICE`)

`ask` requires knowledge 2.0.0 or later. A single known read query, including
`regen --check`, leaves the brain hook without regeneration or checks. Writes
retain regeneration and both checks. Compound commands retain the write-check path.

## Changes in v1.12.2

Each command hook has a switch, `CC_PLUGINS_JTBD_MARKET_DISCOVERY_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## Changes in v1.12.1

K-fresh of the knowledge check runs the copy of a brain plugin that is installed for the project, not the newest cache folder. With no install for the project, it gives a SKIP line (PLAN-STORY-800).

## Changes in v1.12.0

`ask` uses the shared evidence reader first for normal questions. It requires knowledge 2.0.0 or later. Exact domain checks remain available.


## Earlier changes in v1.11.10

- The skills `discover` and `wtp-check` grant `Edit(/.jtbd-market-discovery/**)` in place of `Write`, so they write files only in `.jtbd-market-discovery/` with the file tools, and each other write asks you. Before, the bare `Write` let a plugin run write any path in the project with no question (issue 1598, STORY-378).

## What Was New in v1.11.9

- A very long whole number (about 310 digits or more) in an EVC input gives 1 line that names the field, with exit 1 and no file. This holds for `run_phase_7.py` and for `write-run`. Before, `float()` of the number raised `OverflowError`, and the run ended with a traceback. `is_default` compares the number with `==` and calls no `float()`, and `_number` of `run_phase_7.py` says `<field> is too large for a number`.

## What Was New in v1.11.8

- `write-run` finds the step of a need whose `step` text is a number, a space and text, with no mark after the number (for example `7 Reconcile invoice details with order and receipt records`). The text must agree with the title of that step: one is the start of the other, and the shorter one ends at the end of a word. A text with a number and other text (for example `9 hours to check each invoice`) names no step. Before, a run with this form ended with `GRAPH: FAILED 1 ERROR: the need 'N001' names no step of p2.json` and wrote no page (STORY-320).

## What Was New in v1.11.7

- Phase 7 uses the default of an assumption when nobody gave a value, and takes no rate from `p4.json`. `run_phase_7.py` refuses an assumption that is marked `default` and does not have the default value, and `write-run` stops on a `p7.json` or a `customer_value` result with that fault. Before, a run could use an estimate of Phase 4 (for example a labor rate of 35.5) and name it a default rate in the result file (STORY-287).

## What Was New in v1.11.6

- Each skill names each script that it runs in its Bash grant (`scripts/<file> *`). Before, the grant `scripts/*` also permitted `uv run` of a file outside the scripts folder through a path with `..`, also a file of the project (STORY-283).

## What Was New in v1.11.5

- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## What Was New in v1.11.4

- `setup`, `learn` and `ask` grant only the commands of their steps. `setup` had the whole shell, and `learn` and `ask` had each program that `uv run` can start. `ask` runs no `knowledge.py` command, because `knowledge:ask` runs them. A `setup` with a bundle folder other than `docs/jtbd` asks the person to approve the `sed` command.

## What Was New in v1.11.3

- `write-run` gives a score to each scored need of `p6.json`, and not only to the needs of the top list. The agent `opportunity-scorer` and the phase 6 skill give the full list as `scored`.

## What Was New in v1.11.2

- `setup` writes the router block in `CLAUDE.md` with no refused command.

## What Was New in v1.11.1

- The ODI part (40%) of the composite score is no longer 0 in a real run. The agent `opportunity-scorer` wrote the old key in `p6.json`, and `composite_scorer.py` read `opportunity_score`. Each writer text now gives `opportunity_score`. `composite_scorer.py` and `write-run` read the old key when `opportunity_score` is absent, so a session from before the fix keeps its score.

## What Was New in v1.11.0

- The graph in `docs/jtbd/` is the only output of a run. The plugin does not write the 4 files `customer-needs.json`, `opportunity-scores.json`, `evc-analysis.json` and `wtp-validation.json` any more, and it does not write the `results/` folder.
- The result file is `result.json` in the session folder, a state file of the run. A resumed run writes `result-2.json`, then `result-3.json`. `jtbd_state.py place-result` has the new option `--session-dir`.
- A halt before a session folder writes its result file in `.jtbd-market-discovery/`. After a clean `write-run`, the command removes that file, because the Run page holds its values.
- The plugin does not read the files of an earlier version. A person can delete them.

## What Was New in v1.10.5

- `learn`, Step 6, shows the full text of the GitHub issue after the first yes and asks a second question. The repository `ai-advanced-futures/cc-plugins` is public. The issue opens only after a yes to the second question (STORY-264).

## What Was New in v1.10.4

- `write-run` reads a step that starts with its number ("7. Check ...", "7) ...", "7: ...", "Step 7: ..."). Before, a need with such a step text stopped the run with "names no step of p2.json". The text after the number is matched to a step title first, then the number is matched to a step number. A need that still names no step stops the run, as before.
- `write-run` writes a `wtp-check` that has no upstream run. The WtpValidation page then has no `segment` link, and `write-run` prints a warning. A `wtp-check` that reads a run with Segment pages still stops when a segment name has no page. The `segment` link of WtpValidation is not required any more.
- `write-run` upgrades the manifest of an existing graph before it writes, so a graph from an older version takes the new link rule.

## What Was New in v1.10.2

- `jtbd_graph.py set` and `new --set` keep a value that YAML reads as a date or a time as the text that the person gave. Before, `set RUN-01 finished_at=2026-11-06T22:21:48Z` exited 1, because the schema wants a string, so the Run page got no `finished_at` and `verify-run` refused it.
- `learn`, Step 3, sets `finished_at` of a quick validation from `date` and confirms the run. It names the form of the `run` field and the schema file that lists the fields of each type.

## What Was New in v1.10.0

- `run_phase_9.py --segment-column` gives the survey numbers and the Van Westendorp points of each segment.
- `write-run` and `verify-run` refuse a check with a survey and no survey value.
- `learn`, `ask` and `setup` run `git rev-parse --show-toplevel` on its own and write the path in each command.

## What Was New in v1.9.1

- The commands that read the graph (`results`, `pages`, `resolve`, `verify-run`, and the writes `set`, `body`, `link`, `unlink` and `remove`) stop with exit 1 when a page of the graph does not parse, has no type or cannot be read, or when a folder of the graph cannot be listed. 1 line on stderr names the file. Before, they skipped the page or the folder and gave a wrong answer with exit 0. `check` names a folder that it cannot list.

## What Was New in v1.9.0

- No agent runs code that the model writes. The agents have no `Bash` tool. The skills `discover` and `wtp-check` run the scripts (`uv run`) between the agent starts, and the agents read the result files.
- The agents `orchestrator` and `wtp-check-runner` are gone. The `discover` skill runs the phases and the `wtp-check` skill runs the price check.
- The skill starts the agents one at a time, in the foreground. A person's run works the same as before.
- New scripts for phases 6 to 9 (`run_phase_6.py` to `run_phase_9.py`), `jtbd_state.py merge-needs` and `jtbd_state.py place-result`.
- Each agent has a narrow `tools:` line: `Read, Write`, and `Glob` for `output-assembler` and `wtp-validator`.

## What Was New in v1.8.0

- A run now writes its output as the `jtbd` graph in `docs/jtbd/`. The skills `discover` and `wtp-check` call `jtbd_graph.py write-run` at the end of a run.
- Three new skills: `setup`, `ask` and `learn`. A hook checks the graph after each write.
- At the end of `discover`, `wtp-check` and `quick-validate`, the skill asks one question: "Learn these results?" On yes, `learn` confirms the pages.
- Four files at the root of `.jtbd-market-discovery/` are not written any more: `job-statement.json`, `job-steps.json`, `customer-segments.json` and `final-output.json`. The graph holds the same values. Four files stay, because other plugins read them: `customer-needs.json`, `opportunity-scores.json`, `evc-analysis.json` and `wtp-validation.json`.

## What Was New in v1.7.0

- The plugin has a brain: a graph of pages in `docs/jtbd/`. The save code is `scripts/jtbd_graph.py`.
- `jtbd_graph.py write-run` writes the pages of one run: the job, the steps, the outcomes, the segments, the willingness to pay, and the results. `results` and `pages` read them back.
- `jtbd_graph.py check` is the brain check.

## What Was New in v1.6.0

- Three skills replace the three commands: `discover`, `quick-validate` and `wtp-check`.
- The skills ask you the questions. A subagent cannot ask, so an agent writes a questions file and stops. The `discover` skill asks you, then goes on with the phase.
- Scripts run with `uv run`. Each script lists its own packages.
- The plugin result file standard, its checker and its tests are in the plugin folder.
- Seven defaults are registered in `result-file.json`. Each default that a run used is named in the result file.

See `CHANGELOG.md` for the full list.

## What the plugin does

- **Structured discovery.** It guides you through JTBD analysis with Outcome-Driven Innovation (ODI).
- **Value in money.** It calculates Economic Value to Customer (EVC).
- **Behavior segments.** It finds groups by what people do, not by demographics.
- **Price check.** A 6-layer framework tests that the price is realistic.
- **Hand-off.** It offers the next skill at the end of a run: `/product:explore`, `/gtm` and `/pricing:price`.

### Methods

1. **Outcome-Driven Innovation (ODI)** finds and ranks customer needs.
2. **Economic Value to Customer (EVC)** measures the value that a customer gets: time, errors, revenue and risk.
3. **Christensen's forces** show why people switch: push, pull, anxiety and habit.
4. **Multi-dimensional segmentation** joins needs, circumstances and behavior.
5. **6-layer WTP validation** checks willingness to pay with statistics, comparisons and economics.

## Requirements

- Claude Code 2.1.110 or later.
- The `knowledge` plugin. It installs with this plugin, because `plugin.json` names it as a dependency.
- [`uv`](https://docs.astral.sh/uv/) on your path. The plugin scripts run with `uv run`. `uv` installs `pandas`, `numpy` and `scikit-learn` for the scripts that need them.

## Install

```
claude plugin marketplace add ai-advanced-futures/cc-plugins
claude plugin install jtbd-market-discovery@cc-plugins
```

## Skills

| Skill | Use it to | Time |
|---|---|---|
| `/jtbd-market-discovery:discover` | Run the 10 phases, from the job to the validated opportunity | 45 to 90 minutes |
| `/jtbd-market-discovery:quick-validate` | Start at phase 6 when you have survey data | 15 to 30 minutes |
| `/jtbd-market-discovery:wtp-check` | Test one price with the 6-layer framework | 10 to 20 minutes |
| `/jtbd-market-discovery:setup` | Add the router block for the `jtbd` graph to `CLAUDE.md` | 1 minute |
| `/jtbd-market-discovery:ask` | Ask a question about the runs in the graph | 1 minute |
| `/jtbd-market-discovery:learn` | Confirm the pages of a run, or save other results | 1 minute |

## The jtbd graph

The plugin keeps its output as a graph of pages. The graph is named `jtbd`. Its folder is `docs/jtbd/`, and `.claude/knowledge.json` lists it.

- **Page types.** `Run`, `Job`, `JobStep`, `Outcome`, `Segment`, `WtpValidation` and `Result`. Each page except `Run` links to its run. A new run adds new pages and changes no page of an earlier run.
- **Write flow.** At the end of a run, the skill calls `jtbd_graph.py write-run`. The pages have `status: draft`. When `write-run` fails, the skill writes the line `GRAPH: FAILED <exit code> <first error line>`. No helper writes a page.
- **The question.** At the end of `discover`, `wtp-check` and `quick-validate`, the skill asks one question: "Learn these results?" On yes, the `learn` skill sets `status: stable` and adds a `verified` entry to each page of the run. On no, the pages stay `draft`. With `--defaults`, the skill asks nothing.
- **The hook.** After a write to the graph, a hook runs `regen`, the brain check and the general check of the `knowledge` plugin. The hook runs with `uv`. When `uv` is not on the path, it runs the same steps with `python3`.
- **Needs.** The `knowledge` plugin, `uv`, and Claude Code 2.1.110 or later.
- **Version control.** Your version control tracks the folder `docs/jtbd/`. To keep it out, add the line `docs/jtbd/` to `.gitignore`.
- **Questions.** Run `/jtbd-market-discovery:ask` with a question, for example "which outcomes are most underserved".

### discover

```
/jtbd-market-discovery:discover [--defaults] [market area]
```

The skill asks for the market area and what it needs for each phase. It stops at each checkpoint to show the result. Use `--defaults` to take each default answer and ask nothing.

The 10 phases:

1. Job identification
2. Job decomposition (12 to 15 universal steps)
3. Need generation (80 to 100 needs, 4 helpers, one at a time)
4. Time-task analysis
5. Survey design (optional)
6. Opportunity scoring (ODI)
7. EVC calculation
8. Segmentation. It runs after phase 7, because it reads the EVC.
9. WTP validation
10. Output generation

To continue a run, start `discover` again. The skill reads `state.json` and starts at the first phase that is not complete. When the run waits at a checkpoint and its turn is over, type `/jtbd-market-discovery:discover continue`, or `refine` and your text. A plain reply in the chat starts no phase and saves nothing, because the permissions of the skill end with its turn. The run replies with the command to type, and the command reads your reply from the conversation. When your reply asks for a change of the result that you see, `continue` applies your change, and the run stops at the same checkpoint. In phase 4, the run changes only the estimates that you name and calculates the costs again. In each other phase, the helper of the phase starts again with your change. When you close the question of a checkpoint with Esc in the permission mode `acceptEdits`, a plain `continue` can still make the run go on by itself and pass the checkpoint, so type the command. The command needs no new allow rule. If a reply tells you to add one to your settings, do not add it.

### quick-validate

Use it when you have a job statement, a needs list and a survey CSV with importance and satisfaction ratings. It imports the data, scores the opportunities, estimates EVC, finds segments and validates the price.

### wtp-check

Use it to test a price. The skill asks for the target price, the segment, the market context (B2B or B2C, competitors), the EVC estimate and the survey data if you have it. If you ran `discover` before, `wtp-check` reads the `p7.json` and `p8.json` of that run.

## When to use it

Use it to explore a new market, to check a product idea, to set a price, to find behavior segments or to rank features by customer value.

Do not use it when you know your market well, when you only change an existing feature, or when you cannot reach customers.

```
Do you have survey data?
├─ YES → /jtbd-market-discovery:quick-validate
└─ NO  → /jtbd-market-discovery:discover

Do you only need to test a price?
└─ /jtbd-market-discovery:wtp-check
```

## How it works

The `discover` skill asks the questions in your conversation. It runs the phases itself, and it starts one fresh helper for each phase that has a helper, one at a time. Phase 5, the survey design, has no helper: the skill does it itself. Between the starts, it runs the scripts with `uv run`. A helper is a forked skill: the `discover` skill starts it with the `Skill` tool and waits for its reply. Each helper reads its inputs from disk, writes its output to `.jtbd-market-discovery/<session>/pN.json`, and ends.

- **Small context.** Each helper uses about 5 to 10 thousand tokens. A single conversation that does all phases reaches about 143 thousand.
- **Safe state.** The output of each phase is on disk. A run survives a context compaction.
- **No model-written code.** No helper has `Bash`. A script gives each exact number, and the helper reads the result file.
- **Questions.** At a checkpoint a helper writes `questions.json` and ends with `QUESTIONS: <path>`. The skill asks you, writes `answers.json` and goes on.
- **No checkpoints.** A start with no `checkpoints` field never stops.

The state folder `.jtbd-market-discovery/` can hold your survey data. Do not commit it.

Phases 6 to 9 run a fixed script of the plugin with `uv run` (`run_phase_6.py` to `run_phase_9.py`). The skill runs it, and no helper writes code.

### Architecture

The C4 diagrams are in [docs/diagrams/jtbd-market-discovery-c4.md](docs/diagrams/jtbd-market-discovery-c4.md).

## Output

Each run writes these files to its session folder:

- `final-output.json` (the full result)
- `p1.json` to `p9.json` (the output of each phase)
- `state.json` (the state of the run)
- an executive summary

Each run also writes one result file, in the shared plugin result shape, as `result.json` in its session folder. The save code writes the `Result` pages from it. A halted run writes it too, with its gaps. [ADR-003](docs/adr/ADR-003-plugin-result-file.md) records the rules.

Example of an opportunity in `final-output.json`:

```json
{
  "opportunity_id": "O001",
  "title": "Minimize coverage gaps during critical periods",
  "scores": { "composite": 87, "odi_score_normalized": 82, "financial_score": 91 },
  "segment_id": "S001",
  "evc_monthly": 11513,
  "wtp_validated": 75
}
```

## Documentation

- [ADR-001](docs/adr/ADR-001-jtbd-plugin-architecture.md): plugin architecture
- [ADR-002](docs/adr/ADR-002-orchestrator-architecture.md): orchestrator architecture
- [ADR-003](docs/adr/ADR-003-plugin-result-file.md): the plugin result file
- [ADR-004](docs/adr/ADR-004-jtbd-knowledge-graph.md): the jtbd knowledge graph
- `references/`: ODI, universal job steps, need generation, EVC, WTP and segmentation guides
- `templates/`: job statement, job steps, survey, forces, time-task and output schema

## Grants that a caller must give

A plugin run of this plugin gets no permission from its own tools list. The session that starts it must give these grants, or a run in the default mode refuses the calls and writes no result. `<plugin root>` is the absolute path of the install folder of this plugin. `<answers path>` is the file that the `plugin-run` block names, and it needs a grant only when it is outside the project. Each is an absolute path, so a rule has 2 slashes, for example `Read(//srv/plugins/pricing/**)`. `caller-grants.json` holds the same list.

<!-- caller-grants:start -->
```
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/composite_scorer.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/composite_scorer.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/jtbd_graph.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/jtbd_graph.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/jtbd_state.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/jtbd_state.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/report_exporter.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/report_exporter.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/run_phase_6.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/run_phase_6.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/run_phase_7.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/run_phase_7.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/run_phase_8.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/run_phase_8.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/run_phase_9.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/run_phase_9.py*)
Bash(uv run --quiet --directory <plugin root> <plugin root>/scripts/survey_adapter.py*)
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/survey_adapter.py*)
Edit(/.jtbd-market-discovery/**)
Read(/<plugin root>/**)
Read(/<answers path>)
```
<!-- caller-grants:end -->

The skills `discover` and `wtp-check` use the file tools to write only in `.jtbd-market-discovery/`: their grant is `Edit(/.jtbd-market-discovery/**)`, so each other file tool write asks you. Their scripts write the pages of a run in `docs/jtbd/`. Some scripts also take a path and write there, and the `Bash` rule of each script does not limit that path: `run_phase_6.py` to `run_phase_9.py` (`--out`), `run_phase_6.py` (`--categories`), `survey_adapter.py` (`--output` and `--raw-output`), `report_exporter.py` (`--output-dir`), `jtbd_graph.py` (`--root` and `init`) and `jtbd_state.py` (`--base` and `--session-dir`). The skills `learn` and `quick-validate` can write any path in the project, because their grant is `Write`.

## Troubleshooting

**The CSV does not parse.** Use commas, not tabs. Check that the column names match: `need_id`, `need_description`, `importance`, `satisfaction`. Put double quotes around text that holds a comma.

```csv
need_id,need_description,importance,satisfaction
N001,"Minimize time to estimate departure time",9.2,3.1
N002,"Reduce likelihood of arriving late",9.5,2.8
```

**WTP validation fails for a price that looks fair.** Compare the price with the EVC. The optimal price is 10 to 30% of the EVC. Read the layer that failed in `p9.json`.

**Segmentation finds no distinct groups.** Use more survey responses, or a different segment count.

**All ODI scores are almost equal.** Check that the satisfaction ratings differ from the importance ratings.

**A script fails to start.** Check that `uv --version` works. Read the error text that `uv run` prints.

**A run takes too long.** Use `quick-validate`, or `discover --defaults`.

## Tests

```
python3 -m pytest plugins/jtbd-market-discovery/tests -q
```

Install `plugins/jtbd-market-discovery/requirements-dev.txt` first.

## License

MIT. The notice of the source plugin is in `NOTICE`.

## Hook switches

Each command hook of this plugin has a switch, an environment variable.

| Switch | Events and matchers | What stops at `0` |
|---|---|---|
| `CC_PLUGINS_JTBD_MARKET_DISCOVERY_BRAIN_HOOK_ENABLED` | PostToolUse `Write\|Edit` | The graph check and the regen after a write to the graph of the plugin. |

Only the value `0` turns a hook off. Each other value, and no value, keeps it on.

Example: put this in `.claude/settings.json` (for each person of the project) or in `.claude/settings.local.json` (for you only):

```json
{"env": {"CC_PLUGINS_JTBD_MARKET_DISCOVERY_BRAIN_HOOK_ENABLED": "0"}}
```
