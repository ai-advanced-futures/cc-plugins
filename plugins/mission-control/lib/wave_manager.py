"""Wave manager — wave boundary detection and mission snapshot management."""
from __future__ import annotations

from dataclasses import dataclass

from time_utils import utc_now_iso


@dataclass
class WaveConfig:
    plan_id: str
    total_dpos: int
    dpos_per_wave: int = 3
    spawn_threshold_dpos: int = 4


class WaveManager:
    def __init__(self, config: WaveConfig):
        self.config = config

    def should_spawn_wave_orchestrator(self) -> bool:
        return self.config.total_dpos >= self.config.spawn_threshold_dpos

    def get_wave_dpos(self, wave_number: int, completed_dpos: list[int]) -> list[int]:
        # wave_number is reserved for future logging/tracing; routing is driven by completed_dpos
        all_dpos = list(range(1, self.config.total_dpos + 1))
        pending = [d for d in all_dpos if d not in completed_dpos]
        return pending[: self.config.dpos_per_wave]


_SNAPSHOT_REQUIRED = frozenset({
    "plan_id", "mission_goal", "wave_number", "completed_dpos",
    "pending_dpos", "active_dpos", "last_wave_summary", "created_at",
})


def build_mission_snapshot(
    plan_id: str,
    mission_goal: str,
    wave_number: int,
    completed_dpos: list[int],
    pending_dpos: list[int],
    active_dpos: list[int],
    last_wave_summary: str,
) -> dict:
    return {
        "plan_id": plan_id,
        "mission_goal": mission_goal,
        "wave_number": wave_number,
        "completed_dpos": completed_dpos,
        "pending_dpos": pending_dpos,
        "active_dpos": active_dpos,
        "last_wave_summary": (last_wave_summary or "")[:200],
        "created_at": utc_now_iso(),
    }


def validate_mission_snapshot(snap: dict) -> tuple[bool, list[str]]:
    errors = [f"Missing field: {f}" for f in sorted(_SNAPSHOT_REQUIRED) if f not in snap]
    return (len(errors) == 0), errors
