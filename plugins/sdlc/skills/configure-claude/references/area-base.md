# Area `base`: the base setup of Claude Code

In the column "Options", the first option is the recommended one, and the word in code font is the value for `--choose`.

| Step | Needs | Result | Options | Action |
|---|---|---|---|---|
| `base.claude-md` | none | `claude-md` | "Run /init" (`set-up`) | Start the skill `init`. |
| `base.settings` | `project-settings`, `local-settings-ignored` | `permissions-allow` | "Add the permissions" (`set-up`) | Start the skill `update-config` with the request below. |
| `base.fewer-prompts` | none | none | "Scan my sessions" (`set-up`) | Start the skill `fewer-permission-prompts`. |

## `base.claude-md`

`CLAUDE.md` gives each session the commands and the structure of the repository. `init` writes it, and it improves a file that exists.

Tell me more:

- Plan and cost: each plan. It uses the tokens of 1 short session.
- Files: `CLAUDE.md`.
- To get a longer flow that also offers skills and hooks, the person starts Claude Code with `CLAUDE_CODE_NEW_INIT=1` and types `/init`.
- Docs page: `commands`.

## `base.settings`

An allow rule lets Claude run a command with no question. The rules go into the project settings. After the commit of the file, each person gets them when they trust the folder.

First read the build, test and lint commands in `CLAUDE.md`, and name them in the question. With no such command, save `skipped` with the note "CLAUDE.md names no command".

The request for `update-config`: "In the project file .claude/settings.json, permit these exact commands: `<commands>`. Keep all other settings. Change no other file, and make no commit."

Tell me more:

- Plan and cost: each plan, no cost.
- Files: `.claude/settings.json`. In manual mode, Claude Code asks before it writes this file. In auto mode, a classifier decides, and there can be no question.
- A command that changes a server or publishes a package stays out of the list, because an allow rule removes the question.
- Docs pages: `permission-modes`, `permissions`.

## `base.fewer-prompts`

The skill reads the past sessions, finds the read-only commands that asked for permission most often, and adds them to the project settings.
In a repository with few sessions, put "Skip" first and say: run `/fewer-permission-prompts` after 1 week of work.

Tell me more:

- Plan and cost: each plan. It uses tokens of this session to read the logs.
- Files: `.claude/settings.json`.
- Docs page: `commands`.
