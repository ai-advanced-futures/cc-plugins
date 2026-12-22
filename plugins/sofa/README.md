# sofa

Software factory: a team of Claude Code background sessions that build a product from the PRD and roadmap of a repository. Skills start, station, readiness, onboarding-check, setup, maturity; commands for status, requests, pause, resume, handoff, stop and chat; a mod for role colours, the state store and the dashboard.

## Python version

The sofa scripts need Python 3.9 or later. `slack-listen run` needs Python 3.10 or later, because `slack-sdk` needs it. `slack-listen start` gets that Python with uv.

## Roadmap publication

Plan is the work store of the factory. Two optional views publish it, and each needs a local approval in `/sofa:setup`:

- GitHub Issues and an organization Project: `references/publication.md` (setup step 5.6).
- Jira (PLAN-FEATURE-99): `references/jira-publication.md` (setup step 5.6.1). The mapping of the Plan kinds to the Jira project is the checked-in file `.claude/plan-jira.json`. The credential file stays outside the repository, and sofa saves only its location. A trial with 1 parent item and 1 child item comes before the first full publication. `sofa-plan publication --provider jira disable` turns the publication off and deletes nothing in Jira.

## Hook switches

- `CC_PLUGINS_SOFA_MERGE_GATE_GUARD_ENABLED`: the `PreToolUse` hook `hooks/merge-gate-guard`. It refuses each tool call of a subagent of a process that took the merge lease, except 1 gate script with plain arguments (spec PLAN-STORY-894). Set it to `0` to turn the hook off. The merger then has no tool boundary for its check helpers, so do not start a helper while it is off.
- `CC_PLUGINS_SOFA_ENTERWORKTREE_GUARD_ENABLED`: the `PreToolUse` hook `hooks/enterworktree-guard`. It refuses a call of `EnterWorktree` with a `path` that is not the real absolute path of a worktree in `git worktree list --porcelain`, or that is not below `<main folder>/.claude/worktrees/` (the main folder, and a scratch worktree in `/tmp/sofa-worktrees/<name of the main folder>/`, which a session uses by its path). It also refuses `EnterWorktree` when the folder of the session is gone, also with no `path`, and in a sofa station it refuses `ExitWorktree` with an action other than `keep`. The session gets the cause as a tool error, so it does not wait on a dialog that a person must answer. Set it to `0` to turn the hook off; this also turns off the limit of `ExitWorktree`. In auto mode, a session then waits on that dialog again.
- `CC_PLUGINS_SOFA_START_BANNER_ENABLED`: the `UserPromptExpansion` hook `hooks/start-banner`. When a person types `/sofa:start` or `/sofa:setup`, it shows the name SOFA as a drawing and the version of the plugin, before the skill runs. Set it to `0` to turn the hook off. The start and the setup then show no banner, and do the same work.

The mod (`hooks/register.tsx`) does not run on tool calls. To turn off the mod, turn off the plugin.

## Story stations

A story station is 1 background session for 1 story (ADR-0039). It starts the implementer and the 4 judges of the story (reviewer, verifier, security, code-quality) as subagents, reads their `VERDICT` comments, and sends the orchestrator only `BLOCKED` and `REVIEW`. After the `REVIEW`, the orchestrator stops the session. The script `scripts/sofa-claim-renew` renews the Plan claim while the PR waits for the merge, and the orchestrator finishes the story after the merge. The role file is `references/roles/story-station.md`.

The feature is off by default. To turn it on, set the row `Story stations` of section 1 of `docs/adlc.md` to `on`, and add the `story-station` row to the roles table (template version 40, `templates/MIGRATION.md`). The orchestrator then starts a station with `scripts/dispatch.sh --role story-station --n <n> --story <story id>`.

- The hook `hooks/story-station-hook.py` is a `PreToolUse` hook that only a story station gets: `dispatch.sh` puts it into the `--settings` of that session, so it is not in `hooks/hooks.json` and has no switch. It reads the rules of each caller from `references/story-station-rules.json`, and it refuses each call that the rules do not allow. A fault of the hook refuses the call.
- The start gives the station a station brief: section 1, the rules of section 2 and the message format of `docs/adlc.md`. A long rule is only a title with its file, below `.sofa/briefs/` of the main folder. Each role gets the title of each rule. When `docs/adlc.md` has not the sections 1 to 5, the start prints a warning, and the station reads the full file.
- The optional row `Story station plugins off` of section 1 names the plugins that a story station starts without, each as `<plugin>@<marketplace>`. A plugin that is off also loses its hooks. The start refuses `sofa` and a plugin that a story role uses. The memory of Claude Code is off in a story station.
- In a story station, `sofa-plan` leaves the event list out of its JSON answers, and `claim`, `heartbeat`, `release` and `set` also leave out the story text. `sofa-plan history` gives the events.
- The store keeps the progress of each story: `sofa-state story step` writes 1 row, `sofa-state story show` gives the rows and a summary for a replacement station, `sofa-state story stuck` lists the stations with no progress for 45 minutes, and `sofa-state story cost` gives the tokens and the cost of each role of the story.
