---
name: preparing-changes-for-review
description: "Prepare an implementation for review by checking scope, affected callers, documentation, and the repository's required checks. Use after implementation and before a push or a review request, or when the author checks are missing or stale after a fix. This skill gives the author checks. verifying-acceptance runs the product against its criteria, and reviewing-and-resolving-findings judges the change."
---

# Prepare changes for review

Produce a reviewable change with evidence for its behavior and checks. This
procedure grants no authority to commit, push, open a PR, or change shared state.

## Inputs

- The intended behavior, acceptance criteria, and implementation diff.
- Repository instructions, review policy, and applicable architecture decisions.
- The comparison base and the supported validation commands for affected areas.

## Procedure

1. Identify the exact change and base. Separate unrelated work without discarding
   it. Check that implementation, tests, and documentation serve the stated scope.
2. Compare implemented behavior with the spec and public instructions. Exercise
   changed commands or examples when they make a behavioral claim. Check required
   metadata, registration, version, and changelog updates under repository policy.
3. Inspect affected consumers when changing a signature, data shape, protocol,
   or shared helper. Use repository tools to find callers and run their configured
   checks; checking the edited module alone may miss a broken caller. State the
   limits of searches that cannot find dynamic loading or external consumers.
4. For each defect fixed, search the affected area for the same failure pattern.
   Fix in-scope siblings or record their locations and disposition. Keep unrelated
   refactors separate, because they expand the review beyond the requested fix.
5. Run the required checks using the repository's supported commands. Include
   applicable type, lint, test, prompt, and packaging checks. Compare against the
   base when policy distinguishes existing defects from regressions; a failed
   baseline run is evidence of a limit, not permission to ignore the check.
6. Read the actual output and exit status. A tool error, skipped required test,
   or empty result does not prove success. Resolve failures within scope and
   repeat checks affected by a fix, plus any full rerun required by policy.
7. Inspect the final diff for accidental changes and check code/documentation
   coherence again when a fix changes behavior. Bind results to the final commit,
   or identify the uncommitted diff when the task stops before a commit.

## Output

Report the change scope, checked revision, commands and pass or failure output,
affected-consumer coverage, and unresolved findings or unavailable checks. Keep
secrets and private environment values out of the evidence.

## Completion

The change is ready for review when required preparation checks pass and the
evidence matches the submitted revision. Otherwise report what remains blocked.
Preparation does not replace acceptance verification or required independent review.
