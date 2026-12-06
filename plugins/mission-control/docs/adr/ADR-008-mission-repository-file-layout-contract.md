# ADR-008: Mission Repository File Layout Contract

**Status:** Accepted
**Date:** 2026-03-17
**Deciders:** LFA team
**Supersedes:** N/A (first formal layout standard)

---

## Context

mission-control creates and manages files across two root-level hidden directories in any repository where it operates:

- `.mission-control/` — cross-mission configuration and transient state
- `.mission-NNN/` — per-mission artifacts (one directory per mission)

Prior to v3.2.0, no canonical standard documented which files belong in which directory, what naming conventions apply, which fields are required, or what constitutes malformed state. The absence of this standard caused several classes of real bugs:

1. **Misplaced mission-specific files** — `execution-state.yaml`, `discovery-*.yaml`, `MISSION-LEDGER.md`, and `dpo-anchors.yaml` were occasionally written to `.mission-control/` instead of the per-mission directory. Introduced by path bugs in `orchestrator.md` (8 occurrences, corrected in PR #155).

2. **Activity-phrased directory names** — Early versions of mission-control allowed directory names like `.mission-reviewing-contracts/` or `.mission-fix-auth-bug/`. The v3.1.0 pre-flight improvements introduced outcome-phrasing validation for goals, but the naming convention for directories was never formally specified.

3. **No authoritative reference for tooling** — The `/mission-control:cleanup` command (ADR-009 companion) requires a machine-verifiable definition of correct vs malformed state. Without this ADR, any such tool would encode tribal knowledge rather than a documented standard.

4. **Deprecated fields** — `pre-flight.yaml` accumulated deprecated keys (`quick_mode`, `execution_mode`) from pre-v3.1.0 that no agent reads but none cleaned up.

This ADR defines the canonical file layout contract. It is the normative reference for:
- The `/mission-control:cleanup` command and its `cleanup_missions.py` scanner
- `assert_mission_path()` (implemented in `lib/dpo_plan_validator.py`, v3.2.0)
- Future migration tooling and health checks

---

## Decision

### Root-Level Directory Structure

```
{repo-root}/
├── .mission-control/          # Cross-mission state only — see §1
├── .mission-001/              # Per-mission artifacts — see §2
├── .mission-002/
├── ...
└── .mission-archive/          # Cleanup writes here — see §3
```

---

### §1 — `.mission-control/` (Cross-Mission Directory)

**Purpose:** Stores configuration and transient state that spans all missions in this repository.

**Allowed files:**

| File | Type | Written by | Description |
|------|------|------------|-------------|
| `user-preferences.yaml` | Persistent | orchestrator | User-level settings for this repo |
| `installed_plugins.json` | Persistent | orchestrator | Plugin registry for DPO dispatch |
| `pre-flight.yaml` | Persistent | pre-flight agent | Last pre-flight run — goal, WHY, SMART criterion |
| `SESSION-HANDOFF.md` | Transient | orchestrator | Session context bridge — consumed at session start |
| `RESUME.md` | Transient | orchestrator | Resume instructions — consumed at session start |

**Invariant:** No mission-specific files may be written here. Mission-specific files are:

> `execution-state.yaml`, `discovery-*.yaml`, `MISSION-LEDGER.md`, `dpo-anchors.yaml`, `{plugin}-handoff.json`

The `assert_mission_path()` guard (introduced in `lib/dpo_plan_validator.py`, v3.2.0) enforces this invariant at write time by verifying that any file path passed to it resolves inside the current mission directory — not `.mission-control/`.

**Deprecated fields (pre-v3.1.0):**

The following `pre-flight.yaml` keys were removed in v3.1.0 and should be treated as malformed state if encountered:
- `quick_mode` — Quick Execution mode was removed; always Structured DPO
- `execution_mode` — replaced by WHY + SMART criterion fields

---

### §2 — `.mission-NNN/` (Per-Mission Directory)

#### Naming Convention

- Pattern: `.mission-\d{3}` — three-digit zero-padded numeric suffix
- Examples: `.mission-001`, `.mission-042`, `.mission-100`
- Numbers are monotonically increasing within a repo
- **Prohibited:** Activity-phrased names (`.mission-reviewing-contracts/`, `.mission-fix-auth/`) violate the outcome-phrasing principle established in pre-flight v3.1.0. A directory name must reflect an outcome the repo moves toward, not a task being performed.

#### Required Files

| File | When required | Description |
|------|---------------|-------------|
| `MISSION-LEDGER.md` | Always | Human-readable mission status and goal |
| `discovery-{date}.yaml` | After discover phase | Mission plan — single source of truth for DPOs |

#### Optional Files

| File | Written by | Description |
|------|------------|-------------|
| `execution-state.yaml` | orchestrator | Current DPO execution state |
| `pre-flight.yaml` | pre-flight agent | Mission-specific pre-flight snapshot |
| `dpo-anchors.yaml` | dpo_anchor_manager | Per-DPO keyword anchors for drift detection |
| `{plugin}-handoff.json` | plugin agents | Plugin handoff artifacts (one per plugin per DPO) |
| `quality-watchlist.yaml` | discoverer, plan-auditor, mission-adapter, planner, synthesizer-agent | Second-pass quality signal accumulator. Read-merge-write — never overwrite. Absent = no entries (never fatal). See ADR-034. |
| `validation-needed.yaml` | synthesizer-agent | Post-mission validation marker written after synthesis; read by session-start.sh overdue check. See ADR-036. |

---

#### `MISSION-LEDGER.md` — Required Fields

```markdown
**Status:** EXECUTING
**Goal:** <outcome-phrased goal>
```

Valid `**Status:**` values: `EXECUTING`, `COMPLETE`, `PAUSED`, `FAILED`

A MISSION-LEDGER.md is malformed if it is missing, if `**Status:**` is absent, or if the status value is not one of the four values above.

---

#### `discovery-{date}.yaml` — Required Structure

> **Schema source of truth:** ADR-038 (v3.18.0) — three-tier `agents:` block (`primary` / `sequential` / `conditional`). Supersedes the legacy `plugins: [{role, name}]` form previously defined in ADR-009.

```yaml
goal: "<outcome-phrased goal>"
automated: false            # or true in automated dispatch
dpos:
  - id: 1
    objective: "<objective text>"
    agents:
      primary:              # required — exactly one entry
        - ref: "<plugin-name>:<agent-name>"   # or "<plugin-name>:<skill-name>" or "direct execution (Claude)"
          plugin: "<plugin-name>"
          type: "agent"     # agent | skill
          rationale: "<one-line justification>"
      sequential:           # 0–4 entries — augment / validate / challenge primary output
        - ref: "<plugin-name>:<agent-name>"
          plugin: "<plugin-name>"
          type: "agent"
          rationale: "<one-line justification>"
      conditional:          # 0–2 entries — fire on specific trigger
        - ref: "<plugin-name>:<agent-name>"
          plugin: "<plugin-name>"
          type: "agent"
          condition: "<trigger condition>"
          rationale: "<one-line justification>"
    plugins_involved:       # derived — every plugin referenced in agents block
      - "<plugin-name>"
    agent_count: <int>      # derived — total entries across all role tiers
    plugin_count: <int>     # derived — len(plugins_involved)
    primary_fallback: "direct execution (Claude)"
```

**Required top-level keys:** `goal`, `dpos`

**DPO object — required fields:** `id` (integer), `objective` (non-empty string)

**DPO ordering invariants** (enforced by `validate_dpo_invariants()` in `lib/dpo_plan_validator.py`):
1. The second-to-last DPO's `objective` must match `devil'?s?\s+advocate` (case-insensitive)
2. The last DPO's `objective` must match `mission\s+summary` (case-insensitive)

A discovery YAML is malformed if it is missing `goal` or `dpos`, if `dpos` is empty, if any DPO is missing `id` or `objective`, or if the DA/summary ordering invariants are violated.

---

#### `dpo-anchors.yaml` — Structure (v3.2.0+)

```yaml
anchors:
  - dpo_id: "1"
    frozen_keywords:
      - keyword1
      - keyword2
    captured_at: "2026-03-17T00:00:00+00:00"
```

Valid `severity` field values (written during drift detection): `NONE`, `WARN`, `HALT`

Pre-v3.2.0 artifacts may contain raw string severity values or missing/null severity fields — these are considered malformed state and should be archived by the cleanup command.

---

### §3 — `.mission-archive/` (Archive Directory)

Written exclusively by `/mission-control:cleanup`. Never written by agents during normal mission execution.

**Structure:**

```
.mission-archive/
├── .mission-001-complete-20260317/       # Archived complete mission
├── .mission-002-abandoned-20260317/      # Archived abandoned mission
├── .mission-003-malformed-20260317/      # Archived malformed mission
└── .mission-control-backup-20260317/     # Archived .mission-control state
```

**Archive semantics:** Copy-then-remove. The original directory is not removed until the copy completes successfully. Archives are never deleted — the archive directory is append-only.

---

### §4 — Mission Status Lifecycle

```
(none) → EXECUTING → COMPLETE
              ↓
           PAUSED → EXECUTING
              ↓
           FAILED
```

**Active:** `MISSION-LEDGER.md` status = `EXECUTING` or `PAUSED`, last modified within 7 days

**Abandoned:** `MISSION-LEDGER.md` status = `EXECUTING` or `PAUSED`, last modified more than 7 days ago with no activity

**Complete:** `MISSION-LEDGER.md` status = `COMPLETE`

**Malformed:** See §5

---

### §5 — Malformed State Definition

A per-mission directory (`.mission-NNN/`) is **malformed** if ANY of the following are true:

1. `MISSION-LEDGER.md` is missing
2. `MISSION-LEDGER.md` is present but missing `**Status:**` field
3. `**Status:**` contains a value not in `{EXECUTING, COMPLETE, PAUSED, FAILED}`
4. `MISSION-LEDGER.md` is present but missing `**Goal:**` field
5. `discovery-*.yaml` is missing (for missions that have passed the discover phase)
6. `discovery-*.yaml` is present but missing `goal` or `dpos` keys
7. `dpos` list is empty
8. Any DPO entry is missing `id` or `objective`
9. DA DPO is not second-to-last, or Mission Summary DPO is not last
10. Directory name does not match `.mission-\d{3}` pattern (activity-phrased names)

The `.mission-control/` directory is **malformed** if it contains any mission-specific files (those listed as prohibited in §1).

---

## Consequences

**Positive:**
- Authoritative reference for the `/mission-control:cleanup` command — every flagged item is traceable to a numbered invariant in this ADR
- `assert_mission_path()` now has a documented contract it enforces, making boundary violations auditable
- Activity-phrased directory names are formally prohibited, aligning with the outcome-phrasing principle from pre-flight v3.1.0

**Negative:**
- Repos that used mission-control before v3.2.0 may have state that violates these invariants — specifically: mission-specific files in `.mission-control/`, pre-v3.1.0 deprecated `pre-flight.yaml` fields, activity-phrased directory names, and stale `dpo-anchors.yaml` severity values
- The 7-day abandoned threshold is a heuristic, not a guarantee — a genuinely active mission on a slow-moving codebase could be incorrectly classified

**Migration path:**
The `/mission-control:cleanup` command (see companion ADR-009 for implementation context) provides an interactive repair and archive workflow for bringing existing repos into compliance with this standard. It never deletes — only archives to `.mission-archive/`.

---

## References

- `lib/dpo_plan_validator.py` — `assert_mission_path()` boundary guard, `validate_dpo_invariants()`
- `lib/dpo_anchor_manager.py` — `dpo-anchors.yaml` write/read contract
- `agents/orchestrator.md` — canonical paths used at runtime (corrected in PR #155)
- ADR-003 — Mission drift prevention (pre-flight WHY + SMART context)
- ADR-009 — Sub-project B runtime plugin routing (implementation of the lib layer referenced here)
