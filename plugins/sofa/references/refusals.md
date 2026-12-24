# Known refusals

Each row gives a message, the tool that prints it, what it means, the next action, the owner of that action, and the limit.
The action names the text that owns the rule; that text wins.
A row adds no retry.

Station Rule 5 tells a station to read this file before it runs a refused command again or takes another route.
When a safety check refused the call, station Rule 5b holds, and the action of a row is its first exception.
A message of sofa or Plan is copied from the code, and `<name>` is a variable part.
A message of gh or Claude Code is a short form of the output, with the command.
A new message gets a row through a normal pull request.

## sofa

| Message | Source | Meaning | Action | Owner | Limit |
|---|---|---|---|---|---|
| `recover is not permitted: the last outcome of the last run is not a stop, or a recover (recovered or recover-failed) came after its last part` | `sofa-publish recover` | The run already made its 1 recover, or the last run did not stop. | Read the outcome table of the tracker role file, and follow the row of the last outcome. | operator | No second recover. |
| outcome `refused` of `sofa-publish run` | `sofa-publish` | Plan refused 1 or more writes of the publish run, and `run` made its 1 recover. | Send `BLOCKED · team` with 1 line for each refusal, as the outcome table of the tracker role file says. | tracker | No recover. `BLOCKED · team`. |
| `the snapshot holds <kind>; no snapshot written (in <where>)` | `sofa-state` | A row of the store holds a path, a login or another private value, so the guard writes no snapshot. | Fix the row by station Rule 6 (no path or login in an id), and give `--worktree` as an absolute path. | the role that wrote the row | Do not edit the store with sqlite. |
| `the name is taken, use another name: <path>` | `sofa-worktree scratch` | A scratch worktree with that name is there. | Run the command again with `-2` at the end of the name (station Rule 3b, `<skill folder>/references/station/scratch-worktrees.md`). | the session | Add `-2` 1 time. |
| `no local branch and no origin/<branch>; no worktree from origin/main` | `sofa-worktree add` | The branch of the item is not local and not on the remote. | Send `BLOCKED · team` with the output, as station Rule 3 says. | the session | Do not make the worktree from `origin/main` for a branch with work. |
| `enterworktree-guard: the folder of the session is gone: <folder>. <how>` | the hook `enterworktree-guard` of sofa | The folder of the session is gone, for example because its worktree was removed. `EnterWorktree` cannot run from it. | Call `ExitWorktree` with `keep` 1 time, then `EnterWorktree` again with the same input, as station Rule 3 says. | the session | 1 try. When `ExitWorktree` fails or the error comes again, send `BLOCKED · team`. No other route. |
| `enterworktree-guard: a sofa station calls ExitWorktree only with action keep: <action>. <how>` | the hook `enterworktree-guard` of sofa | A station called `ExitWorktree` with `remove`, or with no `keep`. | Do not call `ExitWorktree` again with that action. Remove a worktree only with `git worktree remove` in the wrapup skill. | the session | No other route. When the work needs the removal before a merge, send `BLOCKED · team`. |
| `enterworktree-guard: <why>: <path>. <how>` | the hook `enterworktree-guard` of sofa | Each other `<why>`: the path is not a worktree below the worktree folder of the team. | Run `sofa-worktree add` as station Rule 3 says, then enter the path that it prints. | the session | Do not call `ExitWorktree`. |
| `push-rule-guard: read <path> in full with the Read tool and limit 2000, then run the same command again. <why>` | the hook `push-rule-guard` of sofa | The current text of the push rules is not in your context. Nothing of the command ran. | Read the file as the message says, then run the same command again, as section 2 of `docs/adlc.md` says. | the session | Do this at each refusal. No other form of the push. |
| `decision log: --basis is not a decision source: <faults>`, `--id must be D- and 1 to 9 digits, ...`, `decision <id> exists (story <story>); give no --id ...`, `decision log: --summary is empty, holds only spaces, ...`, or `decision log: --summary names a decision ID: ...` | `sofa-state decision log` | The decision row has a value that is not valid, so the store wrote no row. | Fix the value and log again with no `--id`, as station Rule 7 says. A D-id is no basis: name the graph page that holds the rule, or send `BLOCKED · decision` when no page holds it. In the summary, say in words what the named decision is. To correct a decision that exists, use `--corrects <id>` and give the full right entry. | the author | Fix the value; do not pick a D-id by hand. |
| `decision <id> was corrected by <new id>; name <new id>` | `sofa-state decision log --corrects`, `sofa-state decision veto` | A later row corrects the named decision, so it is not current. The store wrote no row. | Read the row of `<new id>` (`sofa-state decision list --json`). When your veto or correction still applies to its text, run the command again with `<new id>`. | the author | 1 try for each new ID. |
| `decision <id> has a veto; log the decision again as a new one`, or `decision <id> is a veto; log the decision again as a new one` | `sofa-state decision log --corrects`, `sofa-state decision veto` | A veto is final, and nothing supersedes it. The store wrote no row. | A second veto is not necessary. To take the decision again, run `sofa-state decision log` with no `--corrects`. | the author | No second veto. |
| `decisions takes inserts only: correct with "decision log --corrects", veto with "decision veto --by --summary"; an open session of an older sofa version must start again` | the triggers of the state store | A command of an older sofa version, or a raw write, tried to change or delete a row of the decision log. The store did not change. | In a session of an older version, send `BLOCKED · team`: the session needs a fresh start. Else use the command that the text names. | the session | Do not write the store with sqlite, and do not remove a trigger. |

## Plan

| Message | Source | Meaning | Action | Owner | Limit |
|---|---|---|---|---|---|
| `claim no longer exists; this work attempt is stale` | Plan | The lease of the claim ended or the claim was released, so the token is not valid. | Read the item, and claim it again only when Plan permits, as the claims part of `references/planning.md` says. | the station | Do not use the old token. |
| `only eligible ready work can be claimed` | Plan | The item is not ready, not assigned to you, or another station holds it. | Read the item, and send `BLOCKED · team` when the assignment is not yours, as the claims part of `references/planning.md` says. | orchestrator (assignment) | Do not take over a claim of another station. |
| `a Story needs 1 or more criterion items before ready; add them with new AcceptanceCriterion` | Plan | The story has no criterion, so it cannot go to `ready`. | The specifier sends a `TASK` suggestion for the planner, as the specifier role file says. | planner | The specifier writes no criterion. |
| `<id>: <key> must be text` (for example `<id>: title must be text`, inside `change refused: ...`) | Plan `set` and `new` | Plan reads a value as YAML, so a value such as a date or a number is not text. | Quote the value as YAML text and run the command 1 time. | the station | Quote the value as YAML text. |
| a result with `backup.pushed: false` | the Plan wrapper of sofa | The change is in the store, and the backup push to the remote failed. | Read the backup part of `references/planning.md`; the Backup check user step owns the next action. | operator (Backup check user step) | No manual push. |
| a criterion title stored shorter than the input, with no error | Plan `new` | Plan cut a long title and gave no error. | Read the title back after `new`, and write a shorter title when it is cut. | planner | — |

## gh

| Message | Source | Meaning | Action | Owner | Limit |
|---|---|---|---|---|---|
| GitHub refused the merge of head `<commit>` | `gh pr merge` | GitHub did not merge that head. | Do step 4 of the merger role file. | merger | 1 merge command for each head. |
| `refused <commit>` in the `waits_for` of `PR-<n>-merge` | `sofa-state` | An earlier merge of that head was refused. | Do step 1 of the merger role file. | merger | No merge command for that head. |
| a push that changes `.github/workflows/` is refused | GitHub | The App has no workflows permission. | Send `BLOCKED · user step` with the 3 items of station Rule 5, as station Rule 3 says. | operator (`BLOCKED · user step`) | Do not push with the credential of a person. |
| `gh run list --commit <sha>` prints `[]` while runs exist | gh | The filter of gh misses runs, so the empty list is not a fact. | Read the check runs by REST: `commits/<sha>/check-runs`. | the station | Do not close and reopen a PR because of this output. |
| `gh run cancel` and `gh run rerun` give answers that contradict each other | gh | The answer of 1 call does not show the run state. | Read the run state by REST before a second call. | the station | 1 call, then a REST read. |
| `graphql_rate_limit`, or `API rate limit already exceeded` | gh | The GraphQL budget of the team account is used. | Do the steps of `<skill folder>/references/station/graphql-refusal.md` (station Rule 3c). | the station | No retry loop. |
| a PR with a conflict with `main` has 0 workflow runs | GitHub | GitHub starts no CI for a PR that it cannot merge. | Merge `main` into the branch, as station Rule 8 says. | the author | Do not wait for CI on a PR with a conflict. |
| `gh issue list --search` does not show an issue made a short time ago | gh | The search index is late. | Read the issue by REST with its number. | the station | — |

## Claude Code

| Message | Source | Meaning | Action | Owner | Limit |
|---|---|---|---|---|---|
| `claude respawn` ignores `--help` and restarts sessions | Claude Code | The command reads no `--help` option, so it runs. | Do not give `--help` to `claude respawn`; read the help of `claude --help`. | operator | No `respawn --all` to read help. |
| `AskUserQuestion` is not in a headless session (`claude -p`) | Claude Code | No person answers in a headless session. | Send the question out of your session, as station Rule 4 says. | the session | Do not wait for an answer in the session. |
| a permission refusal of a tool call (auto mode, a deny rule or a hook) | Claude Code | A rule of the machine stops the action. | Follow station Rule 5b. When no exception of that rule holds and your work needs the step, set your work order `blocked` and send `BLOCKED · team` with the refused command and the refusal text. | operator | No other route to do the same action, except an exception of station Rule 5b. |

## Do-not rules with no message

- After a reboot or a resume, a station does not run again a command whose result it did not see; it reads the state first (Plan `show`, a REST read, `sofa-state item list`).
