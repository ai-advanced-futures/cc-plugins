# ADR-045: DPO Canonical Folder Naming with Optional Slug

**Status:** Accepted
**Date:** 2026-05-18
**Plugin:** mission-control
**Version:** 3.23.0
**Supersedes (partially):** ADR-030 Fix 2 ("canonicalize to dpo-N/ only")
**Related:** ADR-023, ADR-026, ADR-030

## Context

Long multi-mission engagements (15+ missions per repo) gravitate toward semantic-slug folder names for human navigation. ADR-030 Fix 2 canonicalized to `dpo-N/` only — leaving users with semantic-slug conventions silently outside lifecycle enforcement. Observed in one long engagement, missions 014–016 (10-week silent drift).

## Decision

Canonical DPO folder form is `dpo-N(-slug)?/`. Slug is optional, kebab-case `[a-z0-9]+(-[a-z0-9]+)*`, decorative (state machinery still keys on the DPO number).

The hook regex and all Python path consumers resolve via `lib/dpo_path_resolver.py` (single source of truth — no inline duplication).

## Invariants

- **I-5:** For any `dpo_n` within a mission, at most one folder matches `dpo-N(-slug)?/`.
- **I-6:** All path consumers (hook, lib helpers, migration script) resolve via `lib/dpo_path_resolver.py` — no inline regex duplication.

## Migration

`schema_version >= 3.23.0` gates the blocking side-effect of enforcement. The resolver itself accepts `dpo-N(-slug)?/` uniformly across schema versions. Legacy `dpoN-slug/` form (no hyphen before digit) is rejected everywhere because it lacks the anchor. Users with legacy folders migrate via `scripts/migrate_dpo_folders.py`.

In-flight missions with `schema_version < 3.23.0` continue under previous hook behavior — exactly as today. Zero forced migration.

## Rejected Alternatives

- **A1:** Regex accepts both `dpo-N/` AND `dpoN-slug/` — leaves two valid forms forever, violates "one canonical form" principle.
- **A2:** Slug in metadata file (`_label.txt`) — doesn't solve file-browser navigation.
- **A3:** Symlink bridge (`dpoN-slug/ → dpo-N/`) — operationally complex, double-write risk.

## Consequences

**Positive:** Engagement-enforcement now structurally extends to semantic-slug users. Path-construction logic centralized. Forward-compatible (existing canonical missions unchanged).

**Negative:** v3.14-v3.22 missions with stray `dpo-N-slug/` folders (rare in practice — one long engagement uses legacy form) now get enforcement under v3.23 hook code. Accepted as forward-compatible behavior change.

## References

- ADR-021 (DPO Lifecycle Pipeline)
- ADR-023 (Universal DPO Lifecycle Enforcement)
- ADR-026 (schema_version gating philosophy)
- ADR-030 (Lifecycle Dispatch Transparency — amended)
- Spec: `docs/superpowers/specs/2026-05-17-mc-execute-engagement-design.md`
