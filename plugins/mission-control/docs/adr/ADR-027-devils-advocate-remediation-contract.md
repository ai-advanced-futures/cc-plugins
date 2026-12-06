# ADR-027: Devils-Advocate Remediation Contract

**Status:** Accepted
**Date:** 2026-04-15
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.13.0
**Related:** ADR-021, ADR-022, ADR-026

---

## Context

The existing devils-advocate stage produces findings but not remediations. `validate` then runs against un-remediated artifacts. Evidence from Pass 3 DPO 1 (spec §2.3) showed this gap: findings surfaced, but fixes were never applied, so the DPO outcome reflected un-remediated state.

## Decision

Devils-advocate stage gains an explicit output contract with three required fields when findings exist:

1. `findings_list` — array of `{finding_id, severity, rationale, target_artifact}`
2. `remediation_plan` — array of `{finding_id, remediation_description, target_artifact, verification}` where `verification` is a machine-checkable assertion (`artifact_contains`, `artifact_not_contains`, `diff_applied`, `field_equals`)
3. `remediated_artifact` — path to the artifact AFTER all remediations applied (required only when findings_list non-empty)

Validate stage gains a "verify remediations applied" step:
- Parse devils-advocate output
- For each remediation, check the verification assertion against the target artifact
- On any failure → `outcome_achieved: false`, `retry_strategy: gap_fill`, `target_stage: devils-advocate`
- Reset cascades through all downstream MUST stages (not just devils-advocate)
- Shares ADR-022 inner-loop retry budget
- Exhaustion → `failure_reason: "remediations_unverified"`, eval-agent escalates, resume-skill exhaustion UX presents failed verifications to user

## Invariant

- **I-R1 (remediation completeness):** A DPO cannot pass validate while devils-advocate findings remain un-remediated (verified by machine-checkable assertion).

## Consequences

### Positive

- Closes the "find but don't fix" gap
- Remediations are now auditable
- Validate becomes stricter without becoming harder to pass in the happy case

### Negative

- Devils-advocate prompt becomes more prescriptive (must produce structured output)
- Retry budget interaction with ADR-022 may cause DPOs to consume budget on verification retries

## Follow-ups

- If verification-retry budget consumption becomes problematic, consider carving a separate sub-budget (deferred to v2)
