---
description: Guides system-design discovery one choice at a time and sends confirmed findings to system-design:learn. Use for "/system-design:explore", "design the system", "decide the data area", or "resume system design".
argument-hint: "[area]"
allowed-tools: Read, AskUserQuestion, Skill(product:ask), Skill(architecture:ask), Skill(business-domain:ask), Skill(knowledge:ask), Skill(system-design:learn), Bash(git rev-parse *), Bash(uv run */scripts/system_design.py --root * resolve system), Bash(test *)
---

# Explore the system design

Explore asks; `system-design:learn` saves supplied findings. The input is
**$ARGUMENTS**.

## Context

Run `git rev-parse --show-toplevel` separately; `ROOT` in this command is its
literal absolute output, with the plugin path expanded:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root ROOT resolve system
```

If the graph is absent, name `/system-design:setup` and stop. Other read failures
stop discovery with their output. Read the graph folder in `.claude/knowledge.json`,
its `system.md`, `areas/index.md`, and the affected area pages.

Read scope, constraints, metrics, and personas through `product:ask`, accepted ADRs through
`architecture:ask`, and bounded contexts and terms through `business-domain:ask`.
When an ask skill is unavailable, use `knowledge:ask`. Missing or unreadable
inputs remain named gaps, not invented constraints. An accepted ADR settles its
recorded choice. Do not ask that choice again, because it already binds the design.
Choices within one building block belong here; unresolved system-wide choices
belong in `architecture:explore`, a separate interview.

When `docs/product/system-design.md` exists and the graph has no Component
page, ask: "Migrate the old design file?" Only after a yes, invoke
`system-design:learn` with the explicit migration request and path. Its result
includes saved paths, unmigrated items, and checks; the old file stays unchanged.

## Discovery and capture

List the saved area states in blocking order:
quality, context, strategy, building-blocks, data, contracts, conventions, deployment.
Start with the first `open` area unless the person names another. On return,
continue from saved open questions and changed evidence, not unchanged decided areas.
A `fog` area needs more context before its question can be stated. Deferred or
uncertain choices remain open, not accepted decisions.

Use `AskUserQuestion` for every question and confirmation. Ask one question at a time.
Put context, two or three options with advantages and disadvantages, and one
recommendation in the tool fields. The person can use **Other** to defer,
choose another area, or stop. Wait for the answer.

For each confirmed finding, invoke `system-design:learn` through Skill with
its area, choice, reason, source, confirmation, affected pages or types, known
fields and relationships, existing ADR or facts for an expensive decision,
and explicit `fog`, `open_rows`, or state changes.

A failed save remains unsaved: report its cause and partial paths before retrying;
only verified saves permit progress to a dependent area. Settlement needs each
open question answered and the person's confirmation. A final answer that also
confirms settlement goes to Learn with its state change in one call. Continue
through open areas until the person stops or none remains.
When no area is `open` or `fog`, ask whether the design is accepted; only a yes permits Learn to save
whole-design acceptance.

## Result

Report saved pages and ADRs, area states, open and deferred choices, unsaved
findings, each ERROR, WARN, and SKIP line from Learn, and one next step. Findings
that were not saved remain only in this session.
