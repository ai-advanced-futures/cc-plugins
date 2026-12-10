---
name: reconciling-delivery-and-release
description: Reconcile completed work with the authoritative plan and release evidence after implementation, merge, or deployment. Use to close delivery gaps or report what remains before release.
---

# Reconcile delivery and release

Match recorded progress to observed results. Run this procedure directly in one session or within a station's coordination rules.

## Inputs

Read the repository instructions for the authoritative plan, permitted writers, completion criteria, and deployment and release gates.
Use the work item's acceptance criteria, implementation references, review results, and available deployment evidence.
If a required source or permission is unavailable, identify the gap and continue only the independent checks.

## Procedure

1. Read the live work item, its parent, dependencies, and related delivery records. Use the configured store and supported commands.
   A board copy, old conversation, or historical roadmap does not prove live state.
2. Map each acceptance criterion to its implementation and verification evidence. Identify missing behavior, failed checks, and unresolved findings.
   Closing child items does not prove that the parent meets its own criteria.
3. Establish each delivery result separately:
   - Merged: identify the change on the configured target branch.
   - Deployed: identify the version or artifact made available in the configured environment, with the deployment result.
   - Released: check the repository's acceptance, approval, and health requirements for release.
   Use the repository's definitions when merge is also deployment. Downstream publication needs its own result, because it can fail after merge.
4. Compare those results with the recorded state. Propose or perform only transitions supported by evidence and existing authority.
   Respect claims, ownership, dependency guards, and approval rules, because a refused transition identifies a missing prerequisite or authority.
5. For an authorized update, use the configured writer and real actor. Supply actual approval evidence when required.
   Read back the returned state and run the store's required consistency checks. Report a refusal or unchanged state as such.
6. Keep incomplete criteria open. Record follow-ups in the configured destination when authorized, with the remaining behavior and evidence.
   A follow-up does not satisfy an unmet release criterion unless the applicable policy or an authorized decision permits it.

## Output and completion

Report the item identifiers, criterion evidence, and separate merge, deployment, and release results.
Include each requested transition, its returned state, its approval reference, and consistency check result.
Name outstanding work and the next action or decision. Keep credentials and claim tokens out of the report.

Reconciliation is complete when the report matches the observed artifacts and authoritative records, including unresolved gaps.
Delivery or release is complete only when its own criteria pass. Invented records, claims, approvals, dates, or results provide no completion evidence.
