---
name: start
description: 'Start a software factory: a team of Claude Code background sessions (orchestrator, hitl, requests, decision-judge, scribe, planner, specifier, implementers, reviewers, verifiers, merger, monitoring and more) that build a product from the PRD and roadmap in a repo. Use when the user says "sofa", "sofa start", "start the team", "spawn the team" or "software factory".'
disable-model-invocation: true
metadata:
  internal: true
---

# sofa:start — start the software factory

This session is the launcher. It checks that the repository is ready, makes sure that `docs/adlc.md` meets the current template, and starts the orchestrator as a background session. The orchestrator starts the other roles.

## Files of the plugin

The skill folder is the root of the `sofa` plugin: two folders up from this file (`${CLAUDE_SKILL_DIR}/../..`). Find its absolute path once and use it as `<skill folder>`.

- `templates/ADLC.md` — the current team definition. Each repository has its own copy in `docs/adlc.md`.
- `templates/rules/` — the rule files of the team definition: the full text of the rules, 1 file for each type of action. Each repository has its own copy in `docs/adlc/rules/`.
- `templates/MIGRATION.md` — how an older `docs/adlc.md` maps to the current template.
- `references/roles/<role>.md` — the work of each role. Sessions read these files from the installed plugin, so a fix here reaches each repository.
- `references/planning.md` — backend selection, Plan calls and claims, board publication, backup and restore, and legacy conversion.
- `scripts/sofa-plan` — selects the configured profile, resolves installed Plan, and binds the absolute profile for commands.
- `references/assessor.md` — the assessor of decision-judge.
- `references/colours.md` — the session colour of each role. The mod sets it, and the orchestrator checks it.
- `skills/station/` — the base behavior of every session.
- `skills/readiness/`, `skills/setup/`, `skills/maturity/` — check, fix and score the repository.
- `commands/` — `/sofa:status`, `/sofa:floor`, `/sofa:request`, `/sofa:pause`, `/sofa:resume`, `/sofa:handoff`, `/sofa:stop`.
- `scripts/dispatch.sh` — starts 1 session of 1 role from the roles table.
- `scripts/sofa-state` — the state store CLI (`.sofa/state.db`).
- `scripts/sofa-migration-check` — checks each changed line of a migrated `docs/adlc.md` and its rule files against its step.
- `scripts/sofa_rules_split.py` — moves the full text of the rules of an older `docs/adlc.md` into `docs/adlc/rules/`. A migration step runs it.
- `hooks/register.tsx` — the mod: role colours, state store hooks, and the dashboard pane.
- `<repo>/docs/adlc.md`, `<repo>/docs/adlc/rules/<file>.md` and `<repo>/docs/adlc/roles/<role>.md` — the team of 1 repository. The retro changes them.

A change that all repositories need goes to `ai-advanced-futures/cc-plugins` as an issue, which the retro offers.

Use `AskUserQuestion` for every launcher question and confirmation. Put the
context in the question and wait for the answer. This does not change the
team's separate asynchronous question channels.

## Step 1 — Readiness

Run `git fetch origin` in the main checkout, because some checks read the local `origin` ref. Then run the `sofa:readiness` skill.

Only a needed item stops the start. When an item other than `adlc-version` has `blocks_start` true, name each such item with its fix, tell the user to run `/sofa:setup`, and stop. Read the flag and not the status, because an item can be `missing` and not block (for example `github-app`). `adlc-version` is the exception, because step 2 updates `docs/adlc.md`. Make no change before this check.

Each other item that is not `ok` is a pending task (step 2.5). Ask no question about it and do not wait for it.

Read `<skill folder>/references/planning.md` and section 1 of `docs/adlc.md`. An absent backend row or explicit `product` means legacy Product; `plan` uses the profile of the `Plan workspace` row, relative to the main checkout. Do not import, change the backend, or create a store at a start, because a conversion needs the approval of the user. A Product writer in a repository role override needs correction before Plan work.

## Step 2 — Make `docs/adlc.md` meet the current template

The result: `docs/adlc.md`, `docs/adlc/rules/` and `docs/adlc/roles/` on `main` meet the current `templates/ADLC.md`, `templates/rules/` and role files, and hold the values of this repository. `docs/adlc.md` meets the template when it has each migration step up to the version of the template. Its lines can differ from the lines of the template.

- If `docs/adlc.md` does not exist: tell the user to run `/sofa:setup`, which asks the setup questions and writes it. Stop.
- If its `sofa-template-version` is lower than the template: update it with `templates/MIGRATION.md`. This preserves the selected backend; version 12 → 13 makes an absent backend explicitly `product`, not `plan`. The file already holds the setup answers; ask only for values marked `ask`. Tell the user what changes, and continue only after agreement, because the file is on `main` and each session reads it. Before the commit, run `<skill folder>/scripts/sofa-migration-check --repo <worktree> --map <file outside the repository>`, because a script that copies template lines also copies lines that no step names. It writes each change of `docs/adlc.md` and of the files of `docs/adlc/rules/` to the map. A line that only moved to another of these files is no change. For each change in the map, find the step of this update that names it, and write the step in `step` and the exact words of the step in `quote`. A step names a change when it gives the new text, or when it tells you to change, move, replace or remove the line or the section, table, paragraph or block that holds it. A step can name the line by its words, its title, a pattern or a description. When the quote does not show the text of the change, write in `why` how the step names it. When no step names the change, put back the old text in the file, and never write a `why` to keep it. Run the script again, and commit only when it exits 0. Copy the lines that it prints into the PR description. Tell the user which lines you put back, and ask no second agreement for them. Land it on `main` with a worktree, a PR and a squash merge. If live sessions of an older team exist (`ListAgents`), stop them before step 3. Do not run a Plan import or activation as part of this template update, because a template update preserves the selected backend.
- If it meets the template: go to step 2.5.

This update is the first change that the start makes. After it lands, pull `main` in the main folder, run the `sofa:readiness` skill again, and do the stop check of step 1 again, because the update can change an item.

## Step 2.5 — Collect the pending tasks

A pending task is a step that the start does not need. Ask no question about it, and run no fix command for it. Keep the list in this session only. When this session also ran `/sofa:setup`, this list replaces the list of setup. The list has these lines:

- Each line that `python3 <skill folder>/scripts/readiness.py --pending` prints in the main folder, with no change.
- The PR flow. Run `<skill folder>/scripts/sofa-pr-flow show --root <main folder> --ref origin/<default branch>` and read its `source` field, because only that field shows a missing PR flow. When `source` is `no-contract` or `default`, add: `- pr-flow · user step · the PR flow is not set (<source>) · fix: /sofa:setup pr-flow`. When the command exits with a code that is not 0, add the same line with its error in place of `not set (<source>)`.
- The auto mode rules. Run `<skill folder>/scripts/sofa-automode --repo <main folder> check`. Do not run `apply`, because the apply is a step of the user. When it exits with a code that is not 0, add: `- auto-mode · user step · the auto mode rules are not applied · fix: /sofa:setup auto-mode`. When the hold of issue 3217 is on, add `; the hold of issue 3217 (D-9577) stops apply now` after `not applied`. The hold is off only when the main folder has `.sofa/state.db` and `<skill folder>/scripts/sofa-state --db <main folder>/.sofa/state.db kv get automode.resume-probe` prints a `result` of `hold: met`.
- The process of `CLAUDE.md`. When the root `CLAUDE.md` names a different process or harness for product work, add: `- claude-md-process · user step · CLAUDE.md names <the process> · fix: decide which process the team follows, and change CLAUDE.md or docs/adlc.md`.

## Step 3 — Start the orchestrator

Find the machine values of this start. They go in the start prompts and not in `docs/adlc.md`, because they are paths and accounts of the factory machine:

- Main folder: `git rev-parse --show-toplevel` in the main checkout, not in a worktree.
- Skill folder: the absolute path of the plugin root.
- GitHub account: `<slug>[bot]` when `<skill folder>/scripts/sofa-github settings` exits 0 (the team has a GitHub App; the name is the value of `GIT_AUTHOR_NAME` in its output, and the command does not call GitHub), else the active account of `gh auth status`. When `<skill folder>/scripts/sofa-github check` then exits 1, stop the start and show its line.
- Launcher name: your session name, on the first line of `ListAgents`.

When the state store has the GitHub App values, `dispatch.sh` gives each new session the App identity (`sofa-github settings`): each `gh` and each `git` of the session acts as `<slug>[bot]`. Only a fresh start with `dispatch.sh` gives a session these settings. A `claude -p --resume` does not keep the `--settings` env of its first start (proven). Whether `claude --bg --resume`, the resume path of `dispatch.sh`, keeps it is not yet proven. So after the App setup (`sofa:setup`, step 5.5), stop the team and start it again.

1. Pull `main` in the main folder. Read `docs/adlc.md`. Make sure `.git/info/exclude` has the line `.sofa/`. Run `<skill folder>/scripts/sofa-state init` from the main folder.
2. If `ListAgents` shows a live session with the orchestrator name, tell the user that the team runs, and how to open it (item 6). Stop, because a second orchestrator starts a second team.
3. Look for an operation of the lifecycle executor on the orchestrator that is not at its end, because a start can then make a second orchestrator. From the main folder, run `<skill folder>/scripts/sofa-lifecycle reconcile`, then `<skill folder>/scripts/sofa-lifecycle show --station <prefix>-orchestrator`. When `ops` has an open row (a state other than `confirmed`, `refused`, `held` and `failed`), or a `held` row with no `confirmed` row after it, show the row to the user, and do not start. A team that never used the executor has no row.

   Then write this start prompt to a temporary file, with the machine values of this step, and start the orchestrator from the main folder with `<skill folder>/scripts/dispatch.sh --adlc docs/adlc.md --role orchestrator --prompt-file <file>`:

   ```
   You are the orchestrator of the <prefix> team. Load the skill sofa:station and do what it says at start.
   Your role files: <skill folder>/references/roles/orchestrator.md, and docs/adlc/roles/orchestrator.md
   if it exists. Where they differ, the repository file wins.
   Do the role "orchestrator" as written there. Start with "At start".
   Machine values: main folder <main folder>, skill folder <skill folder>, GitHub account <gh account>.
   Your store name is <prefix>-orchestrator. Use it in session upsert and in each --session and --from.
   The launcher is <launcher name>. Send it a DONE message when all always sessions of the team are ready.
   ```

4. Wait for the `DONE` message from the orchestrator. It names the live sessions: the orchestrator, each `always` role (the `chat-connector` only when Slack, Teams or the generic adapter is set up: section 1 `Slack` is a channel, or `sofa-chat show` prints `"teams": true` or `"generic": true`), monitoring when section 1 `Environments` names logs or metrics, and `board-writer` when the kv value `board.live.url` is set. The other roles are `on demand`: the orchestrator starts each one at its first trigger.
5. File the pending tasks. When the list of step 2.5 has a line, send 1 request with `SendMessage` (load it with ToolSearch first) to `<prefix>-requests` (the form of `/sofa:request`), with `<n>` as the number of lines:

   ```
   REQUEST · <launcher name> → <prefix>-requests · terminal
   From: <git config user.name>
   Pending setup tasks of the team start: <n>. Route each task by its kind. Ask no question about the list.
   <the lines of the list>
   ```

   Put no secret, no token and no path outside the main folder in it. When the send fails (no `"success":true`, or a notice that the message is held or refused), send it 1 more time. The request is not filed when `<prefix>-requests` is not live (`ListAgents`) or the second send fails. With no line in the list, send no request.
6. Tell the user which sessions run (the names from the `DONE`), and how to work with the team:
   - `claude agents --cwd <main folder>` shows the sessions of this repository in their role colours. Open the orchestrator, hitl or requests from there, or with `claude attach <name>`.
   - `/sofa:status` opens the dashboard; `/sofa:floor` publishes the floor artifact or opens its live page; `/sofa:request <text>` gives the team new work.

   Then tell the user 1 of these 3 results of item 5. Do not tell the user to fix a filed task with `/sofa:setup`, because the team routes it now.
   - Filed: `Pending setup tasks: <n>, filed as 1 request to <prefix>-requests.`, then 1 line for each task with its id and kind, then `requests replies in this session.`
   - Not filed: say that the request was not sent and why. Show the full request text and the line `$ /sofa:request <text>`, which sends it later. Say that the next `/sofa:start` or `/sofa:setup` finds each task again.
   - No line in the list: say that the team has no pending setup task.

   Then this session has no more work, except to show the reply of requests.
