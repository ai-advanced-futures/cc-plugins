---
description: Answers a question about the competitors of a market from the competitive-intelligence graph - which competitors a market has, what a run found, which evidence supports a finding - and follows links into the other graphs. Use for "/competitive-intelligence:ask" and "who are the competitors of X".
argument-hint: "<question>"
allowed-tools: Read, Grep, Glob, Skill(knowledge:ask), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py pages *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py results *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py view *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" pages *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" results *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" view *), Bash(git rev-parse --show-toplevel)
---

# Ask the competitive intelligence

The question is: **$ARGUMENTS**

Never write a page, because the person makes each change through the
`competitive-intelligence:learn` skill or a run. Answer from the graphs only.

## Normal questions

Load `knowledge:ask` with the question unchanged before any page read or root
command. Requires knowledge 2.0.0 or later. This is the normal evidence reader.
It searches local registered graphs, with no caller-selected nodes or filters.
A graph name in a question does not restrict search. Use market evidence; use linked
sources only when they state a fact or condition that the question asks for. When a graph is unregistered or remote, use local source files
when available and report the coverage gap.

## Exact checks

For complete competitor lists, market or competitor filters, latest results, SWOT,
and exact run files, use the matching query below instead of ranked search. Otherwise
use a check only when the returned evidence needs it. Find the root only
for these queries. Check the selected source fields; search rank does not enforce a filter.

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`. When that command fails, stop with: "This is not a git repository." Write that path itself in each command (in single quotes, for example `--root '<git root>'`) and in each Read path (with no quotes), and not a command or a variable, because Claude Code cannot check such a command before it runs, and it then asks the person or refuses the command.
Run each command on its own: one command per Bash call, with no pipe (`|`), no `;` and no `&&`. Also, do not add an `echo` of the exit code, because the Bash tool shows the exit code of a command that fails.
Read `<git root>/.claude/knowledge.json`. The `path` of the graph competitive-intelligence is `<dir>`.
A row of `<dir>/links.tsv` is `source<TAB>relation<TAB>target`. Find rows with `grep -F '<page path>' '<git root>/<dir>/links.tsv'`.

Use only the check that fits the question. Read the selected pages to verify their fields.

| Question | Command |
|---|---|
| Which competitors does market X have? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" pages Competitor --root '<git root>'`. Keep each page whose `market` is the page of X. |
| What did the latest run find? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" results --latest --root '<git root>'`. |
| What does the evidence say about competitor X? | `grep -F '/competitors/<ID>.md' '<git root>/<dir>/links.tsv'`. Keep the rows whose target is that page and whose source is in `/findings/` (type Finding). Read each source page. |
| What are the strengths and weaknesses of competitor X? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" pages SwotItem --root '<git root>'`. Keep each page whose `competitor` is the page of X. |
| What did a run say, as the file it made? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ci_graph.py" view <RUN ID> <file name> --root '<git root>'`. |

## Answer

Cite each page with its graph and path, for example
`(competitive-intelligence:/competitors/COMPETITOR-03.md)`. Write `(draft)` after each
page with `status: draft`, because the person has not confirmed it.
