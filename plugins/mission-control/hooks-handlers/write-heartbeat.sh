#!/bin/bash
# PreToolUse hook: Writes heartbeat before each agent start (Agent or Task) during execution
# Provides liveness detection for interrupted sessions
# Expected state layout: .mission-control/state/<mission-id>/execution-state.yaml
set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

INPUT=$(cat)

# --- Fix 3e: while a mission of the session runs, a start of an agent of this plugin needs a
# dispatch line (lib/dispatch_events.py line_rule). A start that names a DPO needs Phase A first
# (ADR-072), and the plan revalidation after each ended DPO (ADR-073, plan_revalidation.py guard) ---
# The key is the dispatch line in tool_input.prompt (lib/dispatch_line.py).
TOOL_NAME=$(MC_INPUT="$INPUT" mc_python -c "import os,json; print(json.loads(os.environ.get('MC_INPUT','') or '{}').get('tool_name',''))" 2>/dev/null || echo "")
if { [ "$TOOL_NAME" = "Task" ] || [ "$TOOL_NAME" = "Agent" ]; } && { [[ "$INPUT" == *"mc-dispatch: "* ]] || [[ "$INPUT" == *"mission-control:"* ]]; }; then
  # Python exits 3 to block; the shell turns 3 into 2. uv uses exit 2 for its own errors.
  rc=0
  MC_INPUT="$INPUT" PLUGIN_DIR_GUARD="$PLUGIN_DIR" mc_python - <<'PYGUARD' || rc=$?
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml", "jsonschema"]
# ///
import json, os, sys
import yaml

sys.path.insert(0, os.path.join(os.environ["PLUGIN_DIR_GUARD"], "lib"))
from session_folder import session_path
from dispatch_line import STAGES_WITHOUT_A_DPO, parse


def revalidation_guard(mission_dir, dpo):
    """Block a start of a DPO that has not begun, or the mission-end start, while an ended DPO
    owes its revalidation record (plan_revalidation.guard). The judge's own start passes."""
    from plan_revalidation import guard
    allowed, message = guard(mission_dir, dpo)
    if not allowed:
        print(message, file=sys.stderr)
        sys.exit(3)


try:
    payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
except ValueError:
    sys.exit(0)
if not isinstance(payload, dict):
    sys.exit(0)
from dispatch_events import in_bound, line_rule, session_mission
allowed, message = line_rule(payload, session_mission(payload.get("cwd"), payload.get("session_id")))
if not allowed:
    print(message, file=sys.stderr)
    sys.exit(3)
line = parse(((payload.get("tool_input") or {}).get("prompt")) or "")
if not line:
    sys.exit(0)
mission_dir = session_path(payload.get("cwd"), line["mission_dir"])
# The owner session bound (PLAN-STORY-1054 R1): a mission that another session dispatches
# holds no start of this session.
if not in_bound(mission_dir, payload.get("session_id")):
    sys.exit(0)
if line["stage"] == "mission-end" and (mission_dir / "execution-state.yaml").exists():
    revalidation_guard(mission_dir, None)
if line["dpo"] is None or line["stage"] in STAGES_WITHOUT_A_DPO:
    sys.exit(0)
dpo_index = line["dpo"]

esy = mission_dir / "execution-state.yaml"
if not esy.exists():
    sys.exit(0)

try:
    state = yaml.safe_load(esy.read_text()) or {}
except Exception:
    sys.exit(0)

from dpo_step import _dpo_entry  # the one reader: dpos keyed by id, or an old list
dpo_entry = _dpo_entry(state if isinstance(state, dict) else {}, dpo_index) or {}
if not dpo_entry.get("lifecycle_mode"):
    print(f"BLOCKED: a start for DPO {dpo_index} needs a recorded lifecycle_mode in execution-state.yaml.", file=sys.stderr)
    print("Cause: Phase A did not record the mode for this DPO.", file=sys.stderr)
    print(f"Fix: run Phase A for DPO {dpo_index} (the mode-review checkpoint), then start it again.", file=sys.stderr)
    sys.exit(3)
# lifecycle_dispatch_verified: None/missing = bootstrap state (allow);
# explicitly False = Phase A incomplete (block).

if dpo_entry.get("lifecycle_dispatch_verified") is False:
    print(
        f"[write-heartbeat] BLOCKED: a start for DPO {dpo_index} "
        f"needs lifecycle_dispatch_verified=true in execution-state.yaml.",
        file=sys.stderr,
    )
    print(
        "Phase A must finish, and 'lifecycle_router.py mark-lifecycle-dispatched' "
        "must run, before the start.",
        file=sys.stderr,
    )
    sys.exit(3)
revalidation_guard(mission_dir, dpo_index)
sys.exit(0)
PYGUARD
  case "$rc" in
    0) ;;
    3) exit 2 ;;
    *) echo "write-heartbeat: the check could not run (exit $rc), so it does not block. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2; exit 1 ;;
  esac
fi
# --- end Fix 3e block ---

# Fix 3d moved: record-subagent-start.sh writes the start event at PostToolUse (ADR-072).

TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // empty' 2>/dev/null || echo "")
CWD=$(echo "$INPUT" | jq -r '.cwd // empty' 2>/dev/null || echo "")

# Only process agent starts (the host names the tool Agent; Task is its alias)
if [ "$TOOL_NAME" != "Task" ] && [ "$TOOL_NAME" != "Agent" ]; then
  echo '{"allow": true}'
  exit 0
fi

# Default CWD
if [ -z "$CWD" ]; then
  CWD="$(pwd)"
fi

# Find active mission using canonical .mission-NNN/ path (ADR-008)
LATEST_MISSION=$(ls -td "$CWD"/.mission-[0-9][0-9][0-9] 2>/dev/null | head -1 || echo "")
if [ -z "$LATEST_MISSION" ]; then
  echo '{"allow": true}'
  exit 0
fi

# Lifecycle checkpoint guard (ADR-021): block a start while a DPO waits on a checkpoint answer.
# The guard has a scope (ADR-072): an active mission that the session dispatches, and a start of a
# mission agent (dispatch_events.MISSION_AGENTS) or a start that carries a dispatch line. A decision-agent start passes: it
# is the answer. lifecycle_checkpoint_guard.py --hook decides all of this from the hook input.
GUARD_RESULT=$(printf '%s' "$INPUT" | mc_python "$PLUGIN_DIR/lib/lifecycle_checkpoint_guard.py" --hook 2>/dev/null \
    || echo '{"allow": true}')
GUARD_ALLOW=$(echo "$GUARD_RESULT" | jq -r 'if .allow == false then "false" else "true" end' 2>/dev/null || echo "true")
if [ "$GUARD_ALLOW" = "false" ]; then
  GUARD_MSG=$(echo "$GUARD_RESULT" | jq -r '.message // "Lifecycle checkpoint required before stage dispatch."' 2>/dev/null)
  # A PreToolUse hook blocks with exit 2 and the reason on stderr. The host does not read a
  # top-level {"allow": false}, so that form let the start through.
  echo "${GUARD_MSG:-Lifecycle checkpoint required before stage dispatch.}" >&2
  exit 2
fi

STATE_FILE="$LATEST_MISSION/execution-state.yaml"
if [ ! -f "$STATE_FILE" ]; then
  echo '{"allow": true}'
  exit 0
fi

# Read status, current_dpo, current_step in a single Python call (avoids race conditions)
# Paths passed as argv, not interpolated into Python code
HEARTBEAT_DATA=$(mc_python - "$STATE_FILE" <<'PYTHON_EOF'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import yaml, sys

with open(sys.argv[1]) as f:
    state = yaml.safe_load(f)
if state:
    print(f"{state.get('status', '')}|{state.get('current_dpo', 0)}|{state.get('current_step', '')}")
else:
    print("||")
PYTHON_EOF
) || HEARTBEAT_DATA="||"

# Parse the pipe-delimited output.
# The Python script emits exactly 3 fields separated by '|'. CURRENT_STEP may
# contain a literal '|' if a step name was stored with one, which would cause
# IFS='|' splitting to silently truncate the value. To guard against this, we
# replace any '|' in CURRENT_STEP with '-' after the split.
IFS='|' read -r STATUS CURRENT_DPO CURRENT_STEP <<< "$HEARTBEAT_DATA"
# Sanitize: collapse any embedded pipes that survived the split
CURRENT_STEP="${CURRENT_STEP//|/-}"

if [ "$STATUS" = "executing_dpo" ]; then
  # Write .heartbeat (liveness signal)
  HEARTBEAT_FILE="$LATEST_MISSION/.heartbeat"
  # A failed heartbeat write does not block the Task (uv uses exit 2 for its own errors).
  mc_python - "$HEARTBEAT_FILE" "$CURRENT_DPO" "$CURRENT_STEP" <<'PYTHON_EOF' || true
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys, yaml
from datetime import datetime, timezone

heartbeat_file, dpo_id_raw, step_id = sys.argv[1], sys.argv[2], sys.argv[3]
dpo_id = int(dpo_id_raw) if dpo_id_raw.isdigit() else dpo_id_raw
data = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "dpo_id": dpo_id,
    "step_id": step_id,
    "agent_type": "subagent"
}
with open(heartbeat_file, 'w') as f:
    yaml.dump(data, f, default_flow_style=False)
PYTHON_EOF

  # Tier 2: inject grounding block every Nth Task call
  CHECKIN_INTERVAL=3
  COUNTER_FILE="$LATEST_MISSION/.heartbeat-counter"
  COUNTER=$(cat "$COUNTER_FILE" 2>/dev/null || echo "0")
  COUNTER=$(( (COUNTER + 1) % CHECKIN_INTERVAL ))
  echo "$COUNTER" > "$COUNTER_FILE"

  if [ "$COUNTER" -eq 0 ]; then
    # Build Tier 2 check-in via hook_mission_grounding.py
    GROUNDING_TEXT=$(mc_python "$PLUGIN_DIR/lib/hook_mission_grounding.py" \
        "$STATE_FILE" "$HEARTBEAT_FILE" "check-in" "grounding_text" 2>/dev/null || echo "")
    if [ -n "$GROUNDING_TEXT" ]; then
      # Escape for JSON
      GROUNDING_JSON=$(echo "$GROUNDING_TEXT" | jq -Rs . 2>/dev/null || echo '""')
      echo "{\"additionalContext\": $GROUNDING_JSON}"
      exit 0
    fi
  fi
fi

echo '{"allow": true}'
exit 0
