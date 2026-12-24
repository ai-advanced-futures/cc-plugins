---
description: Removes one page from any brain, each page that cannot exist without it, and each reference to it in every graph, after one yes. A protected page, a missing brain plugin, or a graph with no manifest stops it before any change. Use for "/knowledge:forget <graph>:/<path>", "forget this page", and "remove this decision everywhere".
argument-hint: "<graph>:/<path>"
allowed-tools: Read, Edit, Grep, Glob, Skill, AskUserQuestion, Bash(git rev-parse --show-toplevel), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" forget-plan *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py forget-plan *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" brain-save unlink *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py brain-save unlink *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" brain-save remove *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py brain-save remove *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" brain-save log *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py brain-save log *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" remote-checkout *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py remote-checkout *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" remote-publish *), Bash(MSYS_NO_PATHCONV=1 uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py remote-publish *), Bash(gh issue create --repo ai-advanced-futures/cc-plugins *)
---

# Forget a page

Use `AskUserQuestion` for each question or confirmation directed to the user.

The target is: **$ARGUMENTS**

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`.
When it fails, stop with: "This is not a git repository." Write that path
itself in each command, and not a command or a variable.

Run each command alone. Do not join commands with `;`, `&&`, `||` or `|`, and
do not use `$(...)`, backticks, `echo "exit $?"` or a redirect such as
`> file`, because the grant of the step does not match such a command, and
Claude Code then asks.
Put a long text on standard input with the here-document of the step. Write a
file only with the Write tool.

## Step 0: the branch of the knowledge graph

Run `MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" begin --root "<git root>"`. It prints 1 JSON line. When `storage`
is `branch`, the branch of `branch` keeps the graph `knowledge`, and Step 6
saves to it. When `changed` lists files, the copy already has changes that no
learn saved. List them, and ask one question: "Keep these changes in this
forget, or drop them?" When no person can answer (the session has no
`AskUserQuestion` tool), keep them, and name each one in the report. To drop
them, run
`MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" sync --discard --root "<git root>"`. When `begin` exits 2 or 3, stop, show its `reason`, and tell
the person that this run saves nothing.

## Step 1: the plan

Run `MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" forget-plan --root "<git root>" $ARGUMENTS`. Each line has one of these forms:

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

Write each change of a graph through the command `brain-save` of this
plugin, as the items below show. It finds the save code of that graph and runs
its write command (`unlink`, `remove` or `log`) with the arguments after `--`.
On exit 1, stop and report its stderr line. Write each command in full.

`<stem>` is the last part of the node of the UNLINK or REMOVE line, with no
`.md`: the node `ddd:/terms/TERM-17.md` gives `TERM-17`. Write `<value>` as
the plan line gives it.

The prefix `MSYS_NO_PATHCONV=1` stops Git Bash on Windows from changing an
argument that starts with `/`. Take each path of a command with this prefix
from the output of `git rev-parse --show-toplevel` or of a script. Do not
write a path in the form `/c/...`, because with the prefix Git Bash does not
change it into a Windows path, and the save code cannot find it.

Do the steps in this order, for local graphs only:

1. For each UNLINK line: `MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" brain-save unlink --root "<git root>" --graph <graph> -- <stem> <field> <value>`.
2. For each REMOVE line, last line first: `MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" brain-save remove --root "<git root>" --graph <graph> -- <stem>`.
3. For each EDIT line: open the page, and change the mention so that it does
   not name the page. Write one Report entry for each edit:
   `MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" brain-save log --root "<git root>" --graph <graph> -- Report "forget: I edited <node> line <line>: <what changed>"`.

When an operation fails, stop, and report the failed command and its output.

## Step 4: remote graphs

For each REMOTE line, ask a separate yes: "Open a pull request in <repo>
that removes these references?" On yes:

1. `MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" remote-checkout --root "<git root>" <graph>`. It prints the clone folder.
2. Do Step 3 for the lines of that graph, and add `--remote` after `--graph <graph>` in each `brain-save` command, so that it writes the clone.
3. Open the pull request. Before the call, check that no line of the body is
   `CC_PLUGINS_PR_BODY_END`. When 1 is, add `_2` to the delimiter.

   ```bash
   MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" remote-publish --root "<git root>" <graph> --branch knowledge/forget-<date> --title "Forget <target>" --body-file - <<'CC_PLUGINS_PR_BODY_END'
   <the pull request body>
   CC_PLUGINS_PR_BODY_END
   ```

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

When `begin` of Step 0 gave the storage `branch` and the graph `knowledge`
changed, save it first:
`MSYS_NO_PATHCONV=1 uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" save --root "<git root>" --message "docs(knowledge): forget <target>"`.
`saved` and `nothing to save` are a success. Exit 1 is `refused`: correct the
cause of the `reason`, and run `save` again. Exit 2 or 3: stop, show the
`reason`, and tell the person that the change is not saved.

Report each removed page, each removed link, each edit, each pull request,
and each ERROR, WARN, and SKIP line of the checks.

No person can answer when the session has no `AskUserQuestion` tool, when the
tool gives an error, or when the caller says that the run is unattended. When
no person can answer, skip the 2 questions about the issue. Open no issue.
This rule changes only the issue offer: each other step of this skill, and
each yes that a step needs, stays as it is. When this run wrote a Report
entry, end your last message with these 3 parts, so that the caller can give
them to a person:

1. The line `Issue text, not opened: no person can answer. A person must read it and remove each private path and value before it goes to the public repository.`
2. The line `Title: knowledge:forget report`
3. The full issue body, in a fenced block. Make its fence longer than each fence in the body.

When Step 3 wrote a Report
entry, offer to open a GitHub issue in `ai-advanced-futures/cc-plugins`. After
a yes, show the person the full issue body, in a fenced block, as the issue
will hold it. Then ask a second question: "Open the issue with this body?
`ai-advanced-futures/cc-plugins` is public, so remove each path and each value
of the project that must stay private." When the person changes the body, show
it again and ask again. Open it only after a yes to the second question,
because the first yes is to the offer and not to the text.
Only the person in this session gives these 2 yes answers. A `gh` login, a GitHub App or another session is not that person.
Before the call, check that no line of the body is
`CC_PLUGINS_ISSUE_BODY_END`. When 1 is, add `_2` to the delimiter.
The here-document holds only the body that the person accepted.

```bash
gh issue create --repo ai-advanced-futures/cc-plugins --title "knowledge:forget report" --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'
<the body that the person accepted>
CC_PLUGINS_ISSUE_BODY_END
```
