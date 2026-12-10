# Delivery evidence and resumption

Keep one work record with the existing task artifacts. Update it at phase transitions and before a handoff or context reset.
Link to evidence rather than copy entire logs or source documents.

Record:

- Outcome, scope, acceptance criteria, and the user's authorized stopping point.
- Requirement, roadmap, spec, branch, and PR references that actually exist.
- Current phase, checked commit or artifact version, and uncommitted changes when applicable.
- Decisions and their sources; distinguish explicit decisions, inferences, and unresolved questions.
- Checks with commands, exit results, relevant output, criterion mapping, and limitations.
- Required review and approval evidence, including who performed it and which version it covers.
- Blockers, remaining work, follow-up targets, and the next executable action.
- Separate implementation, merge, deployment, and release observations.

Keep credentials, claim tokens, private machine paths, and raw sensitive output out of shared records.
Use the repository's private storage rules for session-only working details.

## Three kinds of proof

Concept proof resolves a technical unknown through a source or experiment. Ordinary changes can state why none is needed.
Process proof connects requirements, specs, decisions, checks, and required reviews.
Product proof records observed user behavior against acceptance criteria on the checked version.
Tests and code inspection support these proofs; a required user-path check supplies separate evidence of actual use.

## Resume from current state

Read the work record, then verify the actual branch, files, remote state, and live work ownership.
A conversation summary or a previous success does not establish their current state.
Recover an existing local branch before considering a remote copy; it can contain unpublished commits.
If neither exists, report the missing work rather than create a replacement from the default branch and claim recovery.

Compare inputs and code versions with recorded evidence. Repeat the affected phases when the evidence is stale.
Preserve unresolved items when advancing the record, because a completed parent label can hide unfinished criteria.
A failed or unavailable state write remains pending until a supported read confirms the result.
