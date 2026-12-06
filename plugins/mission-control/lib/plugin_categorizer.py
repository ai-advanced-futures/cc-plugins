"""Plugin categorization based on keywords and orchestration patterns.

This module provides functionality to categorize plugins using a hybrid approach:
1. Explicit keyword matching against predefined category keywords
2. Inference from orchestration patterns (yolo_mode, full_control)

The categorizer supports multi-category classification, where a plugin can
belong to multiple categories based on its features and metadata.
"""

from typing import Any, Dict, List, Optional

from category_keywords import CATEGORY_KEYWORDS


class PluginCategorizer:
    """Categorizes plugins based on keywords and orchestration patterns.

    This class implements a hybrid categorization system that combines:
    - Keyword-based categorization from plugin metadata
    - Orchestration pattern inference (yolo_mode → execution, full_control → brainstorming)

    Attributes:
        category_keywords: Dictionary mapping category names to keyword lists
    """

    def __init__(self, category_keywords: Optional[Dict[str, List[str]]] = None):
        """Initialize the plugin categorizer.

        Args:
            category_keywords: Optional custom category keywords mapping.
                             Defaults to CATEGORY_KEYWORDS from category_keywords module.
        """
        self.category_keywords = category_keywords or CATEGORY_KEYWORDS

    def categorize_plugin(self, plugin: Dict[str, Any]) -> List[str]:
        """Categorize a single plugin based on keywords and orchestration.

        Steps:
        1. Check keywords from plugin['keywords'] against category keywords
        2. Infer from plugin['orchestration']:
           - If orchestration['yolo_mode'] → add 'execution'
           - If orchestration['full_control'] → add 'brainstorming'

        Args:
            plugin: Plugin dictionary containing 'name', 'keywords', and 'orchestration' fields

        Returns:
            Sorted list of category names (may be empty, may contain multiple categories)

        Example:
            >>> categorizer = PluginCategorizer()
            >>> plugin = {
            ...     'name': 'firework',
            ...     'keywords': ['execution', 'workflow'],
            ...     'orchestration': {}
            ... }
            >>> categorizer.categorize_plugin(plugin)
            ['execution']
        """
        categories = set()

        # Step 1: Keyword-based categorization
        plugin_keywords = plugin.get('keywords', [])
        if plugin_keywords:
            for category, category_keyword_list in self.category_keywords.items():
                # Check if any plugin keyword matches any category keyword (case-insensitive)
                for plugin_keyword in plugin_keywords:
                    if isinstance(plugin_keyword, str):
                        if plugin_keyword.lower() in [ck.lower() for ck in category_keyword_list]:
                            categories.add(category)
                            break

        # Step 2: Orchestration-based inference
        orchestration = plugin.get('orchestration', {})
        if orchestration:
            # yolo_mode → execution
            if orchestration.get('yolo_mode'):
                categories.add('execution')
            # full_control → brainstorming
            if orchestration.get('full_control'):
                categories.add('brainstorming')

        # Return sorted list
        return sorted(list(categories))

    def categorize_plugins(self, plugins: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Categorize multiple plugins in batch.

        Args:
            plugins: List of plugin dictionaries

        Returns:
            Dictionary mapping plugin names to their categories

        Example:
            >>> categorizer = PluginCategorizer()
            >>> plugins = [
            ...     {'name': 'plugin1', 'keywords': ['testing'], 'orchestration': {}},
            ...     {'name': 'plugin2', 'keywords': ['execution'], 'orchestration': {}}
            ... ]
            >>> categorizer.categorize_plugins(plugins)
            {'plugin1': ['quality'], 'plugin2': ['execution']}
        """
        result = {}
        for plugin in plugins:
            plugin_name = plugin.get('name', '')
            if plugin_name:
                result[plugin_name] = self.categorize_plugin(plugin)
        return result

    def filter_by_category(self, plugins: List[Dict[str, Any]], category: str) -> List[Dict[str, Any]]:
        """Filter plugins that belong to a specific category.

        Args:
            plugins: List of plugin dictionaries
            category: Category name to filter by

        Returns:
            List of plugins that have the specified category

        Example:
            >>> categorizer = PluginCategorizer()
            >>> plugins = [
            ...     {'name': 'plugin1', 'keywords': ['testing'], 'orchestration': {}},
            ...     {'name': 'plugin2', 'keywords': ['execution'], 'orchestration': {}}
            ... ]
            >>> categorizer.filter_by_category(plugins, 'quality')
            [{'name': 'plugin1', 'keywords': ['testing'], 'orchestration': {}}]
        """
        filtered = []
        for plugin in plugins:
            categories = self.categorize_plugin(plugin)
            if category in categories:
                filtered.append(plugin)
        return filtered
