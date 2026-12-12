---
description: Show where the sofa team posts new cards, or switch it between Slack, Teams, the generic chat adapter and none
argument-hint: "[slack|teams|generic|none]"
---

Run each command from the main folder of the repository.

Check the argument first, before you run a command:

- No argument: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-chat show`.
- `slack`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-chat use slack`. It prints the new `show` line.
- `teams`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-chat use teams`. It prints the new `show` line.
- `generic`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-chat use generic`. It prints the new `show` line.
- `none`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-chat use none`. It prints the new `show` line.
- Any other argument: tell the user that the argument is `slack`, `teams`, `generic` or `none`, and run nothing.

`show` prints 1 JSON line: `target` (`slack`, `teams`, `generic` or `none`), and whether `slack`, `teams` and `generic` are set up. Show the line to the user as it is.

If `use` exits with code 1, the target is not set up. Show the fix line that the script printed. The fix is `/sofa:setup` (step 5a for Slack, step 5b for Teams, step 5c for the generic chat adapter). If the script exits with code 2 or 3, show the line that it printed.

After a `use` with exit code 0, tell the user that hitl and requests use the new target at their next tick, with no restart. Cards that are open stay in the channel where they were posted. Send no message to the team.
