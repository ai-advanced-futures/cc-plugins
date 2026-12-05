---
description: Saves supplied system-design findings through system_design.py, records expensive decisions through architecture:learn, and runs both graph checks without repeating discovery. Use for "/system-design:learn", "save these design findings", or "record this component". Use system-design:explore for open design questions.
argument-hint: "[findings | explicit migration request]"
allowed-tools: Read, Skill, AskUserQuestion, Bash(uv run *), Bash(git rev-parse *), Bash(gh issue create *), Bash(test *)
---

# Learn the system design

Save **$ARGUMENTS** or this session's confirmed findings, then return to the caller.
Do not ask design questions, because `system-design:explore` owns the interview.
In interactive sessions, use `AskUserQuestion` for each question or confirmation directed to the user.
With no finding, including an area name alone, save nothing and recommend
`/system-design:explore [area]`. Report missing required facts and leave that finding
unsaved, including for an unattended caller. Uncertain findings belong in `open_rows`,
`fog`, or a Deferred page, not an accepted ADR. Scope, source identities, and
acceptance come from the supplied findings; unrelated decisions stay unchanged.

## Save context

Run `git rev-parse --show-toplevel` separately. `ROOT` below is its literal
absolute output; the plugin path is expanded in each command. `S` stands for
`uv run ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root ROOT`.

Run `$S resolve system`; an absent graph needs `/system-design:setup`. Other
command failures stop the save with their output. Read the graph folder in
`.claude/knowledge.json`, its `system.md`, affected area and artifact pages, and
`${CLAUDE_PLUGIN_ROOT}/schema/system-design.yaml` for types and fields.

## Capture contract

Write pages and links through the save code: `$S new <Type>`, `$S set <ID> KEY=YAML`,
and `$S link <ID> <field> <target>`. Existing pages and decision rows keep their
identities; new IDs come from the script and new decision keys are unused.
List updates preserve existing entries except those the supplied finding answers
or removes. This includes whole-list writes with `open_rows=` and `fog=`.

An expensive confirmed decision uses its existing accepted ADR, or
`architecture:learn` with the decision sentence and facts for its five sections.
Its `Parent spec` is `system-design:/areas/<slug>.md`; known component facts include
`model.status: modeled` and `model.element: <COMPONENT-NN>`. A changed accepted ADR
goes through `architecture:amending-adrs` with explicit replacement confirmation.
An ADR save failure leaves the decision unsaved and its area unsettled, with
partial graph paths reported.

The area row links the saved ADR with `--with key=`, `--with binds=`, and
`--with source=adr`. A row without an ADR uses the supplied
`source: "human:<login>, <date>"`, because its source must be real.
An area becomes `decided` only when the supplied findings settle it and
no unresolved `open_rows` or `fog` remains, with
`$S log Settle "<slug> <old state> -> decided"` for the change. Other state changes
need explicit input. Whole-design acceptance requires explicit whole-design acceptance
and no area in `open` or `fog`.

## Explicit legacy migration

Run `$S migrate-file docs/product/system-design.md` only when the input
explicitly requests migration, including a confirmed request from Explore.
The presence of the file alone is not permission. Show each "not migrated" line;
merge it into the known area's existing `open_rows` with
`$S set <slug> open_rows=<YAML list>`. An unknown area leaves the item in the
unsaved report. Leave the old file unchanged.

## Checks and result

Call `knowledge:checking` with `system-design` and each other changed graph,
including `adr` when an ADR changed. Never report success while it returns `CHECKS: FAILED` or a
check did not run, because the save is unverified. Repair and recheck, or return
the partial paths and failed result. The result names saved paths, ADRs, area-state
changes, unsaved findings, each Report entry, and each ERROR, WARN, and SKIP line.

Write no graph page directly, because the save code owns its IDs and generated
links. An unsupported operation leaves its finding unsaved and records
`$S log Report "<operation> failed: <error>. Unsaved: <finding>."`.

In an interactive session, a Report entry permits an offer to open a GitHub issue
in `ai-advanced-futures/cc-plugins`. After a yes, show the person the full issue body
in a fenced block. Then ask a second question: "Open the issue with this body?
`ai-advanced-futures/cc-plugins` is public, so remove each path and each value
of the project that must stay private." When the person changes the body,
show it again and ask again. Open it only after a yes to the second question:
`gh issue create --repo ai-advanced-futures/cc-plugins --title "system-design:learn report" --body-file <file>`.
The file holds only the body that the person accepted. For an unattended
caller, return the Report entry without waiting for an issue decision.

## Save-code reference

A page creation supplies `--title`, `--description`, and required fields through
`--set KEY=YAML`. Example dependency and ADR-row forms:

```text
$S link COMPONENT-01 uses /components/COMPONENT-02.md --with style=sync --with technology=HTTPS
$S link <slug> decisions adr:/<file> --with key=<slug>-<n> --with binds="<what it binds>" --with source=adr
$S set <slug> area_state=decided
$S set system design_state=accepted
```
