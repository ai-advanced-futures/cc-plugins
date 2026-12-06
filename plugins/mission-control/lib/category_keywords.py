"""Category keywords for plugin categorization.

This module defines the keyword mappings used to categorize plugins based on
their purpose and functionality. These keywords are matched against plugin
metadata (particularly the 'keywords' field) to determine plugin categories.

Categories:
    - brainstorming: Planning, design, exploration phases
    - execution: Implementation, automation, deployment
    - quality: Testing, review, validation
    - analysis: Investigation, documentation, metrics
    - business: Business, legal, financial, strategic goals

Shared complexity constants (single source of truth):
    - COMPLEX_KEYWORDS: frozenset of keywords indicating a complex goal
    - SIMPLE_KEYWORDS: frozenset of keywords indicating a simple goal
"""

from typing import Dict, FrozenSet, List

CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    'brainstorming': [
        'brainstorming', 'ideation', 'design', 'exploration',
        'requirements', 'planning', 'architecture',
        'concept', 'discovery', 'research'
    ],
    'execution': [
        'execution', 'implementation', 'autonomous', 'parallel',
        'workflow', 'automation', 'orchestration', 'deployment',
        'build', 'compile', 'run'
    ],
    'quality': [
        'quality', 'review', 'testing', 'verification',
        'validation', 'qa', 'test', 'check', 'lint',
        'coverage', 'security', 'audit'
    ],
    'analysis': [
        'analysis', 'exploration', 'understanding', 'documentation',
        'investigate', 'debug', 'trace', 'profiling',
        'metrics', 'monitoring', 'reporting'
    ],
    'business': [
        'business', 'partnership', 'strategy', 'venture', 'startup',
        'founder', 'incorporation', 'stakeholder', 'board', 'memo',
        'legal', 'lawyer', 'contract', 'agreement', 'compliance',
        'tax', 'cpa', 'financial', 'equity', 'capital', 'investment',
        'revenue', 'profit', 'funding', 'valuation', 'due-diligence',
        'brief', 'roadmap', 'execution-plan', 'mission'
    ]
}

# ---------------------------------------------------------------------------
# Canonical complexity keyword sets — single source of truth for all lib modules.
#
# Union of keywords previously duplicated across:
#   - lib/pre_flight.py         (PreFlightAnalyzer.COMPLEX_KEYWORDS / SIMPLE_KEYWORDS)
#   - lib/complexity_evaluator.py (ComplexityEvaluator.COMPLEX_KEYWORDS / SIMPLE_KEYWORDS)
#   - lib/discovery_triggers.py  (local complex_keywords inside _calculate_complexity)
# ---------------------------------------------------------------------------

COMPLEX_KEYWORDS: FrozenSet[str] = frozenset([
    # pre_flight.py originals
    "refactor", "migrate", "redesign", "implement", "architecture",
    "system", "framework", "infrastructure", "integration",
    # complexity_evaluator.py originals (non-overlapping)
    "authentication", "payment", "dashboard", "platform",
    # discovery_triggers.py originals (non-overlapping)
    "architect", "overhaul", "transform", "integrate",
    # Additional terms from task specification
    "rebuild", "rewrite", "restructure", "modernize",
])

SIMPLE_KEYWORDS: FrozenSet[str] = frozenset([
    # pre_flight.py originals
    "fix", "update", "add", "change", "modify", "adjust", "correct", "tweak", "patch",
    # Additional terms from task specification
    "rename", "move", "delete", "remove", "cleanup", "format",
])
