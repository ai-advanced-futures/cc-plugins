# lib/complexity_evaluator.py
from dataclasses import dataclass
from typing import List

from mission_state import DPO

try:
    from .category_keywords import COMPLEX_KEYWORDS, SIMPLE_KEYWORDS
except ImportError:
    from category_keywords import COMPLEX_KEYWORDS, SIMPLE_KEYWORDS

@dataclass
class ComplexityMetrics:
    """Complexity metrics for a DPO."""
    files_modified: int
    layers_affected: List[str]  # ["ui", "api", "db", "infrastructure", "config"]
    architectural_decisions: bool
    discovery_required: bool
    cross_cutting: bool
    delegation_strategy: str  # "direct_plugin" or "child_mission"
    reasoning: str

class ComplexityEvaluator:
    """Evaluates DPO complexity to determine delegation strategy."""

    # Thresholds
    FILE_THRESHOLD = 15

    LAYER_KEYWORDS = {
        "ui": ["component", "page", "view", "frontend", "react", "UI"],
        "api": ["endpoint", "route", "API", "controller", "handler"],
        "db": ["database", "migration", "model", "schema", "query"],
        "infrastructure": ["deploy", "CI/CD", "docker", "kubernetes"],
        "config": ["config", "environment", "settings"]
    }

    def estimate_files(self, dpo: DPO) -> int:
        """
        Estimate number of files modified based on DPO pathway.

        Simple heuristic:
        - Simple keywords: 3-8 files
        - Complex keywords: 15-30 files
        - Multi-word complexity: scale up
        """
        pathway_lower = dpo.pathway.lower()

        # Count both types first
        simple_matches = sum(1 for keyword in SIMPLE_KEYWORDS
                            if keyword in pathway_lower)
        complex_matches = sum(1 for keyword in COMPLEX_KEYWORDS
                             if keyword in pathway_lower)

        # Prioritize complex over simple (complex signals override simple)
        if complex_matches > 0:
            # Scale with matches: 15-30 files range
            return min(30, 15 + complex_matches * 3)
        elif simple_matches > 0:
            # Scale with matches: 3-8 files range
            return min(8, 3 + simple_matches * 2)

        # Default: medium complexity
        return 10

    def identify_layers(self, dpo: DPO) -> List[str]:
        """Identify which architectural layers this DPO affects."""
        pathway_lower = dpo.pathway.lower()
        layers = []

        for layer, keywords in self.LAYER_KEYWORDS.items():
            if any(keyword.lower() in pathway_lower for keyword in keywords):
                layers.append(layer)

        # Default: assume API layer if unclear
        if not layers:
            layers.append("api")

        return layers

    def evaluate(self, dpo: DPO) -> ComplexityMetrics:
        """
        Evaluate DPO complexity using multi-dimensional metrics.

        Returns ComplexityMetrics with delegation strategy determination.
        """
        files = self.estimate_files(dpo)
        layers = self.identify_layers(dpo)

        # Simple heuristics for other dimensions
        architectural = any(keyword in dpo.pathway.lower()
                           for keyword in ["architecture", "refactor", "redesign"])
        discovery = any(keyword in dpo.pathway.lower()
                       for keyword in ["explore", "research", "investigate"])
        cross_cutting = any(keyword in dpo.pathway.lower()
                           for keyword in ["auth", "logging", "error handling"])

        # Determine delegation strategy
        if (files < self.FILE_THRESHOLD and
            len(layers) == 1 and
            not architectural and
            not discovery and
            not cross_cutting):
            strategy = "direct_plugin"
            reasoning = f"Simple task: {files} files, single layer ({layers[0]}), no architectural decisions"
        else:
            strategy = "child_mission"
            reasons = []
            if files >= self.FILE_THRESHOLD:
                reasons.append(f"{files} files")
            if len(layers) > 1:
                reasons.append(f"multi-layer ({', '.join(layers)})")
            if architectural:
                reasons.append("architectural decisions")
            if discovery:
                reasons.append("discovery required")
            if cross_cutting:
                reasons.append("cross-cutting concerns")

            reasoning = f"Complex task: {', '.join(reasons)}"

        return ComplexityMetrics(
            files_modified=files,
            layers_affected=layers,
            architectural_decisions=architectural,
            discovery_required=discovery,
            cross_cutting=cross_cutting,
            delegation_strategy=strategy,
            reasoning=reasoning
        )
