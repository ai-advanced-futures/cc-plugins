"""
TeamCoordinator: Track agent team state and progress.

This module manages the AgentTeam data structure, tracking teammate
assignments, progress, and completed DPOs for mission orchestration.
"""
import logging
from typing import Optional

from mission_state import AgentTeam, AgentTeammate, MissionState

logger = logging.getLogger(__name__)


class TeamCoordinator:
    """
    Track agent team state and progress.

    Responsibilities:
    - Initialize AgentTeam structure
    - Register teammates and track assignments
    - Update teammate status and progress
    - Handle task completion events
    - Serialize team state for persistence
    """

    def __init__(self, mission_state: MissionState):
        """
        Initialize coordinator.

        Args:
            mission_state: Current mission state
        """
        self.mission_state = mission_state
        self.agent_team: Optional[AgentTeam] = None

    def initialize_team(self, team_name: str) -> AgentTeam:
        """
        Create agent team structure.

        Args:
            team_name: Name for the team

        Returns:
            Initialized AgentTeam
        """
        lead_agent = AgentTeammate(
            name="orchestrator",
            agent_id=None,  # Lead is main session
            model="sonnet",
            role="Mission Coordinator",
            status="coordinating"
        )

        self.agent_team = AgentTeam(
            team_name=team_name,
            lead_agent=lead_agent,
            teammates=[]
        )

        # Update mission state
        self.mission_state.agent_team = self.agent_team

        logger.info(f"Initialized team: {team_name}")
        return self.agent_team

    def add_teammate(self, team: AgentTeam, agent_id: str,
                    dpo_id: int, model: str = "sonnet") -> AgentTeammate:
        """
        Register a new teammate for a DPO.

        Args:
            team: AgentTeam to add to
            agent_id: Agent ID from Task() spawn
            dpo_id: DPO being assigned
            model: Model type (default: sonnet)

        Returns:
            Created AgentTeammate
        """
        # Find DPO
        dpo = next((d for d in self.mission_state.dpos if d.id == dpo_id), None)
        if not dpo:
            raise ValueError(f"DPO {dpo_id} not found")

        teammate = AgentTeammate(
            name=f"specialist-{dpo_id}",
            agent_id=agent_id,
            model=model,
            role=f"DPO {dpo_id}: {dpo.pathway[:50]}...",
            status="working",
            current_dpo=dpo_id,
            completed_dpos=[]
        )

        team.teammates.append(teammate)

        logger.info(f"Added teammate {agent_id} for DPO {dpo_id}")
        return teammate

    def update_teammate_status(self, agent_id: str, status: str) -> None:
        """
        Update teammate work status.

        Args:
            agent_id: ID of teammate
            status: New status (idle/working/blocked/completed)
        """
        if not self.agent_team:
            raise ValueError("Team not initialized")

        teammate = next(
            (t for t in self.agent_team.teammates if t.agent_id == agent_id),
            None
        )

        if not teammate:
            raise ValueError(f"Teammate {agent_id} not found")

        teammate.status = status
        logger.info(f"Updated {agent_id} status to {status}")

    def on_task_complete(self, task_id: str, agent_id: str) -> None:
        """
        Handle task completion event.

        Args:
            task_id: Task ID (e.g., "dpo-1")
            agent_id: Agent that completed the task
        """
        if not self.agent_team:
            raise ValueError("Team not initialized")

        # Extract DPO ID from task ID
        if not task_id.startswith("dpo-"):
            raise ValueError(f"Invalid task ID format: {task_id}")

        dpo_id = int(task_id.split("-")[1])

        # Find teammate
        teammate = next(
            (t for t in self.agent_team.teammates if t.agent_id == agent_id),
            None
        )

        if not teammate:
            raise ValueError(f"Teammate {agent_id} not found")

        # Update teammate
        teammate.completed_dpos.append(dpo_id)
        teammate.status = "idle"
        teammate.current_dpo = None

        # Update DPO status
        dpo = next((d for d in self.mission_state.dpos if d.id == dpo_id), None)
        if dpo:
            dpo.status = "completed"

        logger.info(f"Task {task_id} completed by {agent_id}")

    def get_team_state(self) -> dict:
        """
        Serialize team state for persistence.

        Returns:
            Dictionary representation of team state
        """
        if not self.agent_team:
            return {
                "enabled": False,
                "team_name": None,
                "lead_agent": None,
                "teammates": []
            }

        return {
            "enabled": True,
            "team_name": self.agent_team.team_name,
            "lead_agent": {
                "name": self.agent_team.lead_agent.name,
                "agent_id": self.agent_team.lead_agent.agent_id,
                "model": self.agent_team.lead_agent.model,
                "role": self.agent_team.lead_agent.role,
                "status": self.agent_team.lead_agent.status,
                "current_dpo": self.agent_team.lead_agent.current_dpo,
                "completed_dpos": self.agent_team.lead_agent.completed_dpos
            },
            "teammates": [
                {
                    "name": t.name,
                    "agent_id": t.agent_id,
                    "model": t.model,
                    "role": t.role,
                    "status": t.status,
                    "current_dpo": t.current_dpo,
                    "completed_dpos": t.completed_dpos
                }
                for t in self.agent_team.teammates
            ]
        }
