# ADR-015: PostToolUse Radio Check for Autonomous/Benchmark Grounding

**Status:** Accepted
**Date:** 2026-03-25
**Deciders:** LFA

## Context

During benchmark tests and automated mission execution, Claude Code runs without
user prompts for extended periods. UserPromptSubmit never fires. The only hook
channel available is PostToolUse on Write tool calls.

## Decision

Add a compact "radio check" line to the PostToolUse `message` field every time
`execution-state.yaml` is written (HE-1). This provides Tier 1 grounding during
autonomous runs — the only mechanism available in this context.

Additionally, validate the DPO transition gate: if `current_dpo` advances without
an `eval/dpoN.yaml` file present, append a warning to the message field.

## Consequences

- Radio check is the ONLY grounding mechanism during autonomous runs
- The `message` field is in the tool result stream (harder to ignore than additionalContext)
- Gate validation is non-blocking — warning appended, never blocks
- All state writes that go through the Write tool trigger this; Python file I/O bypasses it
