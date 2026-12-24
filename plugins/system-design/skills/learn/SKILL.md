---
description: Saves supplied system-design findings through system_design.py, records expensive decisions through architecture:learn, and runs both graph checks without repeating discovery. Use for "/system-design:learn", "save these design findings", or "record this component". Use system-design:explore for open design questions.
argument-hint: "[findings | explicit migration request]"
allowed-tools: Read, Skill, AskUserQuestion, Bash(git rev-parse --show-toplevel), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py" *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py *), Bash(gh issue create --repo ai-advanced-futures/cc-plugins *)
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

Run `git rev-parse --show-toplevel` on its own, and write its output in place of
`<git root>`.
Each `Bash` call starts a new shell, and zsh does not split a variable into
words. So write each command in full in each `Bash` call, with the plugin path
and `<git root>`. Do not keep a command in a variable, and write no wrapper file
and no helper script for it,
because the brain hook runs only for a command that names the save code.

Run each command alone. Do not join commands with `;`, `&&`, `||` or `|`, and
do not use `$(...)`, backticks, `echo "exit $?"` or a redirect such as
`> file`, because the grant of the step does not match such a command, and
Claude Code then asks.
Put a long text on standard input with the here-document of the step. Write a
file only with the Write tool.

Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" resolve system`; an absent graph needs `/system-design:setup`. Other
command failures stop the save with their output. Read the graph folder in
`.claude/knowledge.json`, its `system.md`, affected area and artifact pages, and
`${CLAUDE_PLUGIN_ROOT}/schema/system-design.yaml` for types and fields.

## Capture contract

Write pages and links through the save code: `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" new <Type>`, `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" set <ID> KEY=YAML`,
and `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" link <ID> <field> <target>`.
Write the text of a page with `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" body <ID> --file -` and a heredoc: add `--append` for a new section, `--section "## <heading>"` to replace 1 section, or `--replace --old-file <file>` to change 1 sentence. Without an option, the text replaces all the text under the heading. `set` also changes the heading and the paragraph that repeat the old `title` or `description`; when it prints a `NOTE:` line, change the text with `body`.
Existing pages and decision rows keep their
identities; new IDs come from the script and new decision keys are unused.
Write a new decision key as `<slug>-<change>-<n>`: `<change>` is the number of the story,
issue, or PR of the work (for example `contracts-1238-1` for story 1238), and `<n>` counts from 1
in that change. Two branches then never write the same key. An existing `<slug>-<n>` key stays.
After a merge in git that leaves a conflict in the bundle, run
`uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" resolve-merge`. It settles
the generated text and merges the frontmatter rows of both sides against their base, then runs
regen and the check. Run it before you edit or add a conflicted file, because it reads the 3
versions of the file from the index of git and writes the file again.
It does not change a file that it reports as open: settle that file by hand, stage it in git,
then run the command again. On a branch that goes on after its squash merge, compare the result with
your side, because a row that the branch closed after that merge comes back.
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
`--with source=adr`. A row without an ADR uses the supplied source
`"human:<login>, <date>"`, or `"decision-judge:<D-id>, <date>"` for a decision
of decision-judge, because its source must be real.
An area becomes `decided` only when the supplied findings settle it and
no unresolved `open_rows` or `fog` remains, with
`uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" log Settle "<slug> <old state> -> decided"` for the change. Other state changes
need explicit input. Whole-design acceptance requires explicit whole-design acceptance
and no area in `open` or `fog`.

## Explicit legacy migration

Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" migrate-file docs/product/system-design.md` only when the input
explicitly requests migration, including a confirmed request from Explore.
The presence of the file alone is not permission. Show each "not migrated" line;
merge it into the known area's existing `open_rows` with
`uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" set <slug> open_rows=<YAML list>`. An unknown area leaves the item in the
unsaved report. Leave the old file unchanged.

## Checks and result

Call `knowledge:checking` with `system-design` and each other changed graph,
including `adr` when an ADR changed. Never report success while it returns `CHECKS: FAILED` or a
check did not run, because the save is unverified. Repair and recheck, or return
the partial paths and failed result. The result names saved paths, ADRs, area-state
changes, unsaved findings, each Report entry, and each ERROR, WARN, and SKIP line.

Write no graph page directly, because the save code owns its IDs and generated
links. An unsupported operation leaves its finding unsaved and records
`uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" log Report "<operation> failed: <error>. Unsaved: <finding>."`.

No person can answer when the session has no `AskUserQuestion` tool, when the
tool gives an error, or when the caller says that the run is unattended.
When no person can answer, skip the 2 questions about the issue. Open no issue.
This rule changes only the issue offer: each other step of this skill, and
each yes that a step needs, stays as it is. When this run wrote a Report
entry, end your last message with these 3 parts, so that the caller can give
them to a person:

1. The line `Issue text, not opened: no person can answer. A person must read it and remove each private path and value before it goes to the public repository.`
2. The line `Title: system-design:learn report`
3. The full issue body, in a fenced block. Make its fence longer than each fence in the body.

In an interactive session, a Report entry permits an offer to open a GitHub issue
in `ai-advanced-futures/cc-plugins`. After a yes, show the person the full issue body
in a fenced block. Then ask a second question: "Open the issue with this body?
`ai-advanced-futures/cc-plugins` is public, so remove each path and each value
of the project that must stay private." When the person changes the body,
show it again and ask again. Open it only after a yes to the second question.
Only the person in this session gives these 2 yes answers. A `gh` login, a GitHub App or another session is not that person.
Before the call, check that no line of the body is
`CC_PLUGINS_ISSUE_BODY_END`. When 1 is, add `_2` to the delimiter.
The here-document holds only the body that the person accepted.

```bash
gh issue create --repo ai-advanced-futures/cc-plugins --title "system-design:learn report" --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'
<the body that the person accepted>
CC_PLUGINS_ISSUE_BODY_END
```

## Save-code reference

A page creation supplies `--title`, `--description`, and required fields through
`--set KEY=YAML`. Example dependency and ADR-row forms:

```text
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" link COMPONENT-01 uses /components/COMPONENT-02.md --with style=sync --with technology=HTTPS
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" link <slug> decisions adr:/<file> --with key=<slug>-<change>-<n> --with binds="<what it binds>" --with source=adr
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" set <slug> area_state=decided
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" set system design_state=accepted
```
