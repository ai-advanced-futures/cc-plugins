"""Relevance scoring for plugin recommendations.

Scores plugins by keyword overlap and category match, with optional agent-level
keyword overlap (`score_plugin_with_agents`). Used by the discovery flow and by
`subagent_scanner` for goal-keyword tokenization (single source of truth — see
ADR-042).
"""

import re
from typing import Any, Dict, List, Sequence

_DESC_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9'_-]*")


def description_word_set(description: str) -> set:
    """Lowercase word tokens in `description` for word-boundary keyword matching.

    Public — imported by `lib/subagent_scanner.grep_inventory` to keep
    word-boundary semantics identical across the two callers.
    """
    return {m.group(0).lower() for m in _DESC_WORD_RE.finditer(description)}


class RelevanceScorer:
    """Score plugin relevance based on goal and requirements.

    This class implements a scoring system that evaluates how well a plugin
    matches a mission's needs based on keywords and categories.

    Attributes:
        KEYWORD_MATCH_SCORE: Points awarded per matching keyword (default: 10)
        CATEGORY_MATCH_SCORE: Points awarded per matching category (default: 20)
        CAPABILITY_MATCH_SCORE: Points for capability match (reserved, default: 15)
        RECOMMENDATION_THRESHOLD: Minimum score to recommend installation (default: 30)
    """

    # Scoring weights (class attributes)
    KEYWORD_MATCH_SCORE = 10
    CATEGORY_MATCH_SCORE = 20
    CAPABILITY_MATCH_SCORE = 15
    # Equal to KEYWORD_MATCH_SCORE so a single agent match doesn't dominate;
    # cumulative coverage (multiple matching agents in one plugin) is what
    # differentiates a plugin from its plugin-level-only score.
    AGENT_KEYWORD_MATCH_SCORE = 10
    RECOMMENDATION_THRESHOLD = 30

    def score_plugin(
        self,
        plugin: Dict[str, Any],
        goal_keywords: List[str],
        required_categories: List[str]
    ) -> int:
        """Score a single plugin's relevance.

        Args:
            plugin: Plugin metadata with 'keywords' and 'categories' fields
            goal_keywords: Keywords extracted from mission goal
            required_categories: Categories needed for DPOs

        Returns:
            Relevance score (0-100+)

        Scoring logic:
            - For each goal keyword matching plugin keyword: +10
            - For each required category matching plugin category: +20
            - Future: capability matching will add +15

        Example:
            >>> scorer = RelevanceScorer()
            >>> plugin = {
            ...     'name': 'quality-checker',
            ...     'keywords': ['testing', 'validation', 'qa'],
            ...     'categories': ['quality']
            ... }
            >>> score = scorer.score_plugin(plugin, ['testing', 'validation'], ['quality'])
            >>> score
            40
        """
        score = 0

        # Keyword overlap scoring
        plugin_keywords = plugin.get('keywords', [])
        if plugin_keywords and goal_keywords:
            # Convert plugin keywords to lowercase for case-insensitive comparison
            plugin_keywords_lower = [
                pk.lower() for pk in plugin_keywords if isinstance(pk, str)
            ]

            # Count matches (each goal keyword that appears in plugin keywords)
            keyword_matches = sum(
                1 for kw in goal_keywords
                if kw.lower() in plugin_keywords_lower
            )
            score += keyword_matches * self.KEYWORD_MATCH_SCORE

        # Category match scoring
        plugin_categories = plugin.get('categories', [])
        if plugin_categories and required_categories:
            # Count matches (each required category that appears in plugin categories)
            category_matches = sum(
                1 for cat in required_categories
                if cat in plugin_categories
            )
            score += category_matches * self.CATEGORY_MATCH_SCORE

        # Capability match (reserved for future implementation)
        # TODO: Implement capability matching in future phases

        return score

    def score_plugin_with_agents(
        self,
        plugin: Dict[str, Any],
        agent_entries: Sequence[Any],
        goal_keywords: List[str],
        required_categories: List[str]
    ) -> int:
        """Score a plugin combining plugin-level and agent-level keyword overlap.

        Args:
            plugin: Plugin metadata dict (must have 'name' for filtering)
            agent_entries: Sequence of objects with `.plugin` (str) and
                `.description` (str) attributes — typically AgentEntry instances
                from lib/subagent_scanner.py. Entries whose `.plugin` does not
                equal `plugin['name']` are ignored.
            goal_keywords: Keywords extracted from mission goal
            required_categories: Categories needed for DPOs

        Returns:
            int: legacy plugin-level score + agent-level bonus. Agent bonus is
            (count of (agent, keyword) pairs where keyword appears in agent
            description as a word-boundary match) × AGENT_KEYWORD_MATCH_SCORE.

        Example:
            >>> from subagent_scanner import AgentEntry
            >>> scorer = RelevanceScorer()
            >>> plugin = {'name': 'a', 'keywords': [], 'categories': []}
            >>> agent = AgentEntry(plugin='a', agent='x', qualified_name='a:x',
            ...     description='Adversarial reviewer', tools=(), source='frontmatter')
            >>> scorer.score_plugin_with_agents(plugin, [agent], ['adversarial'], [])
            10
        """
        base = self.score_plugin(plugin, goal_keywords, required_categories)

        if not agent_entries or not goal_keywords:
            return base

        plugin_name = plugin.get('name', '')
        if not plugin_name:
            return base

        kw_lower = [kw.lower() for kw in goal_keywords if kw]
        if not kw_lower:
            return base

        bonus = 0
        for entry in agent_entries:
            if getattr(entry, 'plugin', None) != plugin_name:
                continue
            desc = getattr(entry, 'description', '') or ''
            words = description_word_set(desc)
            for kw in kw_lower:
                if kw in words:
                    bonus += self.AGENT_KEYWORD_MATCH_SCORE

        return base + bonus

    def score_plugins(
        self,
        plugins: List[Dict[str, Any]],
        goal_keywords: List[str],
        required_categories: List[str]
    ) -> List[Dict[str, Any]]:
        """Score multiple plugins and return sorted by relevance.

        Args:
            plugins: List of plugin dictionaries
            goal_keywords: Keywords extracted from mission goal
            required_categories: Categories needed for DPOs

        Returns:
            List of plugins with added fields, sorted by relevance (highest first):
            - 'relevance_score': int - The calculated relevance score
            - 'install_recommended': bool - True if score >= RECOMMENDATION_THRESHOLD

        Example:
            >>> scorer = RelevanceScorer()
            >>> plugins = [
            ...     {'name': 'plugin1', 'keywords': ['test'], 'categories': ['quality']},
            ...     {'name': 'plugin2', 'keywords': ['execute'], 'categories': ['execution']}
            ... ]
            >>> scored = scorer.score_plugins(plugins, ['test'], ['quality'])
            >>> len(scored)
            2
            >>> scored[0]['name']
            'plugin1'
            >>> scored[0]['relevance_score']
            30
        """
        scored = []

        for plugin in plugins:
            score = self.score_plugin(plugin, goal_keywords, required_categories)
            scored.append({
                **plugin,
                'relevance_score': score,
                'install_recommended': score >= self.RECOMMENDATION_THRESHOLD
            })

        # Sort by score descending (highest relevance first)
        return sorted(scored, key=lambda p: p['relevance_score'], reverse=True)

    def extract_goal_keywords(self, goal: str) -> List[str]:
        """Extract keywords from mission goal.

        Simple implementation that:
        1. Converts goal to lowercase
        2. Splits on spaces
        3. Removes common stop words
        4. Strips punctuation from each word
        5. Filters out empty strings

        Args:
            goal: Mission goal text

        Returns:
            List of extracted keywords (lowercase, no punctuation)

        Common words removed:
            a, an, the, and, or, but, in, on, at, to, for, of, with, is, are, was

        Example:
            >>> scorer = RelevanceScorer()
            >>> goal = "Implement testing and validation for new feature"
            >>> keywords = scorer.extract_goal_keywords(goal)
            >>> keywords
            ['implement', 'testing', 'validation', 'new', 'feature']
        """
        # Common stop words to remove
        common_words = {
            'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on',
            'at', 'to', 'for', 'of', 'with', 'is', 'are', 'was'
        }

        # Convert to lowercase and split
        words = goal.lower().split()

        # Strip punctuation and filter out common words
        keywords = []
        for word in words:
            # Strip common punctuation characters
            cleaned = word.strip(',.!?:;')
            # Include if not empty and not a common word
            if cleaned and cleaned not in common_words:
                keywords.append(cleaned)

        return keywords
