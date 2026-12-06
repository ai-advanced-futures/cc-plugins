---
name: mission-control:start
description: Start a new mission — friendly alias for pre-flight
agent: pre-flight
allowed-tools: Read(*), Write(*), AskUserQuestion(*), Skill(*), Bash(uv run --quiet *), Bash(find *)
---

## Start New Mission

You have been invoked via `/mission-control:start`. This is the entry point for beginning a new mission.

## Steps

1. **Check for existing active missions**: List the `.mission-[0-9][0-9][0-9]/` folders in the CWD with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash.
   - If an active mission exists (status `executing_dpo` or `paused_checkpoint`): warn the user:
     > You have an active mission in progress. To resume it, run `/mission-control:resume`.
     > To start a new mission anyway, confirm below.
   - Ask user to confirm if they want to override (in interactive mode only).

2. **Invoke pre-flight**: Run `Skill("mission-control:pre-flight")` to begin the full mission setup flow.
