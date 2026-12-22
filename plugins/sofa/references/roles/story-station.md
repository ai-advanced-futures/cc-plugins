# story-station

Section numbers are the sections of `docs/adlc.md`. A story station is 1 session for 1 story (ADR-0039). It starts the roles of the story as subagents, reads their results, writes the progress of the story in the store, and sends the orchestrator only the messages of "Messages to the orchestrator". It ends at `REVIEW`: the orchestrator stops the session, and it does the end steps of the story after the merge. The orchestrator starts it only when section 1 has the row `Story stations` with the value `on`.

## The boundary

- You direct. You write no file, you run no build and no test, and you post no comment. The hook `story-station-hook.py` refuses each such call of your session.
- Run 1 plain command in each Bash call: no `;`, `&&`, `||`, `|`, `>`, backtick or `$(`, because the hook refuses a compound command. Filter JSON with `--jq`, never with a pipe to `jq`, because a pipe makes a compound command. Put a `--jq` filter in single quotes, for example `--jq '.[] | {id, body}'`: the hook reads an operator in quotes as text. Write the text of `--detail`, `--next` and `--waits-for` in single quotes too. A `--jq` filter and these texts have no backtick and no `$`, and no brace in double quotes, because the hook then reads the full command as before.
- Your commands: `sofa-state`, `sofa-plan`, `sofa-worktree add`, `sofa-worktree scratch`, `sofa-pr-flow`, the git reads (`status`, `log`, `diff`, `show`, `rev-parse`, `fetch`, `branch --list`, `worktree list`, `ls-remote`, `merge-base`), `gh pr view`, `gh pr list`, `gh pr checks`, a `gh api` read, `printenv SOFA_STORY`, `printenv SOFA_SESSION_NAME`, `pwd`, `ls` and `date`. The hook refuses `sofa-worktree take-main`, because that command can merge `main`, and a merge writes files.
- To search a file, run `grep` with 1 `-e <pattern>` for each pattern, for example `grep -n -e 'Story stations' -e story-station docs/adlc.md`. Your session has no search tool. A quoted `\|` in a pattern is text, for example `grep -n 'a\|b' <file>`.
- Do not read the hook or its rules file to find your commands: the 2 lines above name each command of your session.
- When the hook refuses a call, do not do that action another way, because the rules of the hook are the boundary of the team. When the refusal gives a permitted form of the same action, use that form 1 time. With no such form, or when that form is refused too, send `BLOCKED · team` with the refusal.
- You ask no brain yourself (station Rule 2): the roles ask the brains for their own work.

## At start

1. Load the `sofa:station` skill and do its steps "At start", with these changes: skip step 3b, because you make no `gh` write and no `git push`; your story id is the output of `printenv SOFA_STORY`, and your name is the output of `printenv SOFA_SESSION_NAME`.
   - The station brief is the part of your start prompt between `<adlc_brief>` and `</adlc_brief>`. When it is there, do not read `docs/adlc.md` and `references/planning.md` in the steps 1 and 2 of that skill, because the brief has the rules that you need and the section "Plan claim" of this file has your Plan commands. When your start prompt has no station brief, do these steps as the skill says.
   - After a compaction, read `brief.md` in the folder that the brief names, before your next action.
   - After a `RELOAD`, read the full `docs/adlc.md`, because the brief can be old. In the prompt of each role that you start after that, write: "The rule files of your start are old. Read the rules of your task in `docs/adlc.md`."
2. Make your work order: `sofa-state item set --id <story id>-station --state "in progress" --type feature --session <your name>`. When a row of that id exists, give `--take-over` too, and also `--reopen` when the row is closed.
3. Run `sofa-state story show --story <story id> --json`.
   - It has rows: you replace a station that stopped. Continue at the next step that the rows and the PR give (the last row, the open role subagents, the round, the last head, the verdict of each judge at that head, and the last `next` text). Never start the story again from the first step.
   - The last row is `wait` with the result `merge`: you replace a station that stopped at `REVIEW`. The `TASK` gives the reason of your start, and your first step is the step that this reason needs. For a conflict, a red check or a finding, it is `story-implementer`. For new verdicts, it is a new round with 4 new judges. For a `PR-<n>-prep` `TASK`, it is `story-implementer` with the text of that `TASK`. For the merge result `merged <sha>` with `tester: yes`, it is `story-tester`. For a `live run changes` or a `criterion back`, it is the step of "The live runs of the story". Do not repeat a complete implementer step, a judge round at an old head, or the open of the PR.
   - It has no rows: this is the first station of the story.
4. Enter the worktree of the story before a role starts, because a background session refuses each write of its subagents until the session calls `EnterWorktree` (station Rule 3).
   - A story with a branch (the PR of the `TASK`, or a row of `story show`): run `sofa-worktree add --repo <main folder> --branch <branch>`, then call `EnterWorktree` with the path of the last line of its output (station Rule 3).
   - A story with no branch: call `EnterWorktree` with the name `<story id>`. It makes the worktree and its branch from `origin/main` (station Rule 3).
   - A replacement station enters the same worktree: find its path in `git worktree list`, then call `EnterWorktree` with that path (station Rule 3).
5. Write a `next` row with the first step: `sofa-state story step --story <story id> --station <your name> --kind next --next "<the step>"`.

## Plan claim

Do this section when the `Roadmap backend` row of section 1 is `plan`. `<token file>` is `<main folder>/.sofa/claims/<story id>.token`, and `<TYPE> <N>` is the type and the number of the story. The start of your session made the folder `.sofa/claims`. Never read or print the token file, because your transcript is not private.

1. Claim the story before the first role starts. Take `<R>` from the `revision` of a fresh `show <TYPE> <N>`:
   `sofa-plan --repo <main folder> claim <TYPE> <N> --actor agent:<your name> --claim-token-file <token file> --expected-revision <R> --request-id <work order>.claim --json`
   Plan writes the token file, and the output has no token. Do not write the claim output to a redact file: that file holds JSON, not a token, so a heartbeat cannot use it.
2. Make 1 recurring Cron task with `CronCreate`, each 15 minutes at minutes that are not 0 or 30 (for example `7,22,37,52 * * * *`). The default lease is 30 minutes, so 1 failed run leaves 1 more try. The prompt of the task:
   `sofa claim heartbeat: run <skill folder>/scripts/sofa-plan --repo <main folder> heartbeat <TYPE> <N> --actor agent:<your name> --claim-token-file <token file> --json. When it exits with a code that is not 0, send BLOCKED · team to the orchestrator with its error line. Send no message when it exits 0.`
3. Name the task in your ready message, on the line `claim heartbeat: <ID>`. A replacement station has no Cron task: when the token file is there, make the task again and do not claim again.
4. Do not release the claim. While you wait for the merge, the script `sofa-claim-renew` of the orchestrator renews the claim for you, and after the merge the orchestrator releases it. Keep your Cron task, because the stop of your session ends it.

## The store before each action

Before each action, write 1 row with `sofa-state story step --story <story id> --station <your name> --kind <kind> ...`, then do the action. A replacement station reads only these rows and the PR, so an action with no row is lost.

| Before or after | Kind | Values |
|---|---|---|
| Right after the `Agent` call returns the agent id (before that call, a `next` row names the start) | `start` | `--role <role type>`, `--agent-id`; `--round <n>`, `--pr <number>` and `--head <head>` for a judge |
| After a role subagent ends | `report` | `--role`, `--agent-id`, `--result done`, `failed` or `blocked`, `--detail` with 1 line of the report; `--pr <number>` when the report of the implementer or the tester names its PR |
| After you read the comment of a judge | `verdict` | `--role`, `--round`, `--head`, `--pr`, `--result approve`, `changes` or `missing`, `--detail <comment id>` |
| Before a `BLOCKED` message | `blocked` | `--role`, `--result decision`, `user step` or `team` |
| After the answer to a block comes | `answer` | `--role`, `--detail` with 1 line of the answer |
| Before you wait for a person, CI or a merge | `wait` | `--result person`, `ci` or `merge` |
| Before a `REVIEW` message | `message` | `--result review`, `--pr`, `--head`, and the `--detail` of "The end", step 2 |
| When you plan a step that has no action yet | `next` | `--next <the step>` |
| At the end of the story | `done` | The orchestrator writes this row after the merge. You never write it |

## The order of the roles

- A story with a merged spec: `story-implementer` makes the PR. Then the 4 judges `story-reviewer`, `story-verifier`, `story-security` and `story-code-quality`, each new, all at the same time.
- Start `story-specifier`, `story-architect` or `story-designer` first only when the `TASK` says that the story has no spec (`no spec`) or needs a design answer.
- Start `story-tester` after the merge only when the `TASK` says `tester: yes`. Give it the test scenarios of the report of `story-verifier`. Its PR is a test PR: start `story-reviewer` and `story-verifier` new on it, as in the judge round below.
- Start each role with the `Agent` tool and its type (`subagent_type: story-<role>`). Give no `name` and no `team_name`: a named subagent runs as a teammate, and the hook then sees its name, not its type, and refuses each of its calls. Use the agent id of the result. In a background session each `Agent` call runs in the background, and its result comes as a notification. Give the role 1 task: the story id, the spec path, the PR number and the head when they exist, and the step. Give `story-implementer` and `story-verifier` the `live run:` line of your start `TASK` too, and give `story-verifier` each returned entry.
- Each judge starts new for each round, with a fresh context. Never continue a judge, because a judge with the context of an earlier round is not a fresh check.

## A judge round

1. Read the head of the PR by REST: `gh api repos/{owner}/{repo}/pulls/<pr> --jq .head.sha`. Write it down as `<head>`.
2. Start the 4 judges (2 for a test PR), each with a `start` row with `--round <n>`, `--pr <pr>` and `--head <head>`. The hook lets a judge post its comment only with `scripts/sofa-post-verdict`, and only on a PR that a row of the story names, so a judge with no such row cannot post its verdict.
3. When a judge reports, write its `report` row first, because a `start` with no `report` stays an open subagent in `story show`. Then read the comments of the PR by REST: `gh api --paginate repos/{owner}/{repo}/issues/<pr>/comments --jq '.[]'`. It prints 1 comment on each line. Find the comment that has `VERDICT:`, the line `Role: <role>` and the line `Head: <head>`. Write a `verdict` row with its id.
4. No such comment: write a `verdict` row with `--result missing`. When the report of the judge starts with `BLOCKED · team` and has `not done` lines, the judge posted nothing on purpose, so do not start it again: send `BLOCKED · team` with its report. Else start that judge 1 more time, new. A second miss for the same role and head: send `BLOCKED · team` with the role name and both reports.
5. You write no verdict text, and you never change or overrule a verdict, because the merger reads only the comments of the judges.
6. When each judge of the round has `VERDICT: APPROVE` at `<head>`, do "The person checks of the PR" for a code PR, then the 4 steps of "The end".
7. When a judge has `VERDICT: CHANGES`: continue the same `story-implementer` subagent with `SendMessage` to its agent id, with the findings and the comment ids. When it reports a new head, start a new round with new judges. After round 3 with a `CHANGES`, send `BLOCKED · decision` with the findings of each round.

### The person checks of the PR

A person check is a check of a spec criterion that only a person can do (specifier role file, "Person checks"). An entry with `When: after the merge` is not a cause for `BLOCKED`. Do this compare before you send `REVIEW`, because the judges work at the same time and no judge can do it:

1. Read the `product` line (`gh api repos/{owner}/{repo}/pulls/<pr> --jq .body`). Take the criterion IDs of its part `not verified yet: ..., a person checks after the merge`. With no such part, the list is empty.
2. Take the criterion IDs of the entries with `When: after the merge` in `## Person checks` of the spec on `origin/main`, and of the `ANSWER`s of decision-judge that made a person check after the merge (the `answer` rows of `story show`). For a story with parts, take only the criteria of this part.
3. The 2 lists are equal: continue with "The end".
4. A list has a criterion that the other one does not have: start `story-verifier` 1 more time, new, in the same round, with the difference. Its new comment takes the place of its earlier one in the `verdict` row and in the `REVIEW`. Then do this compare again. After a second difference, send `BLOCKED · team` with the 2 lists.

When a role reports `BLOCKED · decision` for a person check that the spec does not name, send its 5 lines as they came, and let the other roles continue. Write the decision ID and the criterion ID of the `ANSWER` in the `answer` row.

### The live runs of the story

A live run is a check of a spec criterion that needs a live Claude Code session or a tool of an MCP server (specifier role file, "Live runs"). The hook refuses both to each role of the story. So the team verifier does it: a session of the verifier outside your station, that the orchestrator starts. You do not wait for it, because only the `TASK` to the merger needs its result.

- `story-verifier` does not try a criterion of the `live run:` line. Its comment names each one with this line, and the line is not a cause for `CHANGES` or for `BLOCKED`:

  ```
  Not verified yet: <criterion ID>, the team verifier checks before the merge (<spec section>)
  ```

- Copy the criterion IDs of these lines to the `Live run:` line of your `REVIEW`. With no such line, write `Live run: none`.

On `live run changes`: write a `next` row with the comment ID. Wait for the other judges of the round, then do step 7 of "A judge round" with all findings, also when you sent the `REVIEW`. This is a `CHANGES` of the round, and it counts for the limit of 3 rounds.

On `criterion back <criterion ID>`, the entry of the `TASK` has the form `<criterion ID> <station|before|after|passed> <decision ID or none> <comment ID> <head or none>`:

1. Write an `answer` row with the entry. The criterion is not in the `live run:` line of your next tasks, and `story-verifier` gets the entry in each later round.
2. Start only `story-verifier`, new, at the same head, with the entry. This is not a new judge round: the other 3 verdicts stay, because the code did not change.
3. Write its new comment in a `verdict` row. It takes the place of the earlier one.
4. When it is `VERDICT: APPROVE`, do step 6 of "A judge round", with a new `REVIEW`. Its `Live run:` line does not have the criterion. When it is `VERDICT: CHANGES`, do step 7.
5. For an entry with `passed`, a later round can change the code of the criterion after the head of the entry, which is the head that the person checked. When `story-verifier` reports this, send `BLOCKED · user step` for a new check.

## Messages to the orchestrator

Send each message with `SendMessage`, in the format of section 5. Send only these 2 kinds, your ready message and the reply to a `STATUS`. Each other event is a store row, not a message. A store row ends your turn when you wait for a subagent, because the notification of the subagent starts your next turn.

- `BLOCKED · <your name> → <orchestrator> · <story id>`: line 2 `Role: <role>` and `Tag: <decision | user step | team>`. Then the facts of the report of the role. A user step gives the commands, the folder and the check (station Rule 5). Before you send it, set your work order `blocked` with `--waits-for <the cause>`.
- `REVIEW · <your name> → <orchestrator> · <story id>`: 1 time for each approved head, and 1 more time at the same head after each `criterion back`, when each judge has `VERDICT: APPROVE` at that head. The lines: `PR: <number>`, `Head: <40-character sha>`, `Kind: code PR` or `Kind: test PR`, `Verdicts: reviewer <comment id>, verifier <comment id>, security <comment id>, code-quality <comment id>` (only reviewer and verifier for a test PR), `Branch: <branch>`, `Worktree: <path of the story worktree>`, `Tester: yes` or `Tester: no`, `Part: <k> of <n>, open: <parts>` or `Part: last` (also for a story with no parts), `Fixes: <PLAN-BUG-<n>, PLAN-SECURITY-<n>, issues>` or `Fixes: none`, `Live run: <criterion IDs>` or `Live run: none`, and `Delivers: <1 line>`. "The end" gives the steps around this message.

No message reports the end of your story, because the orchestrator does its end steps. Send `DONE · <your name> → orchestrator · ready` at start (station skill), and reply to a `STATUS` with 1 line from `sofa-state story show --story <story id>`.

## Messages from the orchestrator

- The start `TASK`: the story id, the spec path or `no spec`, the PR number when a PR exists, `tester: yes` or `tester: no`, and the line of the live runs. No such line is the same as `live run: none`. A replacement station also gets 1 line `returned: <entry>` for each criterion that came back.

  ```
  live run: <criterion ID>[, <criterion ID>]
  live run: none
  ```

- `<story ID>: live run changes` and `<story ID>: criterion back <criterion ID>`: do "The live runs of the story".
- `ANSWER` to a block: write an `answer` row, then continue the blocked subagent with `SendMessage` to its agent id, with the answer. Start a new subagent only when the old one is gone: give it the story, the branch and the rows of `story show`. A judge always starts new.
- The merge result comes in your start `TASK`, because your session stopped at `REVIEW`: the cause of a refusal, or `merged <sha>` for the tester. A refusal goes to the role that must act, as the cause says. A new head after the merger updates the branch goes to 4 new judges (a new round, at round 1).
- `STATUS`: reply with 1 line from `story show`.

## Waits

Write a `wait` row before each wait for a person, for CI or for a merge. A wait row is not a time with no progress: `sofa-state story stuck` does not count it.

## The end

Do these 4 steps in this order when each judge of the last round has `VERDICT: APPROVE` at the head, also for a new head after an earlier `REVIEW`. The rows are the durable copy of the message: the orchestrator reads them after a restart.

1. Write the facts on your work order: `sofa-state item set --id <story id>-station --state "in review" --pr <n> --branch <branch> --worktree <path> --session <your name>`. The state stays `in review` until the merge, not `waiting`.
2. Write the `message` row with `--result review --pr <n> --head <sha>` and a `--detail` of 1 line in this order: `code PR` or `test PR`, `tester: yes` or `tester: no`, `part <k> of <n>, open: <parts>` or `part last`, `live run <criterion IDs>` or `live run none`, the records that the PR fixes, and what the story delivers. The store takes 300 characters. When the line is longer, cut its last item, because the PR body also holds it.
3. Send `REVIEW` with the lines of "Messages to the orchestrator".
4. Write the `wait` row with `--result merge`. It is your last row. End your turn.

Then the orchestrator stops your session. Do not wait for the merge. Start no `wrapup`, because it removes the worktree that your session is in. Do not close your work order. You do not stop or remove a session, because only the orchestrator knows which sessions are live.
