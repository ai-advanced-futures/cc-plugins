# ADR-048: DPO Outputs Declaration Invariant (I-17) (v3.24.0)

**Status:** Accepted
**Date:** 2026-05-22
**Author:** Luis F. Amadeo
**Supersedes:** None
**Related:** ADR-046 (synthesis-discipline lifecycle stage); ADR-045 (DPO canonical folder)

---

## Context

Pre-v3.24 missions had a recurring failure pattern: DPOs would write artifacts
directly to canonical destinations (e.g., `strategy/<pack>/<file>.md`) and
leave the DPO folder empty or with only intermediate scratch. mission-control
had no mechanism to observe what each DPO produced:

- The DPO folder could be empty even though the DPO produced 5 files at
  canonical paths.
- Folder scans (`ls dpo-N/`) would return no signal — false-negative on the
  question "did this DPO produce anything?"
- Downstream stages (semantic-review, validate) had no list of files to audit.

We need an observability primitive that:

1. Lives **in the DPO descriptor** (the planner-owned + executor-updatable
   place), NOT inferred from folder layout.
2. Fires **at end of execute stage**, regardless of which stage is next.
3. Is **location-indifferent** — paths may point to DPO folder, project
   folders such as `strategy/`, ordinary project paths
   (`src/`, `tests/`), or anywhere else the work product legitimately lives.

## Decision

**DPO Outputs Declaration Invariant (I-17):** every DPO MUST declare every
file it produced or substantively modified in `descriptor.yaml::outputs` as a
list of absolute file paths.

**Honor-system gate** (`lib/lifecycle_runner._validate_dpo_outputs`) enforces
the invariant at the END of execute stage, regardless of which stage is next.
The gate is honor-system: it does NOT cross-check folder contents against the
declaration. It checks only:

- `outputs` is non-empty (not `[]`, not `null`)
- Every listed path is a string
- Every listed path is absolute (starts with `/`)
- Every listed path exists on disk
- Every listed path is a file (not a directory)

**8 sub-reasons for gate failure:**

| Reason | Trigger |
|---|---|
| `descriptor_missing` | the DPO folder has no descriptor.yaml (3.33.0, ADR-071) |
| `empty` | `outputs: []` or `outputs: null` (M-3) |
| `missing_field` | no `outputs` key in descriptor.yaml |
| `descriptor_malformed` | YAML parse error (M-1 — distinct from missing-field) |
| `empty_string_path` | an output path is empty or whitespace-only (M-2) |
| `relative_path` | an output path does not start with `/` (I-4) |
| `not_a_file` | an output path points to a directory, not a file (I-3) |
| `missing_path` | an output path does not exist on disk |

**On failure** the gate writes an ABORT signal at
`{dpo_dir}/stages/execute/stage-signal.json`:

```json
{
  "status": "ABORT",
  "reason": "dpo_outputs_undeclared_or_missing",
  "invariant": "I-17",
  "detected_at": "<ISO-8601>",
  "outputs_declared": [...],
  "missing_paths": [...],
  "guidance": "DPO completed execute but descriptor.outputs is empty..."
}
```

`confidence_scorer.from_stage_signals` reads this signal as Step 0 (before any
synthesis-discipline OR semantic-review check) and short-circuits the outer
loop to ABORT with the I-17 identifier in `critical_failures`.

**On success** (retry path I-2) the gate writes an OK signal at the same path,
overwriting any prior ABORT. Without this, a DPO that fixes its
descriptor.outputs declaration after an ABORT would still appear blocked on
the next iteration because the prior ABORT would linger on disk.

## Why Honor-System (vs File-System Cross-Check)

Cross-checking folder contents against the declaration would require either:

A. **Scanning every DPO folder** (and configured canonical destinations) at
   gate time, comparing against the declared list. Expensive (O(files in tree)
   per DPO); requires knowing all canonical destinations up front.
B. **Write-tracker hook** firing on every Write/Edit/MultiEdit/Bash, recording
   every file written by execute-stage agents. Intrusive (hook overhead on
   every write); architecturally couples the gate to the hook system.

The honor-system approach catches the symptom we actually care about (empty
`outputs` → ABORT) at ZERO runtime cost and ZERO coupling to how/where files
land. Future hardening (option B — write-tracker + cross-check) is deferred
to v3.25.0 once we have telemetry on how often the honor system is violated.

## Path-Traversal Validation (Fix K9 — Refinement 5)

The I-4 absolute-path check in `_validate_dpo_outputs` prevents relative-path
traversal in the outputs gate. The source repo also had a companion check in
its harness plugin; that plugin is not part of this port (ADR-066).

## Pack-Agnostic Salience

The invariant fires uniformly for every DPO. The descriptor owns
observability.

Non-synthesis-producing DPOs hit the gate too — they must declare their
outputs even though synthesis-discipline will SKIP for them. This uniformity
is intentional: the gate is execute-EXIT, not synthesis-discipline-ENTRY.

## Interaction with I-14

When harness is absent and the DPO is synthesis-producing, synthesis-discipline's
sub-step 3 (promotion) SKIPs per I-14. I-17 validates outputs INDEPENDENTLY —
outputs may legitimately point only to DPO folder paths in this case, and the
gate passes if the files exist. The two invariants do not interact at the
routing layer.

## Consequences

**Positive:**
- mission-control observes every DPO's outputs uniformly via a descriptor
  field, not a folder scan.
- Downstream stages (semantic-review, validate) have an explicit
  artifact list to audit.
- Re-dispatch on ABORT is mechanically actionable: the signal carries
  `missing_paths` + guidance prose.
- Planner is the single recovery point: its prose embeds the canonical
  executor instruction sentence at DPO creation time.

**Negative:**
- Every DPO descriptor schema now has an `outputs` field. Pre-v3.24
  missions don't have this field — but the schema declares it as default `[]`,
  and the gate fires on empty/missing as `missing_field` not `empty`, so the
  reason taxonomy distinguishes "I never set up the field" from "I set it up
  but didn't populate it."
- Planner prose must include the verbatim executor instruction sentence in
  every DPO's executor instructions. The doc-contract test in
  `tests/unit/test_doc_contracts.py::TestPlannerOutputDeclarationDiscipline`
  asserts this is present in planner.md.
- Failure mode #26 added to spec §6.1.

## Deferred to v3.25.0 (M-4 from Round 4 mini-simulator)

**File-system cross-check / write-tracker hook**. The v3.24.0 honor-system
gate catches the most common failure mode (empty `outputs`, missing paths,
relative/non-file paths). Cross-check is hardening only. Re-evaluate after
v3.24.0 telemetry surfaces actual honor-system violation rate. If violations
are common, ship the write-tracker hook + cross-check in v3.25.0. If
violations are rare (planner's prose discipline succeeds), defer indefinitely.

## Alternatives Considered

- **File-system cross-check at gate time** (option A above): rejected as
  expensive + coupling.
- **Write-tracker hook on every Write** (option B above): rejected as too
  invasive for v3.24.0; revisit v3.25.0.
- **Scan DPO folder for substantive content** (require >N files OR >M bytes
  in DPO folder): rejected — forbids legitimate harness-routes-to-canonical
  workflows where the DPO folder is supposed to be empty post-promotion.

## References

- spec §3.4 (I-17 invariant text)
- spec §6.1 (failure mode #26)
- Task 13c (gate implementation in lib/lifecycle_runner.py)
- Task 12 (outputs field schema declaration)
- Task 17 (planner Output Declaration Discipline section)
- Task 15 (stage-agent diagnostic on encountering I-17 ABORT)
- ADR-046 (synthesis-discipline stage — consumer of the gate's upstream short-circuit)
