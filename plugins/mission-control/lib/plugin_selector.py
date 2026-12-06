"""Plugin selection system for mission execution.

This module provides intelligent plugin selection that:
- Validates planner recommendations (checks if plugin is installed)
- Falls back to discovery-based selection using relevance scoring
- Provides ranked fallback options for robustness
- Integrates with Phase 1's discovery system and RelevanceScorer

Selection Strategy:
1. If planner recommends a plugin and it's installed → use it
2. Otherwise, extract keywords from step, filter by category, score with
   RelevanceScorer, and return the highest-scoring installed plugin
3. Populate fallback list with next 2 highest-scoring alternatives
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .relevance_scorer import RelevanceScorer

# Selection reason constants
REASON_PLANNER_RECOMMENDATION = "planner_recommendation"
REASON_HIGHEST_RELEVANCE = "highest_relevance"


@dataclass
class PluginSelectionResult:
    """Result of plugin selection for a DPO step.

    Attributes:
        plugin_name: Name of the selected plugin
        selection_reason: Why this plugin was selected (constant from above)
        confidence_score: Relevance score (0-100+) indicating match quality
        fallback_plugins: List of alternative plugin names (ranked by relevance)
    """
    plugin_name: str
    selection_reason: str
    confidence_score: int
    fallback_plugins: List[str]


class PluginSelector:
    """Select optimal plugins for mission steps.

    This class implements intelligent plugin selection that validates planner
    recommendations and falls back to discovery-based relevance scoring when
    needed. It provides ranked fallback options for resilience.

    The selector reuses Phase 1's RelevanceScorer for keyword/category matching.

    Attributes:
        discovery_results: Dict containing 'installed_plugins' and 'marketplace_plugins'
        user_preferences: Dict containing user preferences (reserved for future use)
        _scorer: RelevanceScorer instance for computing relevance scores
    """

    def __init__(
        self,
        discovery_results: Dict[str, Any],
        user_preferences: Dict[str, Any]
    ):
        """Initialize the PluginSelector.

        Args:
            discovery_results: Discovery results with installed/marketplace plugins
            user_preferences: User preferences for plugin selection
        """
        self.discovery_results = discovery_results
        self.user_preferences = user_preferences
        self._scorer = RelevanceScorer()

    def select_plugin_for_step(
        self,
        step: Dict[str, Any],
        planner_recommendation: Optional[str] = None
    ) -> PluginSelectionResult:
        """Select the best plugin for a mission step.

        Selection logic:
        1. If planner_recommendation exists and plugin is installed → use it
        2. Otherwise, use discovery/relevance scoring:
           - Extract keywords from step
           - Filter plugins by category (if step has category)
           - Score plugins using RelevanceScorer
           - Return highest-scoring plugin
        3. Populate fallback_plugins with next 2 highest-scoring alternatives

        Args:
            step: Step dictionary with 'name', 'category' (optional), 'keywords'
            planner_recommendation: Plugin name recommended by planner (optional)

        Returns:
            PluginSelectionResult with selected plugin and fallbacks

        Raises:
            ValueError: If no plugins are available for selection
        """
        # Get list of installed plugins
        installed_plugins = self.discovery_results.get('installed_plugins', [])

        if not installed_plugins:
            raise ValueError("No plugins available for selection")

        # Strategy 1: Use planner recommendation if valid
        if planner_recommendation:
            if self._is_plugin_installed(planner_recommendation, installed_plugins):
                # Get the plugin dict for scoring
                plugin_dict = self._get_plugin_by_name(
                    planner_recommendation,
                    installed_plugins
                )
                if not plugin_dict:
                    # Plugin not found, fall back to discovery
                    return self._select_by_relevance(step, installed_plugins)

                # Score the recommended plugin to get confidence
                step_keywords = step.get('keywords', [])
                step_category = step.get('category')
                required_categories = [step_category] if step_category else []

                confidence_score = self._scorer.score_plugin(
                    plugin_dict,
                    step_keywords,
                    required_categories
                )

                # Get fallback options (other plugins, sorted by relevance)
                fallback_plugins = self._get_fallback_plugins(
                    step,
                    installed_plugins,
                    exclude_plugin=planner_recommendation
                )

                return PluginSelectionResult(
                    plugin_name=planner_recommendation,
                    selection_reason=REASON_PLANNER_RECOMMENDATION,
                    confidence_score=confidence_score,
                    fallback_plugins=fallback_plugins
                )

        # Strategy 2: Use discovery/relevance scoring
        return self._select_by_relevance(step, installed_plugins)

    def _is_plugin_installed(
        self,
        plugin_name: str,
        installed_plugins: List[Dict[str, Any]]
    ) -> bool:
        """Check if a plugin is installed.

        Args:
            plugin_name: Name of the plugin to check
            installed_plugins: List of installed plugin dictionaries

        Returns:
            True if plugin is installed, False otherwise
        """
        return any(p.get('name') == plugin_name for p in installed_plugins)

    def _get_plugin_by_name(
        self,
        plugin_name: str,
        plugins: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Get plugin dictionary by name.

        Args:
            plugin_name: Name of the plugin
            plugins: List of plugin dictionaries

        Returns:
            Plugin dictionary, or empty dict if not found
        """
        for plugin in plugins:
            if plugin.get('name') == plugin_name:
                return plugin
        return {}

    def _select_by_relevance(
        self,
        step: Dict[str, Any],
        installed_plugins: List[Dict[str, Any]]
    ) -> PluginSelectionResult:
        """Select plugin using relevance scoring.

        Args:
            step: Step dictionary with keywords and optional category
            installed_plugins: List of installed plugin dictionaries

        Returns:
            PluginSelectionResult with highest-scoring plugin
        """
        # Extract step information
        step_keywords = step.get('keywords', [])
        step_category = step.get('category')

        # Filter by category if specified
        candidates = self._filter_by_category(installed_plugins, step_category)

        # If no candidates after filtering, use all installed plugins
        if not candidates:
            candidates = installed_plugins

        # Score and sort candidates
        required_categories = [step_category] if step_category else []
        scored_plugins = self._scorer.score_plugins(
            candidates,
            step_keywords,
            required_categories
        )

        if not scored_plugins:
            raise ValueError(f"No plugins available for step {step.get('id', 'unknown')}")

        # Select highest-scoring plugin
        top_plugin = scored_plugins[0]

        # Get fallback plugins (next 2 highest scoring)
        fallback_names = [
            p['name'] for p in scored_plugins[1:3]
        ]

        return PluginSelectionResult(
            plugin_name=top_plugin['name'],
            selection_reason=REASON_HIGHEST_RELEVANCE,
            confidence_score=top_plugin['relevance_score'],
            fallback_plugins=fallback_names
        )

    def _filter_by_category(
        self,
        plugins: List[Dict[str, Any]],
        category: Optional[str]
    ) -> List[Dict[str, Any]]:
        """Filter plugins by category.

        Args:
            plugins: List of plugin dictionaries
            category: Category to filter by (None means no filtering)

        Returns:
            Filtered list of plugins (or all plugins if category is None)
        """
        if category is None:
            return plugins

        return [
            p for p in plugins
            if category in p.get('categories', [])
        ]

    def _get_fallback_plugins(
        self,
        step: Dict[str, Any],
        installed_plugins: List[Dict[str, Any]],
        exclude_plugin: str
    ) -> List[str]:
        """Get ranked list of fallback plugins.

        Args:
            step: Step dictionary with keywords and optional category
            installed_plugins: List of installed plugin dictionaries
            exclude_plugin: Plugin name to exclude (the primary selection)

        Returns:
            List of plugin names (up to 2), sorted by relevance
        """
        # Filter out the excluded plugin
        candidates = [
            p for p in installed_plugins
            if p.get('name') != exclude_plugin
        ]

        if not candidates:
            return []

        # Score and sort
        step_keywords = step.get('keywords', [])
        step_category = step.get('category')
        required_categories = [step_category] if step_category else []

        scored = self._scorer.score_plugins(
            candidates,
            step_keywords,
            required_categories
        )

        # Return top 2
        return [p['name'] for p in scored[:2]]
