---
name: mission-control:learn
description: Saves knowledge into the mission graph - it confirms the pages of a run after the person accepts them, or it saves a fact that the person gives - through mission_graph.py, then runs both checks and reports. With --queue, it walks the pending brain proposals of a mission, asks one question for each, and gives each accepted one to the learn skill of the plugin that owns its graph. Use for "/mission-control:learn" and "decide the brain proposals".
argument-hint: "[RUN ID | a fact | --queue <mission dir>]"
allowed-tools: Read, Skill, AskUserQuestion, Bash(uv run --quiet *), Bash(git rev-parse *), Bash(git config user.name), Bash(gh api user *)
---

# Learn into the mission graph

The input is: **$ARGUMENTS**

In interactive sessions, use `AskUserQuestion` for each question to the person.
For unattended callers, report the missing input and return without waiting.

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`. When that command fails, stop with: "This is not a git repository." Write that path itself in each command, and not a command or a variable, because Claude Code cannot check such a command before it runs, and it then asks the person or refuses the command.
Run one command per Bash call, with no pipe (`|`), no `;` and no `&&`. Write a value in single quotes, and write each `'` in it as `'\''`.

## Step 1: choose the work

- The input starts with `--queue`: go to "Decide the queue" below.
- The input is a RUN ID (`RUN-<digits>`) or a `run_id`: go to Step 2.
- Other text is a fact: go to Step 3.
- No input: ask which run to confirm.

Before Step 2 or Step 3, run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" resolve RUN-01`. When it exits 2 because the graph is missing, stop with: "This repository has no mission graph. Run `/mission-control:setup` first."

Then run `gh api user --jq .login`. Its output is `<login>`. When the command fails, ask the person for the login. A login is safe in a command only when it matches `[A-Za-z0-9-]{1,39}`. When it does not match, stop and show it.

## Step 2: a run

Run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" verify-run '<RUN ID>' --by "human:<login>"`. It gives the Run page and each page of the run `status: stable` and one more `verified` entry. The Mission page stays `draft`. When the command exits 1 or 2, stop and show its output. Do not report success, because no page is confirmed.

## Step 3: a fact

1. For each name in the fact (a mission, a run, a DPO), run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" resolve '<name>'`. A hit is the same page. Change that page, because a second page splits one thing in two.
2. A new page: `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" new <Type> --title '<title>' --description '<one line>' --set KEY=YAML --by "human:<login>"`. The types are Mission, Run, Dpo, Decision, Lesson and Outcome. Each type other than Mission and Run belongs to a run: add `--set 'run=[/runs/RUN-NN.md]'`. The quotes keep the shell from reading the brackets as a file pattern.
3. A changed field: `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" set <ID> KEY=YAML --by "human:<login>"`.
4. A new link: `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" link <ID> <field> /<folder>/<ID>.md --by "human:<login>"`.

When a command exits 1 or 2, stop and show its output.

## Step 4: both checks

Call the `knowledge:checking` skill with the graph `mission`. Never report success while it returns `CHECKS: FAILED`, because the person must see the failure.

## Step 5: report

Report each page that you made or changed, and each ERROR, WARN, and SKIP line of the checks.

## Decide the queue

At the end of a mission, `brain-proposals.json` holds proposals for the graphs of the project. A person decides each one here. Run this part only in the session of the person, and never from a subagent, because the `learn` skill of an owner needs the tools of that session.

1. The mission dir follows `--queue`. It is safe in a command only when it matches `[A-Za-z0-9._/-]{1,200}` and its last part is `.mission-<digits>`. When it does not match, stop and show it. A path with a space does not match: tell the person to pass the path relative to the git root.
2. Run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/brain_proposals.py" list --mission-dir '<mission dir>' --root "<git root>"`. Each proposal has `owner`, the plugin that owns its graph, and `missing_evidence`. Show each line of `notes`. When the command exits 1 or 2, stop and show its `ERROR:` or usage line.
3. Run `git config user.name`. Its output is `<name>`. When it is empty, `<name>` is `human`.
4. When `notes` says that the project has no mission graph, say once that the person must run `/mission-control:setup`, leave each `mission` proposal pending, and ask nothing for it. Go on with the proposals of the other graphs. Take each proposal with `status: pending`, in the order of the list. Show its graph, action, type, title, description and evidence paths. When `missing_evidence` names a file, say that the file is gone. For a `mission` proposal that is not the Mission page, say in one line: "A Yes also writes the Mission page and the Run page of this run, and the Dpo page of its DPO, and records them accepted." For an `architecture` owner, say in one line that a Yes asks the architecture plugin to write a decision record from the named file. Ask one question: "Save this proposal in the graph <graph>?", with the answers Yes, No and Later.
   - No: run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/brain_proposals.py" decide --mission-dir '<mission dir>' --id <id> --status rejected --by '<name>'`.
   - Later: the proposal stays `pending`.
   - Yes, and the graph is `mission`: run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/brain_proposals.py" apply-mission --mission-dir '<mission dir>' --root "<git root>" --id <id> --by '<name>'`. It writes the page, and the pages that it links to, as `draft`. Then it records `accepted` for each of them. On exit 1, show the `ERROR:` line: the proposal stays `pending`. When the line holds `[needs-rejected]`, say that a page it links to was rejected, so it cannot be saved, and go to the next proposal.
   - Yes, and another graph: find `owner` in the table below. Call the `learn` skill of that owner with the Skill tool, and pass the text that the table names. The save counts only when its output names a saved page or path, and holds no `ERROR:` line and no `CHECKS: FAILED`. Then run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/brain_proposals.py" decide --mission-dir '<mission dir>' --id <id> --status accepted --by '<name>'`. Any other result leaves the proposal `pending`: say why.
   - The owner is null, is not in the table, or is in the list with no fitting `learn`: the proposal stays `pending`. Say so in one plain line. When the Skill tool cannot find `<owner>:learn`, the plugin is not installed: the proposal stays `pending`, and you say which plugin to install. Do not guess another owner.
5. When `apply-mission` wrote a page, call the `knowledge:checking` skill with the graph `mission`. Never report success while it returns `CHECKS: FAILED`. When the check fails, say that the queue already records the Yes and that the check of the graph failed.
6. Report the count of proposals that are accepted, rejected and still `pending`, with the reason for each one that stays `pending`.

### The owner table

The text to pass is built from the proposal. `<title>` and `<description>` are its fields. `<path>` is each path of its `evidence`.

<!-- owner-learn:start -->
| owner | what to pass to `<owner>:learn` |
|---|---|
| `mission-control` | Nothing. This skill saves it with `apply-mission`. |
| `knowledge` | The evidence path. Call it once for each path, because it takes one document. |
| `architecture` | `Read each evidence file, and record only the decision that the file states. When the file states no decision, save nothing.`, then `<title>. <description>` as context, then one line `Source: <path>` for each evidence path. It writes an accepted record and never asks, so it must not make up a decision. |
| `business-domain` | `<title>. <description>`, then one line `Source: <path>` for each evidence path. It takes the text of what to learn. |
| `system-design` | `<title>. <description>`, then one line `Source: <path>` for each evidence path. It takes confirmed findings as text. |
| `competitive-intelligence` | `<title>. <description>`, then one line `Source: <path>` for each evidence path. It takes a fact. |
| `ux-hci-design` | `<title>. <description>`, then one line `Source: <path>` for each evidence path. It takes a fact. |
<!-- owner-learn:end -->

These owners have no fitting `learn`, so their proposals stay `pending`:

<!-- no-fitting-learn:start -->
- `product`: its `learn` takes a lens name and writes the findings of the session to the PRD bundle only. A proposal names no lens, and the graph `roadmap` has no `learn` at all.
- `jtbd-market-discovery`: its `learn` takes a Run page or the result of a quick validation.
- `business-case`: its `learn` takes a Case page, or a note on a Case page.
- `value-ip`: its `learn` takes a result file of `value-ip:analyze` or a RUN ID.
<!-- no-fitting-learn:end -->
