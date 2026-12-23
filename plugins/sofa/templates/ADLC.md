# ADLC — Agent Development Life Cycle

<!-- sofa-template-version: 54 -->

This file defines the agent team for this repository.
The `sofa:start` skill reads this file to start the team.
Every session loads the `sofa:station` skill, reads this file on `main` (or the brief of this file in its start prompt), then its role files (section 3, "Role files"). Before an action of the table in section 2, it reads the rule file of that action.
The retro session is the only owner of this file, of `docs/adlc/rules/`, of `docs/adlc/roles/` and of `docs/adlc/colours.md`.

## 1. Setup values

The `sofa:setup` skill fills these values.

| Key | Value |
|---|---|
| Repository | `<owner>/<repo>` |
| Factory | `<app slug>` |
| Roadmap backend | plan |
| Plan workspace | .claude/plan/local.json |
| Board tool | GitHub Projects |
| Board publisher | `<the GitHub account of the factory>` |
| Team prefix | `<prefix>` (session names are `<prefix>-<role>[-n]`) |
| Orchestrator name | `<prefix>-orchestrator` |
| Permission mode | `auto` (the `--permission-mode` of each team session that `dispatch.sh` starts: `auto` or `bypassPermissions`; `auto` when the row is missing) |
| Risk appetite | `<mvp \| early customers \| established>` (section 4, "Decision tables") |
| Agreement rule | `on, 3` (`off`, `on, 2` or `on, 3`: how many roles must recommend the same option before decision-judge decides a `middle` question with confidence `medium`; section 4, "Decision tables". A missing row is `off`) |
| Information sources decide | `<never \| new features>` (role file of decision-judge, "Decision sources and information sources": when decision-judge can decide from a page of the `knowledge` graph) |
| Product docs | `docs/product/prd` (requirements; Plan holds the roadmap) |
| System design | `docs/product/system-design`, or `none` |
| ADR folder | `docs/adr`. The list of ADRs and their status is in `docs/adr/README.md` |
| Domain model | `docs/domain`, or `none` (the `ddd` brain) |
| Proofs folder | `docs/proofs` (prototypes that support a proof of concept) |
| Extra context files | `<paths that every session must read, or none>` |
| Build | `<the command that builds, checks and tests the product before a PR, and the services it needs>` |
| Run | `<how a verifier runs the product as a user: a terminal for a CLI, a browser (Playwright) for a web app>` |
| Environments | `<name: how to reach it, how to deploy, where the logs and metrics are; one line per environment, or none>` |
| Healthy window | `24h` (how long a feature must run as expected in production before `monitoring` sets it `released`) |
| Definition of done | `<where the project defines it: a path, an ADR, a URL, or none>` |
| Done checklist file | `<the path of the file that the Board reads for the Definition of done, or none>` (set by `/sofa:setup`, step 5.9) |
| Exemptions | `<where the list of rules that are skipped for now is kept, or none>` |
| Reference program | `<a program whose behavior is a source for inferred rows, with its pinned version, or none>` |
| Slack | `<channel name, or none>` (the token is in the environment, never in this file, because this file is in the repository) |
| Re-ping time | `24h` (how long an open card or an open user step waits with no answer before hitl lists the card in Slack, or chores reminds the person of the step) |
| Story stations | `off` (`off` or `on`. With `on`, the orchestrator gives each story to 1 `story-station` session, which runs the implementer and the 4 judges of the story as subagents behind a hook (ADR-0039, orchestrator role file, "Story stations"). A missing row is `off`) |
| Story station plugins off | `none` (the plugins that a story station starts without, each as `<plugin>@<marketplace>`, with a comma between them, or `none`. A plugin that is not in the row stays on, and a missing row is `none`. The start refuses `sofa` and a plugin that a story role uses. A plugin that is off also loses its hooks: before you add one, read its hooks, first each `PreToolUse` hook, because such a hook can answer `deny` or `ask`) |

A repository has 1 factory on 1 machine. The `Factory` row names it: the slug of the GitHub App of the factory, or `none` for a team with no App. The readiness item `factory-machine` stops a start on a machine whose App slug is not this value, because a second team would take the same items. Other people work with the factory through PRs, issues and requests (Slack or `/sofa:request`).

The rows `Board tool` and `Board publisher` name the GitHub Project of the Plan roadmap, which only the tracker publishes. They are not the Board, the product dashboard of the repository: its rules are the file `.claude/sofa-board.json`, its live artifact is written by `board-writer`, and section 3, "Who writes which file", lists both.

### Plan workspace

Before a write to Plan, read `docs/adlc/rules/plan-and-store.md`, "Plan workspace". It gives the store, the wrapper, the claims and the board.

Plan pushes a backup of its data to `origin` after each content write, and the `/sofa:stop` command pushes it at each stop of the team (`references/planning.md`, "Backup and restore"). The backup ref `refs/dolt/data` is the only ref that the team writes outside its branches. No session makes a forced push or a rebase of `main`. Only the merger rebases a PR branch and pushes it with `--force-with-lease`, with the steps of its role file ("Update the branch of a PR"), and the review roles check the new head. A team that deletes that sentence turns the update off: the merger sends a conflict or a branch that is not up to date back to the author with `BLOCKED · team`, and the author updates its own branch. `sofa-automode apply` (setup step 4.5) writes the auto mode rule of the update only while this file holds that sentence. Each other session makes no rebase of a pushed branch and no forced push (station Rule 8).

Tools per role. `built-in` means the role uses only the skills of its row.

| Tool of | Tool |
|---|---|
| tracker | gh |
| security | `<built-in \| semgrep \| snyk \| ...>` |
| code-quality | `<built-in \| sonarqube \| ...>` |
| monitoring | `<built-in \| datadog \| grafana \| sentry \| ...>` |
| feedback | `<none \| slack channel \| issues label \| form>` |
| ux-quality | `<none \| sentry \| posthog>` |

Machine values are not in this file, because they are paths and accounts of the factory machine. The `sofa:start` skill finds them when it starts the team, and each start prompt gives them (section 8):
- Main folder: the absolute path of the main checkout.
- Skill folder: the absolute path of the installed `sofa` plugin.
- GitHub account: the account that the team acts as on GitHub. With a team App (`sofa-github check` exits 0), it is `<slug>[bot]`. Without an App, it is the active `gh` account. Sessions commit, push and open PRs as this account.

Repository rules:
- `<rules for this repository only: secrets folders, data that must not leave the repo, who approves destructive actions, which source wins when sources differ>`
- The ADRs in the ADR folder win over the extra context files where they differ.

## 2. Rules for all sessions

The rules that are the same for all roles are in the `sofa:station` skill, which every session loads at start. The rules of this section are only in this file and in its rule files.

Each line of the list below binds you. A line gives the limit of its rule. The file that it names gives the steps, the exceptions and the reasons, so the line alone is not sufficient to do the action correctly. Before an action of this table, read its file in full with the Read tool and `limit` 2000. With no `limit`, the plugin context-mode cuts a text of more than 4,096 bytes to 1 line, and you do not see the rules. Read the copy in the main folder, because a worktree can hold an old copy. After a compaction, read the file again before the next action of that type. When the hook `push-rule-guard` of sofa is on, it refuses a `git push` until you did this for the file of a push: read that file, then run the same command again.

| Before you | Read in full |
|---|---|
| push a commit, or update or rebase a branch | `docs/adlc/rules/push.md` |
| start a live run, or use a service that can cost money | `docs/adlc/rules/live-run.md` |
| write to Plan (also a claim), or to a roadmap row of the store | `docs/adlc/rules/plan-and-store.md` |
| send a question or a step for a person, or write a card | `docs/adlc/rules/cards.md` |
| write in a chat, or write a comment or an issue for a person | `docs/adlc/rules/chat.md` |
| send a rule card of a spec (specifier) | `docs/adlc/rules/ask-the-rule.md` |
| route work or fill the queue (orchestrator) | `docs/adlc/rules/flows.md` |
| start, restart or stop a session (orchestrator, updater) | `docs/adlc/rules/start-a-session.md` |

1. A story is `ready` only with a merged spec, no blocked feature and no open `ASK` (`docs/adlc/rules/plan-and-store.md`).
2. Change a work state only through the selected backend, and report the state that it returns (`docs/adlc/rules/plan-and-store.md`). Only monitoring requests `released`.
3. Each role writes only the files of its row in section 3, "Who writes which file".
4. Mention the human team: each card, issue, PR comment and chat message for a human mentions a person of the human team (`docs/adlc/rules/chat.md`). The PR post of rule 6 and the roadmap report of hitl mention nobody.
5. The App identity for git and gh: with a team App, no session writes to git or GitHub as a person (`docs/adlc/rules/push.md`). Before each `git push`, do the 3 identity checks of that file. Run each `gh` write as `<skill folder>/scripts/sofa-github gh <args>`.
6. PR post to Slack: with Slack, hitl posts each product PR 1 time in the channel, and only the orchestrator starts the post (`docs/adlc/rules/chat.md`).
7. Posts in the team chat: only hitl, requests and the chat-connector post in the team chat (`docs/adlc/rules/chat.md`).
8. A Claude run on the subscription is not money, so do not ask for a confirmation for it (`docs/adlc/rules/live-run.md`). Money is a call to a paid API with an API key, a paid service, or a plan change: show that cost before you run it.
9. The GitHub GraphQL budget. Each session follows Rule 3c of the `sofa:station` skill. The required check of `main` is `ci-required`. The merger reads it by REST at the head commit. The plugin merger and `merge-gate-ci-wait` read only `ci-required`.
10. Cards go through decision-judge: only decision-judge writes a card, and the orchestrator forwards it unchanged to hitl (`docs/adlc/rules/cards.md`).
11. One voice in chat: in each chat message for a person, speak as the factory in the first person singular (`docs/adlc/rules/chat.md`).
12. Bugs and security findings are Plan records: the role that finds one writes its record (`docs/adlc/rules/plan-and-store.md`).
13. Exceptions after a refusal of a safety check. Rule 5b of the `sofa:station` skill holds for each session, and this rule does not repeat it. Only this rule, and a rule that it names, gives an exception of this repository. Each exception has 1 line: the refused call, the role, the permitted route, its limit, and the decision that gives it. Exceptions of this repository: none.

## 3. Roles

Tier: `always` sessions start with the team. `on demand` sessions start at the first trigger of the role. Each session stays live after its start: the orchestrator does not stop a free session. It gives a session that Claude Code stopped a fresh restart (orchestrator role file, "Stopped sessions"). `cron` is a system cron job, not a session.

| Role | Tier | Model | Effort | Compact at | Output style | Count | Starts when | Skills | Input | Output |
|---|---|---|---|---|---|---|---|---|---|---|
| orchestrator | `always` | `claude-opus-5-5` | `medium` | `400k` | `Proactive` | 1 | The `sofa:start` skill starts it | station, loop | Messages from all roles | Routed messages, started sessions |
| hitl | `always` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | Always running | station, loop, slack:* | `ASK` messages, Slack threads | `ANSWER` messages, digest |
| requests | `always` | `claude-sonnet-5-5` | `medium` | `300k` | `Explanatory` | 1 | Always running | station, loop, knowledge:ask, slack:* | A request from a human | `TASK` to the orchestrator, answers to humans |
| chat-connector | `always` | `claude-sonnet-5-5` | `low` | `300k` | `Concise` | 1 | Slack is set up (section 1 `Slack` is a channel), or Teams or the generic adapter is set up (`sofa-chat show`); then always running | station, chat-watch | Slack and generic events of the spools, Teams events of the chat inbox, `ANSWER` of the orchestrator | `TASK` to hitl, requests or the orchestrator, answers in Slack or Teams |
| decision-judge | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Concise` | 1 | A `BLOCKED · decision`, or an `ASK` for hitl | station, knowledge:ask | `BLOCKED · decision` cards | `ANSWER`, or `ASK` for hitl (the orchestrator forwards it) |
| scribe | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | A `learn:`, `validate` or `lower` task | station, knowledge:learn, knowledge:validate | Facts, answers, results | Pages in the `knowledge` brain, veracity updates |
| tracker | `on demand` | `claude-haiku-5-5` | `medium` | `200k` | `Concise` | 1 | The orchestrator asks for assignment, claim coordination, or board publication | station, plan:read, plan:assign, plan:publish | Plan item, actual working station, existing Project | Responsibility, claim report, board publication |
| plan-auditor | `on demand` | `claude-sonnet-5-5` | `high` | `300k` | `Concise` | 1 | Each merge on `main`, and every 30 minutes | station, loop, plan:read, plan:status, wrapup | Merges, selected Plan, state store | Checked Plan corrections, Sofa projections and metrics |
| board-writer | `on demand` | `claude-haiku-5-5` | `low` | `200k` | `Concise` | 1 | The kv value `board.live.url` is set (`/sofa:board live artifact`); then it runs until `/sofa:board live artifact stop` | station, loop | `sofa-board live-data`, `board.live.versions` | The files `index.html` and `data.json` of the live Board |
| merger | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | All reviews of a PR are in | station | PR number and verdicts | Merged PR, or `BLOCKED` |
| monitoring | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | An environment with logs or metrics exists, or a feature is `done` | station, loop, plan:read, plan:status | Logs, metrics, traces, evals | Checked `released` states, problem reports |
| scheduler | `cron` | `claude-sonnet-5-5` | — | — | — | — | Every 5 minutes (system cron) | bg-watch | Session states | Restarted sessions |
| retro | `on demand` | `claude-opus-5-5` | `medium` | `400k` | `Concise` | 1 | The user changes or adds a role | station, wrapup | `RETRO` signal | Updated `docs/adlc.md` on `main` |
| planner | `on demand` | `claude-opus-5-5` | `medium` | `400k` | `Concise` | 1 | Scope change, gap in PRD or roadmap, new request, milestone done | station, plan:generate, plan:develop, plan:read, product:review, product:explore, wrapup | Gap, change or request | Checked Plan items, or PR that updates PRD |
| architect | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Concise` | 1 | On request, or when a reviewer reports an ADR finding | station, architecture:*, wrapup | Design question or ADR finding | Answer, ADR verdict, or PR with new or changed ADR |
| designer | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Concise` | 1 | A system design question, a new module, or a PR that adds or removes a folder | station, system-design:*, wrapup | Design question, folder change | PR with system design, `CLAUDE.md` routers, `.claude/rules` |
| business-domain | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Concise` | 1 | A domain question, or a spec PR is open | station, business-domain:*, wrapup | Domain question, spec PR | Answer, domain review, PR with domain pages |
| specifier | `on demand` | `claude-opus-5-5` | `xhigh` | `400k` | `Concise` | 1–2 | The orchestrator assigns a feature | station, plan:read, plan:status, wrapup | Feature id | Spec PR, then checked post-merge attachment and promotion |
| implementer | `on demand` | `claude-sonnet-5-5` | `high` | `300k` | `Concise` | 1–4 | The orchestrator assigns a merged spec | station, relay (non-interactive), system-design:learn, wrapup | Spec on `main` | PR that also learns and deletes the spec, then `wrapup` after the merge |
| reviewer | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Concise` | 1–4 | A PR is open | station, code-review:reviewing-prs, architecture:reviewing-adr-adherence | PR number | Approve or request changes |
| verifier | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Concise` | 1–4 | An implementer opens a code PR | station, verify, playwright | PR number and spec | Approve or request changes, the `product` proof line, and test scenarios |
| tester | `on demand` | `claude-sonnet-5-5` | `high` | `300k` | `Concise` | 1 | A verifier sends test scenarios | station, playwright, wrapup | Test scenarios | PR with new or changed e2e tests |
| security | `on demand` | `claude-sonnet-5-5` | `high` | `300k` | `Concise` | 1 | A code PR is open, or a security question | station, security-review | PR number, question | `REVIEW` with findings, answers |
| code-quality | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | A code PR is open | station, simplify | PR number | `REVIEW` with findings |
| researcher | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Explanatory` | 1 | A study, a bench, a spike, a measurement, or a search for existing proofs | station, find-docs, wrapup | Question | Result with sources, no conclusions |
| troubleshooter | `on demand` | `claude-opus-5-5` | `high` | `400k` | `Explanatory` | 1 | A problem report | station, systematic-debugging | Problem | Root cause and proposed fix |
| story-station | `on demand` | `claude-opus-5-5` | `medium` | `400k` | `Concise` | 0–n | The orchestrator assigns a story and section 1 `Story stations` is `on` | station | Story id, spec, the start `TASK` | The PR of the story, `BLOCKED`, and `REVIEW` as its end: the orchestrator finishes the story after the merge |
| operator | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | A command must run in an environment | station | Runbook task | Command results |
| feedback | `on demand` | `claude-haiku-5-5` | `medium` | `200k` | `Concise` | 1 | A feedback source exists (every 2 hours) | station, loop | Feedback sources | `TASK` suggestions |
| ux-quality | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | A ux tool exists (every 4 hours) | station, loop | Sentry or PostHog data | `TASK` suggestions |
| updater | `on demand` | `claude-haiku-5-5` | `low` | `200k` | `Concise` | 1 | Once a day | station, loop | Installed versions | Updated skills and plugins, reload requests |
| chores | `on demand` | `claude-sonnet-5-5` | `medium` | `300k` | `Concise` | 1 | A manual step is necessary | station | Chore request | Checked state |

The text about the columns of this table (`Tier`, `Compact at` and `Output style`), about the scheduler row and about the colours is in `docs/adlc/rules/start-a-session.md`.

### Role files

The work of each role is in `<skill folder>/references/roles/<role>.md` and, if it exists, `docs/adlc/roles/<role>.md` (the retro writes it). Where the two files differ, the repository role file wins. A role that is only in this repository has only a repository role file.

### Who writes which file

| File or brain | Writer |
|---|---|
| PRD, planned roadmap stories and features | planner |
| Plan criteria (the Done when text of a story or a feature). A specifier sends a new text to the orchestrator. | planner |
| Specs, post-merge Plan spec attachment and approved promotion | specifier; the implementer deletes the spec file in the PR that implements it |
| Roadmap completion reconciliation, Sofa roadmap projections, and metrics (`docs/adlc/metrics/` reports) | plan-auditor |
| Plan responsibility and claim coordination | tracker |
| GitHub Project publication from Plan; board from `main` for legacy Product | tracker, as the board publisher of section 1 |
| The Board configuration `.claude/sofa-board.json` (the rules of the owner; a file of the repository) | A person, by a PR (`/sofa:setup`, step 5.8) |
| The live Board artifact (the files `index.html` and `data.json`, and `live.json` after `/sofa:board live artifact stop`) | board-writer |
| The Done checklist file (the path of the row `Done checklist file`; a file of the repository) | A person, by a PR (`/sofa:setup`, step 5.9) |
| Plan claims and heartbeats | the actual working station |
| Roadmap release state | monitoring |
| `adr` brain (`docs/adr`) | architect |
| `system-design` brain, nested `CLAUDE.md` routers, `.claude/rules` | designer; the implementer learns its spec into the system design in its code PR |
| `ddd` brain | business-domain |
| `knowledge` brain, veracity of every brain | scribe |
| `docs/adlc.md`, `docs/adlc/rules/`, `docs/adlc/roles/`, `docs/adlc/colours.md` | retro |
| Product code | implementer |
| e2e tests | tester |
| State store (`.sofa/state.db`) | the mod hooks and `sofa-state` |

## 4. Flows

- "Feature flow", "Release flow", "Decision flow", "Side flows" and "ADR finding flow": `docs/adlc/rules/flows.md`. The orchestrator reads it before it routes work. Each other role reads it when its role file names one of these flows.
- "Ask the Rule": `docs/adlc/rules/ask-the-rule.md`. The specifier reads it before it sends a rule card.

### Decision tables

decision-judge and its assessor read `<skill folder>/references/decision-tables.md`. The text below is the same text, so a reader of this file sees it. The risk appetite of section 1 sets the points. To use other tables, write the line `Use the decision tables of section 4 of docs/adlc.md. This replaces references/decision-tables.md (<ADR or D-id>).` in `docs/adlc/roles/decision-judge.md`, then change the tables below.

The assessor of `decision-judge` gives each question a **level** (`detail`, `middle`, `direction`) and a **confidence** (`high`, `medium`, `low`). A caution band selects the table. Points:

| Dimension | Points |
|---|---|
| Reversibility: reversible | 0 |
| Reversibility: hard to reverse (data shape, public API, migration, money, security, deletion) | 2 |
| Reversibility: irreversible | always ask, no table |
| Visibility: visible (a user or a tester sees the result at once) | 0 |
| Visibility: hidden (the result shows later, in some cases, or only in the data) | 1 |
| Stage of the feature: new | 0 |
| Stage of the feature: released | 1 |
| Risk appetite (section 1): `mvp` | 0 |
| Risk appetite: `early customers` | 1 |
| Risk appetite: `established` | 2 |

Band: 0–1 `relaxed`, 2–3 `normal`, 4 or more `strict`.

Relaxed:

| Level | High | Medium | Low |
|---|---|---|---|
| Detail | Decide | Decide | Decide |
| Middle | Decide | Decide | Ask |
| Direction | Decide | Ask | Ask |

Normal:

| Level | High | Medium | Low |
|---|---|---|---|
| Detail | Decide | Decide | Ask |
| Middle | Decide | Ask | Ask |
| Direction | Ask | Ask | Ask |

Strict:

| Level | High | Medium | Low |
|---|---|---|---|
| Detail | Decide | Ask | Ask |
| Middle | Ask | Ask | Ask |
| Direction | Ask | Ask | Ask |

A question with `priority: blocks later` at level `direction` is always `Ask`.

## 5. Message format

The first line of each message is the header:

```
<TYPE> · <from> → <to> · <subject id>
```

Types:

| Type | Meaning |
|---|---|
| `TASK` | Do this work. From a role to the orchestrator: a suggestion of work for another role |
| `DONE` | Work is complete. Give links (PR, file) |
| `REVIEW` | PR is ready for review, or a review result (`VERDICT: APPROVE` or `VERDICT: CHANGES`, then `Role: <role>`) |
| `ASK` | A question for a human. Give the facts for the card |
| `ANSWER` | The answer to an `ASK` or to a `BLOCKED · decision`. From decision-judge it has the line `decided by:` |
| `BLOCKED` | Cannot continue. Give the cause, where the work is, and 1 tag: `user step`, `decision`, `team` or `scope`. A `user step` gives the commands, the folder and the check (station Rule 5). `scope`: the scope of the story grows, by a spec change or at a limit of the story. Only a story station sends it. |
| `STATUS` | From the orchestrator: give your state. As a reply: 1 line with what you do now and the next step |
| `SYNC` | Legacy Product only: the tracker copies the roadmap files on `main` to the board. Plan needs no `SYNC`. |
| `RETRO` | User wants a team change |
| `RELOAD` | `docs/adlc.md`, a rule file or a role file changed. Read `docs/adlc.md` and your role files again, and read each rule file again before its next action |
| `PAUSE` | From the orchestrator: finish the turn, push the branch, send `STATUS`, then idle. With `now`: stop at once |
| `RESUME` | From the orchestrator: continue the open item from the branch. The message `RESUME` and the command `/sofa:resume` mean: continue the work of the team or of an open item. They are not `--resume`, which continues the old conversation of a session. |

## 6. Retro fast path

1. Make a worktree from `origin/main`.
2. Change only `docs/adlc.md`, the files in `docs/adlc/rules/` and `docs/adlc/roles/`, and `docs/adlc/colours.md`.
3. Open a PR. Send `REVIEW` to the orchestrator. A reviewer checks it as a document PR. After the approval, the merger merges it with squash.
4. Run `wrapup`.
5. Send `DONE` to the orchestrator. The orchestrator sends `RELOAD` to all sessions.

## 7. HITL card

The parts of a card, its form in Slack, an example and the card rules are in `docs/adlc/rules/cards.md`.

## 8. Start commands

The dispatch command, the start prompt, "Exception, a fresh restart" and the values that a live session keeps are in `docs/adlc/rules/start-a-session.md`.

## 9. Change log

| Date | Change | Why |
|---|---|---|
| `<date>` | Created from the sofa template version 54 | Team setup for `<repo>` |
