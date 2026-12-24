---
name: roadmap
description: Writes the data deliverables again from an earlier data strategy assessment (the strategy report, the data platform ADR, and the data roadmap with 4 effort and impact groups). Use when a synthesis.md file already exists. Asks the person nothing.
allowed-tools: Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py *), Edit(/.data-strategy-tmp/**), Skill(data-strategy:deliverable-generator)
---

# Data strategy: roadmap from an earlier assessment

This skill needs the session id of an earlier run (`--session <id>`) or the path of a `synthesis.md` file. Take it from `$ARGUMENTS`.

Start each helper with the `Skill` tool, with its full name `data-strategy:<helper>`, and wait for its reply. A helper is a forked skill of this plugin (`context: fork`, `background: false`): it runs as a subagent, and this turn waits for it. Do not start a helper with an `Agent` call, because an `Agent` call goes to the background in an interactive session, and the next step of this skill is then refused.

Run each command on its own, in one Bash call. Write no heredoc, no `; echo`, and no loop, because the tool refuses a joined command.

Test the session id or the `synthesis.md` path before you use it, because the text comes from `$ARGUMENTS`. The whole value must match `[A-Za-z0-9._/-]{1,100}` and must have no `..` part. When the test fails, say that the value is not allowed, start no agent, and stop.

1. Find the `output_dir`. With `--session <id>`, the `output_dir` is `.data-strategy-tmp/<id>`. With a `synthesis.md` path, run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py new .data-strategy-tmp roadmap`, and the `output_dir` is `.data-strategy-tmp/<the id that it prints>`, because this skill can write only in `.data-strategy-tmp`.
2. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py keep-prev '<output_dir>' strategy-report.md data-platform-adr.md data-roadmap.md`. It renames each of the 3 files that exists in the `output_dir` to `<name>.prev.md`, so that an old file is not read as a new one. If the exit code is not 0, show the line, start no agent, and stop.
3. Start `data-strategy:deliverable-generator` with the `Skill` tool, and wait for its reply. Give these fields in `args`, as lines `key: value`: `session_id` and `output_dir`, or `synthesis_path` and `output_dir`.
4. Check the 3 files in the `output_dir`: `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py has-files '<output_dir>' strategy-report.md data-platform-adr.md data-roadmap.md`. If the exit code is 0, the run is done: show the 3 paths. Else show the last lines of the helper and say that the run failed. The line `DONE: deliverable-generator` is a second sign. Do not fail a run because the line is missing when the 3 files exist.
