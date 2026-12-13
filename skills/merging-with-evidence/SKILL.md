---
name: merging-with-evidence
description: "Merge an authorized change only after checking current revision-bound approvals, required checks, and repository integration evidence, then verify that the merge landed. Use in the merge phase, when a reviewed change is ready and a user or repository policy asks for the merge. Review and fix rounds belong to reviewing-and-resolving-findings. Plan and release records after the merge belong to reconciling-delivery-and-release."
---

# Merge with evidence

Use this procedure for an authorized merge. If merge authority is absent, prepare
the evidence and request it before the merge action. Preserve repository policy
and the host's execution permissions; this skill supplies neither a bypass nor
permission to alter branch protection.

## Inputs

- The target change, source branch, and intended destination branch.
- Repository merge policy, required checks, approvals, and integration procedure.
- Current acceptance evidence and any authorized exceptions.

## Procedure

1. Read the current PR head and source branch tip from the hosting service. They
   must agree before proceeding. Resolve stale or unavailable reads without
   assuming a previous head remains current.
2. Read required check results for that exact head. Read actual review decisions,
   including later changes requests, and their reviewed revisions. Paginate when
   needed. Summaries in a PR body are claims to verify, not gate results.
3. Confirm complete acceptance evidence and policy-required approvals. Reuse
   evidence from another revision only through an explicit repository rule and
   its required verification. A self-review is not independent approval.
4. Perform the repository's required integration check against the destination.
   Record the base and head used. If updating the branch or resolving a conflict
   changes the head, refresh evidence and approvals under repository policy.
5. Treat missing required checks, pending results, tool failures, and unknown
   merge state as unresolved. An empty check list does not establish a pass.
   If policy explicitly requires no checks, record that policy and satisfy its
   remaining conditions. Do not use an administrative override, because it can bypass required gates.
6. Recheck the head and use the hosting service's supported expected-head guard
   when merging. If no equivalent protection is available, report the limitation
   and follow an explicitly approved repository procedure before proceeding.
7. Read any merge refusal before retrying. Refresh evidence when the head or
   gate state changes. A different merge method still requires the same gates.
   Verify the recorded merge result and destination commit after success.

## Output

Report the PR or change identifier, approved head, required gate evidence,
integration result, and merge commit. If blocked, name the unresolved condition.
Keep cleanup and deployment results separate from confirmation that the merge landed.

## Completion

The merge is complete only when the service confirms that the authorized change
landed. A queued merge, accepted request, or successful command alone is insufficient.
