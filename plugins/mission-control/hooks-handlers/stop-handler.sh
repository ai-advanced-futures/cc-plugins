#!/bin/bash
# Mission Control Stop Hook
# Fires when Claude stops responding (Stop event).
#
# Checks whether an active mission was left in mid-execution and:
#   - Updates execution-state.yaml status to "completed" when mission-summary.md
#     passes lib/completion_artifact.py --stage mission-end (ADR-070)
#   - Writes a .mission-interrupted marker in all other cases
#
# Lightweight: bash logic + a single Python call only when state files exist.

set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Read JSON input from stdin
INPUT=$(cat)
CWD=$(echo "$INPUT" | jq -r '.cwd // empty' 2>/dev/null || echo "")
if [ -z "$CWD" ]; then
  CWD="$(pwd)"
fi

# Scan for the most recent .mission-NNN/ directory with an execution-state.yaml
# that has status "executing_dpo".
MISSION_DIR=""
EXEC_STATE=""
MISSION_STATUS=""

for candidate in $(ls -dt "$CWD"/.mission-[0-9]* 2>/dev/null); do
  state_file="$candidate/execution-state.yaml"
  if [ -f "$state_file" ]; then
    status=$(mc_python - "$state_file" <<'PYTHON_EOF'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys, os
import yaml  # outside the try: a missing module must reach python-runner.bash
try:
    with open(sys.argv[1]) as f:
        data = yaml.safe_load(f)
    print((data or {}).get("status", ""))
except Exception:
    print("")
PYTHON_EOF
    ) || status=""
    case "$status" in
      executing_dpo|paused_checkpoint|awaiting_checkpoint_review)
        MISSION_DIR="$candidate"
        EXEC_STATE="$state_file"
        MISSION_STATUS="$status"
        break
        ;;
    esac
  fi
done

# No active executing mission — nothing to do
if [ -z "$MISSION_DIR" ]; then
  exit 0
fi

# The mission is complete when its artifact, mission-summary.md, passes the check (ADR-070).
DONE_FOUND=false
if mc_python "$PLUGIN_DIR/lib/completion_artifact.py" \
    --mission-dir "$MISSION_DIR" --stage mission-end >/dev/null 2>&1; then
  DONE_FOUND=true
fi

if [ "$DONE_FOUND" = "true" ]; then
  # The summary passes: the status becomes completed, or aborted after end-mission
  mc_python - "$EXEC_STATE" <<'PYTHON_EOF' || true
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys
import yaml  # outside the try: a missing module must reach python-runner.bash
try:
    path = sys.argv[1]
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    # end-mission keeps the mission active for its summary and records revalidation.ended (ADR-073).
    final = "aborted" if ((data.get("revalidation") or {}).get("ended")) else "completed"
    if data.get("status") != final:
        data["status"] = final
        with open(path, "w") as f:
            yaml.dump(data, f, default_flow_style=False)
except Exception as e:
    print(f"stop-handler: could not update status to completed: {e}", file=sys.stderr)
PYTHON_EOF
  echo "stop-handler: mission-summary.md passes the check — updated the execution-state status" >&2
else
  # Mission was interrupted mid-execution — write marker for session-start.sh to detect
  MARKER="$MISSION_DIR/.mission-interrupted"
  touch "$MARKER" 2>/dev/null || true
  echo "stop-handler: no valid mission-summary.md for the active mission — wrote $MARKER" >&2

  # Lifecycle interrupt detection (ADR-021):
  # If a dpo-lifecycle-state.json exists with a current_stage set but no signal written,
  # write .stage-interrupted in the DPO directory.
  # I6 fix: nullglob prevents iterating the literal string when no dpo-* dirs exist.
  shopt -s nullglob
  for dpo_dir in "$MISSION_DIR"/dpo-[0-9]*/; do
    lifecycle_state="$dpo_dir/dpo-lifecycle-state.json"
    if [ -f "$lifecycle_state" ]; then
      CURRENT_STAGE=$(mc_python - "$lifecycle_state" <<'PYTHON_EOF'
import json, sys
try:
    data = json.loads(open(sys.argv[1]).read())
    stage = data.get("current_stage") or ""
    # Check if stage signal exists for current stage
    sig = (data.get("stage_signal_paths") or {}).get(stage)
    if stage and not sig:
        print(stage)
    else:
        print("")
except Exception:
    print("")
PYTHON_EOF
      ) || CURRENT_STAGE=""
      if [ -n "$CURRENT_STAGE" ]; then
        STAGE_MARKER="$dpo_dir/.stage-interrupted"
        touch "$STAGE_MARKER" 2>/dev/null || true
        echo "stop-handler: lifecycle stage '$CURRENT_STAGE' interrupted — wrote $STAGE_MARKER" >&2
      fi
    fi
  done
fi

exit 0
