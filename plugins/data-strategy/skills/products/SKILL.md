---
name: products
description: Assesses the data product portfolio of a software company, by how complete each data product is and how mature its data contracts are. Use when the person asks only for a data product or data contract review. Writes products.md.
allowed-tools: Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/product_portfolio_scorer.py *), Read(/${CLAUDE_PLUGIN_ROOT}/docs/intake.md), Read(/${CLAUDE_PLUGIN_ROOT}/docs/frameworks.md), Edit(/.data-strategy-tmp/**), Skill(data-strategy:product-analyst)
---

# Data strategy: data product portfolio only

Ask the questions for the products domain, start the product analyst for the list of products, run the scorer, then start the product analyst for the report.

Start each helper with the `Skill` tool, with its full name `data-strategy:<helper>`, and wait for its reply. A helper is a forked skill of this plugin (`context: fork`, `background: false`): it runs as a subagent, and this turn waits for it. Do not start a helper with an `Agent` call, because an `Agent` call goes to the background in an interactive session, and the next step of this skill is then refused.

Run each command on its own, in one Bash call. Write no heredoc, no `; echo`, and no loop, because the tool refuses a joined command. Write each file with the Write tool.

After each script, if the exit code is not 0, show the error line of the script, start no agent, and stop.

1. Read `${CLAUDE_PLUGIN_ROOT}/docs/intake.md`.
2. Ask part 1 of that file with `AskUserQuestion`.
3. Make the session: `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py new .data-strategy-tmp products`. The script prints the session id. The `output_dir` is `.data-strategy-tmp/<id>`.
4. Write `.data-strategy-tmp/<id>/context.yaml` with the keys of part 1.
5. Start `data-strategy:product-analyst` with the `Skill` tool, and wait for its reply. Give these fields in `args`, as lines `key: value`: `session_id`, `output_dir` (`.data-strategy-tmp/<id>`), and `step: inputs`.
6. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/product_portfolio_scorer.py '.data-strategy-tmp/<id>/products.json' --out '.data-strategy-tmp/<id>/products_result.json'`.
7. Start `data-strategy:product-analyst` with the `Skill` tool again, and wait for its reply. Give these fields in `args`: `session_id`, `output_dir`, and `step: report`.
8. Check the output file: `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py has-files '.data-strategy-tmp/<id>' products.md`. If the exit code is 0, write the flag with `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/session_manager.py done '.data-strategy-tmp/<id>' products`, then show the path `.data-strategy-tmp/<id>/products.md`. Else show the last lines of the helper and say that the run failed. The line `DONE: products` is a second sign. Do not fail a run because the line is missing when the file exists.
