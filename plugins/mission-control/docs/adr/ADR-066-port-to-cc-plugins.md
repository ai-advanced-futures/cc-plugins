# ADR-066: Port mission-control to cc-plugins

**Status:** Accepted
**Date:** 2026-12-05
**Decides:** what of `mission-control` 3.31.1 moves from the source repository into this marketplace, and what stays behind
**Related:** ADR-067 (the dispatch contract here), [porting inventory](../porting-inventory.md)

---

## Context

`mission-control` runs a goal as a mission: it finds the plugins that fit, plans the work as DPOs, runs each DPO through a lifecycle, and writes a summary. It lives in the private plugin repository at version 3.31.1. This marketplace is to hold it, so that later work can make it read the brains of other plugins and keep its own.

The source plugin depends on its repo in three ways that do not carry over:

- It calls 3 plugins that this marketplace does not have: `sdlc-harness`, `fleet`, and `standards`.
- It follows rules of the source repo: a TDD hook, a `release.json` per plugin, the `## Mode Detection` block, and the `DONE: <plugin>` line.
- Some tests read files at the source repo root. The brief's count of such files gives 9 test files; a wider search gives 14.

Everything under `plugins/mission-control/` here ships in a public marketplace, except `tests/`, `docs/superpowers/`, and `CLAUDE.md` files. In the source, 29 shipped files hold a personal name, email, or home path.

## Decision

1. **Port, do not rewrite.** The port copies the source at 3.31.1 and keeps its behavior, except for the removals below. The first version here is `3.31.1`. The inventory lists each file that is copied, dropped, or edited.

2. **Drop `sdlc-harness`.** Four features need it: the harness-gap check and the `harness-bootstrap` DPO type (source ADR-043), harness-aware planning with the `harness-probe` agent (source ADR-061), the promotion step of the synthesis-discipline stage (source ADR-047), and harness suggestions at mission end. The port removes all four. The synthesis-discipline stage stays with its other two steps; the routing function already treats a missing promotion result as "not run".

3. **Drop `standards`, and with it the semantic-review stage.** The semantic-review stage (source ADR-044) only sends the DPO output to `standards:semantic-reviewer` and reads its result. No plugin here has that reviewer. The stage is off unless a mission turns it on, so no default run changes. The port removes the stage agent, `semantic_review_dispatcher.py`, `extract_closures.py` (only the reviewer reads its output), the stage flag, and the stage in the lifecycle files. `substantive_creation.py` stays: the synthesis-discipline classifier uses it.

4. **Drop `fleet`.** No code calls it. The port removes the comments, doc lines, and the one test class that name it.

5. **Drop the TDD hook.** `enforce-tdd.sh` enforces a working rule of the source repo, not a feature of the plugin.

6. **Keep the schema-version guard.** `lib/schema_version.py` and its test read `git diff origin/main...HEAD`, and CI here checks out the full history. The plugin path is the same here. `CURRENT_SCHEMA_VERSION` stays `3.31.0`: this repo has no saved mission state, so the removals in this ADR need no new version. The `harness-probe.md` entry leaves `DISPATCH_SENSITIVE_PATHS`.

7. **Keep the agentic-pricing engagement.** `pricing` here ships the schema the engagement writes and the 7 schemas it reads, and `gtm`, `aiml`, and `competitive-intelligence` here write the 3 inputs it reads. The plugin keeps a local copy of the one schema it validates against, as the other plugins here do.

8. **Keep the `## Mode Detection` block and the `DONE: mission-control` line as this plugin's own contract.** Its tests pin both. They are no longer a repo rule. The `DONE:` line that mission-control waits for from the plugins it dispatches is replaced in Task 3 (ADR-067).
   ADR-070 supersedes this decision for the `DONE: mission-control` line: completion is the artifact.

9. **Ship only the docs that kept files cite.** 49 of the 67 ADR files stay, with `docs/INDEX.md`, the C4 diagram, and `docs/discovery-schema.yaml`. The benchmark ADRs, the records of dropped features, uncited ADRs, the user guides, and the one spec stay in the source. Each kept ADR loses its author line.

10. **Drop the benchmark and the examples.** `tests/benchmark/` (228 files) and `examples/` (6 files) are read by no kept test and no kept prompt.

11. **Source issues #290 and #291 close by removal here, not by a fix.** Both are in `agents/semantic-review-stage-agent.md`, which decision 3 drops:
    - #290: Step 2 builds `modified_files_with_added_lines={}`, so a DPO that only edits existing documents never counts as substantive.
    - #291: Step 5 builds `"[\"$EXECUTE_ARTIFACT\"]"`, so an empty variable gives `[""]` and aims the reviewer at the repo root.

    The port has no code with either defect, so there is nothing to fix or defer here. Both issues stay open in the source. If a later change brings a review stage back, it must carry the test contracts written in both issues.

## Consequences

- Missions here have no harness check, no harness bootstrap, no canonical promotion, and no automatic semantic review. A person who needs them uses the plugin in the source repository.
- The lifecycle has one stage less. A test or prompt that lists the stages changes with it (inventory section 5).
- Kept files that cited ADR-043, ADR-044, ADR-047, or ADR-061 say instead that the feature is not ported, and cite this ADR.
- A kept ADR that links to a dropped ADR shows the number as plain text. The dropped ADRs stay readable in the source repo.
- The two copies of the plugin now change apart. A fix in one does not reach the other by itself.

## Rejected

- **Keep the semantic-review stage and send it to a different reviewer.** No plugin here does that review, and a new reviewer is new work, not a port.
- **Keep the stage code but leave it switched off.** A mission that turned it on would ask for an agent that is not there, and the shipped files would still name `standards`.
- **Fix #290 and #291 in Task 6, as first planned.** That plan held while the agent file was to be ported. With the stage dropped, the fix would land in a file that does not ship.
- **Bump `CURRENT_SCHEMA_VERSION` for the removals.** The version guards saved mission state across versions of one install. This repo has neither yet.
- **Port all 68 entries of `docs/adr/`.** Most dropped ADRs describe features that are not here, and 3 of them hold a personal name.
