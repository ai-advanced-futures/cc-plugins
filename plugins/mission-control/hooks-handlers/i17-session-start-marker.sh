#!/usr/bin/env bash
# plugins/mission-control/hooks-handlers/i17-session-start-marker.sh
#
# SessionStart handler (matchers: startup, resume) — writes the v3.25.0
# hook-registration marker sentinel on the first v3.25.0 session per mission.
# See spec Components table line 55 + ADR-050.
#
# CRITICAL per Anthropic SessionStart contract: stdout is captured-as-context
# and injected into Claude's session — this handler MUST exit 0 with EMPTY
# stdout. Diagnostics go to stderr only.
set -euo pipefail

PLUGIN_DIR="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
PROJECT_DIR="${CLAUDE_PROJECT_DIR:-}"

# No project dir → no-op. Stay quiet.
if [ -z "$PROJECT_DIR" ]; then
    exit 0
fi

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Invoke the Python helper. Suppress stdout (Anthropic SessionStart contract —
# stdout is captured-as-context). M-1 fix from Round 1 simulation: KEEP stderr
# surfaced — Claude Code's session-start observability shows stderr to the user
# or logs it. Suppressing stderr would hide catastrophic crashes silently.
#
# CRITICAL (semantic-review Scanner C A-4 fix): 'PYEOF' MUST stay quoted (single
# quotes around the marker). Quoted heredoc disables shell-expansion inside the
# Python body — so `$PLUGIN_DIR` etc. reach Python intact as os.environ lookups.
# An unquoted heredoc (`<<PYEOF`) would shell-expand every `$var` BEFORE Python
# sees it, turning environ lookups into empty strings and silently breaking the
# handler. Do NOT remove the quotes during any future edit.
PLUGIN_DIR="$PLUGIN_DIR" PROJECT_DIR="$PROJECT_DIR" mc_python - <<'PYEOF' >/dev/null || true
import os, sys
sys.path.insert(0, os.path.join(os.environ['PLUGIN_DIR'], 'lib'))
from i17_session_start_marker import ensure_marker_for_project
ensure_marker_for_project(claude_project_dir=os.environ['PROJECT_DIR'])
PYEOF

exit 0
