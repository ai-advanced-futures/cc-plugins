# ADR-060: discovery-scanner subagent for interactive plugin scan

**Status:** Accepted

## Context

The mission-control interactive setup path (`pre-flight → discover → plan`) runs
as an inline `Skill()` / command-body chain: the `discover` skill and
`commands/discover.md` execute their plugin-relevance scan directly in the main
session context. That scan walks the installed-plugin registry, builds a subagent
inventory, and scores each candidate for relevance — work that loads roughly
30–50k tokens of agent frontmatter, skill descriptions, and registry metadata
into the main window before the user has even confirmed a plan. The scan output
the orchestrator actually needs is small (a ranked shortlist), but the
intermediate scan material dominates the context budget of the setup path.

The repo already ships a rich `discoverer.md` agent, but it is **runtime-inert**:
it is referenced via a bare `agent:` declaration without `context: fork`, so it
never executes as an isolated subagent and its body does not run the scan. The
scan therefore stays inline, and the heavy recall material cannot be confined to
a throwaway context.

## Decision

Introduce a NEW focused `discovery-scanner` agent (sonnet tier) dedicated to the
plugin-relevance scan, dispatched as an isolated `Task` subagent. We do **not**
repurpose `discoverer.md` — that file is in `DISPATCH_SENSITIVE_PATHS` and
carries the full discovery narrative; editing it to run the scan would couple an
unrelated dispatch ABI surface to this change. A new, single-purpose agent keeps
the blast radius small.

- **Recall** is deterministic Python: `lib/scan_cli.py` drives
  `subagent_scanner.build_inventory_from_registry` and
  `find_relevant_subagents(inventory=...)` to produce the candidate set. No
  judgment is spent on the mechanical inventory/scoring step (context-window
  discipline: math/enumeration → Python).
- **Precision** is sonnet semantic rerank: the agent reranks the deterministic
  candidate set and trims to a shortlist using semantic judgment over the goal.
- **Return contract** is compact MARKDOWN with three fixed sections:
  `## Scan summary`, `## Recommended agents`, `## Adversarial`. Only this
  markdown returns to the main context — the 30–50k tokens of scan material stay
  in the subagent's isolated context.
- The scanner is **dispatched from BOTH** the `discover` skill (Step 2) and
  `commands/discover.md` (Step 0.5) via
  `Task(subagent_type="mission-control:discovery-scanner")`.
- The new agent file is registered in `DISPATCH_SENSITIVE_PATHS` and
  `CURRENT_SCHEMA_VERSION` is bumped 3.26.0 → 3.27.0, recording the new dispatch
  hop as a schema/ABI change with a dispatch-map entry.

## Consequences

- **Context savings:** roughly 30–50k tokens of plugin-scan material leave the
  main context on every interactive mission start; the main window receives only
  the compact markdown shortlist.
- **One extra dispatch hop** on mission start (the `Task` round-trip to the
  scanner). This is the deliberate trade — a single hop in exchange for keeping
  the recall material out of the main budget.
- **`discoverer.md` and `planner.md` remain runtime-inert / partly dead** with
  respect to the scan. Reconciling them with the new scanner (or removing the
  dead surfaces) is a tracked follow-up handled in its own PR, since both are in
  `DISPATCH_SENSITIVE_PATHS` and would broaden this PR's sensitive-path footprint.
- **The markdown return contract is doc-contract-tested** so the three-section
  shape (`## Scan summary` / `## Recommended agents` / `## Adversarial`) cannot
  drift away from what the skill and command consume.
- **Slice-2 extensibility:** the dispatch input can later carry a
  `work_type` / pack signal so the scanner can bias recall toward a mission
  archetype without changing the dispatch ABI again.
