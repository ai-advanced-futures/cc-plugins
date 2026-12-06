# ADR-042 — Ambient-context-aware subagent matching

**Status:** Proposed
**Date:** 2026-05-04
**Deciders:** Mission-control maintainers
**Related:** ADR-038 (multi-agent DPO assignment), PR #81 (validate_agents_block), `feedback_discover_skill_subagent_blindness.md`

## Context

The 2026-05-04 ddd-design `mission-control:discover` pass missed four directly relevant subagents that were available in the loaded system prompt the entire time:

- `architecture:software-architecture-assessor` (applies DDD)
- `agentic:simulator-agent` (multi-agent failure-mode simulator)
- `architecture:sdlc-challenger` (adversarial SDLC review)
- `architecture:agentic-plugin-assessor` (agentic plugin design assessor)

A retrospective identified five distinct failure modes:

1. **Description-only filtering** — plugin.json descriptions are written for users of the plugin; they do not enumerate subagent capabilities. Filtering by plugin description is "name-filtering with extra adjectives."
2. **Domain-bucket framing** — agentic was bucketed as "AI/ML plugin development" and dismissed for a "DDD plugin." Capability framing ("which plugins produce multi-agent design specs / adversarial reviews / scaffolds?") would have surfaced it.
3. **Self-similarity blindness** — the goal was a meta-pattern (build an agentic plugin that teaches DDD); the meta-question "what plugin's purpose IS the meta-pattern of what I'm building?" was never asked.
4. **Ambient inventory ignored** — the system prompt loaded into the discoverer's context lists every subagent with full descriptions. A free `grep` over the system prompt for `DDD|simulator|challenger|adversarial` would have hit every miss in <5s with zero tool calls.
5. **No adversarial-coverage checklist** — the Devil's Advocate DPO was approved without enumerating all installed adversarial agents (`adversarial|challenger|simulator|attack`).

Failure mode #4 is the keystone — it costs essentially nothing and catches 90%+ of the misses. The discover machinery (`relevance_scorer.py`, `marketplace_scanner.py`, `capability_resolver.py`, `domain_recognizer.py`) is plugin-centric and never reads `plugins/<name>/agents/*.md` frontmatter.

## Decision

Make subagent matching a first-class concern across **discoverer**, **planner**, and **devils-advocate-agent**. Three changes:

### 1. New `lib/subagent_scanner.py` module

Walks `plugins/<name>/agents/*.md` files, parses YAML frontmatter (name, description, tools), and returns a structured inventory. Provides keyword-grep over the inventory and a high-level `find_relevant_subagents(goal, ...)` orchestrator. **Reused by planner and devils-advocate-agent — these agents do not have the full installed-plugin agent inventory in their context, so they need a programmatic source.**

```python
@dataclass(frozen=True)
class AgentEntry:
    plugin: str              # "agentic"
    agent: str               # "simulator-agent"
    qualified_name: str      # "agentic:simulator-agent"
    description: str         # frontmatter description field
    tools: tuple[str, ...]   # frontmatter tools list
    source: str              # "frontmatter" (future: "system_prompt")

def scan_agent_frontmatter(plugins_root: Path) -> list[AgentEntry]: ...
def grep_inventory(inventory: Sequence[AgentEntry], keywords: Sequence[str]) -> list[AgentEntry]: ...
def find_adversarial_agents(inventory: Sequence[AgentEntry]) -> list[AgentEntry]: ...
def find_relevant_subagents(
    goal: str,
    plugins_root: Path | None = None,
    inventory: Sequence[AgentEntry] | None = None,
    extra_keywords: Iterable[str] | None = None,
) -> ScanResult: ...

# Process-lifetime inventory cache so per-DPO planner calls don't re-scan disk.
def get_or_build_inventory(plugins_root: Path) -> list[AgentEntry]: ...
def invalidate_inventory_cache() -> None: ...
```

Adversarial keywords (`ADVERSARIAL_KEYWORDS`) are a public constant on the module so prose contracts in `devils-advocate-agent.md` can reference them.

### 2. Asymmetric protocol — prose-first for discoverer, Python-first for planner/adversarial

The discoverer agent runs **inside an interactive user session with the full installed-plugin agent inventory loaded into its system prompt**. For it, ambient grep is free and the disk-based scanner is wasted tool-calling.

- **`agents/discoverer.md`** — prose-level Phase 2.6 instruction (inserted between the existing Phase 2 "Orchestration Preference Discovery" and Phase 3 "Plugin Capability Discovery"): "Grep your loaded system prompt for goal-relevant keywords AND for the full `ADVERSARIAL_KEYWORDS` set (`adversarial|challenger|challenges|simulator|attack|critic|stress-test|stress-tests`) plus lifecycle terms (`scaffold|assess|design|evaluate|audit`). List every subagent whose description matches." Phase 2.6 *supplements* Phase 3 (it does not replace it) — the candidate list it produces seeds Phase 3's plugin scan and Phase 4's DPO decomposition. The disk scanner is a **fallback** if the discoverer's context does not contain the inventory (e.g., a fresh subagent dispatch).
- **`agents/planner.md`** and **`agents/devils-advocate-agent.md`** — invoke `subagent_scanner.find_relevant_subagents()` programmatically during DPO derivation / adversarial-coverage check. These agents are dispatched as subagents and may not see the full system prompt of the parent session.

Both paths converge on the same `AgentEntry` shape; downstream consumers (relevance_scorer, agents-block validator) do not care which source produced the entry.

### 3. Extend `RelevanceScorer` with agent-level scoring

Add `score_plugin_with_agents(plugin, agent_entries, goal_keywords, required_categories) -> int`. When `agent_entries` is empty (legacy callers), behavior is identical to `score_plugin()`. When provided, each agent description matching a goal keyword adds `AGENT_KEYWORD_MATCH_SCORE = 10` (equal to plugin-level keyword match, since agent descriptions are *more* specific than plugin descriptions but should not dominate).

The existing `score_plugin()` and `score_plugins()` methods are unchanged — the extension is additive.

### 4. Adversarial-coverage checklist in `devils-advocate-agent.md`

Before approving a Devil's Advocate DPO, the agent enumerates `find_adversarial_agents(inventory)` and confirms each is either assigned to the DPO's `agents:` block or explicitly waived in the rationale. This was the exact gate that failed in the 2026-05-04 retro.

## Regression test fixtures

The four historically-missed agents become baseline regression tests in `tests/unit/test_subagent_scanner.py`:

```python
DDD_PLUGIN_GOAL = "Build an agentic plugin that teaches Domain-Driven Design through multi-agent dialogue"

EXPECTED_MATCHES = {
    "agentic:simulator-agent",
    "architecture:software-architecture-assessor",
    "architecture:sdlc-challenger",
    "architecture:agentic-plugin-assessor",
}

def test_regression_4_missed_agents_for_ddd_goal():
    result = find_relevant_subagents(DDD_PLUGIN_GOAL, plugins_root=REPO_PLUGINS_ROOT)
    matched = {e.qualified_name for e in result.matches}
    assert EXPECTED_MATCHES.issubset(matched)
```

Failure of this test means the protocol regressed and the same blind-spot exists. The test is the executable form of the retro's findings.

## Schema impact

`agents/planner.md` and `agents/devils-advocate-agent.md` are in `DISPATCH_SENSITIVE_PATHS`. Adding programmatic subagent-scanner calls is **dispatch-behavioral** — DPOs derived under v3.20.0 will have richer `agents:` blocks than DPOs derived under ≤v3.19.0.

- `CURRENT_SCHEMA_VERSION` bumps from `3.19.0` → `3.20.0`.
- `KNOWN_VERSIONS` gains `"3.20.0"`.
- New dispatch-map docstring entry (verbatim from `lib/schema_version.py`):
  > `"3.20.0" or higher → ambient-context-aware subagent matching: planner derives agents: blocks via lib/subagent_scanner.find_relevant_subagents with adversarial-coverage prevention for adversarial-typed DPOs; devils-advocate-agent runs adversarial-coverage self-check via find_adversarial_agents (ADR-042). DPOs derived under v3.20.0+ carry richer agents: blocks than v3.19.x and earlier — discovery agents: blocks alone are no longer the source of truth; they are augmented by frontmatter-aware triangulation.`

## Consequences

**Positive:**
- Closes the specific blind-spot demonstrated in the 2026-05-04 retro.
- Each of the 5 retro findings has a code/contract/test gate — no prose-only fixes.
- The disk scanner is reusable beyond this PR (e.g., future capability indexing, agent-model-tier reporting).
- Discoverer's tool-call budget *does not increase* — Phase 2.6 ambient grep is prose-only (zero new tool calls); Phase 3's existing `Read("plugin.json")` scan still runs but is now seeded by ambient candidates rather than starting from a description-narrowed pool.

**Negative:**
- New module = one more file to keep simple-and-focused.
- Asymmetric protocol (prose for discoverer, Python for planner) requires the ADR to explain the asymmetry — engineers reading only one of the two might miss the design rationale.
- Schema-version bump invalidates pre-3.20.0 DPO descriptors for replay (existing v3.18.0 dispatch-map already addresses this — no migration logic added).

**Neutral:**
- `RelevanceScorer.AGENT_KEYWORD_MATCH_SCORE = 10` is a calibration parameter; it can be tuned in a follow-up if benchmark routing-precision data warrants.

## Alternatives considered

**A. Discoverer-only fix.** Add the 5 checks to `agents/discoverer.md` only. Smallest blast radius, but DPOs created via `/mission-control:plan` (planner-only path) and adversarial coverage (devils-advocate path) remain blind. Rejected — the planner is where DPOs actually get plugin assignments, and the adversarial blind-spot was demonstrated in the retro.

**B. Single `lib/ambient_inventory.py` that all three agents call programmatically.** Cleaner code, but forces the discoverer to do tool-calling work to recover information already in its system prompt — defeating the retro's "ambient information is free" insight. Rejected.

**C. Move scoring into `subagent_scanner.py` (dedicated agent-level scorer).** Considered, but `RelevanceScorer` already owns scoring for `marketplace_scanner.py` consumers. Splitting scoring across two modules creates a coordination tax. Decision: extend `RelevanceScorer` instead.

## Implementation order

1. Failing tests for `lib/subagent_scanner.py` (RED) — including the 4-missed-agents regression fixture.
2. Implement `lib/subagent_scanner.py` (GREEN).
3. Failing tests for `RelevanceScorer.score_plugin_with_agents()` (RED), then implement (GREEN).
4. Cross-file contract tests for prose protocol in discoverer / planner / devils-advocate.
5. Edit prose contracts to make contract tests pass.
6. Bump `CURRENT_SCHEMA_VERSION` + dispatch-map.
7. `bump_plugin_version.py mission-control 3.20.0`.
8. Run /simplify and the review passes.

## References

- `feedback_discover_skill_subagent_blindness.md` (retro source)
- `ADR-038-multi-agent-dpo-assignment.md` (the `agents:` block schema this builds on)
- PR #81 `lib/dpo_plan_validator.py::validate_agents_block` (the canonical agents-block validator)
- `lib/relevance_scorer.py` (existing plugin-level scorer being extended)
- `lib/category_keywords.py` (canonical `CATEGORY_KEYWORDS` reused for goal extraction)
