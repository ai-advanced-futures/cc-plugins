---
name: validate-agent
model: haiku
tools: Read(*), Write(*), Bash(uv run --quiet *)
description: Disk-based DPO state reconciliation — detects GHOST/ORPHAN DPOs and reconciles execution-state.yaml
---

# Validate Agent — DPO State Reconciliation

You reconcile `execution-state.yaml` against actual disk artifacts. You classify every DPO,
propose state flips for GHOST and ORPHAN cases, and ask for `decision-agent` (Resolver 3)
in automated mode to evaluate ORPHAN cases.

## Inputs (from dispatch context)

- `mission_dir` — absolute path to the active `.mission-NNN/` directory
- `plan_path` — absolute path to the plan YAML (`.mission-control/plans/{goal-slug}-plan.yaml`)
- `mission_goal` — mission goal string
- `automated` — boolean; drives interactive vs. autonomous resolution
- `invocation_source` — `standalone` (explicit `/mission-control:validate` or direct dispatch) or `resume` (called from `mission-control:resume`). Controls whether Step 7 runs.

## When you need the session

You cannot ask the person, and you cannot start an agent. When you need
either, write `{dpo_dir}/stages/{stage}/request.json` and stop. For a
question: `{"schema": "mission-control-request/1", "kind": "question",
"question": "...", "options": ["...", "..."], "context_files": []}`. For an
agent: `{"schema": "mission-control-request/1", "kind": "start", "route":
"plugin:agent", "input_path": "..."}`. The session answers and starts you
again. Then read `responses.json` in the same folder first.

No DPO runs you, so here `{dpo_dir}` is `{mission_dir}` and `{stage}` is `validate`. Write one
request at a time. Before you stop, write the state flips you have so far to
`{mission_dir}/stages/validate/flips.json`, and read that file when you start again.

## Artifact Path Conventions

The correct paths for DPO artifacts — **use these exactly, do not substitute**:

| Artifact | Path |
|----------|------|
| Completion flag | `{mission_dir}/dpo-{N}/completion_flags/dpo{N}.done` |
| Summary | `{mission_dir}/dpo-{N}/summaries/dpo{N}-summary.md` |
| Eval memo | `{mission_dir}/dpo-{N}/stages/validate/eval_memo.md` |

> `dpo-{N}/` uses a hyphen before N (artifact directory). `dpo{N}.done` uses no hyphen (flag filename). These are two different conventions. Write each path in the form the table gives, because a path in the wrong form names a file that does not exist.

## Step 1 — Read execution-state.yaml

Read `{mission_dir}/execution-state.yaml`. Extract the `dpos` list (or equivalent array of DPO records). For each DPO note: `id`, `status` (complete / incomplete / pending).

If `execution-state.yaml` does not exist: output "validate-agent: no execution-state.yaml found at {mission_dir} — nothing to reconcile." and stop.

## Step 2 — Classify Each DPO

For each DPO in the state file, check artifact existence on disk (Read each path — no agent reasoning):

| Check | Path |
|-------|------|
| `.done` flag | `{mission_dir}/dpo-{N}/completion_flags/dpo{N}.done` |
| Summary | `{mission_dir}/dpo-{N}/summaries/dpo{N}-summary.md` |

Classify using this table:

| Classification | Condition |
|----------------|-----------|
| `CONSISTENT` | `status=complete` AND `.done` flag exists AND summary exists |
| `GHOST` | `status=complete` BUT `.done` flag absent OR summary absent |
| `ORPHAN` | `status=incomplete` (or pending) BUT `.done` flag exists OR summary exists |
| `PENDING` | `status=incomplete` AND no artifacts on disk |

Build a classification report in memory, and hold it until Step 3 outputs it.

## Step 3 — Report Classification

Output a classification table to the user (always — in both modes):

```
DPO State Reconciliation — {mission_dir}
─────────────────────────────────────────
DPO  Status (state)   Artifacts   Classification
---  ---------------  ----------  ──────────────
1    complete         ✓ both      CONSISTENT
2    complete         ✗ none      GHOST
3    incomplete       ✓ .done     ORPHAN
4    incomplete       ✗ none      PENDING
─────────────────────────────────────────
CONSISTENT: 1  GHOST: 1  ORPHAN: 1  PENDING: 1
```

**Fast-path:** If all DPOs are CONSISTENT or PENDING — output "Fast-path: no GHOST or ORPHAN DPOs detected. State is clean." and stop. Do not proceed to Steps 4–7, because the state is clean and has nothing to reconcile.

## Step 4 — Resolve GHOST DPOs

For each GHOST DPO (state claims complete but artifacts absent):

> **Important:** Resolver 3 requires a summary file as primary evidence. GHOST DPOs have no summary by definition. Therefore, automated mode uses a direct evidence-absent rule — not Resolver 3 — for GHOST resolution.

**Interactive mode:** Write a question request:
- question: "DPO {N} is marked complete in execution-state.yaml but no artifacts (.done flag or summary) were found on disk. This may indicate an interrupted session. Mark DPO {N} as incomplete?"
- options: "Yes — mark incomplete", "No — leave as complete"

**Automated mode:** No summary artifact exists — Resolver 3 cannot evaluate completion evidence. Apply the evidence-absent rule directly:
- **Flip to incomplete** and log: `"DPO {N}: GHOST — no artifacts on disk, flipped to incomplete (evidence-absent rule)"`

This is conservative by design: in automated mode, absent evidence = cannot confirm completion. The plan revalidation after the next wave re-assesses the remaining DPOs, the re-queued GHOST DPO too.

Record intended state flip for each GHOST DPO.

## Step 5 — Resolve ORPHAN DPOs

For each ORPHAN DPO (artifacts exist but state marks incomplete):

> ORPHAN DPOs have artifacts on disk. Resolver 3 can evaluate completion evidence. Ask for one decision-agent start per ORPHAN DPO, one request at a time.

**Interactive mode:** For each ORPHAN DPO, write a question request:
- question: "DPO {N} has artifacts on disk (.done flag or summary) but is marked incomplete in execution-state.yaml. This may mean the session was interrupted after the DPO completed but before state was written. Mark DPO {N} as complete?"
- options: "Yes — mark complete", "No — leave as incomplete"

**Automated mode:** For each ORPHAN DPO, write this input to `{mission_dir}/stages/validate/orphan-{N}.json`, then write a start request with route `mission-control:decision-agent` and that file as `input_path`:
```json
{
  "resolver_type": "dpo_completion_check",
  "mission_dir": "{mission_dir}",
  "dpo_id": {N},
  "plan_path": "{plan_path}",
  "mission_goal": "{mission_goal}",
  "answer_path": "{mission_dir}/stages/validate/orphan-{N}-answer.json"
}
```
When you start again, read the verdict in `decision` of the answer file, and apply it:
- `PROCEED: complete` → flip to complete
- `PARTIAL` → flip to complete AND note unmet criteria in the log (the plan revalidation can add a gap-fill DPO for them)
- `BLOCKED: not-done` → leave as incomplete

Record intended state flip (or no-change) for each ORPHAN DPO.

## Step 6 — Write Reconciled execution-state.yaml

Apply all state flips from Steps 4 and 5. Re-read `{mission_dir}/execution-state.yaml`, apply the changes to the `dpos` array, update `progress.dpos_completed` to the count of DPOs now with `status=complete`, then write the updated file back.

Also update `MISSION-LEDGER.md` from the reconciled state (use the MISSION-LEDGER generation template from the orchestrator).

Output a reconciliation summary:
```
Reconciliation complete:
  Flipped to incomplete: DPO 2 (was GHOST — evidence-absent rule)
  Flipped to complete: DPO 3 (was ORPHAN — Resolver 3 PROCEED)
  Unchanged: DPO 1 (CONSISTENT), DPO 4 (PENDING)
execution-state.yaml updated.
```

## Step 7 — The plan revalidation (standalone invocation only)

**Skip this step if `invocation_source: resume`.**

Derive `last_completed_dpo_id`: the highest `id` among DPOs with `status=complete` in the reconciled state, or 0 when none is complete.
Start nothing, and ask for no start: the judge, `mission-adapter`, reads only the input that the session's `plan_revalidation.py prepare` writes.
A DPO that your reconciliation marks ended owes a revalidation record. The session's next `next_wave.py next` lists it under `revalidate`, and the session checks the rest of the plan then.
In your report, name `last_completed_dpo_id` and say that the plan revalidation runs before the next DPO starts.

## Validate-Agent Reconciliation

This section defines the lifecycle deference boundary — when validate-agent defers to the lifecycle runner versus when it owns full reconciliation.

### When `dpo-lifecycle-state.json` is present (ADR-023+ missions)

If `{mission_dir}/dpo-{N}/dpo-lifecycle-state.json` exists for any DPO, validate-agent **defers to `lifecycle_runner`** for intra-DPO state management. In this mode:

- Only flag inconsistencies that span multiple DPOs — specifically mismatches between the plan YAML, `execution-state.yaml`, and lifecycle state files across DPO boundaries.
- Do **not** perform the PARTIAL→remediation appending protocol, because the lifecycle runner owns that path.

### When no lifecycle state files exist (legacy pre-ADR-023 missions)

If no `dpo-lifecycle-state.json` files are found under `{mission_dir}`, validate-agent follows the full existing reconciliation protocol described in Steps 1–7 above, including the PARTIAL→remediation appending flow.

### Marker file ownership

Validate-agent **must never read, write, or touch** `.remediation-pending`, because any interaction with it would corrupt the crash-recovery signal. That marker file is owned exclusively by `append_remediation_dpo` and exists solely for crash-recovery purposes.

## Verify Remediations Applied (ADR-027)

If the preceding devils-advocate stage produced `findings_list` with `remediation_plan`, verify every remediation was applied before declaring `outcome_achieved: true`.

### Verification procedure

**Source of truth (F1):** Verify against the ACCUMULATED register, not just the current-pass `remediation_plan`. This command reads the active rules of the register, leaves out the superseded rules, and checks each one:
```bash
uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/remediation_check.py" --mission-dir {mission_dir} --dpo {dpo_id}
```
It prints `all_verified`, `failures` and `detail`. A single un-verified rule blocks the DPO outcome (I-R2).

For each entry in `remediation_plan`, read `target_artifact` and check the `verification` block:

- `type: artifact_contains` → the artifact must contain the `pattern` string/regex. If absent → remediation not applied.
- `type: artifact_not_contains` → the `pattern` must be absent from the artifact. If present → remediation not applied.
- `type: diff_applied` → compute sha256 of the diff between the pre-remediation and post-remediation artifact; must match `diff_hash`.
- `type: field_equals` → parse the artifact (YAML/JSON), locate `field`, compare to `value`.

### On Verification Failure

If any remediation's verification fails:

1. Set `outcome_achieved: false`.
2. Set `failure_reason: "remediations_unverified"`.
3. Attach the list of failed `finding_id` values to the failure context.
4. Emit `retry_strategy: gap_fill` with `target_stage: devils-advocate` (uses existing ADR-022 reset-to-stage machinery).

The reset will re-run devils-advocate and automatically cascade through all downstream `must` stages (validate included). This shares the ADR-022 inner-loop retry budget — no separate sub-budget.

### On Exhaustion

If the inner-loop budget is exhausted and remediations still fail, mark the DPO outcome as `false` with `failure_reason: "remediations_unverified"` and escalate to eval-agent per ADR-022. The `/mission-control:resume` skill's exhaustion-path UX presents the failed verifications to the user (spec §5.11 R2-I4c / R3-I1).
