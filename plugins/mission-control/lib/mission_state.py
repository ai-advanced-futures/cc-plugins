"""Mission state data structures for mission-control.

This module defines the core data structures used to represent and manage
mission state throughout the mission lifecycle. Uses dataclasses for clean,
typed data structures with default values.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from plan_entry import depends_on
from time_utils import utc_now_iso

# Valid DPO types — 12 primary types from gate-protocol.yaml.
# Note: "research" is NOT a valid type; use "analysis" for research-type work.
VALID_DPO_TYPES: frozenset = frozenset({
    "implementation", "refactor", "documentation", "deployment",
    "testing", "review", "analysis", "strategy", "coordination",
    "simulation", "design", "architecture",
})


@dataclass
class DPO:
    """Duration-Pathway-Outcome milestone.

    Represents a single milestone in a mission plan, following the Navy SEALs
    DPO methodology for goal decomposition.

    Attributes:
        id: Unique identifier for this DPO
        pathway: Description of the approach/method to achieve the outcome
        outcome: Measurable success criteria for completion
        duration_estimate: Estimated time to complete (e.g., "30 minutes", "2 hours")
        assigned_to: Agent name/ID assigned to execute this DPO
        assigned_plugin: Plugin name assigned to execute this DPO
        status: Current status (pending, in_progress, completed, failed)
        started_at: ISO 8601 timestamp when execution started
        completed_at: ISO 8601 timestamp when execution completed
        actual_duration_minutes: Actual time taken in minutes
        actual_tokens: Actual token count used
        actual_cost_usd: Actual cost in USD
        deliverable: Path or description of the deliverable artifact
        dependencies: List of DPO IDs this step depends on (Phase 3); the key is `depends_on`
    """

    id: int
    pathway: str
    outcome: str
    duration_estimate: str = ""
    assigned_to: Optional[str] = None
    assigned_plugin: Optional[str] = None
    status: str = "pending"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    actual_duration_minutes: Optional[int] = None
    actual_tokens: Optional[int] = None
    actual_cost_usd: Optional[float] = None
    deliverable: Optional[str] = None
    dependencies: List[int] = field(default_factory=list)

    # Optional narrative/display fields (added in v1.7.0 audit — unified from narrative_generator.py)
    duration_seconds: Optional[int] = None       # for narrative rendering
    cost_dollars: Optional[float] = None         # estimated cost for display
    checkpoint_question: Optional[str] = None    # shown at DPO checkpoint

    # Verification config (added in v2.0.0) — e.g. {"method": "command_output"}
    verification: Optional[Dict] = None

    # Classification and quality fields (added in v3.8.0)
    dpo_type: str = "implementation"     # e.g. "implementation", "design", "architecture", "analysis", "strategy"
    spec_quality: str = "medium"          # e.g. "low", "medium", "high"
    duration_hours: Optional[float] = None  # numeric duration for scheduling/analytics

    @property
    def name(self) -> str:
        """Human-readable name — returns pathway (DPOs are identified by their pathway)."""
        return self.pathway

    @property
    def pathway_summary(self) -> str:
        """First line of pathway, stripped and truncated to 120 characters."""
        return self.pathway.split("\n")[0].strip()[:120]

    @classmethod
    def from_dict(cls, data: dict) -> "DPO":
        """Create DPO from dictionary.

        Args:
            data: Dict with DPO fields

        Returns:
            DPO instance with all recognised fields populated
        """
        return cls(
            id=data["id"],
            pathway=data["pathway"],
            outcome=data["outcome"],
            duration_estimate=data.get("duration_estimate", ""),
            assigned_to=data.get("assigned_to"),
            assigned_plugin=data.get("assigned_plugin"),
            status=data.get("status", "pending"),
            started_at=data.get("started_at"),
            completed_at=data.get("completed_at"),
            actual_duration_minutes=data.get("actual_duration_minutes"),
            actual_tokens=data.get("actual_tokens"),
            actual_cost_usd=data.get("actual_cost_usd"),
            deliverable=data.get("deliverable"),
            dependencies=depends_on(data)[0],
            duration_seconds=data.get("duration_seconds"),
            cost_dollars=data.get("cost_dollars"),
            checkpoint_question=data.get("checkpoint_question"),
            verification=data.get("verification"),
            dpo_type=data.get("dpo_type", "implementation"),
            spec_quality=data.get("spec_quality", "medium"),
            duration_hours=data.get("duration_hours"),
        )

    def to_dict(self) -> dict:
        """Convert DPO to dictionary, omitting None values."""
        result = {
            "id": self.id,
            "pathway": self.pathway,
            "outcome": self.outcome,
            "duration_estimate": self.duration_estimate,
            "status": self.status,
            "depends_on": self.dependencies,
            "dpo_type": self.dpo_type,
            "spec_quality": self.spec_quality,
        }
        # Optional fields — only include when set
        optional_fields = [
            "assigned_to", "assigned_plugin", "started_at", "completed_at",
            "actual_duration_minutes", "actual_tokens", "actual_cost_usd",
            "deliverable", "duration_seconds", "cost_dollars", "checkpoint_question",
            "verification",
        ]
        for field_name in optional_fields:
            value = getattr(self, field_name)
            if value is not None:
                result[field_name] = value
        if self.duration_hours is not None:
            result["duration_hours"] = self.duration_hours
        return result


@dataclass
class AgentTeammate:
    """Agent team member.

    Represents a single agent (lead or specialist) in an agent team.

    Attributes:
        name: Display name for this agent
        agent_id: Unique identifier if spawned via Task() or Skill()
        model: Model type (sonnet, opus, haiku)
        role: Role description (e.g., "Testing Specialist", "Code Reviewer")
        status: Current status (idle, working, blocked, completed)
        current_dpo: ID of DPO currently being worked on
        completed_dpos: List of DPO IDs this agent has completed
    """

    name: str
    agent_id: Optional[str] = None
    model: str = "sonnet"
    role: Optional[str] = None
    status: str = "idle"
    current_dpo: Optional[int] = None
    completed_dpos: List[int] = field(default_factory=list)


@dataclass
class AgentTeam:
    """Agent team configuration.

    Represents the complete team structure for a mission, including lead
    and specialist agents.

    Attributes:
        team_name: Name for this team
        lead_agent: The lead agent coordinating the mission
        teammates: List of specialist agents on the team
    """

    team_name: str
    lead_agent: AgentTeammate
    teammates: List[AgentTeammate] = field(default_factory=list)


@dataclass
class Reassessment:
    """Reassessment event.

    Records when and why a mission was reassessed, what was analyzed,
    and what changes were recommended/applied.

    Attributes:
        id: Unique identifier for this reassessment
        timestamp: ISO 8601 timestamp of reassessment
        trigger: What triggered the reassessment (dpo_checkpoint, plugin_failure,
                 preference_change, new_plugin)
        dpo_completed: ID of DPO that was just completed (if checkpoint trigger)
        dpo_next: ID of next DPO to execute
        analysis: Dict containing analysis results (capabilities, gaps, risks)
        recommendation: Dict containing recommendations (strategy, plugins, changes)
        user_decision: User's decision on the recommendation
        applied_at: ISO 8601 timestamp when recommendation was applied
    """

    id: int
    timestamp: str
    trigger: str  # dpo_checkpoint, plugin_failure, preference_change, new_plugin
    dpo_completed: Optional[int] = None
    dpo_next: Optional[int] = None
    analysis: Dict = field(default_factory=dict)
    recommendation: Dict = field(default_factory=dict)
    user_decision: Optional[str] = None
    applied_at: Optional[str] = None


@dataclass
class MissionState:
    """Complete mission state.

    Central data structure containing all information about a mission,
    from initiation through completion.

    Attributes:
        mission_id: Unique identifier for this mission
        state: Current state in the state machine
        goal: User's high-level goal statement
        created_at: ISO 8601 timestamp when mission was created
        updated_at: ISO 8601 timestamp of last update
        complexity_score: Complexity score (0-100)
        triggered_by: How mission was initiated (manual, auto, hook)
        discovery: Discovery results (plugins scanned, recommendations, etc.)
        user_preferences: User preferences (control mode, methodology, optimization)
        agent_team: Agent team configuration if using agent teams
        dpos: List of DPO milestones for this mission
        reassessments: List of reassessment events
        cost_tracking: Cost and resource tracking data
        permissions: Permissions and safety guardrails
        dpo_assessments: v2.0.0 — list of per-DPO quality assessment dicts from risk_scorer
        installed_plugins: v2.0.0 — list of installed plugin names for dependency checks
        completed_dpo_ids: v2.0.0 — list of completed DPO IDs tracked by sim_agent_dispatcher
    """

    mission_id: str
    state: str
    goal: str
    created_at: str
    updated_at: str
    complexity_score: int = 0
    triggered_by: str = "manual"

    # Discovery results
    discovery: Dict = field(default_factory=dict)

    # User preferences
    user_preferences: Dict = field(default_factory=dict)

    # Agent team
    agent_team: Optional[AgentTeam] = None

    # DPOs
    dpos: List[DPO] = field(default_factory=list)

    # Reassessments
    reassessments: List[Reassessment] = field(default_factory=list)

    # Cost tracking
    cost_tracking: Dict = field(default_factory=dict)

    # Permissions
    permissions: Dict = field(default_factory=dict)

    # v2.0.0 runtime tracking fields (accessed via getattr in risk_scorer + sim_agent_dispatcher)
    dpo_assessments: List[dict] = field(default_factory=list)
    installed_plugins: List[str] = field(default_factory=list)
    completed_dpo_ids: List[int] = field(default_factory=list)

    @classmethod
    def create_new(cls, mission_id: str, goal: str) -> "MissionState":
        """Create new mission state with default values.

        Args:
            mission_id: Unique identifier for the mission
            goal: User's high-level goal statement

        Returns:
            MissionState instance initialized to INITIATED state
        """
        now = utc_now_iso()
        return cls(
            mission_id=mission_id,
            state="INITIATED",
            goal=goal,
            created_at=now,
            updated_at=now,
        )

    def update_state(self, new_state: str) -> None:
        """Update mission state and timestamp.

        Args:
            new_state: New state to transition to
        """
        self.state = new_state
        self.updated_at = utc_now_iso()
