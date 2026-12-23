# sdlc

This plugin guides you through the setup of the SDLC features that Claude Code already has. It asks which ones you want, explains each step in 1 or 2 sentences, and lets you skip each step. It starts the built-in skills, such as `/init` and `/claude-approvals`, and does not copy them.

## Install

```bash
claude plugin install sdlc@cc-plugins
```

You need Python 3.9 or later and `git`. For the GitHub checks, you also need the GitHub CLI (`gh`) with a sign-in.

## Commands

| Command | What it does |
|---|---|
| `/sdlc:recommend` | Says which areas fit this repository, in which order, and why. It changes nothing. |
| `/sdlc:check` | Shows what is set up, what is missing, and what waits for a person. It changes nothing. |
| `/sdlc:setup` | Goes through the 5 areas, 1 step at a time. |
| `/sdlc:setup <area>` | Goes through 1 area: `base`, `run`, `review`, `shipping`, or `gate`. |

Start with `/sdlc:recommend`.

## Areas

| Area | What you can set up |
|---|---|
| `base` | `CLAUDE.md`, the project permissions, and fewer permission questions |
| `run` | the start of your app, `/verify`, and a browser tool (Claude in Chrome or Playwright) |
| `review` | `/code-review`, `/simplify`, `/security-review`, `REVIEW.md`, and hosted Code Review |
| `shipping` | `/ship`, `/steward`, and hosted PR Steward |
| `gate` | Claude Approvals, first in the mode `observe` |

Hosted Code Review, hosted PR Steward, and Claude Approvals need a Team or Enterprise plan. They do not work with Zero Data Retention, a HIPAA setting, or customer-managed keys. Each hosted review is billed, and it has no limit of its own until an Owner sets one.

## What it changes

- It changes files of your working tree only: `CLAUDE.md`, `REVIEW.md`, `.mcp.json`, and files in `.claude/`. It makes no commit, no push, and no pull request.
- It saves your choices in `.claude/sdlc.json`. Commit this file, so your team can continue the setup. When a run stops, `/sdlc:setup` continues at the step where it stopped.
- It installs no program and changes no file in your home folder. It prints the command, and you run it.
- Some lines that you type yourself do commit, such as `/ship`, `/steward`, and `/run-skill-generator`.
- It cannot do the admin steps on claude.ai or change your GitHub rules. It prints these steps in order.

## When the docs change

The steps that start a built-in skill use the version that you have installed. The admin steps, the limits, and the minimum versions are text in this plugin, from the Claude Code docs of the date in `skills/configure-claude/references/docs.md`. When that date is more than 60 days old, the summary shows a warning. To refresh the plugin, compare each page in `docs.md` with the area files, correct them, and change the date.

## Run it with no questions

`claude -p` has no question tool. Give each answer with `--choose`:

```bash
claude -p "/sdlc:setup base --choose base.claude-md=set-up --choose base.settings=skip --choose base.fewer-prompts=skip" --permission-mode acceptEdits
```

The value is an option of the step, or `keep`, `update`, `skip`, `done`, or `not-yet`. A step with no answer stops the run and shows its values. The mode `acceptEdits` permits the write of `CLAUDE.md` and `REVIEW.md`. In this mode, a write of `.claude/settings.json` or `.claude/approvals.yml` needs a permission that no person can give. The run saves the step as `by-hand` and prints what to do.

## Develop

```bash
python3 -m pytest plugins/sdlc/tests -q
make -C plugins/sdlc itest TIER=all   # live runs, which use your plan or your API credits
```
