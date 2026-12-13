---
name: readiness
description: 'Check if a repository is ready for a sofa team, and print what must be configured. It changes no file that git tracks. Use when the user says "sofa readiness", "is this repo ready for sofa", "what does sofa need", or before /sofa:setup and /sofa:start.'
allowed-tools: Bash(python3 *) Bash(${CLAUDE_SKILL_DIR}/../../scripts/readiness.py *) Read(/${CLAUDE_PLUGIN_ROOT}/references/readiness-items.md)
metadata:
  internal: true
---

# readiness — what sofa needs in this repository

Change no file that git tracks. The 1 write is the token cache of the `github-app` item (`.sofa/github-app-token.json`, which git ignores).

1. Run the check script from the main folder of the repository:

   ```
   python3 ${CLAUDE_SKILL_DIR}/../../scripts/readiness.py --json
   ```

   It prints 1 JSON object per item: `id`, `area`, `status` (`ok`, `missing`, `wrong`, `unknown`), `blocks_start` (true or false), `detail`, and `fix` (the exact command, or the skill that fixes it).

2. Check the items that a script cannot judge, and add them to the table:
   - `claude-md-current`: read the root `CLAUDE.md` (or `AGENTS.md`). Is the build, test and run information in it still true for the repository? `wrong` if a command in it fails or names a file that does not exist.
   - `prompts-fit`: are the repository prompts (`CLAUDE.md` files, `.claude/skills`, `.claude/agents`, `.claude/rules`) short and specific? Only note it; `sofa:maturity` scores it.

3. Show the result as a table, grouped by area, `missing` and `wrong` first:

   | Area | Item | Status | Fix |
   |---|---|---|---|

   Under the table, list the items that block the start as "fix before the start", each with its fix. Then list the pending tasks as "the team gets these after the start": the output of `readiness.py --pending` (1 line for each item that is not `ok`, does not block, and has a fix). Only a needed item (`NEEDED_IDS` of `readiness.py`) can block the start.

## The items

`scripts/readiness.py` defines the checks, and its output gives the status, the detail and the fix of each item. A normal run needs no more than that output.

The list of the items, by area, is in `${CLAUDE_SKILL_DIR}/../../references/readiness-items.md`. Read that file only in one of these cases:

- The user asks what an item means, why it has its status, or if it blocks the start.
- The script prints an item with a status that is not `ok` and with an empty `detail` or an empty `fix`.
- The status of an item is `unknown`, and the `detail` does not say why.
