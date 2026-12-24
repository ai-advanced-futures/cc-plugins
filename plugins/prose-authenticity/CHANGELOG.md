# Changelog

## 0.7.8

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 0.7.7

- check and humanize make their run folder with `lib/run_dir.py make`, in place of `date -u` and 2 `mkdir` calls. A named rule grants it, so a run in the default mode does not stop on these calls.
- humanize copies the accepted candidate to `<run_id>/output/` with `lib/run_dir.py output`, in place of `mkdir` and `cp`.
- check and humanize have the rule `Edit(/.prose-authenticity/**)`, so their `Write` calls in the run folder are granted.
- profile no longer asks to confirm the sample files. It runs `lib/profile_store.py samples` with the paths of `$ARGUMENTS`. With fewer than 3 files, or with a missing file, it stops and shows the line of the script. To continue, give 3 or more sample files that exist.
- The run folder is `.prose-authenticity/run-<time>`; when that name exists, the script adds `-2` to `-99`. A link or a file at `.prose-authenticity` stops the run with the line `run_dir: .prose-authenticity is a link or not a folder`. Remove the link or the file, then run again.
## 0.7.6

- New stop: correctness_checker, ste_checker, zone_parser, extract_prose and fault_delta refuse an `--out` path outside `.prose-authenticity/` of the project, also through `..` or a link. They exit 1 and write no file. Give an `--out` path inside `.prose-authenticity/` (STORY-348).

## 0.7.5

- The helpers detection-analyst, extraction-agent, humanizer and question-adjudicator are forked skills (D-1064). check and humanize start them with the `Skill` tool, and they run in the foreground in an interactive session too.
- The humanizer can now read the bundled voice profile.
- humanize still starts `grounded-synthesis:grounded-synthesis-orchestrator` with the `Agent` tool, because that agent starts its own agents. In an interactive session, that call can go to the background.
- The README no longer gives the rule `Bash(uv run <folder of grounded-synthesis>/lib/*)`. That rule did nothing: Claude Code approves no `uv run` call with an allow rule (D-10828). In a headless run, humanize skips the fact baseline step. In an interactive run, the grounded-synthesis agent asks for each call.

## 0.7.4

- The helper `voice-profiler` is a forked skill (D-1064). The command `profile` starts it with the `Skill` tool, and it runs in the foreground in an interactive session too.
- The helper reads the samples with the Read tool.

## 0.7.3

- The commands `check`, `humanize` and `profile` name each `lib/` file that they run in their Bash grant (`lib/<file> *`). Before, the grant `lib/*` also permitted `uv run` of a file outside the `lib/` folder through a path with `..`, and of each `lib/` file that the command does not run (STORY-313).

## 0.7.2

- `/prose-authenticity:profile` starts the agent `voice-profiler` in the foreground with `run_in_background: false`, and says so in a line at the top. Before, the agent could start in the background and return in a new turn that did not have the `allowed-tools` of the command, and `profile_store.py validate` was refused (STORY-312).

## 0.7.1

- `/prose-authenticity:humanize` no longer adds a sentence about shell commands to the prompt of the `grounded-synthesis` agent, because that agent now holds the rule, from `grounded-synthesis` 0.4.7 (STORY-191). Use `grounded-synthesis` 0.4.7 or later.

## 0.7.0

This version gives each agent a narrow tool grant (STORY-123).

- No agent has the tool `Bash` or `Agent`. Each agent has a `tools:` line, and
  the line holds only `Read` and `Write`, or `Read`.
- The agent `orchestrator` is gone. The command `humanize` runs the loop in the
  main conversation. The command `check` runs the `/check` steps. Both commands
  start the sub-agents with the Agent tool and the full agent names.
- The commands `check`, `humanize` and `profile` have `allowed-tools` for
  `uv run ${CLAUDE_PLUGIN_ROOT}/lib/*`. The commands `check` and `humanize` also
  allow the hf tier command (`uv run --with torch==2.15.0 --with transformers==5.22.2`). The
  versions are pinned, so a new release does not run without a review.
- The agent `detection-analyst` has the tool `Read` only. It reads the JSON
  files that the command wrote, and it returns the report as text. The command
  saves `report.md`, because the runtime refuses a file write by a sub-agent for
  a report.
- The scripts `zone_parser.py`, `correctness_checker.py`, `ste_checker.py` and
  `fault_delta.py` have the option `--out <path>`. They write the JSON to the
  file and print one line. An error exit writes no file.
- The script `run_detectors.py` has the option `--gate-error-file <path>`. It
  replaces `--gate-error`. A message from an agent reaches the script as a file,
  never as an argument. The old option is an error (exit code 2).
- Each placeholder in a command line is in single quotes. A value cannot add a
  second command.
- The plugin no longer prints the line `DONE: prose-authenticity`.
- The new test `tests/unit/test_agent_grants.py` fails when an agent holds a
  wide grant.

## 0.6.0

This version is the port of the plugin to this repository.

- The plugin has no contract with a host system of the source repository. No
  agent has a mode that skips a question, and no agent asks the person a
  question.
- The commands `profile` and `setup` ask the questions. All four commands
  dispatch the agents with the Agent tool and the full agent names.
- The skills have bare names that equal the names of their folders.
- Each script runs with `uv run ${CLAUDE_PLUGIN_ROOT}/lib/<file>.py` and has a
  PEP 723 header.
- The fact check dispatches `grounded-synthesis:grounded-synthesis-orchestrator`.
  When that agent fails, the run goes on with 2 iterations at most and marks
  the output UNVERIFIED FACTS.
- `fact_gate.py` stops with exit code 1 when the handoff file has the status
  failed.
- `extract_prose.py` has the option `--out`. `hf_detectors.py` prints its
  availability when it runs as a script.
- The live tests are in `tests/integration/`. They run with `make itest TIER=hf`.

## 0.5.0

The version of the source repository. The next versions are in this file.
