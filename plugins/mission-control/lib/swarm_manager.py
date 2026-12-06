"""
SwarmManager: Detect and manage Claude Code agent swarm tmux sessions.

Provides utilities for finding active claude-swarm-* tmux sockets,
probing their state, applying layout changes, and killing them on
user request at mission completion.
"""

import glob
import os
import subprocess
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SwarmSession:
    """Represents an active Claude Code swarm tmux session.

    Attributes:
        socket_name: tmux socket name, e.g. "claude-swarm-11977"
        socket_path: Full path to socket, e.g. "/tmp/tmux-501/claude-swarm-11977"
        pane_count: Number of active panes in the swarm session
        pane_names: List of pane title strings from tmux list-panes
    """

    socket_name: str
    socket_path: str
    pane_count: int
    pane_names: list[str] = field(default_factory=list)


class SwarmManager:
    """
    Detect and manage Claude Code agent swarm tmux sessions.

    Responsibilities:
    - Scan /tmp/tmux-<uid>/ for claude-swarm-* sockets
    - Probe each socket to confirm liveness and collect pane info
    - Apply tiled layout for visualization
    - Kill swarm servers on user request
    """

    SWARM_PREFIX = "claude-swarm-"

    def find_active_swarms(self) -> list[SwarmSession]:
        """Scan /tmp/tmux-<uid>/ for active claude-swarm-* sockets.

        Returns:
            List of live SwarmSession objects, sorted by socket name.
        """
        uid = os.getuid()
        pattern = f"/tmp/tmux-{uid}/{self.SWARM_PREFIX}*"
        sockets = sorted(glob.glob(pattern))

        active = []
        for socket_path in sockets:
            socket_name = os.path.basename(socket_path)
            session = self._probe_swarm(socket_name, socket_path)
            if session is not None:
                active.append(session)
        return active

    def _probe_swarm(self, socket_name: str, socket_path: str) -> Optional[SwarmSession]:
        """Check if a swarm socket is live and collect pane info.

        Args:
            socket_name: tmux -L argument, e.g. "claude-swarm-11977"
            socket_path: Full filesystem path to the socket file

        Returns:
            SwarmSession if server is alive, None otherwise.
        """
        try:
            result = subprocess.run(
                ["tmux", "-L", socket_name, "list-panes", "-a", "-F", "#{pane_title}"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if result.returncode != 0:
                return None
            pane_names = [n for n in result.stdout.strip().splitlines() if n]
            return SwarmSession(
                socket_name=socket_name,
                socket_path=socket_path,
                pane_count=len(pane_names),
                pane_names=pane_names,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError):
            return None

    def kill_swarm(self, socket_name: str) -> bool:
        """Kill a swarm server and all its sessions.

        Args:
            socket_name: tmux socket name, e.g. "claude-swarm-11977"

        Returns:
            True if kill-server succeeded, False otherwise.
        """
        try:
            result = subprocess.run(
                ["tmux", "-L", socket_name, "kill-server"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError):
            return False

    def apply_tiled_layout(self, socket_name: str) -> bool:
        """Apply tiled layout to the swarm's main window for even pane distribution.

        Args:
            socket_name: tmux socket name

        Returns:
            True if layout was applied, False otherwise.
        """
        try:
            result = subprocess.run(
                ["tmux", "-L", socket_name, "select-layout", "-t", "claude-swarm:0", "tiled"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError):
            return False

    def is_alive(self, socket_name: str) -> bool:
        """Check if a swarm server is still responding.

        Args:
            socket_name: tmux socket name

        Returns:
            True if server responds to list-sessions, False otherwise.
        """
        try:
            result = subprocess.run(
                ["tmux", "-L", socket_name, "ls"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError):
            return False
