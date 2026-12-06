# ADR-068: The brain proposals queue

**Status:** Accepted
**Date:** 2026-12-06
**Decides:** how mission-control offers additions to the knowledge graphs ("brains") of a project at the end of a mission, who decides, and the format of the queue file
**Related:** ADR-066 (the port), ADR-067 (the dispatch contract); root record 0042 (decisions 5 and 6), root record 0006 (a plugin writes another graph only through its owner), CONSTRAINT-18

---

## Context

A mission produces results. Some of them belong in a brain of the project: a decision for the architecture brain, a fact for the knowledge brain. Today `mission-control` itself writes to no brain.

A plugin that a mission dispatches can save its own results to its own graph, through its own save script (ADR-067, decisions 1, 2 and 6). That save is outside this record.

Decision 6 of root record 0042 plans three steps. The first, a reader, is built. This record covers the second: Stage A. Stage A is the step that, at the end of a mission, puts proposals in a queue: a file that holds changes until a person decides each one. Stage B, the `mission` brain, is ADR-069.

Root record 0006 sets the rule for writes: a plugin writes the graph of another plugin only through its owner. CONSTRAINT-18 sets the rule for people: what `mission-control` adds from a mission needs a person to accept each change, and a run with no person present only keeps proposals.

## Decision

1. **`mission-control` proposes. It does not write.** At the end of a mission it writes the proposals to `.mission-NNN/brain-proposals.json`. `NNN` is digits only. Each proposal starts as `pending`.

2. **A person decides each proposal.** In the top-level session, the person accepts or rejects each one. Nothing is accepted in a batch without a look at it. `status` and `decided_by` are written only after the `learn` call of the owner succeeds. When that call fails, the proposal stays `pending` with `decided_by` null, and the person is told the cause. The person can decide it again later. There is no new state for a failed write.

3. **The owner writes.** When a person accepts a proposal, the `learn` skill of the plugin that owns the graph writes it. The architecture plugin owns ADRs, so `architecture:learn` writes an ADR. `mission-control` never writes another plugin's graph itself (root record 0006). An accepted change passes the same checks as a change that a person makes, because the owner's skill runs them.

4. **A mission only queues.** In both modes, the step at the end of a mission writes the file and stops. It asks no question. A person decides in the top-level session, because the `learn` skill of an owner runs with the tools of the agent that calls it, and a mission subagent does not have the tools of each owner. The proposals stay `pending` until then.

5. **The queue file has one format.** The schema is `schemas/brain-proposals.schema.yaml`. The fields are `schema_version` (1), `mission_id`, and `proposals`. Each proposal has `id`, `graph`, `action` (`new`, `set` or `link`), `type`, `title`, `description`, `source_dpo`, `evidence`, `status` (`pending`, `accepted` or `rejected`) and `decided_by`.

6. **Choices in the format, each with a reason:**
   - **Extra fields are refused** (`additionalProperties: false`, on the file and on each proposal). A misspelled field would pass silently otherwise, and a reader would miss it. A new field needs a new `schema_version`.
   - **`id` is unique in a file. The schema does not enforce it.** JSON Schema cannot compare one field across the items of a list. `lib/brain_proposals.py` (a later task) owns this check. It has one function that reads the queue file, and both `list` and `decide` use that function. The function refuses a file with a repeated `id`. A test pins that the schema alone lets a duplicate through, so nobody believes the schema covers it.
   - **`description` is one line of at most 300 characters.**
     The schema gives `maxLength: 300` and refuses any `\r` or `\n`.
     The rule is a `not` with a pattern, not a `^…$` pattern.
     In Python, `$` matches before a final newline, so `^[^\n]*$` accepts `"text\n"`.
     A person reads each description in a list, so it must stay short.
   - **`evidence` paths are absolute, and Windows paths count.**
     The pattern accepts `/…` and `C:\…` or `C:/…`.
     The plugin runs on Windows hosts too, and a POSIX-only rule would refuse a valid path there.
     A relative path is refused, because it has no meaning once the session that wrote it is gone.
     A drive path with no separator (`C:file`) is refused too. The schema checks the form. It does not check that the file exists. The reading function of `lib/brain_proposals.py` marks a proposal whose evidence file no longer exists.
   - **`decided_by` follows `status`.** A `pending` proposal has `decided_by: null`.
     An `accepted` or `rejected` one has a non-empty string.
     A decided proposal with no name has no record of who decided.
     A pending proposal with a name records a decision that did not happen.
     The schema states this with `if`/`then`/`else`.
   - **An empty `proposals` list is valid.** A mission with nothing to propose still writes the file. A reader then knows that the mission ended and had nothing to offer, which differs from a missing file.
   - **`mission_id` is a non-empty string.** The folder name holds the number. The plugin has no single form for the id inside files, so the schema does not invent one.
   - **`source_dpo` is an integer of 1 or more.** DPO folders are numbered from 1.
     A proposal for the `mission` graph (ADR-069) can have `source_dpo: null`, because its Mission page and its Run page come from no single DPO.
     Every other graph gets proposals from DPO outputs, so the schema refuses null there.

7. **Where it is built.** `lib/brain_proposals.py` writes and reads the queue, with the checks for duplicate ids and missing evidence. `agents/brain-contribution-agent.md` is the step at the end of a mission (3.31.3). It runs once, after `synthesizer-agent`, and only queues. The command that decides pending proposals in the top-level session is `/mission-control:learn --queue <mission dir>` (3.32.0). It writes each decision with `lib/brain_proposals.py decide`, and saves a proposal of the `mission` graph with `apply-mission`. A Yes to a page of the `mission` graph also writes the pages it links to (its Mission, Run and Dpo pages); each of their pending proposals is recorded `accepted` in the same write, and when one of them is `rejected`, the Yes is refused (`needs-rejected`) and nothing is written.

## Consequences

- A mission that runs with no person present leaves a file that a person can read and decide later. No brain changes behind the person's back.
- A person who is never present never sees a proposal go in. The queue grows. A later step lists the pending proposals so they are not forgotten.
- Each brain keeps one writer, its owner. The checks of the owner run on every accepted proposal.
- A plugin that a mission dispatches still saves its own results through its own save script. This queue does not hold or review those saves.

## Rejected

- **Write to the brain at the end of every mission, also with no person present.** A mission can be wrong, and a wrong note in a brain misleads later work. A queue costs one decision per change. A wrong write costs a hunt for the bad page.
- **Write the page file from `mission-control`.** It breaks root record 0006. The owner's checks would not run.
- **Ask the person one question at a time during the mission.** An automated run has nobody to ask, and an interactive one would stop the work for notes that can wait until the end.
- **Accept proposals in a batch with one answer.** One answer cannot be a decision about each change.
- **Allow extra fields for later growth.** Growth goes through `schema_version`, so a reader never meets a field it does not know.
