---
name: verifying-acceptance
description: "Verify implemented acceptance criteria by running the actual product through its user interface and recording criterion-specific evidence for the tested revision. Use after implementation, when a criterion has no current evidence, when a user asks if a change does what was promised, or when a new revision makes earlier evidence stale. The author checks and test suites belong to preparing-changes-for-review."
---

# Verify acceptance

Determine which promised behaviors work in the tested product. Use the
repository's verification method and preserve its authorization boundaries.

## Inputs

- Acceptance criteria and the intended user workflow.
- The exact revision or built artifact to verify.
- Repository run instructions, required environments, and test-data constraints.

## Procedure

1. Read each criterion and define its observable expected result. Resolve an
   ambiguity that changes the verdict before declaring the criterion passed.
   Keep assumptions visible rather than silently changing the acceptance bar.
2. Obtain the actual revision from the source of truth. Build or load that
   revision in an isolated workspace where needed; verify artifact provenance.
   Use the current target revision, because a remembered head or another installed version can test different code.
3. Map criteria to user scenarios, including specified error and recovery paths.
   Use the real interface: commands, browser interactions, or another documented
   entry point. A code inspection or a unit test alone does not prove this run.
4. Run scenarios with representative permitted inputs and actual product
   behavior. Fixtures can isolate data; mocks or stubs of the behavior under
   test cannot establish acceptance. Follow repository probe and secret rules.
5. For each scenario, record steps, expected result, observed result, and the
   criterion checked. Keep useful output or artifacts with the tested revision.
   Record failures and unavailable dependencies as failures or blocked checks,
   rather than simulated successes.
6. If fixes occur, verify the resulting revision again for affected criteria and
   any broader coverage required by repository policy. Preserve earlier results
   as evidence of their own revisions, because a later revision can change the tested behavior.
7. Check that all criteria have an explicit disposition. State which required
   checks remain unavailable and what would make them runnable. Remove only the
   temporary resources created for this verification, under repository policy.

## Output

Provide a criterion-to-evidence table with pass, fail, or blocked for each
criterion, the tested revision, and any verification limits. Identify whether
this was author verification or independent verification. When the same agent
implements and checks the change, report author verification.

## Completion

Acceptance is verified only when the required criteria have passing evidence
for the submitted revision. An allowed exception needs its real authority and
scope recorded. Required independent approval remains a separate condition.
