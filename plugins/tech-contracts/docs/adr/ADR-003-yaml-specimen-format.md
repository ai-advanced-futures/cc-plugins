# ADR-003: YAML Specimen Format and Serializer Architecture

**Date:** 2026-05-20
**Status:** Accepted
**Attribution:** JustKeenAI Agentic Pricing Framework v2.1 (2026-05-13)
**Charter:** the agentic-pricing charter v1.0.0 (shipped in `plugins/pricing`)

## Context

Charter sub-spec 2 required landing canonical specimen clauses for 6 pricing
patterns (P3/P4/P9/P12/P12-Light/P15) as machine-readable, schema-validated
artifacts. Two format candidates were evaluated.

## Decision

**Pure YAML with multiline block scalars for prose fields.** Each specimen is
`yaml.safe_load()`'d into a Pydantic v2 strict-mode dataclass that mirrors the
Charter `clause-package.schema.json` per-clause shape. Schema violations fail at
load time with line:col precision. Round 2 of spec refinement added Gate 7 (field-
order pin) to catch silent Pydantic-vs-Charter property-order drift.

## Alternatives Considered

**Markdown hybrid** (frontmatter + fenced YAML blocks under named headings + HTML
audience fences): Rejected. Requires a custom parser that grammar-matches headings
and code-fence positions. Both are positions an LLM or human can perturb without
breaking rendering but breaking parsing — high drift risk.

**JSON sidecar pattern** (separate .json per specimen alongside a .md): Rejected.
Fragments source-of-truth across two files per pattern; forces engineers to keep
them in sync manually.

## Consequences

- Future legal-team contributors edit YAML (mitigated by IDE YAML schema support).
- No LLM in the serialization path — pure deterministic Python.
- Schema sha256 pin couples tech-contracts to a specific Charter schema revision;
  `scripts/bootstrap_clause_package_schema_hash.py` manages re-pinning.
- Seven pytest gates enforce correctness automatically; CI must show all 7 green.

## Per-Field Audience Convention

Charter envelope declares `audience: "mixed"` — per-clause YAML omits `audience`
entirely (Charter schema has `additionalProperties: false` on per-clause objects).

Convention for downstream consumers:
- `jurisdiction_notes`: INTERNAL-ONLY. Must NOT be rendered in customer-facing PDFs,
  emails, or public pages.
- `redline_or_baseline` and `title`: CUSTOMER-FACING. Vocabulary-linted at Gate 4.
- Structured fields (`clause_id`, `pattern_id`, `graduated_remedy_schedule`): NEUTRAL.

Schema does NOT enforce this. Consumers honor it by convention. Heavier per-field
audience metadata is deferred to a future Charter revision.

## Hermetic Namespace for `clause-library/agentic-pricing/`

The new subdirectory is NOT consumed by `scripts/clause_validator.py`'s
`load_clause_library()` (`VALID_CONTRACT_TYPES` excludes it). Future engineers
MUST NOT add `"agentic-pricing"` to that whitelist — the YAML files would silently
return zero clauses through the markdown regex parser.

## Two-Parser Pattern (Not a Duplication)

`scripts/clause_validator.py` parses **markdown** under `clause-library/{saas,...}/`
for the existing review/draft/redline agents. `scripts/clause_package_serializer.py`
parses **YAML** under `clause-library/agentic-pricing/` for the Charter §8 handoff
schema. The two parsers operate on disjoint subdirectories with disjoint file formats
and serve disjoint consumers. In v2.2.0 the serializer is invoked only via CLI and the
test suite; no tech-contracts agent imports it directly. Runtime agent integration is
deferred to sub-spec 8.

## `.charter-conforms` File Format

Format: `<schema-name>: <role>` per line; role ∈ {produces, consumes}; comments
via `#`. Only schemas this plugin actually emits or validates at the test surface
are listed. Format is anchored by `tests/unit/test_charter_conforms_format.py`.
Full federation-graph builder (parsing across all plugins) is deferred to sub-spec 8.

## Cross-Plugin Pattern Catalogue Source of Truth

`plugins/pricing/schemas/agentic-pricing/pattern_catalogue.yaml` is the canonical
source for pattern_id enum membership. tech-contracts keeps a byte copy in its own
`schemas/` folder (ADR-004 decision 4) and pins its sha256 (Gate 2 + Gate 3). A test
compares the copy with the pricing file, so drift fails the tech-contracts suite.
