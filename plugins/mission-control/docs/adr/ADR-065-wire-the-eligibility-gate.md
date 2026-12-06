# ADR-065 — Wire the eligibility gate, and stop porting it by hand

**Status:** Accepted (v3.31.0 — schema 3.31.0)
**Date:** 2026-08-25
**Supersedes:** nothing. Acts on the rule ADR-063 set for this surface: "A
Python fix on this surface is not done until the prose states it … Until
`evaluate_wave` is wired, that port is the fix, and the Python is the
reference model."

## Context

ADR-062 shipped workflow stage delegation as two surfaces carrying one rule.
`lib/workflow_eligibility.py::evaluate_wave` holds twelve disqualification
reasons and four ceilings in 796 lines of Python. `commands/execute.md` step
1.6 holds the same rule in 10,119 characters of prose. Only the prose runs.
ADR-063 recorded that plainly and set the operating rule for this surface: "A
Python fix on this surface is not done until the prose states it." Until
`evaluate_wave` is wired, it said, the port is the fix and the Python is the
reference model.

That rule has now been measured. The measurement, its scripts and its
evidence are in
`docs/superpowers/measurements/mc-evaluate-wave-shadow/`.

### The planned measurement was impossible, which is itself a finding

The plan was to run `evaluate_wave` in shadow — let it decide, log the
verdict, refuse nothing — and read the disagreement off live traffic. There is
no traffic. Zero plans declare `strategy: workflow`. Zero `workflow-staging/`
directories exist. Zero telemetry events were ever written. The only mission
on disk is dated 2026-04-14, four months before step 1.6 shipped on
2026-08-21.

A logger on that path returns an empty disagreement set, and an empty set
reads exactly like agreement. This is the error ADR-063 names one level down:
a guard added to a module with no call site refuses nothing. A logger added to
it records nothing.

### What was measured instead

54 fixtures run through `evaluate_wave`, whose verdict is exact. The prose is
measured as text, not as behaviour: does step 1.6 contain a clause specifying
this case? The evidence is a literal substring, and the script refuses to
report until every quotation is confirmed present in the section.

The question deliberately NOT answered is what a model decides. Answering that
needs raters who have not read the Python. It stays open.

Over the 52 classified cases:

| class | n | share |
|---|---|---|
| specified on both surfaces, agreeing | 39 | 75.0% |
| implied, never named | 3 | 5.8% |
| stated twice, incompatibly | 3 | 5.8% |
| the module rules, the text is silent | 7 | 13.5% |

### Finding 1 — the mode gate is stated four times, in two forms

| where | wording | outside the enum |
|---|---|---|
| preamble | "**and** the mode is interactive" | allowlist — skip |
| preamble | "In automated or yolo mode … skip" | denylist — proceed |
| step 1, the imperative | "if … the mode is `automated` or `yolo`, stop here" | denylist — proceed |
| flag doc | "Interactive mode only — automated and yolo sessions never…" | both |

The module uses the allowlist: `mode != "interactive"` refuses everything
else. On the canonical vocabulary — `["interactive", "automated", "yolo"]`,
the argparse choices in `lifecycle_runner.py` — all five statements
agree. Outside it they split, and the sentence a model executes is the one
that lets the stage through.

Two other mode vocabularies exist in this plugin.
`agents/discoverer.md` writes
`control_mode: "{full_control|milestone_review|yolo_mode}"`, and `yolo_mode`
is not `yolo`. `lib/pretool_back_stop.py` declares
`Literal["interactive", "yolo"]`. Whether either ever feeds this gate is not
established. The exposure is conditional. The contradiction is not.

### Finding 2 — the prose guards fields, the module guards containers

Six of the seven gaps are one shape: a plan container of the wrong YAML type.
An empty plan file parsing to `None`, a plan whose top level is a list, `dpos`
as a scalar, a DPO as a list, `stage_execution` as a list, `workflow` as a
list. The module dropped each, and step 1.6 described none of them.

Amended after implementation: the first three of those six are the plan
root or its `dpos` field — the two shapes that must be readable before any
DPO can be reached — and the wiring later split them off. A root that is unreadable now
exits 2, because a MISSING plan already did and a corrupt one answering
"nothing to offer" made the more dangerous failure the quieter one. The
three shapes at or below a DPO still drop, which is the wave-mate
guarantee this finding argued for.

Step 1.6 reasons about wrong YAML types carefully, for `max_items`, for
`pattern`, and for `fan_out_over`. It states the general case in its own
words: "YAML supplies those shapes as readily here as it does for `pattern`."
It applies that insight to three fields and never to the five containers
holding them.

One commit put both guard families in the Python. `a2256976` added the
`fan_out_over` field guard and the five `isinstance` container guards —
the plan root, `dpos`, the DPO, `stage_execution` and `workflow`. The same commit
rewrote step 1.6 — carrying across the ownership
paragraph, the unknown-`pattern` clause, the `work_list_empty` clause and the
step-5 emptiness re-check. The container rule is the one thing it did not
carry. The comment above the first of those container guards names that error one level down: the guard
"was added for `dpos` and stopped at the edge of the sentence that argued for
it."

### Why the existing contract could not catch either one

`test_every_reason_the_gate_can_record_is_named_in_the_prose` — the contract
as it stood BEFORE this wiring, replaced here by
`test_the_prose_does_not_restate_a_reason_the_gate_owns`,
`test_the_prose_still_names_the_reasons_the_gate_never_reaches` and
`test_every_reason_the_prose_names_is_a_member_of_the_enum` — iterated
`DISQUALIFICATION_REASONS` and asserted every reason NAME appeared in step 1.6,
boundary-anchored. It was a vocabulary contract, and it was honest about its
reach.

Both findings sit outside that reach, for structural reasons:

- The container cases record NO reason. A dropped stage writes nothing, so no
  vocabulary entry goes missing.
- `mode_not_interactive` and `no_opt_in` are `short_circuit` values, not
  members of the enum, so they are outside the iterated set.

A contract over names cannot see a case. Making it see cases would mean
asserting that prose DESCRIBES a behaviour, which no substring test decides —
the measurement's own classification needed a human for exactly that step.

## Decision

1. **Wire `evaluate_wave`.** Give it a CLI and have step 1.6 run it and obey
   the exit code:

   ```
   exit 0  the stage may be offered
   exit 1  it may not (reason on stdout)
   exit 2  malformed input (reason on stderr)
   ```

2. **The gate is scoped to one wave, and the scope is a required argument.**
   Step 1.6 runs once per wave. The prose it replaces said "Keep only the
   stages in this wave" and the model applied that itself, because Step 1.5
   had just assigned the waves and the assignment sat in its context.
   `evaluate_wave` cannot derive it — knowing which DPOs have already
   completed is execution state this module never reads — so `--wave-dpos`
   carries it explicitly. It is required rather than defaulted: a caller that
   forgets it must fail closed, because the default would be the whole plan,
   which is the regression itself.

3. **Do not stage it through shadow mode.** The recorded plan's first step
   cannot run, for the reason in the Context. Shadow-on-traffic needs traffic.

4. **Do it now, because zero usage makes it free.** The hazard that argued for
   staging — twelve reasons becoming live gates that no caller was written
   expecting — is the same hazard that kept `yolo_safe` declarative in
   ADR-064. That argument holds when there is an installed base. Here there is
   none: nothing has ever run this gate, so nothing can be broken by tightening
   it. That window closes the first time somebody passes
   `--workflow-delegation`.

5. **The wiring covers step 2 only.** Steps 3 through 10 — the offer, the
   decline, the re-check, `Workflow`, the staging writes — stay prose, because
   they need `AskUserQuestion` and the `Workflow` tool, which no CLI has. This
   decision replaces the filter, not the section.

6. **Both measured defects are closed by the wiring, not by porting.** The
   mode gate's three step-1.6 statements collapse to one, in the allowlist
   form — the `--workflow-delegation` flag doc keeps a fourth, the site
   Finding 1's table marks `both`, untouched from `main` — and the gate applies
   it on every path — so a mode outside `interactive` is refused rather than
   offered. The five plan containers need no prose clause at all, because the
   prose no longer decides.

7. **The port discipline and the vocabulary contract are retired.** ADR-063's
   port rule exists because two surfaces must be kept in step by hand. One
   surface needs no porting. The contracts that policed the port are inverted
   rather than deleted: `test_the_prose_does_not_restate_a_reason_the_gate_owns`
   now asserts the ABSENCE of what its predecessor required to be present, and
   `TestTheDescriptorRefusalsAreOnTheSurfaceThatRuns` keeps its name and its
   point while exercising the CLI, which is the surface that runs now.

   Three reasons stay in the prose and are pinned there by
   `test_the_prose_still_names_the_reasons_the_gate_never_reaches`: `declined`,
   `result_oversized` belong to steps 4 and 8, which the gate does not reach.
   `artifact_unparseable` is DUAL-OWNED: `classify_probe_reason` records it
   on the gate's own probe path, and step 6 records it too, so the prose
   keeps a copy for the step-6 path rather than because the gate cannot
   reach it. A rot test refuses a new enum member that
   nobody has classified into one side or the other.

## Consequences

### It costs a schema bump

`lib/workflow_eligibility.py` is registered in `DISPATCH_SENSITIVE_PATHS`,
and ADR-063 shipped an invariant that the seven ADR-062 paths may never be
bypassed through `.schema-version-allowlist`. Adding a call site is
dispatch-behavioural by any reading, so `CURRENT_SCHEMA_VERSION` moves and the
new version needs a dispatch-map entry. This is the correct cost, not an
obstacle: the bump is what tells every consumer the gate now decides.

### It removes Bash calls rather than adding them

Step 1.6 used to instruct the model to run `workflow_staging.py --ledger`,
then `work_list_probe.py` against every survivor, "issuing every call together
in one turn, in parallel, through Bash — never a sequential loop." A single
CLI does the ledger read and the probes itself and returns one verdict set, so
N+1 Bash calls became one.

**Amended after implementation.** This section predicted that the
parallel-probe requirement would move inside the CLI. It did not. Probing is
SEQUENTIAL there, deliberately: the gate probes only what survives the
descriptor guards, and pre-warming in parallel would spend a probe on stages
those guards refuse before probing — which is the property
`decision.probe_requests` exists to let an auditor check. Sequential still
costs less than the prose path, because an in-process call replaces a
subprocess rather than reordering N of them.

`test_probe_calls_are_issued_in_one_turn` was not moved either. It was
REPLACED by `test_the_model_issues_no_probe_calls_at_all`, which asserts the
inverse: the model issues none, so there is no dispatch shape left to get
wrong. This paragraph named a test that has not existed since the wiring
landed, which the sweep-3 semantic pass caught.

### The eligibility LOGIC leaves the prose, and that is the point

10,119 characters of step 1.6 exist mostly to restate what the Python already
decides. What survives is the part a CLI cannot do: ask the user, call
`Workflow`, write the staging records in the right order. A rule stated once
cannot drift from itself.

**Amended after implementation.** This section was headed "the prose gets much
shorter, and that is the point", and that half is false. Step 1.6 measured
10,119 characters before the wiring and 10,388 after — it GREW by 2.7%.
The eligibility LOGIC did leave: the paragraph that restated the ceilings and
the reason vocabulary is gone, replaced by one `Bash` call. What replaced it,
and then some, is contract precision — what the payload carries on each exit
code, which drops leave no row, what an identity must look like — nearly all
of it added by review sweeps that found the first version of that contract
wrong. Shorter was never the load-bearing claim; a rule stated ONCE was, and
that one holds.

### What this does not fix

The offer, the decline and the re-check stay prose, so they stay portable by
hand and driftable by hand. Step 5's re-check duplicates the probe's five
checks deliberately, and that duplication survives this decision.

### What stays open

Whether a model executing step 1.6 actually decides what the prose says is
still unmeasured, and the wiring makes the question smaller rather than
answering it. The two non-canonical mode vocabularies are recorded here
without a verdict on whether either reaches this gate. Both belong to whoever
implements decision 1.
