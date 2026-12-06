"""Two-tier persistence system for mission-control.

This module provides a PersistenceManager that handles state persistence at
two levels:
1. Project-level: .mission-control/ directory in project root
2. User-level: ~/.claude/mission-control/ directory in user's home

The persistence layer supports:
- Mission state serialization (YAML)
- Learning event logging (JSONL)
- User configuration management (JSON)
- Automatic directory structure creation
"""

import json
from pathlib import Path
from typing import Any, Dict

from atomic_write import atomic_write_json, atomic_write_yaml

try:
    import yaml
except ImportError:
    raise ImportError(
        "PyYAML is required for mission-control persistence. "
        "Add PyYAML to pyproject.toml and run: uv sync"
    )


class PersistenceManager:
    """Manages two-tier persistence for mission-control.

    Handles state persistence at both project and user levels, providing
    methods for saving/loading mission state, logging learning events, and
    managing user configuration.

    Attributes:
        project_root: Path to the project root directory
        user_home: Path to the user's home directory
        project_mc_dir: Path to project .mission-control directory
        user_mc_dir: Path to user ~/.claude/mission-control directory
    """

    def __init__(self, project_root: Path, user_home: Path):
        """Initialize persistence manager.

        Args:
            project_root: Path to the project root directory
            user_home: Path to the user's home directory
        """
        self.project_root = Path(project_root)
        self.user_home = Path(user_home)

        # Project-level paths
        self.project_mc_dir = self.project_root / ".mission-control"
        self.missions_active_dir = self.project_mc_dir / "missions" / "active"
        self.missions_completed_dir = self.project_mc_dir / "missions" / "completed"
        self.backups_dir = self.project_mc_dir / "backups"

        # User-level paths
        self.user_mc_dir = self.user_home / ".claude" / "mission-control"
        self.learning_log_path = self.user_mc_dir / "discovery-learning.jsonl"
        self.user_config_path = self.user_mc_dir / "config.json"

    def ensure_directories(self) -> None:
        """Create directory structure if it doesn't exist.

        Creates all required directories for both project-level and user-level
        persistence. Safe to call multiple times (idempotent).
        """
        # Create project-level directories
        self.missions_active_dir.mkdir(parents=True, exist_ok=True)
        self.missions_completed_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)

        # Create user-level directory
        self.user_mc_dir.mkdir(parents=True, exist_ok=True)

    def save_mission_state(
        self, mission_id: str, state: Dict[str, Any], active: bool = True
    ) -> None:
        """Save mission state to YAML file atomically.

        Per ADR-055: uses lib.atomic_write.atomic_write_yaml for POSIX-atomic
        rename semantics. Concurrent readers see either the old state or the
        new state, never partial YAML.

        Args:
            mission_id: Unique identifier for the mission
            state: Mission state dictionary to serialize
            active: If True, save to active directory; if False, save to completed

        Raises:
            OSError: If file cannot be written (disk full, permission, rename failure)
            yaml.YAMLError: If state cannot be serialized
        """
        if active:
            file_path = self.missions_active_dir / f"{mission_id}.yaml"
        else:
            file_path = self.missions_completed_dir / f"{mission_id}.yaml"

        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Atomic write via shared helper (ADR-055)
        atomic_write_yaml(file_path, state)

    def load_mission_state(
        self, mission_id: str, active: bool = True
    ) -> Dict[str, Any]:
        """Load mission state from YAML file.

        Args:
            mission_id: Unique identifier for the mission
            active: If True, load from active directory; if False, load from completed

        Returns:
            Mission state dictionary

        Raises:
            FileNotFoundError: If mission file does not exist
            yaml.YAMLError: If YAML cannot be parsed
        """
        if active:
            file_path = self.missions_active_dir / f"{mission_id}.yaml"
        else:
            file_path = self.missions_completed_dir / f"{mission_id}.yaml"

        if not file_path.exists():
            raise FileNotFoundError(
                f"Mission state file not found: {file_path}"
            )

        with open(file_path, "r") as f:
            return yaml.safe_load(f)

    def log_learning_event(self, event: Dict[str, Any]) -> None:
        """Append learning event to JSONL log.

        Events are logged in JSON Lines format (one JSON object per line),
        allowing for efficient streaming and appending.

        Args:
            event: Learning event dictionary to log

        Raises:
            OSError: If file cannot be written
            json.JSONDecodeError: If event cannot be serialized
        """
        # Ensure user directory exists
        self.user_mc_dir.mkdir(parents=True, exist_ok=True)

        # Append to JSONL file
        with open(self.learning_log_path, "a") as f:
            f.write(json.dumps(event) + "\n")

    def load_user_config(self) -> Dict[str, Any]:
        """Load user configuration from JSON file.

        Returns:
            User configuration dictionary, or empty dict if file doesn't exist

        Raises:
            json.JSONDecodeError: If JSON cannot be parsed
        """
        if not self.user_config_path.exists():
            return {}

        with open(self.user_config_path, "r") as f:
            return json.load(f)

    def save_user_config(self, config: Dict[str, Any]) -> None:
        """Save user configuration to JSON file atomically.

        Concurrent readers see either the old config or the new config, never
        partial JSON (POSIX atomic-rename semantics via lib/atomic_write.py).

        Args:
            config: User configuration dictionary to save

        Raises:
            OSError: If file cannot be written
            TypeError: If config is not JSON-serializable
        """
        self.user_mc_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.user_config_path, config)

    def delete_mission_state(
        self, mission_id: str, active: bool = True
    ) -> None:
        """Delete mission state file.

        Args:
            mission_id: Unique identifier for the mission
            active: If True, delete from active directory; if False, from completed

        Raises:
            FileNotFoundError: If mission file does not exist
        """
        if active:
            file_path = self.missions_active_dir / f"{mission_id}.yaml"
        else:
            file_path = self.missions_completed_dir / f"{mission_id}.yaml"

        if not file_path.exists():
            raise FileNotFoundError(
                f"Mission state file not found: {file_path}"
            )

        file_path.unlink()

    def move_mission_to_completed(self, mission_id: str) -> None:
        """Move mission from active to completed directory.

        Args:
            mission_id: Unique identifier for the mission

        Raises:
            FileNotFoundError: If active mission file does not exist
        """
        active_path = self.missions_active_dir / f"{mission_id}.yaml"
        completed_path = self.missions_completed_dir / f"{mission_id}.yaml"

        if not active_path.exists():
            raise FileNotFoundError(
                f"Active mission state file not found: {active_path}"
            )

        # Ensure completed directory exists
        completed_path.parent.mkdir(parents=True, exist_ok=True)

        # Move file
        active_path.rename(completed_path)

    def list_active_missions(self) -> list[str]:
        """List all active mission IDs.

        Returns:
            List of mission IDs (without .yaml extension)
        """
        if not self.missions_active_dir.exists():
            return []

        return [
            f.stem for f in self.missions_active_dir.glob("*.yaml")
        ]

    def list_completed_missions(self) -> list[str]:
        """List all completed mission IDs.

        Returns:
            List of mission IDs (without .yaml extension)
        """
        if not self.missions_completed_dir.exists():
            return []

        return [
            f.stem for f in self.missions_completed_dir.glob("*.yaml")
        ]

    def read_learning_events(self) -> list[Dict[str, Any]]:
        """Read all learning events from JSONL log.

        Returns:
            List of learning event dictionaries, or empty list if file doesn't exist

        Raises:
            json.JSONDecodeError: If any line cannot be parsed
        """
        if not self.learning_log_path.exists():
            return []

        events = []
        with open(self.learning_log_path, "r") as f:
            for line in f:
                line = line.strip()
                if line:  # Skip empty lines
                    events.append(json.loads(line))

        return events
