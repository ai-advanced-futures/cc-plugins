---
name: platform
description: Audits the data platform of a software company against the 4 Data Mesh principles and the 5 stages of the data engineering lifecycle. Use when the person asks only for a data platform or Data Mesh review. Can scan the current project for pipeline files. Writes platform.md.
allowed-tools: Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/data_mesh_evaluator.py *), Read(/${CLAUDE_PLUGIN_ROOT}/docs/intake.md), Read(/${CLAUDE_PLUGIN_ROOT}/docs/frameworks.md), Edit(/.data-strategy-tmp/**), Skill(data-strategy:platform-auditor)
---

# Data strategy: data platform audit only

Ask the questions for the platform domain, run the Data Mesh scorer, then start the platform auditor.

Start each helper with the `Skill` tool, with its full name `data-strategy:<helper>`, and wait for its reply. A helper is a forked skill of this plugin (`context: fork`, `background: false`): it runs as a subagent, and this turn waits for it. Do not start a helper with an `Agent` call, because an `Agent` call goes to the background in an interactive session, and the next step of this skill is then refused.

Run each command on its own, in one Bash call. Write no heredoc, no `; echo`, and no loop, because the tool refuses a joined command. Write each file with the Write tool.

After each script, if the exit code is not 0, show the error line of the script, start no agent, and stop.

1. Read `${CLAUDE_PLUGIN_ROOT}/docs/intake.md`.
2. Ask parts 1, 4 and 5 of that file with `AskUserQuestion`, one part at a time. For part 5, if the person says yes, scan the current project with `find` through the Bash tool as that file says.
3. Make the session: `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py new .data-strategy-tmp platform`. The script prints the session id. The `output_dir` is `.data-strategy-tmp/<id>`.
4. Write `.data-strategy-tmp/<id>/context.yaml` with the keys of parts 1, 4 and 5.
5. Use the Write tool to write `mesh_answers.json` in the `output_dir`. The file holds the `mesh_answers` object from `context.yaml`. Then run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/data_mesh_evaluator.py '.data-strategy-tmp/<id>/mesh_answers.json' --out '.data-strategy-tmp/<id>/mesh_result.json'`.
6. Start `data-strategy:platform-auditor` with the `Skill` tool, and wait for its reply. Give these fields in `args`, as lines `key: value`: `session_id` and `output_dir` (`.data-strategy-tmp/<id>`).
7. Check the output file: `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py has-files '.data-strategy-tmp/<id>' platform.md`. If the exit code is 0, write the flag with `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py done '.data-strategy-tmp/<id>' platform`, then show the path `.data-strategy-tmp/<id>/platform.md`. Else show the last lines of the helper and say that the run failed. The line `DONE: platform` is a second sign. Do not fail a run because the line is missing when the file exists.
