---
name: mission-control:setup
description: Sets up the mission graph of this repository - the bundle at docs/missions/, the manifest, the registry entry, and the router block in CLAUDE.md - and runs both checks. Use for "/mission-control:setup".
argument-hint: "[bundle folder]"
disable-model-invocation: true
allowed-tools: Read, Skill, Bash(uv run --quiet *), Bash(git rev-parse *)
---

# Set up the mission graph

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`. When that command fails, stop with: "This is not a git repository." Write that path itself in each command, and not a command or a variable, because Claude Code cannot check such a command before it runs, and it then asks the person or refuses the command.
Run one command per Bash call, with no pipe (`|`), no `;` and no `&&`.

## Step 1: make or upgrade the bundle

- When `<git root>/.claude/knowledge.json` names the graph `mission`, run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" upgrade`.
- When not, run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" init`. Add `--dir '<folder>'` when the person gave a folder, in single quotes. A folder name is safe in a command only when it matches `[A-Za-z0-9._/-]{1,100}`, has no `..` part and does not start with `/`. When it does not match, stop and show it, because the shell runs the text of a command before the save code can refuse it.

`init` makes the bundle, the manifest, the log, and the registry entry. When the command exits 1 or 2, stop and show its output. Do not report success, because the graph is not set up.

## Step 2: the router block

Run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root "<git root>" router`. It reads the bundle folder from the registry entry, puts it in `${CLAUDE_PLUGIN_ROOT}/templates/claude-md-block.md`, and writes the block between the markers `<!-- mission-control:router start -->` and `<!-- mission-control:router end -->` of `<git root>/CLAUDE.md`. It changes no text outside the markers. It prints `written` or `unchanged`. On exit 1 or 2, keep its `ERROR:` line for the report and go on.

## Step 3: both checks

Call the `knowledge:checking` skill with the graph `mission`. Setup is done only when it returns `CHECKS: PASSED`.

## Step 4: report

When the router line is `FAILED`, write `setup is not complete` in place of `setup complete` in the first line, because the router block is not written.

    mission-control setup complete: <folder>
    graph: new | upgraded
    CLAUDE.md router: written | unchanged | FAILED <the ERROR line>
    checks: <each ERROR, WARN, and SKIP line, or "none">

Tell the person that git tracks the folder by default. A person who does not want the pages in git adds the folder to `.gitignore`.
