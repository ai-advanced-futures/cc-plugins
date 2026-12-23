---
name: setup
description: 'Configure a repository for a sofa team: runs sofa:readiness, fixes with the user only the items that the start needs, and lists each other missing item as a pending task of the team. Name an item to set it up now, at any time, for example Slack, Microsoft Teams, a generic chat adapter or a scanner. Use when the user says "sofa setup", "set up sofa", "configure sofa", "add slack to sofa", "add teams to sofa", "add a chat adapter to sofa".'
argument-hint: "[item or step]"
disable-model-invocation: true
metadata:
  internal: true
---

# setup — make the repository ready for sofa

A person must get a running team after few questions, so the run depends on what the user named:

- **The default run** (the user named no item and no step): do only the section "The default run".
- **A named run** (for example "add Slack to sofa", `/sofa:setup people`, `/sofa:setup review-contract`, `/sofa:setup pr-flow`): do only the named step, with its questions and fixes, then step 7 for that step. A name is a step, a subject or a readiness item id. The `fix` of a readiness item names its step or its command. `scheduler` is step 4, `people` is step 6, `pr-flow` is step 3.5, and `auto-mode` is step 4.5.

Use `AskUserQuestion` for every interactive setup question and confirmation,
including the human-team interview. Keep secrets in the local credential
setup steps, not in question answers. This does not change the team's
separate asynchronous question channels.

The skill folder is the root of the `sofa` plugin: two folders up from this file (`${CLAUDE_SKILL_DIR}/../..`). Find its absolute path once and use it as `<skill folder>`.

Each optional step has its text in 1 file of `<skill folder>/references/setup/`. The section of the step gives the condition and the file. Open the file only when the run does that step.

## The default run

Do these items in this order:

1. Do step 1.
2. When `docs/adlc.md` is missing or holds a `<...>` placeholder (the readiness item `adlc-placeholders` or a `tool-<role>` item), do step 3. When its `sofa-template-version` is lower than the version of `<skill folder>/templates/ADLC.md`, update it with `<skill folder>/templates/MIGRATION.md`: tell the user what changes, ask only for the values marked `ask`, and after the user agrees, land it on `main` with a worktree, a PR and a squash merge. After a change of this item, do step 1 again, because the change can change other items.
3. Do step 2 for each item with `blocks_start` true, and for no other item.
4. Collect the pending tasks (the next section).
5. Do step 7.

### The pending tasks

A pending task is a step that the start does not need. Ask no question about it, do not offer to do it now, and run no fix command for it, because the team gets it after the start. Keep the list in this session only: write it to no file, no store row and no chore row. The list has these lines:

- Each line that `python3 <skill folder>/scripts/readiness.py --pending` prints in the main folder, with no change.
- The PR flow. Run `<skill folder>/scripts/sofa-pr-flow show --root <main folder> --ref origin/<default branch>` and read its `source` field, because only that field shows a missing PR flow. When `source` is `no-contract` or `default`, add: `- pr-flow · user step · the PR flow is not set (<source>) · fix: /sofa:setup pr-flow`. When the command exits with a code that is not 0, add the same line with its error in place of `not set (<source>)`.
- The auto mode rules. Run `<skill folder>/scripts/sofa-automode --repo <main folder> check`, and do not run `apply`. When it exits with a code that is not 0, add: `- auto-mode · user step · the auto mode rules are not applied · fix: /sofa:setup auto-mode`. When the hold of issue 3217 is on, add `; the hold of issue 3217 (D-9577) stops apply now` after `not applied`. The hold is off only when the main folder has `.sofa/state.db` and `<skill folder>/scripts/sofa-state --db <main folder>/.sofa/state.db kv get automode.resume-probe` prints a `result` of `hold: met`.

### On a running team

The team runs when `ListAgents` shows a live session with the orchestrator name of `docs/adlc.md`. Then the default run sends no `TASK` for the designer or scribe. When the list of pending tasks is not empty, it sends 1 request after step 7 item 3, with `SendMessage` to `<prefix>-requests`:

```
REQUEST · <your session name> → <prefix>-requests · terminal
From: <git config user.name>
Pending setup tasks of the team start: <n>. Route each task by its kind. Ask no question about the list.
<the lines of the list>
```

Put no secret, no token and no path outside the main folder in it. When `<prefix>-requests` is not live, or the send fails 2 times, show the full request text to the user and the line `$ /sofa:request <text>`, and say that the next `/sofa:setup` finds each task again.

## Step 1 — Check

Run the `sofa:readiness` skill. Keep its table. If all items are `ok`, tell the user. In a named run for the publication, limit the work to its prerequisites, step 5.6 or step 5.6.1, and the report.

## Step 2 — Fix 1 item at a time

The default run does this step only for the items with `blocks_start` true. Use the `osaat` way: for each of these items, in the order of the table, show the item, the fix, and what the fix changes. Do the fix only after the user agrees. After each fix, run the check of that item again, and show the new status. The user can skip an item.

There are 3 kinds of fix:

- **The skill does it** (a script or a file change): add `.sofa/` to `.git/info/exclude`; `scripts/sofa-state init`; `knowledge.py registry add <name> --path <path>` for a brain folder that exists but is not registered; install the scheduler cron line (step 4); write `docs/adlc.md` (step 3); get a rule file that `docs/adlc.md` names and that is not there back from the git history, because it can hold rules of this repository, and copy it from `<skill folder>/templates/rules/` only when the history has no such file; set `crossSessionInbound` with `sofa_inbound.py set` (step 5.10); add `EnterWorktree`, `ExitWorktree` and `Bash(git worktree list:*)` to `permissions.allow` with `sofa_worktree_allow.py set` (step 5.11).
- **The user runs a command** (built-in commands and `disable-model-invocation` skills that you cannot run): show the command with the `$ ` prefix on its own line, wait for the user to say it is done, then check again. Examples: `/init`, `/config` (autocompact, project instructions), `/code-review:setup` (the review contract; it writes files in the working tree, so land them on `main` as the next kind of fix says), `/auto-mode-setup`, `/knowledge:setup`, `/architecture:setup`, `/system-design:setup`, `/business-domain:setup`, `/product:setup`, `gh auth login`, `claude plugin install <plugin>@<marketplace>`.
- **A change in the repository** (a router `CLAUDE.md`, a `.gitignore` line, a project `verify` skill): make it in a worktree, open a PR, and tell the user. In a named run on a repository with a running team, send it to the orchestrator as a `TASK` for the designer instead.

Factory skills (the `skill-<name>` items of the names in `references/factory-skills.txt`): fix all of them together with step 2.5. Other missing skills: show `npx skills add '<owner>/<repo>#<commit>' --skill <name> -a claude-code -a codex -y`, with a full commit ID, so a later install gives the same skills. Missing plugins: show `claude plugin install` commands.

## Step 2.4 — Roadmap backend and workspace

Read `<skill folder>/references/planning.md`. For a repository with no factory, offer `Roadmap backend | plan` and `Plan workspace | .claude/plan/local.json`, relative to the main checkout. Agree the PRD source. Configure the workspace with `plan:setup`. Do not initialize a second store, because the team then has 2 plans. Check `describe`, the PRD reads, and `check` before the first start. Then turn the automatic backup on, after the user agrees: `<skill folder>/scripts/sofa-plan --repo <main folder> backup --remote origin --auto on`. Run `describe --json` with the same prefix: `backup.auto` must be `true`. Do the same for a factory whose `describe` shows `backup.auto` as `false`.

Keep any existing GitHub Project and its bindings. Publication is optional and configured in step 5.6, after App setup; it is not a prerequisite for local Plan work. Do not use Product writers on reconstructed files or a raw `bd` command, because these routes bypass the checks of Plan. Product `explore` and `review` remain PRD tools.

An existing factory with no backend row stays legacy Product. A `product` row also stays legacy. Do not convert it as a missing-item fix, because a conversion needs the approval of the user and a stopped team (`references/planning.md`, "Conversion of a legacy Product factory").

### Plan store form (any time)

For selected Plan, follow "Plan server setup" in `<skill folder>/references/planning.md`, only in a named run, even when readiness is all `ok`. The default run does not offer it, because the start does not need it. Offer the server form after the selected profile is available through `sofa-plan`. Keep legacy Product unchanged. Keep 1 result line for step 7: the form that the checks prove, a declined change, or a blocked change with its cause.

### A Plan profile that is still shared

Do this sub-step when `sofa:readiness` shows `roadmap-backend` as `wrong` with "the Plan profile is still shared". Do the items of "One-time unshare" in `<skill folder>/references/planning.md` in order:

1. **The user runs a command**: `/sofa:stop`, and the update of the plan plugin.
2. **The skill does it**, after the user agrees: `<skill folder>/scripts/sofa-plan --repo <main folder> unshare`.

If the command refuses, stop this sub-step and show its error.

### A machine that is not the factory

Do this sub-step when `sofa:readiness` shows `factory-machine` as `wrong`. The `Factory` row of `docs/adlc.md` names an App slug, and `machine.github-app.slug` of the state store of this machine is missing or is another slug. Ask the user which case is true, and do its fix:

- This machine is the factory, and its App values are missing or wrong: do step 5.5.
- The factory moves to this machine (`/sofa:handoff`, item 7): do step 5.5, items 4 to 6, with the values of the same App.
- The factory has a new App: change the `Factory` row through a PR.
- The factory is on a different machine: stop. Start no team on this machine, because a second team takes the same items. The user works with the factory through PRs, issues and Slack.

## Step 2.5 — The factory skills

Do this step in a named run for step 2.5 or for a `skill-<name>` item of `references/factory-skills.txt`. The default run does not do this step, because no such item has `blocks_start` true.

Read `<skill folder>/references/setup/step-2-5-factory-skills.md` in full before the first action of this step.

## Step 3 — The setup questions (only when `docs/adlc.md` is missing or a value is a `<...>` placeholder)

Ask with `AskUserQuestion`, at most 4 questions at a time. Skip a question that the repository already answers.

1. Team prefix for session names: 1 to 32 characters of `a-z`, `0-9`, `.`, `_` and `-`, with a small letter or a digit first.
2. Risk appetite: `mvp` (pre-release, move fast), `early customers`, `established` (many customers).
3. Roadmap backend and workspace from step 2.4. For Plan, confirm the profile and the retained GitHub Project. For legacy Product: board tool (GitHub Projects, Linear, Jira, files, none).
4. Environments: for each one (dev, staging, prod), how to reach it, how to deploy, where the logs and metrics are. `none` is a valid answer.
5. Tools per role: security (`built-in`, semgrep, snyk, ...), code quality (`built-in`, sonarqube, ...), monitoring, feedback source, ux tool (`none`, sentry, posthog).
6. Healthy window (default `24h`).
7. Definition of done, in these words: "How do you decide that a piece of work is finished? Point me to your checklist (a page, a document, an ADR), or say that you do not have one." Before you ask, run the search of step 5.9, point 1, and offer the files it lists. Write the answer in the row `Definition of done` (1 or more paths, ADRs or URLs separated by commas, or `none`). Leave it there: the row `Done checklist file` stays `none` until step 5.9, which turns the answer into the file that the Board reads.
8. Exemptions, in these words: "Where do you keep the list of rules you are skipping for now, if you have one?" Write the answer in the row `Exemptions` (or `none`).
9. Slack: a channel, or `none`. Write only the value: the app of step 5a is a pending task.
10. Changes to the roles, models, efforts, output styles or counts in the template.
11. Repository rules: secrets, private data, who approves destructive actions.
12. Permission mode of the team sessions: `auto` (recommended: the auto mode classifier checks each action; after the hold of issue 3217 ends, the rules of step 4.5 let the normal operations of the team run, and until then only the built-in rules apply, so the classifier can deny some team operations) or `bypassPermissions` (no check; only the `permissions.deny` rules of `dispatch.sh` apply). Write the answer into the `Permission mode` row of section 1. `dispatch.sh` starts each session with this mode, and with `auto` when the row is missing.
13. Agreement rule: how many roles must recommend the same option before decision-judge decides a `middle` question with confidence `medium` (`references/decision-tables.md`, "Agreement rule"). Options: `on, 3` (recommended: the asking role, the role that owns the brain of the question, and decision-judge), `on, 2` (the asking role and decision-judge), `off` (the decision tables only). Write the answer into the `Agreement rule` row of section 1.

For a repository with no factory, copy `<skill folder>/templates/ADLC.md` to `docs/adlc.md`, and copy each file of `<skill folder>/templates/rules/` to `docs/adlc/rules/`, because section 2 names these files and a session reads them there. Then fill section 1 and the first row of section 9 from the answers. Fill the `Factory` row with the output of `<skill folder>/scripts/sofa-state kv get machine.github-app.slug`, or with `none` when the store has no such key (a team with no App). Fill `Board publisher` with `<slug>[bot]`, or with the active `gh` account for a team with no App. The template's Plan rows need the workspace of step 2.4; they are not permission to import a legacy roadmap. For an existing factory, preserve its backend, values, role rows, and rules; use `templates/MIGRATION.md` for its template update, not a fresh copy of the Plan-default template. No machine value and no `<...>` placeholder stays. Land changes on `main` with a worktree, a PR and a squash merge.

## Step 3.5 — The PR flow (any time)

In the default run, this step is the pending task `pr-flow`. Do it only in a named run, after the readiness item `review-contract`. Run the `sofa:maturity` skill with the argument `pr-flow`. When the contract is not yet on the default branch, pass the worktree of the contract PR. With no contract, maturity reports `not set (no review contract ...)`.

When the `AskUserQuestion` tool is not available, do not run maturity. Step 7 reports `PR flow: not asked (no question tool: run /sofa:maturity pr-flow)`.

Keep 1 line for step 7: the report line of maturity, or the line of the no-tool case.

## Step 4 — The scheduler

bg-watch no longer uses jag, so the scheduler does not need it.

1. Show the cron line of `references/roles/scheduler.md` with the machine values filled in (that file lists them). Make sure that Claude Code trusts the main folder, that Python 3 is on the cron PATH, and that `bg-watch` has the pinned version from step 2.5. Check `claude --version`: the launcher needs 2.1.259 or later and account access to Sonnet 5.5 and auto mode. Report a missing prerequisite; do not use bypass mode as a fallback.
2. Read `crontab -l` and preserve its text. If no `bg-watch check` line exists, show the new line. Otherwise, compare the existing line with the launcher line: an old direct Claude call or a different plugin root needs replacement. An old line with a jag folder in its `PATH` needs no change for that folder, because the extra folder does no harm. Show the old line and the new line. Ask before any change.
3. After the user agrees, write the approved crontab as literal text to a temporary file, preserving every unrelated line, then install that file with `crontab <file>`. Do not place the line inside an `echo` command or run `crontab -r`, because shell expansion can change the command and `crontab -r` deletes unrelated jobs. Read `crontab -l` again to confirm the change. Report the path `.sofa/scheduler.log` for denied actions and failed checks.

## Step 4.5 — The auto mode rules (any time)

In the default run, this step is the pending task `auto-mode`: the default run runs only the `check` of "The pending tasks". Do this step in a named run after `docs/adlc.md` is on `main`. Do it again after a change of the repository name, the team prefix, the Slack channel or the App, after an update of the plugin, and when step 5c sends the run here.

Read `<skill folder>/references/setup/step-4-5-auto-mode-rules.md` in full before the first action of this step.

## Step 5 — Chat (optional, any time)

Ask the user where the team talks with people: in Slack (step 5a), in Microsoft Teams through the mailbox of product-messenger (step 5b), in another chat tool or through an own connection with a generic adapter script (step 5c), in more than 1 of them, or in none. Do the step of each answer. New cards go to 1 target at a time. `<skill folder>/scripts/sofa-chat use slack|teams|generic|none` (or `/sofa:chat`) changes the target, with no restart. Open cards stay where they were posted.

### Step 5a — Slack

Do this step when the user answers Slack in step 5, or names Slack in a named run (for example "add Slack to sofa").

Read `<skill folder>/references/setup/step-5a-slack.md` in full before the first action of this step.

### Step 5b — Teams

Do this step when the user answers Microsoft Teams through the mailbox of product-messenger in step 5, when the user names Teams in a named run, or when step 2 fixes the readiness item `teams`.

Read `<skill folder>/references/setup/step-5b-teams.md` in full before the first action of this step.

### Step 5c — A generic chat adapter

Do this step when the user answers another chat tool or an own connection in step 5, when the user names a chat adapter in a named run, or when step 2 fixes the readiness item `chat-adapter`.

Read `<skill folder>/references/setup/step-5c-generic-chat-adapter.md` in full before the first action of this step.

## Step 5.5 — The GitHub App of the factory (optional, any time)

Do this step in a named run for the GitHub App, when step 2 fixes the readiness item `github-app`, or when the sub-step "A machine that is not the factory" of step 2.4 sends the run here. The App is optional: with no App, the team acts on GitHub as the active `gh` account.

Read `<skill folder>/references/setup/step-5-5-github-app.md` in full before the first action of this step.

## Step 5.6 — GitHub publication (optional, any time)

Do this step in a named run for the GitHub publication. It is for selected Plan, and it is not a prerequisite for local Plan work.

Read the part "GitHub publication (step 5.6)" of `<skill folder>/references/setup/step-5-6-publication.md` in full before the first action of this step.

## Step 5.6.1 — Jira publication (optional, any time)

Do this step in a named run for the Jira publication. It is for selected Plan. Its first question asks if the team wants the roadmap in Jira, and a no ends the step.

Read the part "Jira publication (step 5.6.1)" of `<skill folder>/references/setup/step-5-6-publication.md` in full before the first action of this step.

## Step 5.7 — The floor configuration (any time)

Do this step in a named run: the user names this step, the floor configuration, or the readiness item `floor-config`. Do it also when another step, a command or `<skill folder>/templates/MIGRATION.md` sends the run here. With no file `.claude/sofa-floor.json` in the main folder, the floor views and the operating loop are off.

Read `<skill folder>/references/setup/step-5-7-floor-configuration.md` in full before the first action of this step.

## Step 5.8 — The Board configuration (any time)

Do this step in a named run: the user names this step, the Board, or the readiness item `board-config`. Do it also when step 5.9 or a command sends the run here. When the readiness item `board-config` is `ok`, skip this step and ask nothing. With the Roadmap backend `product`, tell the user that the Board reads only Plan, and stop this step.

Read `<skill folder>/references/setup/step-5-8-board-configuration.md` in full before the first action of this step.

## Step 5.9 — The Definition of Done (any time)

Do this step in a named run: the user names this step, the Definition of Done, or the readiness item `definition-of-done`. Do it also when a command sends the run here. When the readiness item `definition-of-done` is `ok`, skip this step and ask nothing. When the row `Definition of done` of section 1 of `docs/adlc.md` is `none`, skip this step, unless the user asks for this step by name.

Read `<skill folder>/references/setup/step-5-9-definition-of-done.md` in full before the first action of this step. For step 3, item 7, read only point 1 of that file: it gives the search.

## Step 5.10 — Messages from the other sessions (any time)

Do this step in a named run: the user names this step or the readiness item `cross-session-inbound`. Do it also when step 2 sends the run here.

Read `<skill folder>/references/setup/step-5-10-cross-session-messages.md` in full before the first action of this step.

## Step 5.11 — The EnterWorktree permission (any time)

Do this step in a named run: the user names this step or the readiness item `enterworktree-allow`. Do it also when step 2 sends the run here.

Read `<skill folder>/references/setup/step-5-11-enterworktree-permission.md` in full before the first action of this step.

## Step 6 — The human team

The outcome: 1 person page for each person of the human team in the `knowledge` brain, from 1 confirmed table, in 1 PR or on the branch of the graph, with 0 knowledge check errors, and 1 row for each person in the state store (the line `store:` of `add` gives the counts). The pages are the record, and each session reads the team from the store. The user types only corrections, because `<skill folder>/scripts/sofa-people draft` already gathers what GitHub, git and Slack know. Show each `unavailable` source with its cause.

Interview the user and write the batch as `<skill folder>/references/human-team.md` says. On a running team, send the batch to the orchestrator as a `TASK` for scribe instead of the PR.

The person who starts the team needs a person page with the tag `github:<login>` (the readiness item `operator-page`). The interview asks for the GitHub login of each person. Item 4 of the interview checks the batch for the login of that person before you write the batch. On a running team, run no command of the 2 parts below, because scribe writes and saves the pages, and readiness checks the item at the next start.

Before `add`, read the key `branch` of the graph `knowledge` in `.claude/knowledge.json`. It selects 1 of the 2 parts.

**No `branch`, or `null`: the pages go into a PR.** After `add`, run `python3 <skill folder>/scripts/readiness.py --json` in the worktree of the PR, and read the item `operator-page`. When its detail says "only in the working tree", the batch is correct, and the item waits for the merge of the PR. When its detail says that no person page has the tag, show the detail and go back to item 4 of the interview. When the item is `unknown`, show its detail and its fix: step 6 ends, and the report of step 7 names the item. After the merge, run `git fetch origin` in the main folder, and run `readiness.py --json` there again. The item must be `ok`, because hitl posts with no mention of the person until then. Until then, the report of step 7 names the PR, or the skip of item 4.

**A `branch`: the pages go to that branch, and no PR holds them.** `<branch script>` is `<knowledge plugin>/scripts/knowledge_branch.py`, and `<knowledge plugin>` is the `installPath` of the plugin `knowledge` in `~/.claude/plugins/installed_plugins.json`. Do these steps in this order (ADR-0060):

1. Run `python3 <branch script> begin --root "<worktree>"`. It prints 1 JSON line.
   - Exit 2 or 3: show the `reason`, and do not run `add`. Step 6 ends, and the report of step 7 names the item.
   - `storage` is not `branch`: use the part for a PR.
   - `changed` lists files: the copy has older changes that nobody saved, and the save of item 3 also saves them. Show the files, and ask the user to keep them or to drop them. To drop them, run `python3 <branch script> sync --discard --root "<worktree>"`, then `begin` again, because `sync` exits 0 also when it fails. When `changed` still lists files, show the line of `sync`, and end as for exit 2.
2. Run `add`.
3. Run `python3 <branch script> save --root "<worktree>" --message "docs(knowledge): add the human team"`. The save is done when its JSON line has the result `saved` or `nothing to save`. On another result, show its `reason`: step 6 ends, and the report of step 7 names the item and the worktree, because only that worktree has the pages.
4. Run `git fetch origin`, then `python3 <skill folder>/scripts/readiness.py --json`. The item `operator-page` must be `ok`. When it is `unknown` because `gh` names no account of a person, show its detail, and name the item in the report of step 7: the pages are saved. When no person page has the tag, go back to item 4 of the interview, or name the skip of item 4 in the report.

## Step 7 — Report

For the default run, give these parts in this order:

1. The table of a new `sofa:readiness` run.
2. The needed items that are not `ok` (`blocks_start` true), each with its fix.
3. The pending tasks: the lines of the list. With no line, say that the team has no pending setup task.
4. When no needed item is open and the team does not run, this last line, with no text after it: `Run /sofa:start in this session. The team gets these pending tasks as 1 request.` On a running team, the last line says in place of it: `Pending setup tasks: <n>, filed as 1 request to <prefix>-requests.`, or that the request was not sent.

For a named run, run the check of the item again and show its new status. Show the Plan store result line of step 2.4 and the 1 PR flow line of step 3.5 when the run did that step. Report publication separately as disabled, ready, verified, partial, failed, or blocked, using the command evidence. Ready means configured, not a verified live publication.
