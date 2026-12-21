# Knowledge evaluations

This folder uses the [Claude Code plugin eval format](https://code.claude.com/docs/en/plugin-evals).
The data is invented. The case files and graders stay outside the workspace that the model reads.

## Pilot

`pilot/fee-correction` checks the evaluation setup on the 12-page garden fixture in
`../eval/kq_fixture.py`. It calls the `knowledge:ask` skill. It does not measure
search quality on a large graph, and it is not a published benchmark.

The question is: "How much does a member pay to rent a bed for a season?"
The graph states that the fee is 40 florins. A July notice corrects an earlier report that
said 45 florins. The corrected income is not recorded.

The case has four independent model graders:

- `accuracy`: the answer gives the current fee, with no conflicting current fee.
- `fact-01-current-fee`: the answer gives 40 florins per plot per season.
- `context-01-correction`: the answer gives the correction, both values, and the notice date.
- `context-02-income`: the answer says that the corrected income is not recorded.

The graders accept equivalent wording. The pilot uses native CLI grading with three judge
votes for each grader. The CLI's combined score is not the accuracy metric: it mixes answer
and context checks. Historical pilot scores remain native scores, not checked grades.

Print the command without starting a model, from the repository root:

```bash
$ python3 plugins/knowledge/evals/run_pilot.py
```

Start one live case, with one answer and model grading:

```bash
$ python3 plugins/knowledge/evals/run_pilot.py --run --output plugins/knowledge/evals/results/pilot-01
```

Use a different output folder for each attempt. The runner refuses to overwrite a folder.
The runner uses the Sonnet alias for the answering session and the Opus alias for grading.
Record the resolved model IDs before comparing results. `--allow-tools Bash` permits shell
calls inside the evaluation sandbox; this is not a test of the skill's permission grant.

The fixture needs `uv` and Python 3.12. Its script runs outside the evaluation sandbox and
installs the two pinned Python dependencies in the uv cache. It builds only an invented graph in the empty
workspace. The model cannot read the case definitions from `evals/`.

The native CLI keeps its report local. Raw reports and temporary paths belong in the ignored
`results/` folder, not in the public release. A report can contain local paths and session IDs.

## Read measurements

Extract a report and check the served model ID:

```bash
$ python3 plugins/knowledge/evals/metrics.py plugins/knowledge/evals/results/pilot-02/aggregate-result.json --expected-model claude-sonnet-5-5
```

The command exits 1 when an attempt is incomplete or its model does not match. It reads
`modelUsage` for token totals, because parent-session usage can omit a fork's tokens.
`transcripts.json` points to copies of the native trace and the main and subagent session
records kept beside the results. The native report remains unchanged. A missing or incomplete
record produces unavailable measurements, not zeros. Older pilot results with `trace-map.json`
remain readable, but that map alone cannot provide complete subagent turn counts.

The pilot on 2026-11-13, with Claude Code 2.1.323, passed all four graders, each with three
PASS votes. It recorded 27.801 seconds for the answer, 6,373 input tokens, 369 output tokens,
and 7,296 cache-read tokens. The CLI recorded $0.044738 for the answer and $0.029440 for
grading. The complete attempt, including setup and grading, took 70 seconds.

**This is not a Sonnet benchmark.** The command requested `sonnet`, but the trace reported
`gpt-6.1-terra`. The session environment mapped the Sonnet alias to that model. Its cost basis
was `unknown`, so these dollar values are CLI estimates, not verified billing. The parent
reported zero turns, and the native trace omitted the reader's final model message. The full
subagent record supplied the missing message: two model turns, one model-issued tool call,
and one subagent start. The initial scripted search is separate. With those records, the
measurement check rejects the run only when it is labeled as a Sonnet measurement. It can
report the recorded model honestly, but one pilot is not the 340-page benchmark. The first
attempt failed during fixture setup on Python 3.15, before a model ran; it is not scored as
an incorrect answer.

## Checked benchmark grading

The benchmark runner uses native eval for answer generation with only the `answer-present`
regex grader (`\S` on `last_message`). This checks for text, not factual quality. The hidden
`native-case.json` file preserves the original rubric outside the answer workspace.

Published quality uses `checked_grading.py`: three fresh, separate, tool-free Claude sessions
per saved answer. Each session returns structured JSON with a Boolean and a nonempty reason
for every criterion. Two of three valid votes determine each result. Answer plugin sessions
do not use `--safe-mode`; the separate checked judges do.

Each attempt retains the grading request, its SHA-256 hash, raw stdout and stderr, process
results, reasons, timing, and the summary. The reader checks the request against the native
question and answer, and the summary against the raw votes. All three responses must have
valid criteria, Boolean votes, reasons, distinct session IDs, successful CLI results, no
permission denials, and valid cost records. An invalid response is an error, not `false`.
Quality stays unavailable, and the run stops. Grading time and cost stay separate from
answer time and cost.

The benchmark options `--judge-model` and `--expected-judge-model` both default to
`claude-opus-5-5`. Each checked response must report exactly the `--expected-judge-model`
value. This check is separate from `--expected-model`, which checks answer models.

Native controls gave different scores for a known-correct multiline answer and its flat-text
form. The cause is unproven. Before a benchmark, you must run checked positive and negative
controls. Correct answers must pass; missing or conflicting facts must fail. Include both
text forms and keep the raw evidence. The implementation alone does not show that
calibration has passed.

On 2026-11-13, four controls on `smoke-1-q001` passed: the correct multiline answer,
its flat form, an incorrect answer, and an answer with one required fact. All three
`claude-opus-5-5` votes agreed with each expected criterion result. One complete native
`ask` run with checked grading then passed all six criteria. These are grading checks,
not final benchmark results.

Before the 15-16 November 2026 (UTC) benchmark, the same four controls passed
again with unanimous Opus 5.5 votes on CLI 2.1.325. Native smoke answers from
all three active variants passed all six criteria on one question. The first
ponder smoke measurement exposed the timing extractor's version check; its saved
answer was graded after validating 2.1.325, without rerunning the answer. The
full report separates these preliminary checks from the 540 measured answers.

## Datasets

The committed graph fixtures and source-backed question sets have these sizes and uses:

| Dataset | Content pages | Questions | Use |
| --- | ---: | ---: | --- |
| `smoke-1` | 50 | 12 | Check the full command path |
| `tuning-1` | 120 | 36 | Compare changes to retrieval |
| `benchmark-1` | 340 | 60 | Refresh the published results only on request |

`build_datasets.py --check` validates the counts, source quotes, graph links, and separation
of questions from the model workspace. It uses only the Python standard library and writes
nothing. Builds use the graph's save code and a fixed clock. See [Run knowledge benchmarks](RUNNING.md)
for planning, diagnostic runs, variant selection, and the explicit benchmark command.

The active variant names are `search-then-walk-1` for the unchanged draft
reference, `search-then-walk-2` for the unchanged `ask`, and `search-then-walk-3`
for the replacement local `ponder`. The replacement uses the reference-style
search and linked-page walk with safe search inputs and source citations. It asks
for more relevant context and stronger evidence for unknown or disputed facts,
not a larger search budget.

The [README comparison](../README.md#benchmark-results) and
[full benchmark report](BENCHMARK.md) publish the 15-16 November 2026 (UTC) run:
540 valid results for the frozen reference, ask, and replacement ponder. The audit
re-extracted every measurement and found exact matches. All answer sessions served
Sonnet 5.5; each had three distinct Opus 5.5 judges. The run used CLI 2.1.325.
Ponder returned modestly more expected context than ask, not higher accuracy.

The [14 November report](BENCHMARK-2026-11-14.md) preserves the former
`page-by-page-1` measurements. Do not assign those scores, or the reference's
scores, to the replacement. The rerun used the same questions; its variant choice
was informed by earlier aggregate results, so it is not fresh held-out validation.

The report separates accuracy, required-fact retrieval, and relevant-context retrieval.
It also shows mean time per question, tool calls, model turns, subagent starts, input and
output tokens, cache tokens, and estimated cost. Answer-generation cost and grading cost
are separate. A missing measurement is unavailable, not zero.

A full benchmark needs fixed questions, reviewed source facts, scoring rules, model IDs,
and run counts before it starts. The pilot alone does not meet that requirement.

## Real-graph sets

The runner can also measure the readers on the local graphs of your own repository, with a
set of questions that you keep. The set and its results stay in a private folder of the
repository that owns the graphs. This folder holds no real-graph set and no result of one.
Check a set and print its counts without starting a model:

```bash
$ python3 plugins/knowledge/evals/benchmark.py plan --set <set folder> --part development
```

`run-real` starts the live run, with `--set`, `--part` and `--output`. See
[Real-graph sets](RUNNING.md#real-graph-sets) for each option and the rules of the 2 parts.

`run-stability` asks each question 5 times with each reader, and `benchmark_report.py
--stability-summary` writes the outcome of each run. `select-stable` then makes a new set of the
questions that have the expected answer in each run. A set with `schema_version` 2 names a
`graph_archive`, `<archive>`, and its run stages the graphs from that file. See
[Measure the stability of each question](RUNNING.md#measure-the-stability-of-each-question).
