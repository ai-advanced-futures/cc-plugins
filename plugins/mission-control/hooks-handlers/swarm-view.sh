#!/bin/bash
# Mission Control — Swarm View
#
# Opens a tiled view of all agent teammate panes for the active swarm session.
# Called by the orchestrator at team spawn time (Wave 1) so the user can
# monitor all teammates in real time.
#
# Usage:
#   swarm-view.sh <socket_name> <mission_display> [repo_name]
#
# Arguments:
#   socket_name      tmux -L socket name, e.g. "claude-swarm-11977"
#   mission_display  Short mission label shown in the window title
#   repo_name        (optional) Repository/project name shown in title
#
# Behaviour:
#   1. Applies tiled layout to the swarm session (all panes visible at once)
#   2. Opens a new Terminal.app window (macOS) attached to the swarm,
#      titled "Swarm: <mission> | <repo>" so the user can see what it is
#   3. If the current shell is inside a tmux session, also adds a 'swarm'
#      window to that session so the user can switch with Ctrl-b n/p
#
# The user can freely close or minimize the new Terminal window — teammates
# keep running. Re-attach at any time with:
#   tmux -L <socket_name> attach

set -euo pipefail

SOCKET_NAME="${1:?Usage: swarm-view.sh <socket_name> <mission_display> [repo_name]}"
MISSION_DISPLAY="${2:-Unknown Mission}"
REPO_NAME="${3:-}"

# Build window title
WINDOW_TITLE="Swarm: ${MISSION_DISPLAY}"
if [ -n "$REPO_NAME" ]; then
    WINDOW_TITLE="Swarm: ${MISSION_DISPLAY} | ${REPO_NAME}"
fi

# Truncate title to keep it readable in tab bars
WINDOW_TITLE="${WINDOW_TITLE:0:80}"

ATTACH_CMD="tmux -L ${SOCKET_NAME} attach"

# --- Step 1: Apply tiled layout ---
if tmux -L "$SOCKET_NAME" select-layout -t "claude-swarm:0" tiled 2>/dev/null; then
    PANE_COUNT=$(tmux -L "$SOCKET_NAME" list-panes -a 2>/dev/null | wc -l | xargs || echo "0")
else
    PANE_COUNT="?"
    echo "Warning: Could not apply tiled layout (swarm may still be starting)" >&2
fi

# --- Step 2: Open new Terminal.app window (macOS) ---
if [[ "${OSTYPE:-}" == "darwin"* ]] && command -v osascript &>/dev/null; then
    # Use AppleScript to open a new Terminal window and set its title.
    # The title includes the mission and repo so the user knows at a glance
    # what this window is monitoring.
    #
    # Sanitize any user-controlled strings before interpolation into AppleScript:
    # AppleScript string literals use double-quotes, so we escape " -> \" in each value.
    AS_ATTACH_CMD="${ATTACH_CMD//\"/\\\"}"
    AS_WINDOW_TITLE="${WINDOW_TITLE//\"/\\\"}"
    osascript <<APPLESCRIPT 2>/dev/null
tell application "Terminal"
    activate
    set newTab to do script "${AS_ATTACH_CMD}"
    delay 0.8
    set custom title of front window to "${AS_WINDOW_TITLE}"
end tell
APPLESCRIPT
    echo "✓ Opened swarm view: '${WINDOW_TITLE}' (${PANE_COUNT} panes)"
    echo "  → Minimize or close that window at any time — teammates keep running"
    echo "  → Reattach later: ${ATTACH_CMD}"
else
    # Non-macOS or no AppleScript: print the attach command for the user
    echo "→ Open a new terminal and run: ${ATTACH_CMD}"
    echo "  Then press Ctrl-b Space to cycle layouts until panes are tiled"
fi

# --- Step 3: Add swarm window to current tmux session (if running inside tmux) ---
if [ -n "${TMUX:-}" ]; then
    CURRENT_SESSION=$(tmux display-message -p '#S' 2>/dev/null || echo "")
    if [ -n "$CURRENT_SESSION" ]; then
        # Check if a 'swarm' window already exists (idempotent)
        EXISTING=$(tmux list-windows -t "$CURRENT_SESSION" -F '#{window_name}' 2>/dev/null \
            | grep -c "^swarm$" || echo "0")
        if [ "$EXISTING" -eq 0 ]; then
            tmux new-window \
                -t "${CURRENT_SESSION}:" \
                -n "swarm" \
                "${ATTACH_CMD}" 2>/dev/null \
                && echo "✓ Added 'swarm' window to this tmux session — press Ctrl-b n to view" \
                || echo "  (Could not add swarm window to current tmux session)" >&2
        else
            echo "  'swarm' window already present in this tmux session"
        fi
    fi
fi

exit 0
