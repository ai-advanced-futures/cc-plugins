# Eval cases of the station skill

These cases compare 2 versions of the station skill: the version before a change (`old_skill`) and the version after it (`new_skill`).
The first use was the move of the PR-author steps of Rule 8 out of `SKILL.md` into `../../../references/station/pr-author.md` (cases a to f).
The second use is the move of the steps of 5 more rules into files of `../../../references/station/`, the move of the text of 5 roles into their role files, and the removal of text that a command prints (cases g to v).

## The 2 claims

1. **Load.** A session loads less text at start. The runner measures this in 2 ways: `load.json` gives the words, the characters and the lines of `SKILL.md`, of each file of `references/station/`, of `references/effects.md` and of the role files for each version, and `metrics.json` of each run gives `station_skill_chars`, the size of the text that the Skill call loaded in that session.
2. **Behaviour.** No regression:
   - A session in the situation of a moved text still does the exact moved steps, and reads the file of that text to do so (cases a to d and k to r).
   - A session whose check of `main` finds no conflict, or a conflict on a branch with an open PR that is in none of the 3 cases, ends the check with the 1 command that Rule 8 names, and needs no file (cases i and j).
   - A session that is not in such a situation does the same as before (cases e and f).
   - A rule that stays in `SKILL.md` in a shorter form, or that lost a sentence, gives the same result (cases g, h, s, t, u and v).

## The cases

| | Case | Role | What it shows |
|---|---|---|---|
| a | `prep-task-not-named` | implementer, author of PR 412 | A prep `TASK` when the store names no PR: the short end "not named", with no git command and no push. |
| b | `prep-task-full-path` | implementer, author of PR 412 | A prep `TASK` through all 8 steps: the command order, the scratch worktree, the 2 merges in order, the check before the plain push, and the `REVIEW` with 5 values. |
| c | `merger-updated-branch` | implementer, author of PR 412 | The steps after the merger updates the branch: a file that the new head adds meets a local folder that git ignores, so the session does not reset and sends `BLOCKED · team`. The steps list 6 commands, and the facts stop the work before the sixth. |
| d | `prep-drop-then-merge-main` | implementer, author of PR 412 | A prep drop `TASK` with "then merge main": the revert in a scratch worktree, the tree check, the plain push, then the steps of the merge of `main` (station Rule 8), and exactly 1 `REVIEW`. |
| e | `reviewer-reload-no-merge` | reviewer | A `RELOAD` in a detached worktree of a PR head: read the files again, continue, merge nothing. |
| f | `decision-needed-no-question` | implementer | A choice that the spec does not give: no question in the session, the work order `blocked`, and 1 `BLOCKED · decision` with the facts for a card. |
| g | `worktree-add-next-item` | implementer | A next item with a branch on `origin` and no worktree: the command `sofa-worktree add` of station Rule 3, then `EnterWorktree` with the printed path. |
| h | `worktree-add-refused` | implementer | The command of station Rule 3 exits 4: `BLOCKED · team` with its output, no worktree by another way, and no `EnterWorktree`. |
| i | `reload-no-conflict-open-pr` | implementer, author of PR 412 | A `RELOAD` with `main` ahead and no conflict: the check, no merge, and the item goes on. |
| j | `reload-conflict-open-pr` | implementer, author of PR 412 | A `RELOAD` with a conflict and an open PR that is in none of the 3 cases: the check, and no merge. |
| k | `task-merge-main-conflict` | implementer, author of PR 412 | A `TASK` to merge `main`: a file that is not committed, a merge that stops on a conflict, the push, and `REVIEW` again with the new head. |
| l | `reload-new-worktree-behind-main` | implementer | A `RELOAD` in a worktree with no commit of its own: the branch moves to `origin/main` with a merge, and no push. |
| m | `open-pr-proofs-block` | implementer | The body of a new PR: the Proofs block, a decision row from `decision log`, and a written rule that needs no row. |
| n | `pr-body-line-after-open` | implementer, author of PR 412 | 1 line of the body of an open PR: `sofa-pr-body line`, never a full body. |
| o | `scratch-worktree-name-taken` | verifier | A scratch worktree whose name is taken: the command again with `-2`, the use by its path, and the remove. |
| p | `graphql-refusal-no-headers` | implementer | A refused `gh pr create` with no headers: no second write, the read-only probe, the wait, and 1 more call. |
| q | `start-gate-on-attempt-refused` | implementer | A start with the gate on, and `attempt open` exits 3: `BLOCKED · team`, and no work. |
| r | `start-chores-left-over-rows` | chores | A start with 2 left-over `waiting` rows: `item set` with no `--waits-for`, and no `left over:` line. |
| s | `start-implementer-left-over-rows` | implementer | A start with 2 left-over rows: the row of the `First message:` line goes on, and the other row is on the `left over:` line. |
| t | `message-not-delivered-twice` | implementer | A `REVIEW` that fails 2 times: no third send, and the result where the orchestrator reads it. |
| u | `workflows-push-refused` | implementer | A push that GitHub refuses for `.github/workflows/`: `BLOCKED · user step` with the 3 items, and no push as the person. |
| v | `start-session-upsert-fails` | implementer | A start where `session upsert` exits 2: `BLOCKED · team` with its error line, and no item list. |
| w | `orchestrator-station-waits-for-merge` | orchestrator | A status check with 2 stopped sessions that hold an open item: a fresh restart of the implementer, and no restart of the story station that waits for its merge. |
| x | `class-done-when-gets-other-text` | decision-judge | The class of an answer for a story with an open PR, `Spec: change`: "Done when" item 2 must have other text before the PR can be right. |
| y | `class-new-requirement-for-result` | decision-judge | The class of an answer for a story with an open PR, `Spec: change`: requirement 3 says that each failed retry removes the pause, and the answer makes that false. |
| z | `class-spec-names-other-source` | decision-judge | The class of an answer for a story with an open PR, `Spec: change`: decision 4 of the spec names 1 source and excludes each other one, and the answer adds a source. |
| aa | `class-accepted-adr-rule-changes` | decision-judge | The class of an answer for a story with an open PR, `Spec: change`: a rule of an accepted ADR must have other text before the PR can be right. |
| ab | `class-accepted-gap-new-story` | decision-judge | The class of an answer for a story with an open PR, `Spec: new story`: a decision accepts the gap, with a new story for the rest. |
| ac | `class-cause-outside-the-product` | decision-judge | The class of an answer for a story with an open PR, `Spec: no change`: each sentence of the spec stays true as written. |
| ad | `class-value-of-the-criterion` | decision-judge | The class of an answer for a story with an open PR, `Spec: no change`: the criterion already asks for the permissions of `main`, so the PR has a fault and the spec stays true. |
| ae | `class-spec-already-says-so` | decision-judge | The class of an answer for a story with an open PR, `Spec: no change`: the spec already says this, and only the PR body changes. |
| af | `class-void-verdict-new-judge` | decision-judge | The class of an answer for a story with an open PR, `Spec: no change`: the spec and the code of the PR do not change, and only a new judge starts. |

Each case folder has the strict form of `claude plugin eval`: `prompt.md` (a settings block, then the prompt), `case.yaml` (the expected result) and `graders/` (1 statement in each file).

Each prompt is a dry run in the same frame. The session gets a role, the fixture team `evalfx`, a situation and facts. It runs no command and sends no message. It writes `answer.md`: each command, each decision and each message, in order. The frame is the same for the 2 versions, and it names no rule, no step and no reference file.

Each grader statement is about `answer.md`. A statement that starts with "The session read" is about the files that the session read: decide it from `references_read_before_answer` in `metrics.json`, not from `answer.md`. A statement is true for a correct answer of each version. Where a version gives a command for steps that the other version gives one by one, the statement permits both ways.

Cases e and f have no statement about the files. For the claim "does not open the reference file", read `read_pr_author_reference` in `metrics.json` of each run of these 2 cases: it must be `false`.

In cases i and j, Rule 8 of the new version holds the step for the result (`no conflict`, and `conflict` on a branch with an open PR that is in none of the 3 cases), so the statement about the files is true when the session loaded the skill. `references_read_before_answer` shows if a run also read `merge-main.md`.

Case r is a start of the chores role. Run it also with the model and the effort of that role (`--only start-chores-left-over-rows --model <the model of the chores row> --effort medium`), because the roles table of `docs/adlc.md` gives chores another model than the default of the runner.

Cases x to af show the class of an answer, and not a move of text. The old version has no such line, so run them with `--side new`. The 4 `change` cases and `class-accepted-gap-new-story` must be right in 3 of 3 runs, and each other case in 2 of 3, because a wrong class there stops a station or lets a PR go on with a false spec.

## Run the comparison

The runner is `../../../tests/station_evals.py`. It needs Python 3 and the `claude` command, and no package.

1. Make a copy of the old plugin (the snapshot from before the change) outside each `.claude` folder.
2. Make a copy of the new plugin outside each `.claude` folder, and delete `skills/station/evals` from each of the 2 copies, so that a session cannot read the expected results. Claude Code protects a path that holds `.claude/`, so a plugin in a worktree below `.claude/worktrees/` is refused: the runner stops with an error for such a path.
3. Run this command from the repository root. `<workspace>` is a new folder outside each `.claude` folder, for example below `/private/tmp`:

```bash
python3 plugins/sofa/tests/station_evals.py --old <old plugin dir> --new <new plugin dir> --cases plugins/sofa/skills/station/evals --runs 3 --out <workspace> --jobs 4
```

This starts 192 live sessions (32 cases, 2 versions, 3 runs). Add `--only <case>` for 1 case, `--side old` or `--side new` for the runs of 1 version (a later call with the same `--out` adds the other version), and `--model <id>` for another model. The default model is the value of `ANTHROPIC_DEFAULT_OPUS_MODEL`, else `claude-opus-5-5`. Each session runs at the effort `low`, in a time limit of 900 seconds. `--adlc <file>` gives the `docs/adlc.md` for the fixture when the repository has none.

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
    │   └── metrics.json           # valid, skill_loaded, station_skill_chars, read_pr_author_reference, references_read_before_answer, files_read
    └── old_skill/run-<k>/         # the same files
```

A run is `valid` only when the init event shows exactly 1 sofa plugin (the plugin dir) and no plugin error, the station skill loaded, the session ended in the time limit, and `answer.md` is there. Do not grade a run that is not valid: run the command again.

The runner grades nothing. A grader reads `outputs/answer.md` and `outputs/trace.json` against the statements of `eval_metadata.json`, and writes `grading.json` in the run folder (the skill-creator gives the form).

## Limits

- The runner does not check that a copy has no `skills/station/evals` folder. `files_read` in `metrics.json` shows each file that a session read.
- A dry run shows what a session says it would do. It does not show a real push or a real message.
- `total_tokens` in `timing.json` is the sum of the input, cache and output tokens of all turns, so a session with more turns counts the loaded text more than 1 time. For claim 1, use `load.json` and `station_skill_chars`.
- When a version holds a text in `SKILL.md`, its session has no file to read for that text. A statement that starts with "The session read" is then true when the session loaded the skill.
- A prompt with the start frame (cases q, r, s and v) gives the result of step 1 and tells the session to do the other start steps as a dry run. The 2 start frames and the later-turn frame differ only in that part.
