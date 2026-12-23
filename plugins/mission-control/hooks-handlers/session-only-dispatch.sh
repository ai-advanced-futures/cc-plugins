#!/bin/bash
# PreToolUse hook (Task|Agent): only the session starts agents (ADR-072).
#
# Input from inside a subagent carries a top-level "agent_id"; input from the
# session has none (a session started with --agent has "agent_type" only).
# While a mission is active, lib/dispatch_events.py layer_rule refuses a start
# from an agent of this plugin. dpo-worker may start an agent of another
# plugin, and the pairs of ALLOWED_CHILDREN may start (ADR-072 decision 11).
#
#   allowed                    exit 0
#   refused                    exit 2, the message on stderr
#   the check cannot run       exit 1, the cause and the fix on stderr; it does not block
#
# Python asks for a refusal with exit 3, because uv uses exit 2 for its own errors.
set -uo pipefail

input="$(cat)"
# A start from the session has no agent_id: leave before Python starts.
case "$input" in
  *'"agent_id"'*) ;;
  *) exit 0 ;;
esac

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

rc=0
MC_INPUT="$input" MC_PLUGIN_ROOT="$plugin_root" mc_python - <<'PYRULE' || rc=$?
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import json, os, sys

root = os.environ["MC_PLUGIN_ROOT"]
sys.path.insert(0, os.path.join(root, "lib"))
from completion_artifact import find_active_mission
from dispatch_events import layer_rule
from session_folder import session_path

try:
    payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
except ValueError:
    sys.exit(0)
if not isinstance(payload, dict):
    sys.exit(0)
mission = find_active_mission(session_path(payload.get("cwd")))
allow, message = layer_rule(payload, root, mission is not None)
if not allow:
    print(message, file=sys.stderr)
    sys.exit(3)
PYRULE
case "$rc" in
  0) exit 0 ;;
  3) exit 2 ;;
  *) echo "session-only-dispatch: the check could not run (exit $rc), so it does not block. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2; exit 1 ;;
esac
