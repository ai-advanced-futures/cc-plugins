# ADR-063 — Schema 3.30.0: corrections to the ADR-062 workflow surfaces

**Status:** Accepted
**Date:** 2026-08-22
**Supersedes:** nothing. Corrects surfaces introduced by ADR-062.

## Context

ADR-062 shipped workflow stage delegation at schema 3.29.0 and registered
seven files as dispatch-sensitive. It also shipped an invariant that those
seven may never be bypassed through `.schema-version-allowlist`
(`test_allowlist_gains_no_entry_for_this_change`). Any later edit to them
must move `CURRENT_SCHEMA_VERSION`.

The v3.30.0 review rounds left a backlog of deferred findings against those
surfaces. Working them means editing four of ADR-062's seven registered
paths — `lib/workflow_eligibility.py`, `lib/workflow_result_shaping.py`,
`lib/workflow_staging.py` and `commands/execute.md` — so the invariant
requires a bump, and the module docstring requires an ADR for it.

They are named rather than counted on purpose. This sentence has said "four",
then "three", then "four" again: a revert late in the branch took
`commands/execute.md` back to its origin/main state and dropped it out of the
diff, and a later commit put the prose rule back and returned it. Each move
left a number nothing would have caught. Two reviewers then derived the count against two different
sets and reached two different answers, both defensible from the bare figure.
A name can be checked against a set; a count can only be checked against
whichever set the reader picks. `TestADR063NamesThePathsItEdits` pins
these four against ADR-062's own costs table.

The corrections are behaviour-adjacent rather than dispatch-behavioural.
`evaluate_wave` still has no production call site — the gate that runs is the
prose in `commands/execute.md` — and no corrected value reaches persistence
or routing. The bump is what the invariant demands, not evidence that
dispatch changed. That distinction is recorded here so a future reader does
not infer a routing delta from the version number.

## Decision

1. **`CURRENT_SCHEMA_VERSION` moves to 3.30.0**, and 3.30.0 joins
   `KNOWN_VERSIONS`. No consumer needs to dispatch differently between
   3.29.0 and 3.30.0; the bump records that a path on
   `DISPATCH_SENSITIVE_PATHS` changed. There is no routing, validation or
   persistence delta between the two versions.

2. **`should_consume` gains its third term.** It returns True only for a
   `workflow` decision that is unconsumed AND carries a payload. Two terms
   disagreed with `agents/dpo-worker.md` Step 0b, which states three, on
   exactly the record `commands/execute.md` step 6 writes before the
   `Workflow(` call — `strategy: workflow`, `result: null`. Two tests pinned
   the divergent answer. `coverage_gate_passes` deliberately keeps ignoring
   the result: a billed-but-empty run was still delegated and must not fall
   back to `plugin_skills_to_invoke`. The two gates ask different questions.

3. **`evaluate_wave` evaluates condition 1 (mode) before condition 2
   (opt-in)**, matching spec section 4's table. Only the reported
   `short_circuit` reason changes, and only when both conditions fail — a
   case no test previously reached.

4. **Spec section 4 states what its ordering carries.** Conditions 1 to 4
   before condition 5 is the load-bearing part, because `work_list_probe.py`
   is the only check that spawns a process. The order within 1 to 4 selects a
   refusal reason and nothing else.

5. **Version-pinned assertions assert membership, not currency.**
   A test called `test_current_version_is_3_29_0` asserting equality against a
   literal is true only until the next bump, so every bump edited tests named
   for the version they no longer checked. A registration test's actual
   invariant is that ITS version is registered, in order. Those assertions now
   say that, and survive later bumps unchanged.

6. **A malformed descriptor refuses its own stage; it never takes down its
   wave.** `PATTERN_AGENTS_PER_ITEM[pattern]` raises `KeyError` for an unknown
   scalar and `TypeError` for an unhashable one, and the guard caught only the
   first — so `pattern:` written as a YAML list raised out of `evaluate_wave`.
   The same escape existed at every container on the path (`stage_execution`,
   `workflow`, `agents`, `plugin_skills_to_invoke`), in `dpo_identity` (which
   supplies half the ledger key `(dpo_index, stage)`), and in the probe's
   return, where `record_count` was indexed bare while the `bytes` check beside it
   was type-checked. The fix then stopped one level short: the CONTAINERS
   were type-checked and the values inside them — `entry["ref"]`,
   `entry["plugin"]`, `skill_entry["skill"]` — were not, so a hostile leaf
   either crashed the gate or read as "no owner". Both are guarded now,
   through one predicate, with UNREADABLE distinguished from ABSENT: a null
   `ref` names no owner and is still offered.

   Measured with the shipped fuzz test, which derives 21 positions including
   the contents of the agent and skill lists: 0 of 210 descriptor
   combinations and 0 of 49 probe shapes escape.

   Only the descriptor-driven lookup is guarded, not the whole estimate: a
   fault in this library should crash rather than masquerade as bad input
   under a descriptor reason.

   The matching rule is in `commands/execute.md` step 1.6, which is the gate
   that RUNS — `evaluate_wave` still has no production call site, so the
   defect was latent and staged for wiring, not live. That is why this
   release edits `commands/execute.md`, making four of ADR-062's seven
   registered paths rather than three.

7. **The ownership gate fails CLOSED.** `_stage_is_plugin_owned` answers
   "does a plugin other than mission-control own this stage?", so being unable
   to walk a container is not the same as walking it and finding nothing. An
   earlier revision added shape checks to stop a malformed container crashing
   `evaluate_wave` and SKIPPED whatever it could not walk, which turned a
   visible crash into a silent bypass of condition 4: measured with the same
   plugin name in every case, a flat `agents` list, a mapping where a list
   belongs, a list of plain strings and a mapping `plugin_skills_to_invoke`
   were all offered for a native fan-out. Every unwalkable container now
   returns True, and a bare-string entry is parsed for an owner rather than
   skipped — the two halves of that function disagreed on this for fifteen
   lines. Verified against every `agents` shape `agents/planner.md` documents,
   plus an absent tier, a null tier, an entry with `plugin` and no `ref`, and
   empty tiers: none is refused.

8. **An empty work list is refused, under its own reason.** Zero records
   passed every other check — present, parseable, under the count cap, under
   the byte cap, no probe error — so the stage was offered at "0 items, 0
   tokens", and free offers get accepted. On accept the run returns an empty
   PAYLOAD rather than a null, which `dpo-worker` Step 0b consumes as the
   stage's output, so the stage reports complete having invoked no skill and
   `plugin_skills_to_invoke` is skipped permanently. The `result: null` branch
   built for "billed and produced nothing" cannot catch it, because an empty
   payload is a real result: a fan-out over six items that found nothing did
   run. `work_list_empty` rather than the cheaper `artifact_absent`, which
   would be false — the artifact is present and well-formed, and declares no
   work. Checked at step 2 AND at step 5's re-check: `0` is not more than
   `max_items`, so the count clause cannot catch an artifact that emptied
   between the offer and the call.

9. **The probe's return and the ledger are inputs, and both cross a
   subprocess boundary.** `classify_work_list` type-checked `record_count` and
   `bytes` while indexing `exists` and `parses` bare, two lines above them —
   the same asymmetry decision 6 names as what makes a bare index a defect
   rather than a choice. `evaluate_wave` read `ledger.values()` and
   `entry.get(...)` with no check at all, on the argument that `scan_ledger`
   is closed at the producer. The probe's producer was closed in the same
   sense and the guarantee did not survive `Bash`: step 2 runs both through a
   subprocess so the artifact's bytes never enter the session, and a model
   transcribes what comes back. The ledger crosses it worse, because
   `workflow_staging.py --ledger` prints a list of flat rows while the gate
   needs a dict keyed by `(dpo_index, stage)` and JSON has no tuple keys. Both
   halves matter: the loud one raises out of the gate and takes every stage's
   offer with it, and the quiet one — a ledger keyed by strings, or by a
   stringified `dpo_index` — answers every lookup with `None`, so declined
   stages are re-offered and billed stages re-billed. A ledger that is not the
   shape `scan_ledger` produces raises `LedgerUnreadable`, which is what
   `commands/execute.md` already specifies: a ledger that cannot be read is not
   an empty ledger. The key's element types are checked, not only its arity;
   arity alone let the stringified index through, and that is the shape the
   boundary actually produces.

10. **`plan` and `plan["dpos"]` are containers a model writes.** Both are
    shape-checked, and a non-mapping plan or a non-list `dpos` yields an empty
    wave rather than raising. An empty plan file parses to `None`. This is
    recorded because the guard for `dpos` was added first and stopped one level
    out, at `plan` itself, in the commit whose own test argued that a YAML
    container can arrive as a scalar — the pattern decision 7 describes,
    reproduced one commit after it was written down. A non-list `dpos` is
    silent by design: `emit_disqualification` raises on an unknown reason, and
    a refusal event needs a `(dpo_index, stage)` pair a non-list cannot supply.

11. **A namespaced `ref` outranks `plugin`, and the fall-through still splits.**
    `plugin` won unconditionally, so `{"ref": "comp-intel:analyze",
    "plugin": "native"}` was offered while the string spelling of the same ref
    was refused — an allowlisted `plugin` laundering a ref that names someone
    else. Two fields naming different plugins is ambiguity, and this gate
    refuses what it cannot tell. Only a DISQUALIFYING namespaced ref
    short-circuits: an allowlisted one falls through to `plugin`, and the
    fall-through must still split the namespace off, or
    `mission-control:dpo-worker` becomes its own owner and mission-control's
    own agents are refused. That over-refusal shipped for two commits and
    contradicted `commands/execute.md` step 2, which keeps a stage naming no
    plugin other than `mission-control` or `native`. A null or absent owner
    field names no owner in all four spellings, including `skill`, which
    answered oppositely to `ref` and to itself.

12. **A Python fix on this surface is not done until the prose states it.**
    `evaluate_wave` has no production call site; `commands/execute.md` step 1.6
    is what a model executes. Decisions 6, 8 and 9 were each ported into that
    prose, and the ownership decisions above were not, until a review found the
    release notes describing a bypass as closed while the dispatching surface
    still carried one sentence that never mentioned `ref`. Every rule in
    decision 11 is now stated at step 2 and bound by a doc-contract test.
    Until `evaluate_wave` is wired, that port is the fix, and the Python is the
    reference model.

## Consequences

- Editing any of ADR-062's seven registered paths continues to cost a schema
  bump plus an ADR. That is deliberate friction on a dispatch surface, and it
  worked here: it refused an allowlist entry that had been drafted.
- A reader diffing 3.29.0 against 3.30.0 finds no routing change. Decision 1
  says so explicitly, so the absence is documented rather than surprising.
- Registration tests no longer need editing on every bump, so the class of
  defect where a test name states a version it stopped checking does not
  recur for them.
