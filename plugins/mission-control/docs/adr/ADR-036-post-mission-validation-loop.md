# ADR-036: Post-Mission Validation Loop

**Status:** Accepted
**Date:** 2026-04-27
**Authors:** LFA Engineering
**Context:** mission-control plugin — Design Handoff Optimizations (Gap 3)

---

## Context

Missions mark themselves `completed` but never formally ask: "Did this actually work?" Adoption,
satisfaction, and problem resolution go unmeasured. The synthesizer has all the context needed
to generate validation questions (completion_criterion, why_statement), but no mechanism existed
to surface them at a future session when results would be observable.

---

## Decision

After mission completion, `synthesizer-agent` writes `{mission_dir}/validation-needed.yaml`
with derived validation questions and a 14-day review window. `session-start.sh` scans the
last 5 mission directories at every session start and emits a non-blocking reminder when a
marker is overdue.

**`validation-needed.yaml` schema:**
```yaml
mission_id: <mission_id>
validate_by: <today + 14 days, YYYY-MM-DD>
questions:
  - "<derived from completion_criterion>"
  - "<derived from why_statement>"
  - "Were there unexpected side effects from these mission outcomes?"
generated_from: mission-summary.md
status: pending     # pending | resolved
```

**session-start.sh detection:** Loops through last 5 `.mission-NNN/` directories. For any
`validation-needed.yaml` with `status: pending` and `validate_by < today`, emits:
`⚠️  {mission_name} validation overdue (due: {validate_by}). Review mission-summary.md Open
Validation Questions.`

---

## Alternatives Rejected

- **PostStop hook** — fires immediately at mission end; user has no time to observe results.
- **New scheduled agent** — requires external scheduling infrastructure not available in all
  environments.
- **Synthesizer blocks until validated** — violates mission completion semantics.
- **New hooks.json entry** — unnecessary; session-start.sh already scans `.mission-NNN/`
  directories and is the natural observation point.

---

## Consequences

- New canonical file path in `.mission-NNN/` — registered in ADR-008.
- `validation-needed.yaml` written by synthesizer only; read by session-start.sh.
- session-start.sh complexity increases marginally; existing mission detection logic must not
  be broken.
- Cross-reference: ADR-015 update (synthesizer extensions).
