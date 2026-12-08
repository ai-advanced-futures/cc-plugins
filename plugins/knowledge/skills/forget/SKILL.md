---
description: Removes one page from any brain, each page that cannot exist without it, and each reference to it in every graph, after one yes. A protected page, a missing brain plugin, or a graph with no manifest stops it before any change. Use for "/knowledge:forget <graph>:/<path>", "forget this page", and "remove this decision everywhere".
argument-hint: "<graph>:/<path>"
allowed-tools: Read, Edit, Grep, Glob, Skill, AskUserQuestion, Bash(uv run *), Bash(MSYS_NO_PATHCONV=1 uv run *), Bash(bash *), Bash(git *), Bash(gh issue create *)
---

# Forget a page

Use `AskUserQuestion` for each question or confirmation directed to the user.

The target is: **$ARGUMENTS**

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`.
When it fails, stop with: "This is not a git repository." Write that path
itself in each command, and not a command or a variable. Run one command for
each Bash call.

## Step 1: the plan

Run `MSYS_NO_PATHCONV=1 uv run "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" --root "<git root>" forget-plan $ARGUMENTS`. Each line has one of these forms:

| Line | Meaning |
|---|---|
| `TARGET <node>` | The page to forget. |
| `REMOVE <node>` | A page of the tree. It goes. |
| `UNLINK <node> <field> <value>` | A link to remove from a page that stays. |
| `EDIT <node>:<line> <text>` | A body mention to edit by hand. |
| `REMOTE <graph> <repo>` | A graph in another repository. |
| `STOP <reason>` | The plan cannot run. |

When the command exits 1, or when the plan has a `STOP` line, show each
`STOP` line and stop. Change nothing. Never change protected, because only a
person sets or removes it.

## Step 2: one yes

Show the full plan: each REMOVE, UNLINK, and EDIT line. Ask one question:
"Forget these pages and remove these references?" On no, stop. Change nothing.
The person gives one yes for the whole tree.

## Step 3: the save code

For each graph of the plan, read `plugin` and `save_code` in its
`manifest.md`, and find the plugin:
`MSYS_NO_PATHCONV=1 uv run "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" --root "<git root>" brain-root --graph <graph>`.
It prints the plugin root. On exit 1, stop and report its stderr line.
The save code of that graph is `MSYS_NO_PATHCONV=1 uv run "<plugin root>/<save_code>" --root "<git root>"`.
Write it in full in each command below.

`<stem>` is the last part of the node of the UNLINK or REMOVE line, with no
`.md`: the node `ddd:/terms/TERM-17.md` gives `TERM-17`. Write `<value>` as
the plan line gives it.

The prefix `MSYS_NO_PATHCONV=1` stops Git Bash on Windows from changing an
argument that starts with `/`. Take each path of a command with this prefix
from the output of `git rev-parse --show-toplevel` or of a script. Do not
write a path in the form `/c/...`, because with the prefix Git Bash does not
change it into a Windows path, and the save code cannot find it.

Do the steps in this order, for local graphs only:

1. For each UNLINK line: `MSYS_NO_PATHCONV=1 uv run "<plugin root>/<save_code>" --root "<git root>" unlink <stem> <field> <value>`.
2. For each REMOVE line, last line first: `MSYS_NO_PATHCONV=1 uv run "<plugin root>/<save_code>" --root "<git root>" remove <stem>`.
3. For each EDIT line: open the page, and change the mention so that it does
   not name the page. Write one Report entry for each edit:
   `MSYS_NO_PATHCONV=1 uv run "<plugin root>/<save_code>" --root "<git root>" log Report "forget: I edited <node> line <line>: <what changed>"`.

When an operation fails, stop, and report the failed command and its output.

## Step 4: remote graphs

For each REMOTE line, ask a separate yes: "Open a pull request in <repo>
that removes these references?" On yes:

1. `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" --root "<git root>" remote-checkout <graph>`. It prints the clone folder.
2. Do Step 3 with `--root <clone>` for the lines of that graph.
3. `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" --root "<git root>" remote-publish <graph> --branch knowledge/forget-<date> --title "Forget <target>" --body-file <file>`.

One pull request for each repository. Until it merges, the remote graph can
still link to the page. The general check reports that link as a warning.

## Step 5: both checks

Call the `knowledge:checking` skill with each graph that changed.
Give each graph by its name in `.claude/knowledge.json`, which is the
`<graph>` of the page ID `<graph>:/<path>` (for example `knowledge`), not by
the folder name of its bundle. A
`SKIP: brain-check (the graph '<graph>' is not in the registry)` line means a
wrong graph name: give the name again from `.claude/knowledge.json`.
Never report success while it returns `CHECKS: FAILED`, because a failed
check means that a page or a link is now broken. Each `remove` already
writes the page ID to `retired_ids` and a Forget entry in the log (`log/`). No new
page gets that ID.

## Step 6: report

Report each removed page, each removed link, each edit, each pull request,
and each ERROR, WARN, and SKIP line of the checks. When Step 3 wrote a Report
entry, offer to open a GitHub issue in `ai-advanced-futures/cc-plugins`. After
a yes, show the person the full issue body, in a fenced block, as the issue
will hold it. Then ask a second question: "Open the issue with this body?
`ai-advanced-futures/cc-plugins` is public, so remove each path and each value
of the project that must stay private." When the person changes the body, show
it again and ask again. Open it only after a yes to the second question,
because the first yes is to the offer and not to the text.
