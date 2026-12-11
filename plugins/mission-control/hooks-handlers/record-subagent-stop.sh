#!/bin/bash
# SubagentStop hook: write a stop event for a start that carried a dispatch line (ADR-072).
#
# lib/dispatch_events.py record_stop reads the first 64 KB of agent_transcript_path.
# When it finds the dispatch line, it appends a stop event with the start_id
# to the events file of the line's DPO. It never blocks: always exit 0.
# It has its own switch, so turning off the completion check keeps this evidence.
set -uo pipefail

input="$(cat)"
# A transcript with no dispatch line is not a start of a mission: leave before Python starts.
# This hook runs at every agent stop in every project. Python reads the same first 64 KB.
transcript="$(printf '%s' "$input" | sed -n 's/.*"agent_transcript_path"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
[ -n "$transcript" ] && [ -r "$transcript" ] || exit 0
# `|| true`: under pipefail, head stopped by a closed pipe must not read as "no line".
{ head -c 65536 "$transcript" 2>/dev/null || true; } | grep -q 'mc-dispatch: ' || exit 0

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

MC_INPUT="$input" MC_PLUGIN_ROOT="$plugin_root" mc_python - <<'PYSTOP' || echo "record-subagent-stop: the stop event could not be written. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import json, os, sys

sys.path.insert(0, os.path.join(os.environ["MC_PLUGIN_ROOT"], "lib"))
from dispatch_events import record_stop

try:
    payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
except ValueError:
    sys.exit(0)
if isinstance(payload, dict):
    record_stop(payload)
PYSTOP
exit 0
