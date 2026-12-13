---
name: reviewing-and-resolving-findings
description: "Review a change against repository policy, resolve evidenced findings, and repeat the required review after fixes until blocking findings are cleared or work is blocked. Use in the review phase, when a prepared change needs a review, when review findings need fixes, or when a new revision needs a recheck. The author checks before the review belong to preparing-changes-for-review."
---

# Review and resolve findings

Apply the repository's review bar and fix-round policy. Reviewing a change does
not grant authority to post a review, approve a PR, or merge it.

## Inputs

- The change, its exact revision and base, and its intended behavior.
- The review contract, applicable decisions, and required reviewers or approvals.
- Check results and acceptance evidence for the same revision.

## Procedure

1. Read the review policy before evaluating findings. Identify the required
   design, correctness, security, deterministic quality, and acceptance checks.
   These can be separate passes within one session where policy permits.
2. Inspect the diff and relevant callers. Verify each finding against code,
   accepted decisions, or observed output. Name the reachable trigger and wrong
   result; a preference or an unverified report does not establish a defect.
3. Apply the repository's severity and blocking rules. Distinguish review
   findings from results owned by deterministic gates. Keep both available to
   the delivery decision without claiming that a review replaces a required gate.
4. Record each finding with evidence, location, severity, and disposition.
   Ground recommendations in applicable conventions and decisions; surface a
   conflict rather than silently introducing a replacement convention.
5. Fix findings within the authorized scope according to the repository's round
   policy, including non-blocking findings when that policy requires them. Check
   for sibling defects. Record disputed or deferred findings with reasons.
6. After fixes, run affected checks and the review passes required for the new
   revision. A fix is not the final evidence of correctness. A missing review or
   failed review tool cannot count as a clean verdict. Stop an unproductive loop
   to report its concrete blocker instead of repeating unchanged attempts.
7. When no blocking finding remains, record required follow-ups in the permitted
   location. Creating external issues still requires task authority. Preserve
   earlier verdicts with their revisions and identify the final reviewed head.

## Output

Report the reviewed revision, findings and dispositions, check evidence, remaining
follow-ups, and approval status. Label a review performed by the implementing
agent as self-review. Separate passes by the author still use the same reviewer.

## Completion

Review is complete when policy-required passes cover the final revision and
blocking findings are resolved. If independent approval is required, obtain the
actual approval or report it pending, because self-review supplies no independent evidence.
