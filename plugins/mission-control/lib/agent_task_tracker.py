"""Agent task tracking for teams foundation.

Tracks which agent worked on which DPO step for future agent teams coordination.
"""

from typing import Dict, Optional

from time_utils import utc_now_iso

# Constants
STATUS_WORKING = "working"
STATUS_COMPLETED = "completed"


class AgentTaskTracker:
    """Track agent task assignments and completion."""

    def __init__(self):
        """Initialize empty task tracker."""
        self.tasks: Dict[str, Dict] = {}

    def record_agent_task(
        self,
        agent_id: str,
        agent_type: str,
        assigned_step: str,
        plugin_name: str
    ) -> None:
        """
        Record that an agent was spawned for a step.

        Args:
            agent_id: Task ID from Task() tool
            agent_type: Agent subtype (e.g., "code-reviewer")
            assigned_step: Step ID (e.g., "2.3")
            plugin_name: Plugin providing the agent
        """
        self.tasks[agent_id] = {
            "agent_type": agent_type,
            "assigned_step": assigned_step,
            "plugin_name": plugin_name,
            "status": STATUS_WORKING,
            "started_at": utc_now_iso()
        }

    def get_agent_task(self, agent_id: str) -> Optional[Dict]:
        """
        Get task info for an agent.

        Args:
            agent_id: Task ID

        Returns:
            Task info dict or None if not found
        """
        return self.tasks.get(agent_id)

    def complete_agent_task(
        self,
        agent_id: str,
        outcome: str
    ) -> None:
        """
        Mark agent task as completed.

        Args:
            agent_id: Task ID
            outcome: Outcome description (e.g., "success", "failed")
        """
        if agent_id in self.tasks:
            self.tasks[agent_id]["status"] = STATUS_COMPLETED
            self.tasks[agent_id]["completed_at"] = utc_now_iso()
            self.tasks[agent_id]["outcome"] = outcome

    def to_state_dict(self) -> list:
        """
        Convert to state dict for persistence.

        Returns:
            List of agent task dicts for execution-state.yaml
        """
        return [
            {
                "agent_id": agent_id,
                **task_info
            }
            for agent_id, task_info in self.tasks.items()
        ]
