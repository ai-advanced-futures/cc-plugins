"""Ambient-context-aware subagent matching (ADR-042).

Reads agent frontmatter from `plugins/<name>/agents/*.md` so the planner and
devils-advocate-agent can find subagents whose capabilities are described in
their own frontmatter but not in plugin.json descriptions. Backs three callers:
the planner (DPO agents: block derivation), devils-advocate-agent (adversarial-
coverage self-check), and the discoverer (disk fallback when the ambient
inventory is not in context).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import yaml
from relevance_scorer import RelevanceScorer, description_word_set

ADVERSARIAL_KEYWORDS: frozenset[str] = frozenset(
    {
        "adversarial",
        "challenger",
        "challenges",
        "simulator",
        "attack",
        "critic",
        "stress-tests",
        "stress-test",
    }
)


@dataclass(frozen=True)
class AgentEntry:
    """Single agent surfaced from frontmatter or ambient inventory."""

    plugin: str
    agent: str
    qualified_name: str
    description: str
    tools: tuple[str, ...]
    source: str  # "frontmatter" (future: "system_prompt")


@dataclass(frozen=True)
class ScanResult:
    """Result of find_relevant_subagents — matches plus provenance metadata."""

    matches: tuple[AgentEntry, ...]
    keywords_used: tuple[str, ...]
    sources_scanned: tuple[str, ...]


# ---------------------------------------------------------------------------
# Frontmatter parsing
# ---------------------------------------------------------------------------

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)


def _parse_frontmatter(text: str) -> dict | None:
    """Parse a YAML frontmatter block from `text`. None if missing/invalid."""
    m = _FRONTMATTER_RE.match(text)
    if not m:
        return None
    try:
        data = yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def _entry_from_file(plugin_name: str, agent_path: Path) -> AgentEntry | None:
    """Build an AgentEntry from a single agents/*.md file. None if no frontmatter."""
    try:
        text = agent_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    fm = _parse_frontmatter(text)
    if fm is None:
        return None

    agent_filename = agent_path.stem
    name_field_raw = fm.get("name")
    name_field = name_field_raw.strip() if isinstance(name_field_raw, str) else ""

    # The frontmatter `name:` may be qualified (e.g. "architecture:sdlc-challenger"),
    # bare (e.g. "sdlc-challenger"), or absent — derive consistently.
    if name_field and ":" in name_field:
        qname = name_field
        agent = name_field.split(":", 1)[1]
    else:
        agent = name_field or agent_filename
        qname = f"{plugin_name}:{agent}"

    description_raw = fm.get("description") or ""
    description = description_raw if isinstance(description_raw, str) else str(description_raw)

    tools_raw = fm.get("tools") or []
    tools = (
        tuple(t for t in tools_raw if isinstance(t, str))
        if isinstance(tools_raw, list)
        else ()
    )

    return AgentEntry(
        plugin=plugin_name,
        agent=agent,
        qualified_name=qname,
        description=description.strip(),
        tools=tools,
        source="frontmatter",
    )


def build_inventory_from_registry(registry_path: Path) -> tuple[list[AgentEntry], int]:
    """Build the agent inventory from the installed-plugins registry.

    Reads `installed_plugins.json`, resolves each plugin's first-entry installPath,
    and parses every `installPath/agents/*.md`. Returns (inventory, registry_count)
    where registry_count is the number of plugin entries in the registry. Dedups by
    qualified_name. Entries whose installPath lacks an `agents/` dir are skipped.
    Malformed per-plugin entries (not a list-of-dicts) are skipped, not fatal —
    they still count toward registry_count.

    Raises FileNotFoundError/OSError if the registry file is unreadable,
    json.JSONDecodeError if the file is not valid JSON, and ValueError if the
    JSON is well-formed but malformed (root not an object, or `plugins` not an
    object).
    """
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"registry JSON root must be an object, got {type(data).__name__}")
    plugins = data.get("plugins", {})
    if not isinstance(plugins, dict):
        raise ValueError(f"registry 'plugins' must be an object, got {type(plugins).__name__}")
    registry_count = len(plugins)

    entries: list[AgentEntry] = []
    seen: set[str] = set()
    for plugin_name, plugin_entries in sorted(plugins.items()):
        if not plugin_entries:
            continue
        # A well-formed entry is a non-empty list whose first element is a dict
        # with an installPath. Skip malformed entries (e.g. a dict instead of a
        # list-of-dicts) rather than crashing with KeyError/AttributeError.
        if not isinstance(plugin_entries, list) or not isinstance(plugin_entries[0], dict):
            continue
        install_path_str = plugin_entries[0].get("installPath", "")
        if not install_path_str:
            continue
        install_path = Path(install_path_str)
        if not install_path.is_absolute():
            continue
        agents_dir = install_path / "agents"
        if not agents_dir.is_dir():
            continue
        short = plugin_name.split("@", 1)[0]
        for agent_file in sorted(agents_dir.glob("*.md")):
            entry = _entry_from_file(short, agent_file)
            if entry is not None and entry.qualified_name not in seen:
                entries.append(entry)
                seen.add(entry.qualified_name)
    return entries, registry_count


def scan_agent_frontmatter(plugins_root: Path) -> list[AgentEntry]:
    """Walk `plugins_root/<plugin>/agents/*.md`, parse YAML frontmatter, return entries.

    Sorted by (plugin, agent) for deterministic output. Files without frontmatter
    or plugins without an `agents/` subdirectory are silently skipped.
    """
    if not plugins_root.is_dir():
        return []

    entries: list[AgentEntry] = []
    for plugin_dir in sorted(plugins_root.iterdir()):
        if not plugin_dir.is_dir():
            continue
        agents_dir = plugin_dir / "agents"
        if not agents_dir.is_dir():
            continue
        for agent_file in sorted(agents_dir.glob("*.md")):
            entry = _entry_from_file(plugin_dir.name, agent_file)
            if entry is not None:
                entries.append(entry)
    return entries


# ---------------------------------------------------------------------------
# Keyword grep (word-boundary, case-insensitive)
# ---------------------------------------------------------------------------


def grep_inventory(
    inventory: Sequence[AgentEntry], keywords: Sequence[str]
) -> list[AgentEntry]:
    """Filter `inventory` by case-insensitive word-boundary keyword match.

    Each entry is returned at most once (dedup by qualified_name) even if it
    matches multiple keywords. Returns [] when keywords is empty.
    """
    if not keywords:
        return []

    kw_set = {kw.lower() for kw in keywords if kw}
    if not kw_set:
        return []

    seen: set[str] = set()
    out: list[AgentEntry] = []
    for entry in inventory:
        if entry.qualified_name in seen:
            continue
        words = description_word_set(entry.description)
        if kw_set & words:
            out.append(entry)
            seen.add(entry.qualified_name)
    return out


def find_adversarial_agents(inventory: Sequence[AgentEntry]) -> list[AgentEntry]:
    """Return inventory entries matching ADVERSARIAL_KEYWORDS.

    Used by agents/devils-advocate-agent.md for the adversarial-coverage
    checklist — every adversarial agent must be assigned to the Devil's
    Advocate DPO or explicitly waived in the rationale.
    """
    return grep_inventory(inventory, sorted(ADVERSARIAL_KEYWORDS))


# ---------------------------------------------------------------------------
# High-level orchestrator
# ---------------------------------------------------------------------------

_SCORER = RelevanceScorer()

# Cache scope is one Python process — i.e. one Task dispatch of the planner
# or devils-advocate-agent. The cache does NOT survive across separate Task
# dispatches; each fresh subagent process imports this module and starts with
# an empty cache. That is correct for the use case: per-DPO calls during one
# planner dispatch reuse the cache; replanning (a new planner dispatch) gets
# a fresh inventory.
_INVENTORY_CACHE: dict[Path, list[AgentEntry]] = {}


def get_or_build_inventory(plugins_root: Path) -> list[AgentEntry]:
    """Return a cached inventory for `plugins_root`, building on first call.

    Cache lifetime is the calling Python process (one Task dispatch). Call
    `invalidate_inventory_cache()` to force a rebuild within the same process
    (tests; long-running daemons that watch for plugin installs).
    """
    key = plugins_root.resolve()
    cached = _INVENTORY_CACHE.get(key)
    if cached is None:
        cached = scan_agent_frontmatter(plugins_root)
        _INVENTORY_CACHE[key] = cached
    return cached


def invalidate_inventory_cache() -> None:
    """Drop all cached inventories. Call after disk mutation in tests."""
    _INVENTORY_CACHE.clear()


def find_relevant_subagents(
    goal: str,
    plugins_root: Path | None = None,
    inventory: Sequence[AgentEntry] | None = None,
    extra_keywords: Iterable[str] | None = None,
) -> ScanResult:
    """Find subagents relevant to `goal`.

    Either `plugins_root` (disk scan, cached per resolved path) or `inventory`
    (caller-provided sequence) must be given. `extra_keywords` are unioned with
    goal-extracted keywords (case-insensitive dedup).
    """
    if inventory is None and plugins_root is None:
        raise ValueError("must provide either plugins_root or inventory")

    if inventory is None:
        assert plugins_root is not None
        inventory = get_or_build_inventory(plugins_root)

    keywords = list(_SCORER.extract_goal_keywords(goal))
    if extra_keywords:
        existing_lower = {k.lower() for k in keywords}
        for kw in extra_keywords:
            if kw and kw.lower() not in existing_lower:
                keywords.append(kw)
                existing_lower.add(kw.lower())

    matches = grep_inventory(inventory, keywords)

    if plugins_root is not None:
        sources_scanned = (f"frontmatter:{plugins_root}",)
    else:
        sources_scanned = ("inventory:provided",)

    return ScanResult(
        matches=tuple(matches),
        keywords_used=tuple(keywords),
        sources_scanned=sources_scanned,
    )
