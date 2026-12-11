# sofa

Software factory: a team of Claude Code background sessions that build a product from the PRD and roadmap of a repository. Skills start, station, readiness, onboarding-check, setup, maturity; commands for status, requests, pause, resume, handoff, stop and chat; a mod for role colours, the state store and the dashboard.

## Hook switches

- `CC_PLUGINS_SOFA_MERGE_GATE_GUARD_ENABLED`: the `PreToolUse` hook `hooks/merge-gate-guard`. It refuses each tool call of a subagent of a process that took the merge lease, except 1 gate script with plain arguments (spec PLAN-STORY-894). Set it to `0` to turn the hook off. The merger then has no tool boundary for its check helpers, so do not start a helper while it is off.
- `CC_PLUGINS_SOFA_ENTERWORKTREE_GUARD_ENABLED`: the `PreToolUse` hook `hooks/enterworktree-guard`. It refuses a call of `EnterWorktree` with a `path` that is not the real absolute path of a worktree in `git worktree list --porcelain`, or that is not below `<main folder>/.claude/worktrees/` (the main folder, and a scratch worktree in `/tmp/sofa-worktrees/<name of the main folder>/`, which a session uses by its path). The session gets the cause as a tool error, so it does not wait on a dialog that a person must answer. Set it to `0` to turn the hook off. In auto mode, a session then waits on that dialog again.

The mod (`hooks/register.tsx`) does not run on tool calls. To turn off the mod, turn off the plugin.
