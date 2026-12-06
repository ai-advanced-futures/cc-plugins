"""Marketplace scanning for available plugins.

This module provides the MarketplaceScanner class for discovering plugins
available in marketplace indexes but not yet installed locally. Features
include 24-hour caching, multi-marketplace support, and installed plugin
filtering.
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List


class MarketplaceScanner:
    """Scan marketplaces for available-not-installed plugins.

    The scanner fetches marketplace index files (with caching), filters out
    already-installed plugins, and returns available plugins with metadata
    indicating they are available for installation.

    Attributes:
        cache_dir: Directory for storing cached marketplace indexes
        cache_ttl: Time-to-live for cached indexes (default: 24 hours)
    """

    def __init__(self, cache_dir: Path):
        """Initialize the marketplace scanner.

        Args:
            cache_dir: Directory path for storing marketplace cache files
        """
        self.cache_dir = cache_dir
        self.cache_ttl = timedelta(hours=24)

        # Ensure cache directory exists
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def scan_marketplaces(
        self,
        marketplace_urls: List[str],
        installed_plugins: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Scan marketplaces and return available plugins.

        Fetches plugin indexes from multiple marketplace URLs, filters out
        installed plugins, and returns the list of available plugins with
        marketplace metadata added.

        Args:
            marketplace_urls: List of marketplace index URLs to scan
            installed_plugins: Dictionary of installed plugins from registry
                Expected format: {'plugins': [{'name': 'plugin-name', ...}, ...]}

        Returns:
            List of available (not installed) plugins, each with:
                - All original plugin metadata
                - 'marketplace_url': URL where plugin was found
                - 'available_not_installed': True

        Example:
            >>> scanner = MarketplaceScanner(Path('/tmp/cache'))
            >>> installed = {'plugins': [{'name': 'installed-plugin'}]}
            >>> available = scanner.scan_marketplaces(
            ...     ['https://marketplace.example.com/index.json'],
            ...     installed
            ... )
        """
        available = []

        for url in marketplace_urls:
            plugins = self._fetch_marketplace_index(url)
            for plugin in plugins:
                if not self._is_installed(plugin['name'], installed_plugins):
                    available.append({
                        **plugin,
                        'marketplace_url': url,
                        'available_not_installed': True
                    })

        return available

    def _fetch_marketplace_index(self, url: str) -> List[Dict[str, Any]]:
        """Fetch marketplace index (with caching).

        Checks if a fresh cache exists for the given marketplace URL.
        If cache is fresh (< 24 hours old), loads from cache.
        If cache is stale or missing, returns empty list.

        Note:
            Actual HTTP fetching will be implemented in Phase 1.5.
            This implementation focuses on the caching mechanism.

        Args:
            url: Marketplace index URL

        Returns:
            List of plugin metadata dictionaries from marketplace
        """
        cache_file = self._get_cache_file(url)

        # Check cache
        if self._is_cache_fresh(cache_file):
            with open(cache_file, 'r') as f:
                return json.load(f)

        # For now, return empty (actual fetching will be Phase 1.5)
        # TODO: Implement actual HTTP fetching
        return []

    def _get_cache_file(self, url: str) -> Path:
        """Get cache file path for marketplace URL.

        Creates a safe filename by hashing the marketplace URL using MD5.
        This ensures that URLs with special characters don't cause filesystem
        issues while maintaining deterministic cache file paths.

        Args:
            url: Marketplace index URL

        Returns:
            Path to cache file for the given URL

        Example:
            >>> scanner = MarketplaceScanner(Path('/tmp/cache'))
            >>> path = scanner._get_cache_file('https://example.com/index.json')
            >>> str(path)
            '/tmp/cache/marketplace-abc123def456.json'
        """
        # Hash URL to get safe filename
        url_hash = hashlib.md5(url.encode()).hexdigest()
        return self.cache_dir / f"marketplace-{url_hash}.json"

    def _is_cache_fresh(self, cache_file: Path) -> bool:
        """Check if cache file is fresh (< 24 hours old).

        Determines cache freshness by comparing the file's modification time
        against the configured cache TTL (time-to-live).

        Args:
            cache_file: Path to cache file to check

        Returns:
            True if cache file exists and is younger than cache_ttl,
            False otherwise

        Example:
            >>> scanner = MarketplaceScanner(Path('/tmp/cache'))
            >>> cache_file = Path('/tmp/cache/marketplace-abc123.json')
            >>> scanner._is_cache_fresh(cache_file)
            False  # Returns False if file doesn't exist
        """
        if not cache_file.exists():
            return False

        mtime = datetime.fromtimestamp(cache_file.stat().st_mtime, tz=timezone.utc)
        age = datetime.now(timezone.utc) - mtime
        return age < self.cache_ttl

    def _is_installed(
        self,
        plugin_name: str,
        installed_plugins: Dict[str, Any]
    ) -> bool:
        """Check if plugin is installed.

        Args:
            plugin_name: Name of plugin to check
            installed_plugins: Dictionary of installed plugins from registry
                Expected format: {'plugins': [{'name': 'plugin-name', ...}, ...]}

        Returns:
            True if plugin is installed, False otherwise

        Example:
            >>> scanner = MarketplaceScanner(Path('/tmp/cache'))
            >>> installed = {'plugins': [{'name': 'test-plugin'}]}
            >>> scanner._is_installed('test-plugin', installed)
            True
            >>> scanner._is_installed('other-plugin', installed)
            False
        """
        plugins_list = installed_plugins.get('plugins', [])

        # Handle both list of dicts and dict formats
        if isinstance(plugins_list, list):
            installed_names = {p['name'] for p in plugins_list if 'name' in p}
        else:
            # If plugins is a dict mapping names to metadata
            installed_names = set(plugins_list.keys())

        return plugin_name in installed_names
