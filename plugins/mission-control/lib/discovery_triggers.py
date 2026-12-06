"""Discovery trigger heuristics.

This module provides functionality to determine when to automatically trigger
plugin discovery based on mission goal complexity, with built-in throttling
and user preference tracking.

The trigger system considers:
- Explicit user requests (always honored)
- Goal complexity based on length, keywords, and structure
- Throttling to prevent spam (30-minute cooldown)
- User decline history (respect repeated "no" responses)

This ensures discovery runs intelligently without being intrusive.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

try:
    from .category_keywords import COMPLEX_KEYWORDS
except ImportError:
    from category_keywords import COMPLEX_KEYWORDS


class DiscoveryTriggers:
    """Determine when to auto-trigger discovery.

    This class implements heuristics to decide whether plugin discovery
    should be automatically triggered based on mission goal complexity
    and user interaction patterns.

    Attributes:
        COMPLEXITY_THRESHOLD: Minimum complexity score to trigger (default: 30)
        THROTTLE_MINUTES: Cooldown period between discoveries (default: 30)
        MAX_DECLINES_PER_HOUR: Maximum user declines before pausing (default: 2)
        last_discovery_time: Timestamp of last discovery trigger
        decline_history: List of user decline timestamps
    """

    # Trigger thresholds and limits
    COMPLEXITY_THRESHOLD = 30
    THROTTLE_MINUTES = 30
    MAX_DECLINES_PER_HOUR = 2

    def __init__(self) -> None:
        """Initialize discovery trigger tracker.

        Starts with no discovery history and empty decline tracking.
        """
        self.last_discovery_time: Optional[datetime] = None
        self.decline_history: list[datetime] = []

    def should_trigger_discovery(
        self,
        goal: str,
        explicit_trigger: bool = False
    ) -> bool:
        """Determine if discovery should be triggered.

        Args:
            goal: User's mission goal text
            explicit_trigger: True if user explicitly requested discovery

        Returns:
            True if discovery should run, False otherwise

        Decision logic:
            1. If explicit_trigger=True: always return True
            2. If throttled (< 30 min since last): return False
            3. If too many declines (>= 2 in last hour): return False
            4. Calculate complexity score
            5. Return complexity >= 30

        Example:
            >>> triggers = DiscoveryTriggers()
            >>> goal = "Implement comprehensive testing framework with refactor"
            >>> triggers.should_trigger_discovery(goal)
            True
        """
        # Always honor explicit user requests
        if explicit_trigger:
            return True

        # Check throttling to prevent spam
        if self._is_throttled():
            return False

        # Respect user preferences (too many declines)
        if self._too_many_recent_declines():
            return False

        # Calculate goal complexity and decide
        complexity = self._calculate_complexity(goal)
        return complexity >= self.COMPLEXITY_THRESHOLD

    def _calculate_complexity(self, goal: str) -> int:
        """Calculate complexity score (0-100).

        Scoring factors:
        - Word count: >50 words = +20, >20 words = +10
        - Complexity keywords (each match +10):
          ['refactor', 'migrate', 'architect', 'redesign',
           'overhaul', 'transform', 'integrate', 'implement']
        - Multiple phases mentioned (>= 2 phase indicators = +15):
          ['phase', 'step', 'stage', 'part', 'first', 'then']
        - Multiple "and" conjunctions (>= 3 = +10)

        Args:
            goal: Mission goal text

        Returns:
            Complexity score from 0 to 100 (capped)

        Example:
            >>> triggers = DiscoveryTriggers()
            >>> goal = "Implement testing in multiple phases with refactor"
            >>> score = triggers._calculate_complexity(goal)
            >>> score >= 30
            True
        """
        score = 0

        # Length-based complexity
        word_count = len(goal.split())
        if word_count > 50:
            score += 20
        elif word_count > 20:
            score += 10

        # Complexity keywords detection (uses canonical set from category_keywords)
        matches = sum(1 for kw in COMPLEX_KEYWORDS if kw in goal.lower())
        score += matches * 10

        # Multiple phases mentioned
        phase_indicators = ['phase', 'step', 'stage', 'part', 'first', 'then']
        phase_mentions = sum(1 for ind in phase_indicators if ind in goal.lower())
        if phase_mentions >= 2:
            score += 15

        # Multiple "and" conjunctions
        and_count = goal.lower().count(' and ')
        if and_count >= 3:
            score += 10

        # Cap score at 100
        return min(score, 100)

    def _is_throttled(self) -> bool:
        """Check if within throttle window.

        Returns:
            True if < 30 minutes since last_discovery_time.
            False if last_discovery_time is None.

        Example:
            >>> triggers = DiscoveryTriggers()
            >>> triggers._is_throttled()
            False
            >>> triggers.record_discovery()
            >>> triggers._is_throttled()
            True
        """
        if self.last_discovery_time is None:
            return False

        elapsed = datetime.now(timezone.utc) - self.last_discovery_time
        return elapsed < timedelta(minutes=self.THROTTLE_MINUTES)

    def _too_many_recent_declines(self) -> bool:
        """Check if too many recent declines.

        Filters decline_history to last hour.
        Returns True if >= 2 declines in last hour.

        Returns:
            True if user has declined >= 2 times in last hour,
            False otherwise.

        Example:
            >>> triggers = DiscoveryTriggers()
            >>> triggers._too_many_recent_declines()
            False
            >>> triggers.record_decline()
            >>> triggers.record_decline()
            >>> triggers._too_many_recent_declines()
            True
        """
        # Filter declines to last hour only
        one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
        recent_declines = [
            d for d in self.decline_history
            if d > one_hour_ago
        ]
        return len(recent_declines) >= self.MAX_DECLINES_PER_HOUR

    def record_discovery(self) -> None:
        """Record that discovery was triggered.

        Sets last_discovery_time to current timestamp.
        Used for throttling calculations.

        Example:
            >>> triggers = DiscoveryTriggers()
            >>> triggers.record_discovery()
            >>> triggers.last_discovery_time is not None
            True
        """
        self.last_discovery_time = datetime.now(timezone.utc)

    def record_decline(self) -> None:
        """Record that user declined discovery.

        Appends current timestamp to decline_history.
        Used to respect user preferences and avoid being pushy.

        Example:
            >>> triggers = DiscoveryTriggers()
            >>> triggers.record_decline()
            >>> len(triggers.decline_history)
            1
        """
        self.decline_history.append(datetime.now(timezone.utc))
