# ADR-064 — The `mission_control_integration` block's required fields are declarative, and now say so

**Superseded in part by:** ADR-072. The lifecycle agent and the wave orchestrator are deleted; the session starts every agent. This record stays as written.
**Status:** Accepted
**Date:** 2026-08-24
**Supersedes:** nothing. Corrects a claim made by ADR-002 §Decision 6 (line 194).

## Context

Thirty-two plugins declare a `mission_control_integration` (MCI) block in their
`release.json`. Twenty declare `yolo_safe: true`. Every one of those
declarations is documentation: mission-control reads none of the five REQUIRED
fields to make a runtime decision.

The block is not wholly inert, and this ADR must say so precisely or it repeats
the error it exists to correct. One OPTIONAL key IS enforced —
`handoff_contract.required_fields`, read at dispatch time by
`agents/orchestrator.md`'s "Validate Handoff Contracts" step via `lib/handoff_contract_validator.py`, which
halts the mission on FAIL in automated mode. Four plugins declare it. Everything
below concerns the required five.

Three separate facts, each grounded in code rather than in the standard:

**`done_signal` reaches no decision.** `lib/plugin_manifest_reader.py` parses it
into a `PluginIntegrationConfig` field. That dataclass has no production caller.
The live completion contract is the literal `DONE: <plugin>` line an agent
prints and the orchestrator observes in its output.

**`yolo_safe` in `release.json` reaches no decision either.** The value that
does comes from the **DPO descriptor**: `wave-orchestrator.md` puts it in the
`dpo-lifecycle-agent` dispatch context, and that agent turns it into
`--yolo-safe` on `lifecycle_runner.py`. Two separate decisions consume it, and
conflating them is easy — `lifecycle_runner.py` suppresses the simulate
CHECKPOINT, while `risk_policy.compute_risk_policy` computes `run_simulate`,
which decides whether the simulate STAGE runs at all. Neither reads
`release.json`. The manifest copy is never consulted; the two have the same name
and no connection.

**The reader could not have worked if it had been called.** It built
`<plugin>/release.json`. Every manifest in this repo lives at
`<plugin>/.claude-plugin/release.json` — 0 of 36 at the path it used. A missing
file returns `None`, the same answer as "declares no MCI block", so a caller
would have been told, silently and uniformly, that no plugin in the repo
integrates with mission-control.

That last one survived because the module's own tests wrote their fixture to
`<plugin>/release.json` — the same wrong path the reader assumed. The tests did
not miss the defect; they encoded it, and stayed green for as long as it lived.
A test that supplies its own input cannot discover that the real input lives
somewhere else.

Meanwhile two documents told readers the opposite.
The source repo's integration standard listed the reader under
Reference Implementations as "how the block is consumed", and
`agents/orchestrator.md` instructed the orchestrator to "use
`plugin_manifest_reader.py` to read plugin `release.json` at dispatch time".

## Decision

**Keep the block declarative. Do not wire it. Make the one checkable claim
checked, and stop the documents from claiming more than that.**

1. **`done_signal` becomes checkable, as a test rather than a gate.**
   `tests/unit/test_release_json_mci_contract.py` derives its subject set by
   globbing every `release.json`, and asserts that a plugin declaring
   `supports_automated_mode: true` carries the literal it declares **on a line
   of its own** in a dispatched file. Describing or forbidding the signal does
   not count. Twenty-nine of thirty pass; `architecture` emits from a numbered
   list item and is pinned in `KNOWN_NON_BARE_EMITTERS` with the file, line and
   reason, all three of which are checked. The test changes no behaviour and can
   only refuse a future declaration that describes nothing.

2. **The search is scoped to `agents/`, `commands/`, `skills/`.** That scoping
   is the assertion, not an optimisation. Across all `.md`, a plugin that emits
   nothing would pass because `DONE: <plugin>` appears in an ADR describing the contract it
   deliberately does not implement. Only dispatched files can emit.

3. **Two exemption sets, both pinned, and disjoint.** `agentic-sdlc` and one other
   plugin declare `supports_automated_mode: false` and correctly emit
   nothing; because the check keys off that flag, flipping it would silently buy
   an exemption, so the set is derived from disk and compared against a pin.
   `KNOWN_NON_BARE_EMITTERS` holds plugins that emit without a bare line, each
   citing a file and line that must still hold the signal and must still not be
   bare. A plugin in both sets would be checked by nothing, so they are asserted
   disjoint.

4. **`yolo_safe` stays declarative and gets a precise definition.** It means
   the plugin bypasses `AskUserQuestion` under automated dispatch, and nothing
   more. It does not assert that a command terminates or returns.

5. **The reader is repaired, not deleted, and labelled.** It now resolves the
   canonical path and is tested against real plugins on disk, including a total
   check that no plugin declaring a block is unreadable. Its docstring states
   it has no production caller.

## Why not wire it

Wiring is the dangerous direction. Twenty plugins declare `yolo_safe: true`
under a definition nothing has ever enforced; making it a live gate would turn
twenty untested assertions into dispatch behaviour in a single commit. None was
written expecting enforcement. A guard added after the fact refuses things
nobody checked.

There is also nothing to wire it *to* that would be honest. No field in this
schema can express "this command terminates and that one does not" — the
property a dispatcher would actually need. Another plugin of the source repo
models it separately with `terminating_commands` / `non_terminating_commands`. If the repo ever wires
anything here, that shape is the candidate, and it needs its own design.

## Consequences

- A new plugin cannot declare automated dispatch and forget to emit its signal.
- The two false "this is consumed" claims are corrected at their source.
- Twenty-one of thirty-two MCI blocks carry keys outside the required five
  (`handoff_file`, `capabilities`, `checkpoint_signal`, and others). With the
  single exception of `handoff_contract`, nothing validates them, and no schema
  restricts which may appear. This ADR does not change that; it is recorded
  here so the next reader does not mistake presence for enforcement — nor read
  the required five's inertness as covering the whole block.
- Deleting the reader outright remains available and is a smaller change now
  that its status is documented in one place.
