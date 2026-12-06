# ADR-049: Bilateral Cross-Plugin Handoff Lockstep (v3.24.1)

**Status:** Accepted
**Date:** 2026-05-26
**Author:** Luis F. Amadeo
**Supersedes:** None
**Related:** ADR-046 (synthesis-discipline stage), ADR-007 of grounded-synthesis (mission-control integration declaration)

---

## Context

v3.24.0 shipped the synthesis-discipline lifecycle stage (ADR-046), which dispatches grounded-synthesis as a sub-step and reads its `handoff.json`. grounded-synthesis ADR-007 declared a bilateral-lockstep obligation:

> "Mission-control side obligation: PR-3 (mission-control v3.24.0) MUST add a mirror doc-contract test referencing the canonical values from this side's `expected_mc_integration` fixture. PR-3 cannot merge without it."

The PR-3 mirror test (`tests/integration/test_synthesis_discipline_e2e.py::TestGroundedSynthesisHandoffFixture::test_fixture_carries_adr_005_required_keys`) was shipped but it asserted a **fabricated** schema that diverges from grounded-synthesis's actual writer schema (`lib/handoff_schema.py`, ADR-005):

| Field | MC v3.24.0 fixture expected | grounded-synthesis actually writes |
|---|---|---|
| `schema_version` | `"0.3.0"` | `"1"` (per ADR-005/ADR-007: unchanged in v0.3.0) |
| `output_dir` (top-level) | required | NOT EMITTED |
| `gap_report_path` (top-level) | required | NOT EMITTED — gs writes `outputs.gap_report_path` |
| `draft_audited` (top-level) | required | NOT EMITTED |
| `summary.facts_grounded` | required | NOT EMITTED — gs writes `summary.facts_present` |
| `summary.coverage_percent` | required | NOT EMITTED |

The drift was invisible because each side tested its own code in isolation; neither side ran the OTHER side's writer/validator over the contract surface. Additionally, the v3.24.0 dispatcher (`lib/synthesis_discipline_dispatcher.py`) passed `"key_facts_per_source": {}` (empty dict) where grounded-synthesis's orchestrator expects an integer — a separate runtime bug that would have crashed gs's Step 3 fact-count clamping had MC actually dispatched gs in production.

## Decision

Promote the writer-defined contract to the single source of truth, enforced bilaterally in code:

1. **Replace the MC fixture** (`tests/fixtures/grounded-synthesis-handoff-v0.3.0.json`) with a shape that mirrors grounded-synthesis's `lib/handoff_schema.py` exactly. Update top-level keys (`session_id`, `plugin`, `version`, `schema_version: "1"`, `invocation`, `outputs`, `summary`, `status`) and `summary` sub-keys (`facts_present` not `facts_grounded`; add `sources_analyzed`, `sources_skipped`; drop `coverage_percent`).

2. **Add `TestBilateralHandoffLockstep`** (3 tests in `tests/unit/test_bilateral_handoff_lockstep.py` — NOT `tests/integration/` per the CI-discoverability constraint below) that:
   - Import grounded-synthesis's `validate_handoff` by absolute path and run it against MC's fixture (writer-defined-contract gate).
   - Assert MC's fixture top-level keys equal grounded-synthesis's `sample_handoff.json` keys (field-name parity).
   - Assert `summary` sub-keys match (sub-object field-name parity).

3. **Fix the dispatcher**: omit `key_facts_per_source` from the dispatch context (gs falls back to its documented default 12 per `grounded-synthesis-orchestrator.md` Dispatch Parameters). Future callers MAY pass a positive int in `[8, 20]` per gs's `FACTS_PER_SOURCE_BOUNDS`. Add `TestDispatchContextKeyFactsType` to enforce: if present, must be int in [8, 20]; otherwise must be omitted.

4. **Update the dispatcher doc-contract** (`test_doc_contracts.py::test_3_grounded_synthesis_dispatch_context_fields`) to (a) remove `key_facts_per_source` from required dispatch keys, (b) assert the dict-key form is NOT present, (c) assert the source references ADR-049.

5. **Allowlist the agent-prose change** (`agents/synthesis-discipline-stage-agent.md`) — Step 3d's reference fix is docs-only (still dispatches the same orchestrator, still reads handoff from the same path, still calls the same routing function). Add to `.schema-version-allowlist` with justification.

## Why import gs's validator instead of duplicating the schema

Three alternatives were considered:

- **A1:** Copy gs's `handoff_schema.py` into MC's `lib/` as a synced fixture. Rejected — copies drift, and the whole point of this ADR is to prevent drift.
- **A2:** Add MC's `tests/integration/test_synthesis_discipline_e2e.py` to gs's `tests/integration/`. Rejected — that inverts the dependency direction; gs is the writer (lower-level plugin) and should not depend on MC (higher-level orchestrator).
- **A3:** Have gs ship a thin `scripts/validate_handoff.py` CLI and have MC call it via `subprocess.run`, parsing stdout JSON. This is the established cross-plugin pattern per ADR-047 (which states "ZERO cross-plugin Python imports" for the harness-promotion-map contract). Considered and **rejected for the test-time use case** — see "Scope boundary vs ADR-047" below. The subprocess pattern is correct for runtime production code where process isolation matters; the importlib pattern is correct for test-time contract enforcement where in-process speed matters and process isolation adds overhead without benefit.

The chosen approach (import gs's `validate_handoff` by absolute path in MC's tests) keeps gs as the single source of truth, requires no code copying, and surfaces drift the next time either side changes its end of the contract.

## Scope boundary vs ADR-047

ADR-047 (not ported, ADR-066) declared **"ZERO cross-plugin Python imports"** for the promotion-map contract — MC invoked the CLI of a harness plugin via `subprocess.run` and parsed stdout JSON. This ADR introduces cross-plugin `importlib.util` imports of grounded-synthesis's `validate_handoff()` in MC's test suite. The two patterns are **complementary, not contradictory**:

| Pattern | Where | Why |
|---|---|---|
| ADR-047 subprocess isolation | Runtime production code (a promotion client, not ported) | Process isolation prevents transitive-import failures from cascading into MC at request time; language-neutral (gs could be replaced with a Go/Rust binary); honors the dispatch-time fault-isolation contract |
| ADR-049 importlib import | Test-time contract enforcement (`tests/unit/test_bilateral_handoff_lockstep.py`) | In-process speed (sub-10ms vs subprocess startup ~50-100ms × N tests); access to the writer's actual Python validator with full schema error messages; save-and-restore `sys.modules` prevents pollution of downstream MC tests |

**The scope rule:** "ZERO cross-plugin Python imports" applies to production code in `lib/` and `agents/`. Test-time contract enforcement via `importlib.util` is explicitly permitted in `tests/` when it enforces a writer-defined schema contract, provided the save-and-restore `sys.modules` pattern in `_import_gs_validator` is used to prevent test pollution.

If a future contributor wants to enforce a similar contract at runtime (not test-time), they should follow ADR-047's subprocess pattern, not extend the ADR-049 pattern into `lib/`.

## Why save-and-restore sys.modules in `_import_gs_validator`

When MC's full test suite runs, other tests have already imported MC's `lib` package onto `sys.path` / `sys.modules`. A naïve `sys.path.insert(0, gs_plugin_root) + from lib.handoff_schema import ...` would still resolve `lib.jsonschema_utils` to MC's `lib/` (where the module doesn't exist) due to the cached `lib` parent in `sys.modules`.

The fix uses `importlib.util.spec_from_file_location` to load gs's `lib` package by absolute path, temporarily registers it under the canonical `lib` name, imports `handoff_schema`, and restores MC's `lib` state in a `finally` block. This isolates the cross-plugin import without polluting downstream tests.

## Consequences

**Positive:**
- Drift between the two sides is now caught by `TestBilateralHandoffLockstep` in MC's CI on every PR.
- The v3.24.0 fabricated-schema bug and the `key_facts_per_source: {}` runtime bug are both gated against regression by 4 new tests + 1 updated doc-contract test.
- The writer (grounded-synthesis) remains the single source of truth — MC reads gs's actual schema, not a prose summary of it.
- The pattern generalizes: any future MC sub-step that reads another plugin's handoff can adopt the same `_import_writer_validator` + dual-fixture-comparison pattern.

**Negative:**
- MC tests now have a soft dependency on gs being present in the sibling `plugins/grounded-synthesis/` directory. In CI this is always true (both plugins live in the same monorepo). For local development, running MC tests requires the gs plugin to exist on disk; otherwise `TestBilateralHandoffLockstep` fails with a clear ImportError.
- Cross-plugin import via `importlib.util` is more complex than a plain `from lib.X import Y`. The `_import_gs_validator` helper isolates the complexity to one method and documents it inline.

## Anti-Pattern Established

Going forward: **never invent a fixture for an external plugin's writer contract.** When MC reads another plugin's output, MC's fixture/tests MUST validate against the other plugin's actual writer (Python validator, JSON Schema, or canonical sample fixture). If the other plugin doesn't expose a validator, the fix is to ship one — not to write a parallel schema on the reader side.

## Lockstep with grounded-synthesis

grounded-synthesis is NOT bumped by this PR. The fix is entirely on the MC side: MC was reading the contract wrong; gs's `handoff_schema.py` was already correct. If gs ever bumps its handoff schema (`schema_version` from `"1"` to `"2"`), `TestBilateralHandoffLockstep::test_mc_fixture_validates_against_grounded_synthesis_schema` will fail in MC's CI on the next PR that touches either side — surfacing the migration need at the moment of drift, not months later.

## Rejected Alternatives

- **B1:** Bump grounded-synthesis to v0.3.1 with a `handoff_schema_v2.py` that matches MC's fabricated schema. Rejected — the fabricated schema is worse than the writer schema (it loses `session_id`, `invocation`, `outputs.session_dir`, `version`, etc. that downstream debugging needs).
- **B2:** Defer the lockstep test to a separate PR. Rejected per ADR-007: gs's ADR-007 explicitly required this in PR-3; the obligation is now overdue, and the fix is small enough to ship with the bug fixes it enforces.

## Test Coverage Summary

| Test | File | What it gates |
|---|---|---|
| `test_mc_fixture_validates_against_grounded_synthesis_schema` | tests/unit/test_bilateral_handoff_lockstep.py | MC fixture must pass gs's own validate_handoff() |
| `test_mc_fixture_uses_real_grounded_synthesis_field_names` | tests/unit/test_bilateral_handoff_lockstep.py | MC fixture top-level keys == gs sample_handoff.json keys |
| `test_mc_fixture_summary_field_names_match_grounded_synthesis` | tests/unit/test_bilateral_handoff_lockstep.py | MC fixture summary sub-keys == gs sample summary sub-keys |
| `test_key_facts_per_source_is_omitted_or_valid_int` | tests/unit/test_synthesis_discipline_dispatcher.py | Dispatcher's key_facts_per_source must be omitted or int in [8,20], never empty dict |
| `test_3_grounded_synthesis_dispatch_context_fields` (updated) | tests/unit/test_doc_contracts.py | Dispatcher source must NOT add key_facts_per_source dict key AND must reference ADR-049 |
| `test_3b_dispatcher_docstring_matches_dict_literal` | tests/unit/test_doc_contracts.py | AST-walks build_dispatch_context — docstring `contains:` list MUST equal dict literal keys (prose↔Python lockstep per CLAUDE.md Critical Rule #4) |
| `test_3c_bilateral_lockstep_tests_discoverable_by_ci` | tests/unit/test_doc_contracts.py | The bilateral lockstep class must live in tests/unit/ (CI only runs tests/unit/ — tests in tests/integration/ silently skipped) |

## CI Discoverability — Critical Lesson from Pre-PR /simplify Pass

The first draft of v3.24.1 placed `TestBilateralHandoffLockstep` in
`tests/integration/test_synthesis_discipline_e2e.py`. The /simplify pre-PR
pass (Angle A — line-by-line) caught that `.github/workflows/plugin-tests.yml`
only runs `pytest tests/unit -q`, so the bilateral lockstep tests would
have NEVER executed in CI. This is the **same shipping gap** that caused
the v3.24.0 fabricated-fixture bug — the original `TestGroundedSynthesisHandoffFixture`
also lived in tests/integration/.

Fix: lockstep tests moved to `tests/unit/test_bilateral_handoff_lockstep.py`.
Anti-regression: `test_3c_bilateral_lockstep_tests_discoverable_by_ci`
greps `tests/unit/test_*.py` for the class definition and fails if the
class is moved back to tests/integration/.

**Generalizable lesson:** when a test enforces a cross-plugin or cross-file
invariant, verify CI's pytest invocation actually discovers it. The
plugin's `release.json::test` field may say one thing while the CI workflow
runs a narrower glob. The discovery gap is invisible at the source level
because pytest happily collects integration tests when invoked locally
via `uv run pytest tests/`.
