---
name: delivering-work
description: "Carry an authorized development task through requirements, planning, specification, implementation, review, and release in one session, and choose the next phase from existing evidence. Use when a user asks to deliver, build, or finish a task end to end, to resume unfinished delivery work, or when repository instructions route standalone work here. For one bounded assignment, use the skill of that phase alone."
---

# Delivering work

Complete the requested outcome through the applicable delivery phases. Run the work directly in the current session.
Delegation is optional when authorized; this procedure requires no orchestrator, message service, or particular agent runtime.

## Establish the delivery context

Read the repository instructions and their delivery policy before edits. Record the requested outcome and authorized stopping point.
Use the repository's actual requirements, roadmap, spec, review, and release sources; distinguish live records from historical copies.
Inspect the branch, worktree, existing changes, relevant open work, and current claims before starting new work.
Create an isolated worktree and feature branch when the repository requires them. Preserve unrelated and unpublished work.

Read [the evidence contract](references/evidence.md) when establishing or resuming the work record.
Reuse an existing plan or work record; otherwise keep a short record in the repository's permitted location.
An unregistered local plan is not a roadmap item or an approved state transition.

## Choose the next phase

Use the first applicable row whose completion evidence is missing or stale. Read only the needed skills.
Read the linked skill of that row in full before the work of its phase, and follow it.
A row points to the procedure and does not replace it. Name each skill that you read in the work record.
The linked skills are siblings in this collection. If a required skill is absent, report its name and the affected step.
Use another supported procedure only when it satisfies the same contract and the repository permits it.

| When | Procedure | Evidence needed to continue |
| --- | --- | --- |
| Requirements or planning evidence are missing, unclear, or changed | [planning-traceable-work](../planning-traceable-work/SKILL.md) | Requirements and work slices with criteria, dependencies, and traces |
| A design or implementation decision lacks an answer | [grounding-decisions](../grounding-decisions/SKILL.md) | Sourced decision, stated inference, or a real unresolved question |
| A technical unknown prevents a sound spec | [proving-technical-assumptions](../proving-technical-assumptions/SKILL.md) | Existing proof or a bounded experiment with results and limits |
| The change needs an implementation contract | [specifying-work](../specifying-work/SKILL.md) | Spec with behavior, boundaries, criterion checks, and resolved prerequisites |
| Domain terms, architecture, or code layout change | [maintaining-design-context](../maintaining-design-context/SKILL.md) | Applicable decisions and supported updates to affected records |
| Implementation needs work, or author checks are missing or stale | Implement or fix the agreed scope as needed, then [preparing-changes-for-review](../preparing-changes-for-review/SKILL.md) | Changed artifacts and applicable author checks |
| Acceptance behavior lacks current evidence | [verifying-acceptance](../verifying-acceptance/SKILL.md) | Criterion-to-result evidence for the checked version |
| The change needs evaluation or a fix round | [reviewing-and-resolving-findings](../reviewing-and-resolving-findings/SKILL.md) | Current findings, required reviews, and tracked follow-ups |
| Merge is in scope and its prerequisites are satisfied | [merging-with-evidence](../merging-with-evidence/SKILL.md) | Confirmed merge of the checked commit under repository gates |
| Delivery records or release remain to be verified | [reconciling-delivery-and-release](../reconciling-delivery-and-release/SKILL.md) | Actual delivery, deployment, and release results, reported separately |
| Work produced reusable knowledge | [capturing-validated-learning](../capturing-validated-learning/SKILL.md) | Sourced learning saved through the supported writer, or pending capture |

For a bounded fix, use its reproduction and acceptance criteria rather than invent a new product initiative.
Use a change plan containing scope, behavior, and checks when policy permits it; retain a separate spec or spec merge when required.
Use [running-isolated-probes](../running-isolated-probes/SKILL.md) for experiments or live checks with child processes or sensitive inputs.

## Continue, revisit, or stop

Carry out each authorized phase without asking for ceremonial confirmation. Existing user decisions remain valid within their scope.
Ask the user directly for missing decisions in standalone work. A station caller retains its existing question route and assigned boundaries.
Do not interpret a skill invocation as permission to merge, publish, change credentials, or take another actor's work.

A changed requirement returns to planning or specification. A failed check returns to implementation or investigation.
A new code version requires refreshed affected verification and review. Apply only the repository's documented evidence-reuse exceptions.
Stop a repeated failing loop at the repository's limit; otherwise surface the cause when another identical attempt cannot add evidence.
Continue independent authorized work when one dependency is blocked. Record what cannot proceed and why.

At the requested stopping point, report artifacts, checks, unresolved work, and actual delivery state.
Distinguish implementation complete, review pending, merged, deployed, and released. Clean up only after proving the work is preserved.
