# ADR-002: Agent Patterns and Architectural Decisions

**Status:** Accepted
**Date:** 2026-04-08 (rewritten for the port, 2026-11-05)
**Authors:** Luis F. Amadeo

---

## Context

This ADR records how the plugin shows its features to the user, how parallel work gets done, who asks the person questions, and how the model cost is shared between the helpers. ADR-001 records the overall design.

---

## Decision 1: Skills only (no `commands/` folder)

### Decision

The plugin has no `commands/` folder. Each entry point (`/aiml:decide`, `/aiml:design`, and so on) is a skill.

### Rationale

Each feature starts a helper that reads files, runs scripts and writes files. A skill can state all of this. A command adds one more layer between the command and the helper, and gives no gain.

### Consequences

- Each feature is started as `/aiml:<skill>`.
- There is one place for the full text of a feature.

---

## Decision 2: The skill runs the parallel analyses of `design` and `simulate` as small helpers

### Context

`design` and `simulate` each have independent analysis tasks. A subagent cannot start an agent, and a `general-purpose` agent has each tool of the session, so an agent must not start the tasks.

### Decision

The skill starts the small helpers in the main conversation, in one message. `design` starts `design-analyst` 2 times (`data-requirements`, `model-architecture`), runs `feasibility_check.py` on the input file that the model run wrote, and starts `design-agent`. `simulate` starts `simulation-checker` 3 times (`ml-gaps`, `timeline`, `risks`) and then `simulator-agent`. Each small helper has `Read` and `Write`, and writes its result to a file. The parent helper reads the files and merges them. No helper has `Agent`, `Bash` or `Skill` in these flows.

### Rationale

The wall-clock time is that of the slowest run, not the sum. The feasibility values depend on the architecture, so the script runs after the analyses and before the merge, in the skill.

### Consequences

- The skill must give each small helper its input paths and its output path.
- A run that returns no file is recorded as `status: "unavailable"` by the parent helper, and the report names the gap.

---

## Decision 3: Only a skill asks the person

### Context

A sub-agent that the `Agent` tool starts cannot ask the person a question. Its `AskUserQuestion` call does not reach the person. Only the main conversation can ask.

### Decision

- Only a skill asks questions, with `AskUserQuestion`. A skill that needs answers asks them before it starts its helper, and gives the answers to the helper as fields of the prompt.
- No helper has `AskUserQuestion`: its `disallowed-tools` list removes it.
- When a helper needs more information, it writes the questions to `.aiml/open-questions.md` and ends its reply with `NEEDS-INPUT: <helper>`. The skill reads the file, asks the person, and starts the helper again with the answers.
- A skill starts its helper with the `Skill` tool and the name `aiml:<helper>` (STORY-373). The helper is a forked skill (`context: fork`, `user-invocable: false`) with the `Edit` grants of the files that it writes, and a `disallowed-tools` list that removes `Agent`, `Skill`, `Bash` and `AskUserQuestion`. The calling skill itself is not forked, so it can ask the person.
- The skill `orchestrate` runs in the main conversation. It runs the next skill with the `Skill` tool. It runs 1 phase each turn, and then tells the person to type `/aiml:orchestrate` for the next phase.
- `scaffold-agent`, `tune-agent`, `simulate` and the three producers need no input in the normal case. `tune` and `evaluate` ask only when they find no log, or cannot tell the mode.

### Rationale

The rule follows what Claude Code allows. It also keeps the helpers free of dialogue, so that they are easy to test and to read.

### Consequences

- A helper always ends with `DONE: <helper>` or `NEEDS-INPUT: <helper>`. The three producer helpers end with `DONE: aiml`. A skill reads the last line.
- There is no "automated mode". The key `automated` is not in `.aiml/handoff.json`, and no helper has a block that tests for a run without a person.
- A test (`test_prompt_rules.py`) fails when a helper grants `AskUserQuestion` or `Task`, or does not deny `AskUserQuestion`.

### Alternatives considered

- **Helpers that ask.** Rejected: the question does not reach the person.
- **Two sets of helper files, for runs with and without a person.** Rejected: it doubles the files, and the two sets drift apart.

---

## Decision 4: Opus for 5 helpers, sonnet for 5, haiku for 3

### Context

The helpers have different reasoning needs. Opus costs about 5 times more per token than sonnet.

### Decision

**opus**:
- `decision-agent`: the choice of LLM, ML or hybrid fixes all later work.
- `design-agent`: architecture choices add up. A wrong choice means rework in each later step.
- `simulator-agent`: it must find the failures of a plan that the engineer did not see.
- `design-analyst` and `simulation-checker`: small helpers that the skills `design` and `simulate` start. They make the analyses that `design-agent` and `simulator-agent` merge, and they have the same needs.

**sonnet**:
- `plan-agent`, `scaffold-agent`, `tune-agent`, `evaluate-agent`, `ops-agent`: the input is well defined and the output has a fixed form.

**haiku**:
- The three producer helpers. They run one script and report the result.

Each helper has `model:` with the alias `opus`, `sonnet` or `haiku`.

### Rationale

The opus helpers have unclear inputs, or choices with large effects. The sonnet helpers have clear inputs from earlier files. The haiku helpers have no judgment to make.

### Consequences

- The steps `decide`, `design` and `simulate` cost more than the others.
- If opus is not available, `decision-agent` has the highest priority, then `simulator-agent`, then `design-agent`.

### Alternatives considered

- **All sonnet.** Rejected: the choice of approach and the search for failures are worse on sonnet.
- **All opus.** Rejected: about 5 times the cost for the structured steps, with no gain.
