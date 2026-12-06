"""
DPOOrchestrator: Orchestrate DPO execution with optional parallelization.

This module decides between sequential and parallel execution modes,
manages concurrency limits, and coordinates task creation for agent teams.
"""
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

# Support both relative imports (production) and absolute imports (tests)
try:
    from .dependency_analyzer import DependencyAnalyzer
    from .mission_state import DPO, MissionState
except ImportError:
    from dependency_analyzer import DependencyAnalyzer
    from mission_state import DPO, MissionState

logger = logging.getLogger(__name__)

# Minimum DPOs required to use parallel (agent-teams) execution mode.
# Must match wave_manager.py spawn_threshold_dpos (source of truth).
MIN_DPOS_FOR_PARALLEL = 4


@dataclass
class TaskListItem:
    """Task list item for Claude Code agent teams."""

    id: str
    title: str
    description: str
    dependencies: List[str]
    metadata: Dict


class DPOOrchestrator:
    """
    Orchestrate DPO execution with optional parallelization.

    Responsibilities:
    - Detect if agent teams should be used
    - Convert DPOs to task list items
    - Enforce concurrency limits
    - Manage task queue
    - Switch between sequential/parallel modes
    """

    MAX_CONCURRENT_AGENTS = 5
    MIN_DPOS_FOR_PARALLEL = MIN_DPOS_FOR_PARALLEL  # module-level constant

    def __init__(self, mission_state: MissionState, agent_teams_enabled: bool = False,
                 max_concurrent: Optional[int] = None):
        """
        Initialize orchestrator.

        Args:
            mission_state: Current mission state with DPOs
            agent_teams_enabled: Whether agent teams feature is enabled
            max_concurrent: Maximum concurrent agents (default: 5)
        """
        self.mission_state = mission_state
        self.agent_teams_enabled = agent_teams_enabled
        self.max_concurrent = max_concurrent or self.MAX_CONCURRENT_AGENTS
        self.active_agents: List[str] = []
        self.queued_dpos: List[int] = []

        # Determine execution mode
        self.execution_mode = self._determine_execution_mode()

        # Build dependency graph
        self.analyzer = DependencyAnalyzer(mission_state.dpos)
        if len(mission_state.dpos) > 0:
            self.analyzer.build_graph()

    def _determine_execution_mode(self) -> str:
        """
        Determine if sequential or parallel execution should be used.

        Returns:
            "sequential" or "parallel"
        """
        if not self.agent_teams_enabled:
            return "sequential"

        if len(self.mission_state.dpos) < self.MIN_DPOS_FOR_PARALLEL:
            return "sequential"

        # Check if there's any independent work
        analyzer = DependencyAnalyzer(self.mission_state.dpos)
        if len(self.mission_state.dpos) > 0:
            analyzer.build_graph()
            waves = analyzer.get_independent_sets()
            has_parallel_waves = any(len(wave) > 1 for wave in waves)

            if not has_parallel_waves:
                return "sequential"

        return "parallel"

    def should_use_agent_teams(self) -> bool:
        """
        Check if agent teams should be used for this mission.

        Returns:
            True if parallel execution warranted, False otherwise
        """
        return self.execution_mode == "parallel"

    def create_task_list(self) -> List[TaskListItem]:
        """
        Convert DPOs to task list items for agent teams.

        Returns:
            List of TaskListItem objects
        """
        task_items = []

        for dpo in self.mission_state.dpos:
            task_item = self.create_task_list_item(dpo)
            task_items.append(task_item)

        return task_items

    def create_task_list_item(self, dpo: DPO) -> TaskListItem:
        """
        Convert a single DPO to a task list item.

        Args:
            dpo: DPO to convert

        Returns:
            TaskListItem for agent teams
        """
        # Build dependency references
        dependencies = []
        if hasattr(dpo, 'dependencies') and dpo.dependencies:
            dependencies = [f"dpo-{dep_id}" for dep_id in dpo.dependencies]

        # Build metadata
        metadata = {
            "dpo_id": dpo.id,
            "mission_goal": self.mission_state.goal,
            "duration_estimate": dpo.duration_estimate,
            "outcome_criteria": dpo.outcome,
        }

        # Add plugin recommendation if available
        if hasattr(dpo, 'assigned_plugin') and dpo.assigned_plugin:
            metadata["plugin_recommendation"] = dpo.assigned_plugin

        return TaskListItem(
            id=f"dpo-{dpo.id}",
            title=dpo.pathway,
            description=f"""
Execute DPO {dpo.id} for mission: {self.mission_state.goal}

**Pathway:** {dpo.pathway}
**Success Criteria:** {dpo.outcome}
**Estimated Duration:** {dpo.duration_estimate}

Complete this step and report results.
        """.strip(),
            dependencies=dependencies,
            metadata=metadata
        )

    def should_spawn_agent(self) -> bool:
        """
        Check if another agent can be spawned.

        Returns:
            True if under concurrency limit, False otherwise
        """
        return len(self.active_agents) < self.max_concurrent

    def queue_or_spawn(self, dpo_id: int) -> bool:
        """
        Queue DPO or spawn agent if under limit.

        Args:
            dpo_id: ID of DPO to execute

        Returns:
            True if spawned immediately, False if queued
        """
        if self.should_spawn_agent():
            self.active_agents.append(str(dpo_id))  # R5: populate active_agents to enforce limit
            logger.info(f"Spawning agent for DPO {dpo_id}")
            return True
        else:
            self.queued_dpos.append(dpo_id)
            logger.info(f"Queued DPO {dpo_id} (limit: {self.max_concurrent})")
            return False

    def on_agent_complete(self, agent_id: str) -> Optional[int]:
        """
        Handle agent completion and process queue.

        Args:
            agent_id: ID of completed agent

        Returns:
            Next DPO ID to process, or None if queue empty
        """
        if agent_id in self.active_agents:
            self.active_agents.remove(agent_id)

        # Process queue if slots available
        if self.queued_dpos and self.should_spawn_agent():
            next_dpo = self.queued_dpos.pop(0)
            logger.info(f"Processing queued DPO {next_dpo}")
            return next_dpo

        return None
