---
name: mission-control:start
description: Start a new mission — use when user wants to begin a fresh mission from scratch
---

# /mission-control:start

Friendly entry point for beginning a new mission. Use when:
- The user says "start a mission", "new mission", "I want to start a mission"
- User explicitly invokes `/mission-control:start`

## What It Does

Thin alias for `/mission-control:pre-flight`. Adds a guard that warns if an active mission already exists before launching pre-flight.

## Behavior

1. List the `.mission-[0-9][0-9][0-9]/` folders with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash, and read each `execution-state.yaml` top-level `status` field.
2. **If an active mission exists** (`executing_dpo` or `paused_checkpoint`): warn the user and suggest `/mission-control:resume` instead. Do not proceed to pre-flight without confirmation, because pre-flight starts a new mission.
3. **If all missions are complete** (`completed` or `aborted`) or no missions exist: emit a grounding line — `"All prior missions complete. Launching pre-flight for a new mission."` — then immediately invoke `mission-control:pre-flight`. Do not invoke `mission-control:discover` first, because pre-flight is always the mandatory entry point regardless of how much existing context is available.
4. **Never skip pre-flight** to jump directly to discover, even when the user has indicated they have additional context, because context gathering happens inside discover, after goals are defined in pre-flight.

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Use values from the dispatch context. Proceed through all steps without pausing for user input.
- **Interactive** (default): Engage Socratic dialogue at checkpoints as described in the workflow below.

## See Also

- `/mission-control:resume` — to continue an existing mission
- `/mission-control:pre-flight` — the underlying implementation
