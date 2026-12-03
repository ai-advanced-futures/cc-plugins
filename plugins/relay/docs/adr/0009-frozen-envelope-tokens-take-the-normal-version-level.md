---
status: accepted
date: 2026-12-03
---

# Four envelope tokens stay frozen, and a change to them takes the normal version level

`ROLE_DONE`, `BLOCKED: <reason>`, `NEEDS_DECISION: <question>`, and the capture
regex `^([A-Z][A-Z0-9_]*=.*|ROLE_DONE)$` are a public contract. Their exact byte
sequences stay pinned in `test_envelope_tokens.py`. A change to them takes the version
level of the marketplace rule, the same as each other change: a major only for a
substantial change to how the plugin is built and works in all its areas, a minor for
a significant change to the functionality of one area, and a patch for each other
change. There is no major-bump exception for these tokens. Supersedes ADR-0007.

## Context

These four are the entire boundary between free-text model output and deterministic
downstream parsing. The dispatcher scans the last 200 lines of stdout for the
envelope grammar; the watcher classifies a turn by matching the two sentinels against
its first non-empty line. Routing, retry and landing verification are ordinary code
that works on the parsed values, and all of it breaks silently if a token drifts.

ADR-0007 also said that a token change needs a major version bump. The marketplace
now gives each plugin change 1 level rule, and that rule has no exception for these
tokens (D-9874, 2026-12-03).

## Why

The byte pin is what protects the boundary: a drift fails the test, so no token can
change by accident. A forced major added no protection, because the change is already
deliberate when the test is changed. The author picks the level with the same test
as for each other change, and the CHANGELOG line tells a user who parses the tokens
what changed.

## Consequences

Per-role `output-tokens` remain free to vary, and `ROLE_RESULT` stays internal
driver-to-watcher plumbing. Only the four are frozen, so roles can evolve their own
vocabulary without touching the contract.

The two sentinels contain a colon and therefore deliberately do *not* match the
envelope regex; they are classified by a dedicated first-line branch. That asymmetry
is load-bearing and easy to "tidy" into a single unified matcher, which is why it is
written down here as well as in the contract doc.

`FILES_TOUCHED` is validated downstream with
`jq -e 'type == "array" and all(type == "string")'`, so a role emitting prose where
an array belongs fails loudly at the boundary rather than corrupting the coordinator's
view of what changed.
