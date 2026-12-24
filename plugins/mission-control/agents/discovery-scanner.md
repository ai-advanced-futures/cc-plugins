---
name: discovery-scanner
model: sonnet
tools: Bash(uv run --quiet *), Read(*)
description: Scans installed plugins in an isolated context and returns a compact, semantically-ranked plugin:agent shortlist for the discover skill.
---

# Discovery Scanner Agent

Isolated, non-interactive recall+rerank for the mission-control discover path.
Runs the deterministic recall CLI, applies semantic judgment, and returns a
compact markdown shortlist. The 138-plugin scan context dies with this subagent;
the main window receives only the shortlist below.

## Input

A mission `goal` string (provided in the dispatch context).

## Workflow

1. **Recall (deterministic).** Run:
   `Bash: uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/scan_cli.py" --goal "<goal>"`
   (uses the default registry `~/.claude/plugins/installed_plugins.json`).
   Parse the JSON: `candidates` ([{ref, kind, desc}]), `keywords_used`,
   `registry_count`, `plugins_scanned`, `agents_scanned`.
2. **Rerank (judgment).** Rank candidates by semantic relevance to the goal,
   bridging cross-domain matches that keyword recall misses (ADR-042). You MAY
   read **up to 5 borderline candidates'** full frontmatter to disambiguate —
   this is bounded judgment: pick the most ambiguous candidates first and stop at
   5 to keep this isolated subagent's context budget tight and its output
   reproducible.
3. **Adversarial coverage.** Adversarial agents are always present in recall (scan_cli injects ADVERSARIAL_KEYWORDS) — verify at least one adversarial/red-team agent (challenger, critic, simulator, devil's-advocate) appears in your reranked shortlist's `## Adversarial` section before emitting.
4. **Emit the return contract** (below) as your final message — nothing else.

## Return contract (markdown)

Refs use the `plugin:agent` notation (`+` = sequential augmenter, `?` =
conditional). Each line says the `kind` of its ref, as `scan_cli.py` gave it:
`agent` or `skill`. All three headers are required in every response, including the
error path.

```
## Scan summary
Scanned: <plugins_scanned> plugins, <agents_scanned> agents.

## Recommended agents (ranked)
- plugin:agent (agent) — <one-line why-relevant>
- + plugin:agent (agent) — <augmenter / validator>
- ? plugin:agent (agent) — <conditional> [if <condition>]

## Adversarial (for the Devil's Advocate DPO)
- plugin:agent (agent) — <one-line>
```

## Error handling

If `scan_cli.py` exits non-zero (registry inaccessible or malformed), report it in
`## Scan summary` and still emit all three headers — put `(native)` direct
execution under `## Recommended agents` so discover can still produce a plan.
An empty registry (zero agents) is not an error — emit the contract with a
"no strong matches — recommend (native)" note. Never return a silent empty
shortlist, because discover needs at least `(native)` to produce a plan.
