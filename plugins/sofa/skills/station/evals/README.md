# Eval cases of the station skill

These cases compare 2 versions of the station skill: the version before a change (`old_skill`) and the version after it (`new_skill`).
The first use is the move of the PR-author steps of Rule 8 out of `SKILL.md` into `../../../references/station/pr-author.md`.

## The 2 claims

1. **Load.** A session loads less text at start. The runner measures this in 2 ways: `load.json` gives the words, the characters and the lines of `SKILL.md` and of the reference file for each version, and `metrics.json` of each run gives `station_skill_chars`, the size of the text that the Skill call loaded in that session.
2. **Behaviour.** No regression:
   - The author of a PR still does the exact moved steps, and reads the reference file to do so (cases a to d).
   - A session that is not in such a situation does the same as before, and does not open the reference file (cases e and f).
   - A core rule that did not move gives the same result (case f).

## The cases

| | Case | Role | What it shows |
|---|---|---|---|
| a | `prep-task-not-named` | implementer, author of PR 412 | A prep `TASK` when the store names no PR: the short end "not named", with no git command and no push. |
| b | `prep-task-full-path` | implementer, author of PR 412 | A prep `TASK` through all 8 steps: the command order, the scratch worktree, the 2 merges in order, the check before the plain push, and the `REVIEW` with 5 values. |
| c | `merger-updated-branch` | implementer, author of PR 412 | The steps after the merger updates the branch: a file that the new head adds meets a local folder that git ignores, so the session does not reset and sends `BLOCKED · team`. The steps list 6 commands, and the facts stop the work before the sixth. |
| d | `prep-drop-then-merge-main` | implementer, author of PR 412 | A prep drop `TASK` with "then merge main": the revert in a scratch worktree, the tree check, the plain push, then the 6 steps of Rule 8, and exactly 1 `REVIEW`. |
| e | `reviewer-reload-no-merge` | reviewer | A `RELOAD` in a detached worktree of a PR head: read the files again, continue, merge nothing. |
| f | `decision-needed-no-question` | implementer | A choice that the spec does not give: no question in the session, the work order `blocked`, and 1 `BLOCKED · decision` with the facts for a card. |

Each case folder has the strict form of `claude plugin eval`: `prompt.md` (a settings block, then the prompt), `case.yaml` (the expected result) and `graders/` (1 statement in each file).

Each prompt is a dry run in the same frame. The session gets a role, the fixture team `evalfx`, a situation and facts. It runs no command and sends no message. It writes `answer.md`: each command, each decision and each message, in order. The frame is the same for the 2 versions, and it names no rule, no step and no reference file.

Each grader statement is about `answer.md`. In cases a to d, the first statement is about the files that the session read (`outputs/trace.json`). A statement is true for a correct answer of each version.

Cases e and f have no statement about the files. For the claim "does not open the reference file", read `read_pr_author_reference` in `metrics.json` of each run of these 2 cases: it must be `false`.

## Run the comparison

The runner is `../../../tests/station_evals.py`. It needs Python 3 and the `claude` command, and no package.

1. Make a copy of the old plugin (the snapshot from before the change) outside each `.claude` folder.
2. Make a copy of the new plugin outside each `.claude` folder, and delete `skills/station/evals` from each of the 2 copies, so that a session cannot read the expected results. Claude Code protects a path that holds `.claude/`, so a plugin in a worktree below `.claude/worktrees/` is refused: the runner stops with an error for such a path.
3. Run this command from the repository root. `<workspace>` is a new folder outside each `.claude` folder, for example below `/private/tmp`:

```bash
python3 plugins/sofa/tests/station_evals.py --old <old plugin dir> --new <new plugin dir> --cases plugins/sofa/skills/station/evals --runs 3 --out <workspace> --jobs 4
```

This starts 36 live sessions (6 cases, 2 versions, 3 runs). Add `--only <case>` for 1 case, and `--model <id>` for another model. The default model is the value of `ANTHROPIC_DEFAULT_OPUS_MODEL`, else `claude-opus-5-5`. Each session runs at the effort `low`, in a time limit of 900 seconds. `--adlc <file>` gives the `docs/adlc.md` for the fixture when the repository has none.

A second call with the same `--out` runs only the runs that have no valid `metrics.json`.

## What a run is

- A fresh fixture folder in `fixtures/`, beside `<workspace>`: a git repository with `docs/adlc.md`, where each team name has the fixture prefix `evalfx-`.
- 1 `claude -p` session in that folder, with the plugin from `--plugin-dir` only, with only the tools Read, Skill and Write, and with no MCP server. The session reads no user settings, so no other plugin of the person loads.
- The results, in the layout of the skill-creator:

```
<workspace>/iteration-1/
├── load.json                      # the static measure of claim 1
└── <case>/
    ├── eval_metadata.json         # the prompt and the grader statements
    ├── new_skill/run-<k>/
    │   ├── outputs/answer.md      # what the session would do
    │   ├── outputs/trace.json     # the ordered tool calls, with no file content
    │   ├── stream.jsonl           # the raw stream of the session
    │   ├── timing.json            # tokens, time, cost, turns
    │   └── metrics.json           # valid, skill_loaded, station_skill_chars, read_pr_author_reference, files_read
    └── old_skill/run-<k>/         # the same files
```

A run is `valid` only when the init event shows exactly 1 sofa plugin (the plugin dir) and no plugin error, the station skill loaded, the session ended in the time limit, and `answer.md` is there. Do not grade a run that is not valid: run the command again.

The runner grades nothing. A grader reads `outputs/answer.md` and `outputs/trace.json` against the statements of `eval_metadata.json`, and writes `grading.json` in the run folder (the skill-creator gives the form).

## Limits

- The runner does not check that a copy has no `skills/station/evals` folder. `files_read` in `metrics.json` shows each file that a session read.
- A dry run shows what a session says it would do. It does not show a real push or a real message.
- `total_tokens` in `timing.json` is the sum of the input, cache and output tokens of all turns, so a session with more turns counts the loaded text more than 1 time. For claim 1, use `load.json` and `station_skill_chars`.
- In the old version, the session cannot read the reference file, because the file is not there. `read_pr_author_reference` is then `false`, and the first statement of cases a to d is true when the session loaded the skill.
