"""
DependencyAnalyzer: Parse DPO dependencies and build execution graph.

This module analyzes DPO dependencies to enable parallel execution of
independent steps while respecting dependency constraints.
"""
import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# Support both relative imports (production) and absolute imports (tests)
try:
    from .mission_state import DPO
except ImportError:
    from mission_state import DPO

logger = logging.getLogger(__name__)


# Keywords indicating independence
INDEPENDENT_KEYWORDS = ['independently', 'in parallel', 'concurrently', 'separate from']


@dataclass
class DependencyGraph:
    """Represents a directed acyclic graph of DPO dependencies."""

    nodes: List[int] = field(default_factory=list)
    edges: List[Tuple[int, int]] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert graph to dictionary for persistence."""
        return {
            "nodes": self.nodes,
            "edges": [{"from": src, "to": dst} for src, dst in self.edges]
        }


class DependencyAnalyzer:
    """
    Analyze DPO dependencies and build execution graph.

    Features:
    - Parses explicit dependencies from DPO dependency list
    - Builds directed acyclic graph (DAG)
    - Identifies independent DPO sets for parallel execution
    - Validates no circular dependencies
    """

    def __init__(self, dpos: List[DPO]):
        """
        Initialize analyzer with DPOs.

        Args:
            dpos: List of DPO objects to analyze
        """
        self.dpos = dpos
        self.graph: Optional[DependencyGraph] = None

    def build_graph(self) -> DependencyGraph:
        """
        Build dependency graph from DPOs.

        Returns:
            DependencyGraph with nodes and edges

        Raises:
            ValueError: If a DPO references a non-existent dependency
        """
        nodes = [dpo.id for dpo in self.dpos]
        edges = []

        for dpo in self.dpos:
            if hasattr(dpo, 'dependencies') and dpo.dependencies:
                for dep_id in dpo.dependencies:
                    # Validate dependency exists
                    if dep_id not in nodes:
                        raise ValueError(
                            f"DPO {dpo.id} depends on non-existent DPO {dep_id}"
                        )
                    edges.append((dep_id, dpo.id))

        self.graph = DependencyGraph(nodes=nodes, edges=edges)
        return self.graph

    def parse_dependencies(self, dpo: DPO) -> List[int]:
        """
        Parse dependency IDs from pathway text using keyword patterns.

        Args:
            dpo: DPO to analyze

        Returns:
            List of DPO IDs this step depends on
        """
        # Check for explicit dependencies first
        if hasattr(dpo, 'dependencies') and dpo.dependencies:
            return dpo.dependencies

        # Check for independence keywords
        pathway_lower = dpo.pathway.lower()
        if any(keyword in pathway_lower for keyword in INDEPENDENT_KEYWORDS):
            return []

        # Parse dependency patterns from text
        dependencies = set()

        # Keywords that may be followed by multiple numbers
        multi_number_keywords = ['assuming', 'requires', 'depends on']

        for keyword in multi_number_keywords:
            if keyword in pathway_lower:
                # Find the keyword position
                keyword_match = re.search(keyword, pathway_lower)
                if keyword_match:
                    # Extract everything after the keyword
                    after_keyword = pathway_lower[keyword_match.end():]
                    # Find all numbers in that portion (until we hit a period or end)
                    section = after_keyword.split('.')[0]  # Stop at period
                    numbers = re.findall(r'\d+', section)
                    for num_str in numbers:
                        dep_id = int(num_str)
                        # Only add if the ID exists in our DPO list
                        if any(d.id == dep_id for d in self.dpos):
                            dependencies.add(dep_id)

        # For other patterns, use single-match regex
        single_number_patterns = [
            r'after\s+(?:step\s+|dpo\s+)?(\d+)',
            r'once\s+(?:step\s+|dpo\s+)?(\d+)',
            r'when\s+(?:step\s+|dpo\s+)?(\d+)',
        ]

        for pattern in single_number_patterns:
            matches = re.finditer(pattern, pathway_lower)
            for match in matches:
                dep_id = int(match.group(1))
                # Only add if the ID exists in our DPO list
                if any(d.id == dep_id for d in self.dpos):
                    dependencies.add(dep_id)

        return sorted(list(dependencies))

    def get_independent_sets(self) -> List[List[int]]:
        """
        Group DPOs into waves that can execute in parallel.

        Uses topological sort to identify levels where all dependencies
        at previous levels are satisfied.

        Returns:
            List of lists, where each inner list is a wave of DPO IDs
            that can execute concurrently.

        Example:
            [[1], [2, 3], [4]] means:
            - Wave 1: DPO 1
            - Wave 2: DPOs 2 and 3 (in parallel)
            - Wave 3: DPO 4
        """
        if not self.graph:
            self.build_graph()

        # Build adjacency list and in-degree count
        in_degree = {node: 0 for node in self.graph.nodes}
        children = {node: [] for node in self.graph.nodes}

        for src, dst in self.graph.edges:
            in_degree[dst] += 1
            children[src].append(dst)

        # Topological sort by levels
        waves = []
        remaining = set(self.graph.nodes)

        while remaining:
            # Find all nodes with no remaining dependencies
            current_wave = [
                node for node in remaining
                if in_degree[node] == 0
            ]

            if not current_wave:
                # Should not happen if graph is acyclic
                raise ValueError(
                    f"Circular dependency detected among DPOs: {sorted(list(remaining))}"
                )

            waves.append(sorted(current_wave))

            # Remove current wave nodes and update in-degrees
            for node in current_wave:
                remaining.remove(node)
                for child in children[node]:
                    in_degree[child] -= 1

        return waves
