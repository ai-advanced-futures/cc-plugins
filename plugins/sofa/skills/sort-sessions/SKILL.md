---
name: sort-sessions
description: 'Sort the sessions of the `claude agents` view in a fixed order: by colour, then by role, then by name. A script does the sort. Use when the user says "/sofa:sort-sessions", "sort the sessions", "organize the agents view", or "put the sessions in order".'
argument-hint: "[--dry-run]"
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/../../scripts/sofa-sort-sessions *)
---

# sort-sessions — put the agents view in order

1. Run the script. Add `--dry-run` only when the user asks to see the order first:

   ```
   ${CLAUDE_SKILL_DIR}/../../scripts/sofa-sort-sessions
   ```

   It sorts each background session of this machine, also the sessions of other repositories. It replaces an order that the user made with `Shift+↑` and `Shift+↓`.

2. Give the user the last line of the output, and each line that starts with `sofa-sort-sessions:`. An open view shows the new order in some seconds. Each fresh start of a station with `dispatch.sh` also runs the script. Another session that starts later is not in the order until the next run.

The order of the colours and the roles is in `COLOURS` and `ROLES` of the script.
