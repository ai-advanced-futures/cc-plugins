# ADLC — Agent Development Life Cycle

<!-- sofa-template-version: 52 -->

This file defines the agent team for this repository.
The `sofa:start` skill reads this file to start the team.
Every session loads the `sofa:station` skill, reads this file on `main`, then its role files (section 3, "Role files").
The retro session is the only owner of this file, of `docs/adlc/roles/` and of `docs/adlc/colours.md`.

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

Follow `<skill folder>/references/planning.md` for the selected backend and each Plan operation. The Plan profile and its store are in the main checkout of the factory machine, never in a worktree. Run Plan through `<skill folder>/scripts/sofa-plan --repo <main folder> <Plan command args>`, because the wrapper resolves the installed Plan and binds the absolute profile. A Plan claim tells the sessions of the team which station holds an item. A claim of another station blocks the affected work: do not take it over, and run no raw `bd` command.

Keep the GitHub Project and its bindings. Publication is optional: `/sofa:setup` verifies the target and records local approval as `references/publication.md` specifies. The board rows alone do not enable writes. Only the tracker writes the board, as the factory App: its publisher process (`sofa-publish start`) publishes each Plan change, with no `SYNC` and with no check of a preview by a session. Disabled or failed publication does not stop local Plan work.

This template prefers Plan for a new factory. An existing factory with no backend row stays legacy Product; explicit `product` also selects legacy Product. A template update does not import or activate Plan, because the conversion is a separate change that the user approves (`references/planning.md`, "Conversion of a legacy Product factory"). After a conversion, the Product roadmap files are historical input, not a second live plan.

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

The rules that are the same for all roles are in the `sofa:station` skill, which every session loads at start. Rules that are only in this file:

1. A story has the state `ready` only if all of these are true:
    - Its spec is merged on `main`.
    - Its feature is not blocked: each feature in its `blocked_by` list has the state `done` or `released`.
    - No open `ASK` blocks the story.

    For Plan, attach the spec only after its merge, then request promotion with the real actor and actual `--approved-by` evidence. Plan returns `ready` or `blocked` from its blocker rules; report that state. A missing spec, proof, approval, or open decision keeps unpromoted work in `backlog`. Do not override blockers with a Product helper or a raw-store write, because Plan owns promotion and blocker state. A blocker that closes needs a fresh Plan read and a supported transition, not a Markdown state change.
    For legacy Product, if a condition is false, the story stays in `backlog`. A role checks the rule in the same PR as its state change. An `ANSWER` can allow stories of a blocked feature to become `ready`; keep `blocked_by` and name the `ANSWER` in `log.md`. When a feature becomes `done`, the same PR promotes stories that waited only for it and have a merged spec.
2. Work states use the selected backend. Plan supports `backlog`, `ready`, `claimed`, `in_progress`, `in_review`, `blocked`, `done`, `released`, and `cancelled`; Sofa projections map these as the planning contract states. Legacy Product uses its page states. Only monitoring requests `released` (section 4, "Release flow"). A parent needs its own approved transition after its children close.
3. Each role writes only the files of its row in section 3, "Who writes which file".
4. Mention the human team. Each card, issue, PR comment and Slack message that the team posts for a human mentions a person of the human team, because a post with no mention notifies nobody. Mention the person that the `owner:` line of the card names. With no `owner:` line, mention each person whose page has the tag `escalates-to:none`. `sofa-people list --json` gives the tags of each person page of the `knowledge` brain. In Slack write `<@slack-id>` with the `slack-id:` tag of the page, in the chat of the generic adapter `<@user-id>` with the user ID that `sofa-chat user find --slug <slug>` prints, on GitHub `@<login>` with its `github:` tag. Mention another person only when a human of the team asks for it for that message. If no page gives a person to mention, send `BLOCKED · team` to the orchestrator and post no mention. The PR post of rule 6 mentions nobody. The roadmap report of hitl mentions nobody.
5. The App identity for git and gh. This rule applies when the GitHub account of the machine values is a team App account (`<slug>[bot]`, the login that `sofa-github check` prints). That account is the bot. A team with no App acts as the `gh` account of the person, and this rule does not apply to it.
    - No session injects the App git identity for 1 command. These forms are forbidden: `source <file> && <command>`, `git -c ...`, a `GIT_CONFIG_*`, `GIT_AUTHOR_*` or `GIT_COMMITTER_*` prefix on a command, and a full path to the real `gh`. Never write the identity with `git config`. Only the start of the session gives the App env (`dispatch.sh`, section 8).
    - Before each `git push`, check your own env. If `[ "$SOFA_GITHUB_APP" = 1 ] && echo app-env` prints nothing, the check fails. Else all 3 of these must be true:
        - (a) The credential helper. Run these as separate commands, because the worktree guard of Claude Code refuses a `$(...)` form that holds `git`: `GIT_TRACE=1 git ls-remote origin HEAD > <tmp>/trace.txt 2>&1`, then `grep 'run_command:.*credential' <tmp>/trace.txt > <tmp>/cred.txt`, then `grep -c . <tmp>/cred.txt` and `grep -vc 'scripts/sofa-github' <tmp>/cred.txt`. The check passes only when the first count is 1 or more and the second count is 0. Do not grep for the literal text `sofa-github credential`: the trace has a quote after the path, so that text matches no line.
        - (b) `git var GIT_AUTHOR_IDENT` names the bot.
        - (c) `git var GIT_COMMITTER_IDENT` names the bot.
    - Each `gh` write (a PR, a comment, an issue, a label, a merge, a body edit): run it as `<skill folder>/scripts/sofa-github gh <args>`. It needs no check, because it always sets the App token and stops when it has no token. Run a plain `gh` write only when the 2 commands of station skill step 3b pass under the same `PATH` as the write: `command -v gh` prints `<skill folder>/scripts/github-shim/gh`, and `gh api installation/repositories --jq .total_count` exits 0 and prints a number. `gh api user` is not an identity check: through the shim, `sofa-github` changes `user` to `users/<bot>`, so it prints the bot each time. `git var GIT_AUTHOR_IDENT` does not prove the `gh` identity either: a plain `gh` can use the login of the person while git uses the App.
    - If a check fails, do not push and do not write. Send `BLOCKED · team` with the output of the check, `command -v gh` and the first 3 `PATH` entries. The orchestrator starts the session again fresh with `dispatch.sh`, not with `--resume` (section 8, "Exception, a fresh restart"), because `dispatch.sh --resume` gives the session no new `--settings`, and only a fresh start gives it the App env.
6. PR post to Slack. With Slack (section 1), hitl posts each product PR 1 time in the channel, as a courtesy for the human team: a title message, and the details in its thread. The details are the roadmap item, what the PR does, and the `Attention:` value (1 to 4) and the review topics from the `Focus:` lines of the first `VERDICT` comment. The post shows no author role or file path; it describes the topics in plain words and links the PR. A product PR is the direct result of the work of the team: its Proofs `process` line names a roadmap item, and it is not internal work of the team (a change of only `docs/adlc.md` or `docs/adlc/`, a change of only a brain that learns a merged PR (for example a `knowledge` or a ddd learn), a roadmap or board sync, or a chores PR). A PRD or ADR PR for a roadmap item stays a product PR. A product PR is not the `product` line of the Proofs block. A PR with no roadmap item gets no post. The post asks nothing: it mentions nobody (the exception to rule 4), nobody waits for a reply, and a reply is not a verdict or an approval. The attention value does not change the merge gate. The orchestrator starts each post (`references/roles/orchestrator.md`, "PR post to Slack"), and only when this rule is in `docs/adlc.md`.
7. Posts in the team chat. Only hitl, requests and the chat-connector post in the team chat. A post is a message or a card that the team sends to the chat; a reaction is not a post. A user step never goes to the chat: it goes to chores as `BLOCKED · user step`. Each post writes the route key of its thread or card, unless that thread or card has a key already. The key names the role that owns the replies: `chat.route.<adapter>.<id>` in Slack or the generic chat, with the `id` of the thread, and the card key of the role in Teams. A reply in a thread or on a card with a key uses that key, so the chat-connector routes each reply.
8. A Claude run on the subscription is not money. A session, a subagent, a workflow, or a live test (`claude -p`, `claude --bg`) that runs on the Claude subscription uses the quota of the subscription, and it costs no money. Do not ask for a confirmation for it, and do not call it a "paid run". It is not a reason for `BLOCKED · decision`, for a hitl card, or for `hard to reverse` or `irreversible`. When a proof needs a live run, make it. Money is only a cost that the team pays per use: a call to a paid API with an API key (for example the Anthropic API with `ANTHROPIC_API_KEY`), a paid service, or a plan change. Show that cost before you run it, as the decision tables say (section 4, "Decision tables"). To check if a run uses an API key, run `[ -n "$ANTHROPIC_API_KEY" ] && echo api-key || echo subscription`. Never print the key.
9. The GitHub GraphQL budget. Each session follows Rule 3c of the `sofa:station` skill. The required check of `main` is `ci-required`. The merger reads it by REST at the head commit. The plugin merger and `merge-gate-ci-wait` read only `ci-required`.
10. Cards go through decision-judge. The orchestrator sends each `ASK` of a role and each `BLOCKED · decision` to decision-judge, also an item of its own. Only decision-judge writes a card, with its `Judge:` line, and it sends the card to the orchestrator as an `ASK` for hitl. The orchestrator forwards it unchanged to hitl in the same turn. The orchestrator never writes a card itself, except the recommendation card `REC-<n>` of the queue fill. hitl sends a card with no `Judge:` line back to the orchestrator as `BLOCKED · team`, also a `TASK` that asks hitl to put a question to a person, and does not post it.
11. One voice in chat. In each Slack or Teams message for a person, speak as the factory in the first person singular. Describe what I do, not a transfer to another role. Keep role names, session names and IDs, request IDs, `seq` values, question IDs, decision IDs, work order IDs, store keys, and paths out of the text. A PR, issue, roadmap item, or ADR ID that the person can open is allowed. Keep internal details in the store and internal messages. This rule applies to cards, answers, summaries, digests, and PR posts, also when the source text has an internal header. It wins over a `from <role>` card header in chat, but changes no GitHub issue comment format. The chat roles read `<skill folder>/references/chat-messages.md` for this rule and the Slack message marks.
12. Bugs and security findings are Plan records. With Plan, each bug and each security finding gets 1 Plan record (`Bug` or `SecurityFinding`), and the fix is a roadmap story, and its work order has `--type bug`. The role that finds it writes the record (station skill, Rule 6, and the role files of reviewer, verifier, security and monitoring), and the role that fixes it sets `closed_at` with the PR of the fix. A SecurityFinding holds no detail. A GitHub issue is only a link in a Bug. Legacy Product has no such record.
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

Tiers: orchestrator is `always`, because it starts the team. requests is `always`, because a human can write a request at any time. hitl is `always`, because a human can answer a card or the digest at any time. chat-connector is `always` when Slack is set up (section 1 `Slack` is a channel; a missing token does not change this) or Teams or the generic adapter is set up (`sofa-chat show` prints `"teams": true` or `"generic": true`), because a human can write in a chat at any time. With none of them, the orchestrator does not start it. monitoring is `on demand`, but the orchestrator starts it with the team when section 1 `Environments` names logs or metrics, because a problem can start before the first feature. board-writer is `on demand`, but the orchestrator starts it only while the kv value `board.live.url` is set, and ends it when the value is cleared, because it writes the live artifact of the Board and has no other job. Each other role is `on demand`: the orchestrator starts it at its trigger.

Compact at: the size of the context window at which the session compacts its conversation by itself (`--autocompact`, section 8). The value comes from the model: `400k` for Opus, `300k` for Sonnet, `200k` for Haiku. A new row, or a row that changes its model, takes the value of its model.

Output style: a built-in style of Claude Code, passed with `--settings '{"outputStyle":"<style>"}'`. The names are `Proactive`, `Concise`, `Explanatory` and `Learning`, case-sensitive.

Scheduler: the row gives the model and the effort of `scripts/bg-watch check`, which the system cron starts. It is not a team session, so it has no `Compact at`, `Output style` or `Count` value. `—` in its `Effort` cell means that the launcher passes no `--effort`: Claude Code uses its default effort, or the effort of a user setting.

Colour: the session colour of each role is in `<skill folder>/references/colours.md`. A row in `docs/adlc/colours.md` (the retro writes it) wins for its role.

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
| `docs/adlc.md`, `docs/adlc/roles/`, `docs/adlc/colours.md` | retro |
| Product code | implementer |
| e2e tests | tester |
| State store (`.sofa/state.db`) | the mod hooks and `sofa-state` |

## 4. Flows

### Feature flow

This flow uses the Plan store of the factory and the retained GitHub Project. Legacy Product keeps its roadmap-file and board-sync instructions in the role files.

```
Plan store of the factory
  → orchestrator reads readiness and order from Plan
  → tracker assigns responsibility; the actual working station claims eligible work as itself
  → a claim of another station blocks the work
  → specifier: spec PR (business-domain reviews the domain language) → merge
       a spec with an unknown → specifier asks researcher for existing proofs
       no proof exists → orchestrator coordinates a proof of concept (research or a prototype in docs/proofs/)
       architect, designer or researcher learn the result into their brain
  → specifier attaches the merged spec through Plan, then requests approved promotion (rule 1)
  → orchestrator assigns a ready Story to a free implementer (or starts one); that station takes its own claim
  → implementer: code PR with the Proofs block → REVIEW; the same PR learns the spec into the system design (`system-design:learn`) and deletes the spec file (a spec lives only until its implementation)
  → reviewer (code, Proofs block, autonomous decisions), verifier (functions, product line), security and code-quality, at the same time
       request changes → implementer fixes → the same roles again (max 3 rounds)
       after 3 rounds  → decision-judge → card → orchestrator forwards it unchanged → hitl
  → merger: squash merge, also when the PR is behind main; on a conflict the merger updates the branch (a merge, or a rebase with a lease push) and the review roles check the new head → author runs `wrapup`
  → tester: e2e tests from the verifier scenarios → test PR → reviewer and verifier, at the same time → merger
  → plan-auditor: approved Plan completion after code and required tests merge; Sofa projections and metrics
  → Plan check → the publisher process of the tracker (`sofa-publish start`) publishes
```

### Release flow

```
feature done on main
  → operator deploys (or CI deploys), reports the environment and the time
  → monitoring watches the feature for the healthy window
       healthy → monitoring requests approved Plan status released for stories and feature → Plan check → plan-auditor writes Sofa projections and metrics
       not healthy → troubleshooter → root cause → TASK to the orchestrator (implementer or operator)
       no metric to watch → 1 ASK → decision-judge → card → orchestrator forwards it unchanged → hitl
  → feedback and ux-quality propose a proof-of-intent score and improvements → hitl confirms → planner writes stories
```

### Decision flow

```
any role: BLOCKED · decision (with the result of knowledge:ask) → orchestrator
  → decision-judge: knowledge:ask (station Rule 2), assessor subagent (level, confidence, reversibility, visibility), cross-check
       cell = decide → ANSWER to the orchestrator (line `decided by: decision-judge (...)`), decision in the state store, TASK to scribe
       cell = ask    → card → orchestrator forwards it unchanged → hitl → human → ANSWER → decision-judge validates the pages it used (scribe)
  → orchestrator sends the ANSWER to the role that asked, and to the planner or the architect when a rule or an ADR changes
  → hitl: daily digest of the autonomous decisions. A veto by number → ASK, and the pages lose veracity
```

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

### Side flows

- Design question from any role → architect (ADR) or designer (system design).
- Domain question → business-domain.
- ADR finding from a reviewer → architect → decision flow (section 4, "ADR finding flow").
- Rule question from the specifier → decision flow. A `revisit:` → planner or architect (section 4, "Ask the Rule").
- Gap in PRD or roadmap, or a new request → planner → checked Plan result, or PR for PRD files → tracker updates the Project from Plan. Legacy Product uses roadmap files for its tracker `SYNC`.
- Manual step → chores.
- Study, bench, spike, measurement, or a search for existing proofs → researcher.
- Problem in an environment → troubleshooter.
- Command in an environment → operator.
- Security question → security.
- A new folder in a PR → designer (router), except a folder in the Proofs folder of section 1.
- A new fact (an answer, a result, a retro outcome) → scribe.
- User changes a role → retro.
- Blocker from any role → orchestrator → chores (`user step`, with the 3 items of station Rule 5: the commands, the folder and the check), decision-judge (`decision`) or the role that must act (`team`).

### ADR finding flow

```
reviewer: ADR finding → VERDICT: CHANGES → orchestrator
  → orchestrator: finding → architect (starts the architect if it is not running)
  → architect: verdict → orchestrator → reviewer and implementer
       no ADR change          → reviewer: new VERDICT for the PR
       contradicts ADR-NNNN   → BLOCKED · decision (change the code | change the ADR | deviate)
       needs an ADR           → BLOCKED · decision (accept the decision | change the code)
  → decision flow → ANSWER
  → architect: ADR PR (status proposed) if the ANSWER changes an ADR, adds one, or deviates (`deviates_from`) → merge
  → implementer: code fix if the ANSWER says so
  → reviewer and verifier: new check of the code PR
```

- The orchestrator gives the question the priority `blocks code now`.
- The implementer does not change the code for an ADR finding before the `ANSWER`. An ADR finding and its new check are not one of the 3 review rounds.
- The code PR does not merge until the `ANSWER` is in, the ADR PR (if there is one) is merged, and the reviewer and the verifier approve the last code.
- On the ADR PR of the architect, the reviewer checks that the ADR names the `ANSWER`.
- An ADR finding from a review is an exception to any rule that says "write the ADR now and do not stop to ask".

### Ask the Rule

The specifier asks for the rule, not for the value. A spec meets these conditions:

1. A rule card asks about 1 rule. Its answer decides 2 or more open rows, changes a PRD decision or an ADR, or decides a thing that is hard to undo. Hard to undo: a done feature, a public option, released behavior, public data, money. The answer of a card does not depend on another card in the same batch. No card asks about a row that `main` decides at the time that you send the card.
2. Each rule card has the block `This answer decides:` with at most 5 lines, in plain words. 1 line can name a group of rows. The lines name each PRD decision and each ADR that changes, each done feature that changes, and each public option that goes away or changes.
3. Round 1: at most 2 rule cards. A priority question that changes the order of features or a `blocked_by` link goes in the same batch, with the line `owner: planner`. The batch has at most 4 cards. Round 2: at most 2 cards, only for rows that stay open. There is no round 3. After round 2, each open row gets the recommended option with the source `default after round cap`, and the PR body names the row. If that row is hard to undo, send `BLOCKED` with the cause.
4. A rule answer is 1 row with the source `human:<login>, <date>` or `decision-judge:<D-id>, <date>`. Each row that follows from it has the confidence `inferred`, the source `derived from row <n>`, and a place in the Assumptions list.
5. Each other inferred row has the option that you would mark `[recommended]` and 1 source that a reviewer can open. The sources, from strong to weak: an accepted ADR, a PRD decision page, a `decided` area of the system design, a page of the `ddd` brain, a decision of a person or of decision-judge in the decision log, the behavior of the reference program of section 1 at its pinned version, a line of the current code. A weak source does not count if a stronger source disagrees. An information source of the role file of decision-judge ("Decision sources and information sources": a page of the `knowledge` graph that names no such decision, a row of the spec of another story) is not a source for a row. Send such a row as `BLOCKED · decision`: decision-judge applies the row `Information sources decide` of section 1. A row with no source stays open.
6. The body of the spec PR lists the inferred rows with their sources, the stories that need no build, and the spec groups.
7. The owner of the page decides a change to an accepted ADR or a PRD decision that no card named. Send a `BLOCKED · decision` with the line `revisit: <page>`, the row, and the change that you recommend. A `revisit:` of an ADR goes to the architect; a `revisit:` of a PRD decision goes to the planner.

The ADR of a rule: for selected Plan, send the architect the rule and its `ANSWER` when it binds code outside the feature. The architect owns the ADR; no Plan specification helper writes it. For legacy Product, `product:specifying-stories` writes 1 ADR with `status: proposed` for each such rule row, and none for a derived row. The rule card's `ANSWER` is the acceptance evidence (see the architect).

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
| `RELOAD` | `docs/adlc.md` or a role file changed. Read them again |
| `PAUSE` | From the orchestrator: finish the turn, push the branch, send `STATUS`, then idle. With `now`: stop at once |
| `RESUME` | From the orchestrator: continue the open item from the branch. The message `RESUME` and the command `/sofa:resume` mean: continue the work of the team or of an open item. They are not `--resume`, which continues the old conversation of a session. |

## 6. Retro fast path

1. Make a worktree from `origin/main`.
2. Change only `docs/adlc.md`, the files in `docs/adlc/roles/` and `docs/adlc/colours.md`.
3. Open a PR. Send `REVIEW` to the orchestrator. A reviewer checks it as a document PR. After the approval, the merger merges it with squash.
4. Run `wrapup`.
5. Send `DONE` to the orchestrator. The orchestrator sends `RELOAD` to all sessions.

## 7. HITL card

A card has these parts, in this order:

1. The header: `from <role> → "<title>"`. The title tells the topic of the question in a few plain words.
2. The context block, only when the `ASK` gives context or links: the line `Context:`, then a quote (each line starts with `> `). Explain what the decision needs, then give the main facts as bullets. Explain each project idea in a few words. Link the story and its PR when they exist (rule "Links"). Do not make context from the options or the question.
3. The question, in 1 sentence.
4. The decides block, for a rule card only (section 4, "Ask the Rule"): the line `This answer decides:` and at most 5 lines below it.
5. The options: 2 or 3 options. Each option has a short bold name, 1 line of description, and 1 or 2 pros and 1 or 2 cons.

The card has no ID. These lines stay in the `ASK` message and the state store, and hitl keeps them out of the text that a human sees: the question ID, the routing line (the priority, the area, the owner names), the `Judge: <level>, <confidence>, <reversibility>, <visibility>, band <band>` line of `decision-judge`, and each line that tells why the question goes to a human.

In Slack, and in the chat of the generic adapter, hitl posts the card as a thread (`<skill folder>/references/roles/hitl.md`, "With Slack or the generic adapter"):

1. The top message in the channel: the title in bold, the question, and the mention of the owner. Nothing more.
2. In the thread: the `Context:` block only when the `ASK` gives context or links, then the `This answer decides:` block for a rule card. Omit this message when neither block applies. Keep both blocks outside code blocks, so their links stay clickable. In Slack a link is `<url|plain title>`.
3. In the thread: the quote message, the question again as a quote, and the answer line `React with ✅ on the option that you choose, or reply with ✅, decided or confirmed.`
4. In the thread: 1 short message for each option. Put the whole option in 1 code block: a line with 3 backticks before the name and a line with 3 backticks after the cons. Include the name, description, pros, and cons. Use no bold markup inside the code block. Keep `[recommended]` at the end of the description line. A ✅ reaction of a person of the human team on 1 option message is the answer.

A card with buttons: a generic adapter can show a card as 1 message with a button for each option, in place of the thread (`<skill folder>/references/roles/hitl.md`, "Cards with buttons"). A person who set up the adapter with `sofa-chat adapter set --can-card` turned these cards on. hitl posts each card with 2 to 6 options in this form, and the card also shows 1 sentence with the reason of the recommendation. A press on the button of an option is the answer, also with a condition, and needs no second confirmation. **Undo** takes the answer back, until 24 hours after hitl recorded it. The message shows the answer to everybody. The rules of this section for the option messages, the code blocks, the answer line and the emojis are for the thread only.

A read at the start of a Slack watch is never its base, because a person can give a reaction before that read. The first check of each watch reports each reaction on an option message of an open card as new, and before each start of a watch hitl reads the current reactions and replies of each open card (`<skill folder>/references/roles/hitl.md`, "With Slack or the generic adapter").

Example of the card before Slack formatting (markdown source):

```markdown
from specifier → "The label for standard input"

Context:
> The search command shows where each result comes from. Standard input is text that another command sends to the search. Its results need the label "(standard input)".
> - The search reads files, but cannot read standard input yet.
> - A later story adds standard input and a test of the full command.

What do we build for the "(standard input)" label?

- **Only the output code:** print "(standard input)" for a result from standard input, with a unit test. [recommended]
  - **Pros:** ✅
    - This work stays small
  - **Cons:** ❌
    - Only the later end-to-end test fully proves the label
- **The full standard input search:** read standard input and print the label, with an end-to-end test.
  - **Pros:** ✅
    - The label is fully proven
  - **Cons:** ❌
    - This work gets much larger
```

Example of 1 Slack option message, including the literal code fences:

````
```
Only the output code: print "(standard input)" for a result from standard input, with a unit test. [recommended]
Pros: ✅
  - This work stays small
Cons: ❌
  - Only the later end-to-end test fully proves the label
```
````

Rules:
- Plain words: Write the title, the question, the context and the options in plain English. Describe what a feature, story, decision, constraint, or criterion does instead of showing its ID, including in the title.
- Links: Use verified, clickable links for each story or PR that the context names, with plain titles. Get the URL from the selected roadmap backend or GitHub. When no issue URL exists, link a verified spec or related PR and name the missing issue. When no source URL is available for a source that the context names, say so; do not invent a URL.
- Question IDs: Hitl keeps the question ID for itself. It uses the ID in the `ANSWER` message and in the store, but not in the card.
- Options: Start each option with a short bold name and a colon, then 1 line of description, with no number in front. In a Slack code block, use a plain name instead. Do not use tables, because tables do not show correctly on a mobile screen or in Slack.
- Pros and cons: Write `**Pros:** ✅` and `**Cons:** ❌`. In a Slack code block, write `Pros: ✅` and `Cons: ❌` with no `*`. Give each option 1 or 2 pros and 1 or 2 cons, each on its own indented bullet.
- Recommended option: Put the text `[recommended]` at the end of the description line of the option. This is the only place of the recommendation: the card has no `Judge:` line and no other line that recommends an option.
- Emojis: In the card text, use only ✅ and ❌, and only on the Pros and Cons lines and in the answer line of the quote message.
- Number of options: Use 2 or 3 options.
- `AskUserQuestion`: In Slack, the card is a thread of short messages, and each option is 1 message. With no Slack, use the short bold name of each option as its label, and the description line as its description.
- Series: A card series is 3 or more cards that 1 work order sends for 1 subject (for example the items of 1 inventory). The role that asks writes the line `Series: <work order>` on each card of a card series, and each role keeps the line when it sends the card on. hitl asks the cards of 1 card series 1 card at a time: it asks the next card only after the answer of the last card. hitl does not post the line on the card. The cards of 1 spec round (section 4, "Ask the Rule") are not a card series, because their answers do not depend on each other.

## 8. Start commands

The `sofa:start` skill starts the orchestrator. The orchestrator starts each other session with the dispatch script of the plugin, from the main folder:

```
<skill folder>/scripts/dispatch.sh --adlc docs/adlc.md --role <role> [--n <n>] --prompt-file <file>
```

The script reads the row of the role in section 3 and the `Permission mode` row of section 1, and runs:

```
claude --bg -n <prefix>-<role>[-n] --model <model> [--effort <effort>] --autocompact <compact at> --settings '{"outputStyle":"<output style>"}' --permission-mode <permission mode> "<start prompt>"
```

It prints the session id and the name. The orchestrator gives each session a name that no other session of this repository has, live or stopped (`claude agents --json --all`). The first session of a role has no number. The next sessions take the lowest free number, from `-2`.

Exception, a fresh restart: when the orchestrator stops a session and starts a fresh session in its place (not `--resume`), the fresh session takes the store name of the stopped session (its row in `sofa-state session list`), not the next number. This holds for each restart of a session. The restarts are the reload, a change of section 3, the colour, a failed identity check, and a session that Claude Code stopped. The orchestrator runs `dispatch.sh` with the `--n` of that store name (no `--n` for a name with no number), so a fresh `<prefix>-hitl` stays `<prefix>-hitl`, not `<prefix>-hitl-2`. The fresh session writes its new id on the store row of that name with `sofa-state session upsert` (station skill, step 3), so no store row keeps the id of the stopped session. The orchestrator stops the old session before it starts the fresh one, and it does not resume the old id again. Why: the orchestrator finds each session by the id on its store row. Claude Code can change the list name of a session, so the store row gives the name, not the list.

A live session does not change its model, effort, compact value or output style after `RELOAD`. If section 3 changes one of them, restart each session of that role when it has no work. The colour of each role is in `<skill folder>/references/colours.md`, not in this file. The orchestrator restarts a session that does not have the colour of its role (orchestrator role file, "Status check").

A session also keeps the `PATH` and the git credential helper of its start, with the skill folder of that time. `RELOAD` and `claude respawn` keep them as they are. So after a sofa update that changes the skill folder, the orchestrator does a fresh restart of each session when it has no work (the paragraph "Exception, a fresh restart"), not a respawn. The sessions of hitl, requests and monitoring get `RELOAD` with the new skill folder in place of a fresh restart (orchestrator role file, "A fresh restart"), so they keep the `PATH` and the git credential helper of their start until the next start of the team.

If a session stops before its item is done, the `scheduler` (system cron, `bg-watch check`) restarts it and sends it `retry`. The orchestrator checks the stopped sessions with an open item. It does a fresh restart of each one that the scheduler did not restart in 15 minutes (the paragraph "Exception, a fresh restart"). A story station that waits for its merge (a line of `sofa-claim-renew list`) is an exception: it gets no restart, because the orchestrator stopped it at `REVIEW` (orchestrator role file, "A station that waits for its merge"). It runs the dispatch script with no `--resume` and with the store name of the session. The first message of the start prompt starts with the line `First message: RESUME · orchestrator → <role> · <item>` and the line `You have a fresh start. Continue your open item <item>.` The next lines give the branch, the PR and the worktree of the item when the store has them (orchestrator role file, "A fresh restart"). It does not resume the old id, because a resume can make a copy that runs in another permission mode and has no App env.

Start prompt:

```
You are the <role> of the <prefix> team. Load the skill sofa:station and do what it says at start.
Your role files: <skill folder>/references/roles/<role>.md, and docs/adlc/roles/<role>.md if it exists.
The orchestrator is <orchestrator name>.
Machine values: main folder <main folder>, skill folder <skill folder>, GitHub account <gh account>.
Your store name is <session name>. Use it in session upsert and in each --session and --from.
```

The orchestrator start prompt is in the `sofa:start` skill. It gives the machine values, and the orchestrator copies them into each start prompt.

Each start prompt names the store name of its session. The orchestrator writes it with the name that it gives to the dispatch script, and the session uses it in `sofa-state session upsert` and in each `--session` and `--from` (station skill, step 3). Why: a session that guesses its name can write the row of another session.

## 9. Change log

| Date | Change | Why |
|---|---|---|
| `<date>` | Created from the sofa template version 52 | Team setup for `<repo>` |
