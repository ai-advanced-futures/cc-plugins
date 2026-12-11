# ADR-062: Workflow Stage Delegation

**Superseded in part by:** ADR-072. The lifecycle agent and the wave orchestrator are deleted; `dpo_step.py` records a workflow result. This record stays as written.
**Status:** Accepted. The Phase 0 spike has run and its four decisions are
folded in (design spec section 16)
**Date:** 2026-08-19
**Deciders:** LFA team
**Implements:** plugin v3.30.0
**Schema bump:** CURRENT_SCHEMA_VERSION 3.28.0 to 3.29.0
**Issue:** #257
**Related:** [ADR-021](ADR-021-dpo-lifecycle-pipeline.md) (10-stage lifecycle),
[ADR-028](ADR-028-plugin-invocation-model.md) (plugin invocation model),
[ADR-038](ADR-038-multi-agent-dpo-assignment.md) (`agents:` block),
[ADR-050](ADR-050-i17-write-tracker.md) (I-17 write-tracker),
[ADR-053](ADR-053-log-state-discriminator.md) (log-state discriminator)

---

## Context

Some DPOs are wide. Audit 40 files across 6 dimensions. Verify 130 claims.
Review every changed file in a branch. Work of that shape wants bounded
concurrency, and mission-control does not provide it: `dpo-worker` invokes
plugin skills one at a time and blocks on each.

Claude Code ships a dynamic workflow runtime that does provide it. A workflow
script holds the loop, caps concurrency at 16, and keeps intermediate results
in script variables rather than in an agent's context window. That last
property is the one `wave-orchestrator` was built to obtain by other means.

The obvious move is to rewrite mission-control's orchestration as a workflow.
That move is wrong, and this ADR records why, so nobody spends a week
rediscovering it.

### Why mission-control is not itself a workflow

| Mission-control needs | A workflow script has |
|---|---|
| Dispatch plugin skills through `plugin_skills_to_invoke` | No skill invocation. `agent()` only. |
| State across 11 YAML schemas on disk | No filesystem access. |
| `lifecycle_runner.py` for every next-action decision | No Bash. |
| `AskUserQuestion` checkpoints across 10 agents | No mid-run user input. |
| Resume a mission days later | Resume works in the same session only. |

`dpo-lifecycle-agent` is a thin coordinator. It calls `lifecycle_runner.py`
for every decision it makes. Remove Bash and no coordinator remains, only an
agent guessing at a state machine.

The resemblance between the two systems is at the level of shape, not
substrate. Both have deterministic control flow. Mission-control gets it from
Python that reads YAML. A workflow gets it from JavaScript that can touch
neither. The plumbing does not transfer.

### Why a DPO cannot invoke a workflow either

Issue #257 proposed a narrower move: keep the lifecycle, and let one DPO
stage delegate its wide step to a workflow. Grounding against the platform
documentation showed that this shape is also unbuildable, for a reason no
amount of design can route around.

`Workflow` is on the universal-removal list for subagents. The platform
removes it from every subagent, and it removes it even when the agent's
`tools:` field names it. Mission-control runs its entire lifecycle in
subagents. So no agent in the chain can make the call.

The only place in mission-control that can call `Workflow` is a skill body
running in the main session. a skill of another plugin in the source repository already
demonstrates the pattern and marks it main-loop-only.

Two smaller findings followed from the same pass.

Mission-control has no stage-level fan-out today. The one site that emits
concurrent `Task` calls fans out per DPO, not per stage. So this is a new
path, not a replacement for an existing one.

Automated mode **can** reach `Workflow`, so our own check is the only thing
stopping it. A first draft of this ADR said the opposite and read the platform
docs wrong. The passage it relied on scopes the `ultracode` **keyword** as a
trigger, not the **tool** as a capability. The docs list workflows as
available in "non-interactive mode with `claude -p`, and the Agent SDK". The
approval table gives those surfaces "Never. The run starts immediately".

Issue #257 asked for a check the platform does not perform. Condition 1 is a
mechanism, not a restatement, and the design's risk register carries it as
such.

## Decision

1. A DPO descriptor may declare one stage workflow-eligible through a new
   `stage_execution` block.
2. The `Workflow` call happens in `commands/execute.md`, in the main
   session, before the wave dispatches. It never happens in a subagent. That
   file's `allowed-tools` does not currently grant `Workflow`, and the
   implementation must add it.
3. The stage is not skipped. It runs, gates, emits its signal, and takes part
   in loop-back exactly as today. Only its interior fan-out is supplied
   from outside.
4. The workflow returns a schema-validated value and writes no files. The
   stage writes.
5. Eligibility is a deterministic predicate, not agent judgment.
6. **A leaf is a prompt.** v1 ships no `agent_ref`, so every leaf runs
   `prompt_template` on the default workflow subagent. The spike measured the
   pool a purity rule would admit. Eleven agents declare no writing tool, and
   four of those cannot serve, which leaves **seven** in the whole repository.
   That does not justify a parser change, a purity predicate, a fallback event
   and ten tests.
7. Every disqualification emits a telemetry event carrying its reason.
8. Without session opt-in, an eligible stage runs the normal path. It does
   not warn and it does not degrade.
9. Everything this feature writes before the wave dispatches lives under
   `{mission_dir}/workflow-staging/`, never inside a DPO directory and never
   in `dpo-lifecycle-state.json`.
10. **One file per stage**, CREATED once and written atomically (see decision
   16 for the completing writes), carrying the
   strategy, the result and `consumed_at`. There is no second artifact and so
   no transaction to get wrong.
11. **The workflow script enforces the size ceiling**, before it returns. The
   main session never holds an oversized result.
12. **Step 2 is the reader for every remembered value** — the per-mission cap
   of four, and `spent: true` for verdicts that cost a run to reach.
13. **The probe reports byte size as well as record count**, and a stage whose
   fan-out artifact exceeds `max_items` x `WORK_LIST_BYTES_PER_RECORD` is
   disqualified with `work_list_oversized_bytes`.
14. **The ledger read is projected and goes through `Bash`.** `scan_ledger`
   returns strategy, spent, reason and consumed_at — never `result` — and
   `lib/workflow_staging.py` carries a `__main__` so step 2 never `Read`s the
   staging files. A read that fails raises rather than returning an empty
   ledger, and step 1.6 stops for the wave.
15. **`max_items` is refused unless it is an integer in
   1..`MAX_ITEMS_CEILING`**, in `commands/execute.md` as well as in Python,
   recording `max_items_out_of_range`. The TYPE half matters as much as the
   range: a quoted `"40"` or an empty key raised out of the gate and took down
   the whole wave, and YAML produces both.
16. **The staging write is split.** `record_decision` creates the record once,
   before the call bills; `finalize_decision` completes it — the result, or the
   oversized verdict, and later `consumed_at`. `record_decision` refuses an
   existing file, which is what makes the ordering guarantee real, so the
   second and third writes need their own function rather than a raw `Write`.
17. **A wave offers no more stages than the budget has room for.** The
   per-mission cap of four (decision 12) only refuses once the budget is
   already spent. Without a per-wave cap, a wave of five eligible stages at
   nothing-yet-billed offers all five in the single question and bills one over
   the cap. Stated in `commands/execute.md` as well as in Python, because the
   prose is the gate.
18. **A `declined` record cannot be finalized into a `workflow` one.**
   `finalize_decision` is the only write path that rewrites a decision, and the
   decline guarantee — a stage the user declined is never re-offered — rested
   on nobody calling it that way. It refuses instead.

## Consequences

### Decision 16 splits a write the flow always needed twice

Decision 10 said the staging file is written once. The flow it describes writes
it three times: step 6 stages the record before the `Workflow` call bills, step
8 or 9 completes it with the verdict or the result, and `dpo-worker` later sets
`consumed_at`.

Those are not in tension once the words are right. What must happen once is the
CREATION, because that write is what makes a billed run impossible to mistake
for a run that never happened. `record_decision` therefore keeps refusing an
existing file, and `finalize_decision` completes what it staged.

Leaving the module without that second function did not leave the flow
unwritten — it left it written by a raw `Write`, which is how a model resolves
an instruction the library refuses. That loses the atomicity the module exists
to provide, on the file that records whether a mission has spent its budget.
Two agent files now name which function may write when, which is why this is a
decision rather than an implementation detail.

`LedgerUnreadable` and the exit code it maps to belong to decision 14: the
prose gate branches on the literal marker the CLI prints, so the string and the
code are an interface between a Python `__main__` and a sentence, not internals.

### Decision 14 keeps the ledger from re-importing what decision 13 excluded

The ledger read is the other cost the main session pays per wave, and it was
larger than the one decision 13 bounds. `scan_ledger` returned the parsed
staging record whole, and that record carries the script's `result` — up to
the 32 KB the script ceiling permits, near 47 KB on disk once the write
indents it. Four billed stages, re-read on every later wave including waves
after the budget is spent, is tens of thousands of tokens the budget table had
no row for at all.

Projecting costs nothing: every reader of that dict uses `strategy` and
`spent`. The payload's real consumer calls `read_stage_decision`, which runs
in the DPO's context rather than the main session's.

The read fails CLOSED for the same reason the probe does. The staging files
are model-written, so a truncated one is reachable, and an unreadable ledger
is not an empty ledger — treating it as empty re-offers stages the user
declined and re-bills stages that already ran. That is the one guarantee the
ledger exists to hold, and losing it costs money rather than correctness,
which is why it is refused rather than defaulted.

### Decision 15 puts the range check where the gate actually is

Decision 13's ceiling is derived from `max_items`, and nothing on the path
that reads it validates the plan against the schema. The cost ceiling does not
cover the gap: it bounds the product, so a `sweep` stage at `max_items` 176
sits under it and is handed four times the byte budget the design states.

The check exists in `lib/workflow_eligibility.py`, but that module has no
production call site — `commands/execute.md` step 1.6 is the gate, and the
model executes that prose. A guard added only to the module refuses nothing.
So the rule is stated in the prose too, and a doc-contract test pins every
number the prose restates against the module's constants.

### Decision 13 bounds the one cost this feature does not write

Decision 11 bounds the result, because the script produces it. The fan-out
artifact is different: the mission writes it, and this feature only asks
that it stay still for the run. So its size was an assumption, not a bound.

The context budget states the step-5 read at 40 records of ids and paths.
Nothing enforces that shape. Forty records of prose satisfy the count cap and
cost roughly ten times the budgeted read, twice per stage, across as many as
four stages — enough to crowd the session the feature exists to protect.

The check has one honest home. Every later point runs after the `Read` that
pays the cost, so a check there is a diagnostic rather than a bound. The
probe runs through `Bash`, in a subprocess, and returns scalars, so it is the
last place the file's bytes can be measured without entering a context
window. That is why the probe's return grew a fourth value rather than the
step-5 re-check growing a fifth check.

The ceiling scales with `max_items` rather than sitting flat, so a stage that
may fan out over five items is not handed a forty-item budget. At 320 bytes a
record there is room for a long path and, at the cap, no room for 40
paragraphs. The bound is on the artifact, not on each record. When an
artifact breaches both the count and the byte bound, the count reason wins, so
one artifact always produces one telemetry reason.

### Decision 9 is what makes the feature runnable at all

The first design wrote its result to `{dpo_dir}/stages/{stage}/` and its
strategy record into `dpo-lifecycle-state.json`. Neither write can happen,
for two independent reasons that a review found together.

A first version of this section gave two reasons. Only one of them is true,
and the false one is recorded here because it nearly shipped as a test.

The false reason was the PreToolUse hook. `enforce-lifecycle-state.sh` does
exit 2 for a DPO-directory write with no signed state file, but it reaches
that check only after `resolve_dpo_dir` succeeds. That call raises
`DPONotFoundError` when the `dpo-N/` folder does not exist, and the handler
catches it as a bootstrap exemption and allows the write. The folder's only
creator is `init_signed_state` (`lifecycle_runner.py:973`), which runs at the
same step that creates the state file. So through the feature's whole window
the hook allows the write.

The true reason is the rebuild. `init_state` (`lifecycle_runner.py:878-905`)
builds a fresh dict and `save_state` overwrites unconditionally — no read, no
merge. Two call sites say so in prose: `orchestrator.md:129` and
`wave-orchestrator.md:26` both call the call idempotent *because init-state
overwrites the state file*.

The mission-root staging path is outside both mechanisms. `DPO_DIR_RE`
(`lib/dpo_path_resolver.py:19`) anchors `dpo-N` as the first segment under
`.mission-NNN/`, so `extract_dpo_n_from_path` returns `None` for a staging
path. `init_state` writes one file, and it is not this one.

The general lesson is worth keeping: the per-DPO directory is owned by the
lifecycle. Nothing that runs outside the lifecycle may write there.

### The rule in decision 4 is load-bearing

The I-17 gate has three layers, and the second is fed by a PostToolUse hook
that fires on real `Write` and `Edit` calls.

That hook does not fire for this feature. `i17-write-tracker.sh:144-152`
records nothing unless `dpo-lifecycle-state.json` exists and `current_stage`
equals `execute`. Every step of the design's control flow runs before the
wave dispatches, and that is when the file is created. So a write by a workflow
agent never reaches the tracker log at all.

An earlier draft of this section said such a write would cap the gate at
WARN. It would not. The ADR-053 discriminator compares the log's mtime
against `entered_at`, and no log exists to be stale. The gate later reports
healthy. The write is invisible rather than degraded.

So the workflow returns values and only the stage writes, and decision 6 is
the sole thing enforcing it. Section 8.1 of the design spec carries the
detail and test 33 pins it.

The first draft of this ADR argued the guarantee from the script alone: the
script has no filesystem access, so nothing writes. The review found that
wrong. The script never writes, but its agents can, and the platform runs
every workflow agent in `acceptEdits` mode with file edits auto-approved. So
what closes the gap the first draft left open is decision 6 itself: every
leaf runs `leaf.prompt_template` on the default workflow subagent, and v1
ships no `agent_ref` field. There is no agent to vet because the descriptor
cannot name one, and the write risk is bounded by that absence — a leaf has
no `agent_ref` to point at a write-capable agent.

### Decision 6 changed after measurement

An earlier version of this ADR argued at length for a leaf-purity rule. Which
tools disqualify an agent, why the platform does not force the rule, why a hard
gate beats a warning. The argument was sound and the rule is gone anyway,
because the Phase 0 spike measured what it admits.

Eleven agents across 271 files declare no writing tool, and four of those
cannot serve as leaves. `mission-control:dpo-dispatcher` is a vestigial
passthrough scheduled for removal. The three `vera` coaches declare
`AskUserQuestion`, which subagents do not receive and workflows cannot use.
Seven remain, none of them mission-control's own.

The correction worth recording is about the remedy rather than the diagnosis.
A draft of this ADR assumed the small pool was a scanner bug — that
`subagent_scanner` fails to parse most `tools:` declarations, so the real pool
was larger. The scanner bug is real, and fixing it does not change the number.
Those agents genuinely hold `Write`, `Task` or `Bash`. The parser fix is a
safety guard against admitting an orchestrator, not a way to grow the pool.

So `agent_ref` is deferred rather than argued for. What would bring it back is
a repository with more read-only agents, which is a convention question, plus
the scanner fix as its precondition.

### Decision 7 exists because a hard gate can ship and do nothing

One rate can make this feature worthless, and it shows up in no artifact.

Most mission-control DPOs name plugin agents, so condition 4 may disqualify
far more stages than it admits. That risk is real. It is not a reason to
soften the gate; it is a reason to measure it.

An earlier version of this section named a second rate, leaf fallback, and
argued that a rate near 100% would make `agent_ref` decorative. The spike
measured the pool directly instead, and decision 6 dropped the field. There is
no fallback to count.

So `workflow_stage_disqualified` is the one event, and its reasons are
compared against the outcomes the flow can produce rather than against a
remembered list. If the data shows the ownership gate is too tight, a later
revision can loosen it against evidence rather than argument.

### What this costs

`DISPATCH_SENSITIVE_PATHS` already lists the descriptor schema and the
lifecycle-state schema. The implementation adds **seven** files to it, and
this table is the authoritative list of all seven:

| File | Why it belongs |
|---|---|
| `commands/execute.md` | carries the `Workflow` call and, at step 6, assembles `args` through `lib/workflow_args.py` from the record set the pre-call re-check validates |
| `lib/work_list_probe.py` | decides whether a stage's work list is eligible |
| `lib/workflow_eligibility.py` | decides whether a stage is eligible at all — conditions 1-4, the ledger scan, and the per-mission budget count |
| `lib/workflow_result_shaping.py` | decides `result_oversized` — dispatch-behavioural by the same criterion that lists `lib/work_list_probe.py`, since it disqualifies a stage and sets `spent: true` |
| `lib/workflow_staging.py` | writes the `strategy`/`spent`/`consumed_at` record the coverage gate and the consumption both key on, and `record_decision`/`finalize_decision` are what set `spent` |
| `schemas/workflow-staging.schema.yaml` | the shape of that record |
| `agents/dpo-worker.md` | gains the staged-input read and the coverage-gate escape |

`lib/workflow_args.py`, the module the first row's `assembles args through`
clause names, is deliberately **absent** from this table. It is a pure
projection of `(block, records)` into a dict — it decides nothing. The
criterion this table applies is whether a file disqualifies a stage or sets
`spent: true`; `lib/workflow_args.py` does neither. If a future change makes
it do either, add it to this table and to `DISPATCH_SENSITIVE_PATHS` together
— the design spec's section 10 `args` row and this table stay in lockstep by
convention, not by a test that spans both files.

The first row names `commands/execute.md`, not `skills/execute/SKILL.md`.
Both files exist and both register `/mission-control:execute`, so the choice
needed checking rather than assuming. The command body is the one that holds
the procedure this feature inserts into. Its wave loop lives at
`commands/execute.md:101-121`, and the 156-line `SKILL.md` has no wave loop
at all.

The main-session premise survives that correction. `commands/execute.md`
declares `agent: orchestrator` with no `context: fork`. ADR-060 records that a
bare `agent:` declaration without `context: fork` is runtime-inert, so the
body runs inline in the main session.

All seven are additions, not bumps against an existing entry. The change also
requires a `CURRENT_SCHEMA_VERSION` bump with a dispatch-map entry.

Two documents named one file each before this table existed. Neither was
wrong and neither was complete, and no gate catches that.
`test_sensitive_change_requires_bump_or_allowlist` fires when someone edits a
path already on the list. It never fires for a path that belongs on the list
and is missing from it. An implementer working from the ADR alone would have
added one file and passed their own reading.

Four costs are not offsets.

The aggregate result passes through the main session, which lives for the
whole mission. So the feature reduces per-item context and lengthens the life
of the aggregate. The manifest of item ids and paths passes through that same
session on the way in. That is a smaller cost than the items themselves, but
it is not nothing.

The pre-wave call is a serial point, and the eligibility probes sit inside
it. Both are bounded: the probes by a 5-second timeout, the offer by one
question per wave. It delays every DPO in the wave,
including DPOs with no eligible stage. And leaf spend multiplies: work billed
once at the DPO tier becomes `max_items` times the pattern's agents-per-item,
at that tier. The spec bounds that product in tokens, against a 12M ceiling
(design spec section 9.1.1) rather than the platform's 1000-agent cap. That
ceiling is a chosen policy limit, not a number the Phase 0 spike itself
produced — section 9.1.1 says so directly.

It was described here as sitting "with headroom above the measured worst
case". A v3.30.1 spike falsified that half: the headroom is above the worst
case the MODEL computes at 68,000 per agent, and on the metric that constant
is denominated in the same run measured 77,273, at which the binding case
already exceeds the ceiling. Section 9.1.1 and the comment above
`MEASURED_TOKENS_PER_LEAF` carry the measurement; re-calibrating the constant
and the ceiling together is recorded there as open. The design leaves the
other three costs documented rather than solved.

An earlier draft of this section said spend rises to "up to `max_items` calls".
That holds only for a one-agent-per-item pattern. `judge-panel` runs four, so
the item count alone never bounded the bill. Bounding one factor is not
bounding a product.

`dpo-worker` gains one read. It checks the staging directory for
`{stage}.json`, consumes the result when `consumed_at` is null, and sets
`consumed_at` when it writes `stage-signal.json`. That timing is what stops
a loop-back from re-consuming a stale result. No rename: one file with one
status field removes the need for the gate to recognize two names for the
same artifact.
Every other obligation `dpo-worker` holds today is unchanged. The read is why
`agents/dpo-worker.md` joins `DISPATCH_SENSITIVE_PATHS` above.

### What is deferred

A mid-lifecycle yield would let a stage delegate a work list that an earlier
stage produced. It needs a new action in `lifecycle_runner.next_action()` and
it pulls the yielding DPO out of its wave. Both are real costs to the
dispatch ABI. Deferred until a use case needs it.

Accelerating another plugin's internal fan-out stays that plugin's decision.
Mission-control does not reach past a plugin that owns its own orchestration.
