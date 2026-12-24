---
description: Answers a question about the system design from the system-design graph - which component realizes a capability, which interface two components use, which scenarios constrain a component, and why the design is this way - and follows links into the PRD, ADR, and domain graphs. Use for "/system-design:ask", "which component does X", and before a change to a component boundary.
argument-hint: "<question>"
allowed-tools: Read, Grep, Glob, Skill(knowledge:ask), Skill(architecture:ask), Bash(git rev-parse --show-toplevel), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py regen --check), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py regen --check)
---

# Ask the system design

The question is: **$ARGUMENTS**

Never write a page, because `system-design:learn` owns design saves.
Answer from the graphs only.

For a design interview or an open design choice, route to
`system-design:explore [area]`. To save supplied findings or an accepted
answer, route to `system-design:learn`. Ask does not conduct the interview
or save the findings.

## Check the graph first

Before a page read or `knowledge:ask`, run the read-only check from the project root:

    uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py regen --check

If `uv` is not installed, run `python3` with the same path.

- Exit 0: continue.
- Exit 1 with `STALE:` lines: show each `STALE:` line. Stop this lookup, because generated
  links can give a wrong answer. Tell the user to run `system_design.py regen`, then ask again.
- Exit 1 with an `ERROR:` line: the graph has a page or a folder that `system_design.py`
  cannot read. Show the line and stop this lookup. Do not answer from the pages that you can
  read, because the answer can miss a page. Do not offer `regen`, because `regen` does not
  repair the page or the folder. Tell the user to run `system_design.py check`, then fix each
  page or folder that it names, then ask again.
- Exit 2 or another error: stop and show the output.

## Normal questions

Load `knowledge:ask` with the question unchanged before any design page read or other root
command. Requires knowledge 2.0.0 or later. This is the normal evidence reader, not a
fallback. It searches local registered graphs only and accepts no caller-selected nodes
or filters. A graph name in a question does not restrict search. Use design evidence;
use linked sources only when they state a fact or condition that the question asks for. For an unregistered or remote graph, read local source
files when available and report the coverage gap.

## Exact checks

For complete sets, typed relations, deployment, or decision status, use the matching
check below instead of ranked search. Otherwise run a check only when the returned
evidence needs it. Find the root only when a check needs it.

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`. When that command fails, stop with: "This is not a git repository."
Write that path itself in each next command (in single quotes) and in each Read path (with no quotes). Do not write a command or a variable in its place, because Claude Code cannot check such a command before it runs, and it then asks the person or refuses the command.
Run each command on its own: one command per Bash call, with no pipe (`|`), no `;` and no `&&`.
Read `<git root>/.claude/knowledge.json`. The `path` of a graph is `<dir>` of that graph.
A row of `<dir>/links.tsv` is `source<TAB>relation<TAB>target`. Find rows with `grep -F '<page path>' '<git root>/<dir>/links.tsv'`.

Use only the check that fits the question. Read each selected source page to verify its fields.

| Question | Check |
|---|---|
| Which component realizes capability X? | `grep -F 'prd:/capabilities/<X>.md' '<git root>/<dir>/links.tsv'`, with `<dir>` of system-design. Keep the rows whose relation is `realizes` and whose source is in `/components/`. |
| Which interface do A and B use? | Read the `uses` entries of A. The `via` of the entry to B is the interface. |
| Which scenarios constrain component A? | `grep -F '/components/<A>.md' '<git root>/<dir>/links.tsv'`, with `<dir>` of system-design. Keep the rows whose target is that page and whose source is in `/scenarios/` (type QualityScenario). |
| Why is the design this way? | Read the DECISION-INDEX block of `system.md` and the `decisions` of the area. |
| Is this decision still in force? | Read `<git root>/<dir>/<file>`, with `<dir>` of adr. Read `lifecycle`. The design never copies it. |
| Where does component A run? | Read `deployed_to` of A, then the DeploymentNode pages. |

For each ADR used in an answer, check its source `lifecycle` and amendment or
supersession links. Use `architecture:ask` when the decision history needs explanation;
a ranked hit alone does not show which decision is in force.

## Answer

Cite each page with its graph and path, for example
`(system-design:/components/COMPONENT-03.md)`. Write `(draft)` after each
draft page. Give the lifecycle of each ADR that the answer uses.
