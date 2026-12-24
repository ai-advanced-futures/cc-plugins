---
description: Answers a question about the UX design of the product from the ux-hci-design graph - which personas the product has and on which findings, which screens, state rules and interaction rules the design has, what the evaluation of a screen found - and follows links into the other graphs. Use for "/ux-hci-design:ask" and "which personas does the product have".
argument-hint: "<question>"
allowed-tools: Read, Grep, Glob, Skill(knowledge:ask), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py behavior *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py pages *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py view *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" behavior *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" pages *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" view *), Bash(git rev-parse --show-toplevel)
---

# Ask the UX design

The question is: **$ARGUMENTS**

Never write a page, because the person makes each change through the `ux-hci-design:learn` skill or a run. Answer from the graphs only.

## Normal questions

Load `knowledge:ask` with the question unchanged before any page read or root
command. Requires knowledge 2.0.0 or later. This is the normal evidence reader.
It searches local registered graphs, with no caller-selected nodes or filters.
A graph name in a question does not restrict search. Use UX evidence; use linked
sources only when they state a fact or condition that the question asks for. When a graph is unregistered or remote, use local source files
when available and report the coverage gap.

## Exact checks

For typed lists, findings, behavior results, diagram or journey relations, and exact run
files, use the matching query below instead of ranked search. Otherwise use a check
only when the returned evidence needs it. Find the root only for these queries.

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`. When that command fails, stop with: "This is not a git repository." Write that path itself in each command (in single quotes, for example `--root '<git root>'`) and in each Read path (with no quotes), and not a command or a variable, because Claude Code cannot check such a command before it runs, and it then asks the person or refuses the command.
Run each command on its own: one command per Bash call, with no pipe (`|`), no `;` and no `&&`. Also, do not add an `echo` of the exit code, because the Bash tool shows the exit code of a command that fails.
Read `<git root>/.claude/knowledge.json`. The `path` of the graph ux-hci-design is `<dir>`.
A row of `<dir>/links.tsv` is `source<TAB>relation<TAB>target`. Find rows with `grep -F '<page path>' '<git root>/<dir>/links.tsv'`.

Use only the check that fits the question. Read the selected pages to verify their fields.

| Question | Shortcut |
|---|---|
| Which personas does the product have, and on which findings? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" pages Persona --root '<git root>'`. Follow the `findings` links. |
| Which screens, state rules and interaction rules does the design have? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" pages Screen --root '<git root>'`, `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" pages StateRule --root '<git root>'`, `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" pages InteractionRule --root '<git root>'`. |
| What did the evaluation of screen X find? | An Evaluation links only to its run, so start from the run of the screen. Read the `run` of the screen page. `grep -F '<run page>' '<git root>/<dir>/links.tsv'`. Keep the rows whose target is that page and whose source is in `/evaluations/` (type Evaluation). For each evaluation page, `grep -F` its path, and keep the rows whose source is in `/issues/` (type EvalFinding). Read each source page. An evaluation covers each screen of its run: say that in the answer, and give each finding that names the screen first. |
| Which journey does flow X belong to? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" pages Diagram --root '<git root>'`. Keep the page of X and follow its `journey` link. |
| What does the PRD need from the behavior results? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" behavior --root '<git root>'`. |
| What did a run say, as the file it made? | `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ux_graph.py" view <RUN ID> <file name> --root '<git root>'`. |

## Answer

Cite each page with its graph and path, for example `(ux-hci-design:/personas/PERSONA-03.md)`. Write `(draft)` after each page with `status: draft`, because the person has not confirmed it.
