#!/bin/bash
# PostToolUse hook (Task|Agent): write the start event of a start that launched (ADR-072).
#
# The host runs the PreToolUse hooks of one start in parallel, so a PreToolUse hook
# cannot know that another one refused the start. PostToolUse fires only for a start
# that launched. A start of the session runs in the background, so this hook fires at
# launch, with a receipt and not the result.
#
# lib/dispatch_events.py record_start reads the dispatch line in tool_input.prompt and
# writes to the events file of its DPO. It never blocks: always exit 0.
set -uo pipefail

input="$(cat)"
# A start with no dispatch line is not a start of a mission: leave before Python starts.
# This hook runs at every agent start in every project.
case "$input" in
  *'mc-dispatch: '*) ;;
  *) exit 0 ;;
esac

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

MC_INPUT="$input" MC_PLUGIN_ROOT="$plugin_root" mc_python - <<'PYSTART' || echo "record-subagent-start: the start event could not be written. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import json, os, sys

sys.path.insert(0, os.path.join(os.environ["MC_PLUGIN_ROOT"], "lib"))
from dispatch_events import START_TOOLS, record_start

try:
    payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
except ValueError:
    sys.exit(0)
if isinstance(payload, dict) and payload.get("tool_name") in START_TOOLS:
    record_start(payload)
PYSTART
exit 0
