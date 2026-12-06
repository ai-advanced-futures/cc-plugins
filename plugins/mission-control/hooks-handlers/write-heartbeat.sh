#!/bin/bash
# PreToolUse hook: Writes heartbeat before Task tool calls during execution
# Provides liveness detection for interrupted sessions
# Expected state layout: .mission-control/state/<mission-id>/execution-state.yaml
set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

INPUT=$(cat)

# --- Fix 3e: verify lifecycle_mode is recorded before dispatching dpo-lifecycle-agent ---
TOOL_NAME=$(MC_INPUT="$INPUT" mc_python -c "import os,json; print(json.loads(os.environ.get('MC_INPUT','') or '{}').get('tool_name',''))" 2>/dev/null || echo "")
if [ "$TOOL_NAME" = "Task" ]; then
  SUBAGENT=$(MC_INPUT="$INPUT" mc_python -c "import os,json; print(json.loads(os.environ.get('MC_INPUT','') or '{}').get('tool_input',{}).get('subagent_type',''))" 2>/dev/null || echo "")
  if [ "$SUBAGENT" = "mission-control:dpo-lifecycle-agent" ]; then
    # Python exits 3 to block; the shell turns 3 into 2. uv uses exit 2 for its own errors.
    rc=0
    MC_INPUT="$INPUT" mc_python - <<'PYGUARD' || rc=$?
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import json, os, sys
import yaml
from pathlib import Path

payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
inp = payload.get("tool_input", {}).get("input", {}) or {}
mission_dir = inp.get("mission_dir")
dpo_index = inp.get("dpo_index")

if not mission_dir or dpo_index is None:
    sys.exit(0)

esy = Path(mission_dir) / "execution-state.yaml"
if not esy.exists():
    sys.exit(0)

try:
    state = yaml.safe_load(esy.read_text()) or {}
except Exception:
    sys.exit(0)

dpo_entry = state.get("dpos", {}).get(str(dpo_index), {})
if not dpo_entry.get("lifecycle_mode"):
    print(f"BLOCKED: dispatching dpo-lifecycle-agent for DPO {dpo_index} requires a recorded lifecycle_mode in execution-state.yaml.", file=sys.stderr)
    print("Cause: orchestrator did not call lifecycle_router.py record-user-override (or did not complete the AskUserQuestion checkpoint).", file=sys.stderr)
    print("Fix: run the mode-review checkpoint and record the user's selection before dispatching.", file=sys.stderr)
    sys.exit(3)
# lifecycle_dispatch_verified: None/missing = bootstrap state (allow);
# explicitly False = Phase A incomplete (block).

if dpo_entry.get("lifecycle_dispatch_verified") is False:
    print(
        f"[write-heartbeat] BLOCKED: dpo-lifecycle-agent dispatch for DPO {dpo_index} "
        f"requires lifecycle_dispatch_verified=true in execution-state.yaml.",
        file=sys.stderr,
    )
    print(
        "Phase A (mode-review checkpoint) must complete and "
        "'lifecycle_router.py mark-lifecycle-dispatched' must be called before dispatch.",
        file=sys.stderr,
    )
    sys.exit(3)
sys.exit(0)
PYGUARD
    case "$rc" in
      0) ;;
      3) exit 2 ;;
      *) echo "write-heartbeat: the check could not run (exit $rc), so it does not block. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2; exit 1 ;;
    esac
  fi
fi
# --- end Fix 3e block ---

# --- Fix 3d: audit-trail start event for Task dispatches with mission context ---
# Reuse $INPUT. Never block the Task.
if [ "$TOOL_NAME" = "Task" ]; then
  MC_INPUT="$INPUT" PLUGIN_DIR_AUDIT="$PLUGIN_DIR" mc_python - <<'PYAUDIT' || true
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import json, os, sys
from pathlib import Path
from datetime import datetime, timezone

plugin_dir = os.environ.get("PLUGIN_DIR_AUDIT", "")
if plugin_dir:
    sys.path.insert(0, os.path.join(plugin_dir, "lib"))

try:
    payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
except Exception:
    sys.exit(0)

subagent = payload.get("tool_input", {}).get("subagent_type", "")
inp = payload.get("tool_input", {}).get("input", {}) or {}
mission_dir = inp.get("mission_dir")
dpo_index = inp.get("dpo_index")
stage = inp.get("stage", "")

event = {
    "ts": datetime.now(timezone.utc).isoformat(),
    "event": "start",
    "subagent": subagent,
    "stage": stage,
    "dispatched_by": "parent",
}

try:
    if mission_dir and dpo_index is not None:
        from state_file_writer import locked_append  # type: ignore
        target = Path(mission_dir) / f"dpo-{dpo_index}" / "subagent-events.jsonl"
        with locked_append(target) as f:
            f.write(json.dumps(event) + "\n")
    else:
        orphan = Path(os.environ.get(
            "MISSION_CONTROL_ORPHAN_LOG",
            os.path.expanduser("~/.claude/logs/mission-control-orphan-events.jsonl"),
        ))
        orphan.parent.mkdir(parents=True, exist_ok=True)
        with open(orphan, "a") as f:
            f.write(json.dumps(event) + "\n")
except Exception:
    pass
PYAUDIT
fi
# --- end Fix 3d block ---

TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // empty' 2>/dev/null || echo "")
CWD=$(echo "$INPUT" | jq -r '.cwd // empty' 2>/dev/null || echo "")

# Only process Task tool calls
if [ "$TOOL_NAME" != "Task" ]; then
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

# Lifecycle checkpoint guard (ADR-021): block Task dispatch if checkpoint unanswered.
# Guard fires whenever a mission directory exists — execution-state.yaml may not exist
# yet at DPO lifecycle time (I4 fix: don't require STATE_FILE).
# Skip the guard if the Task is dispatching decision-agent — that Task IS the checkpoint
# answer and must not be blocked. Use subagent_type (not description) for reliable
# matching since description is a free-form string (C3 fix).
if [ -n "$LATEST_MISSION" ]; then
  TOOL_SUBAGENT_TYPE=$(echo "$INPUT" | jq -r '.tool_input.subagent_type // empty' 2>/dev/null || echo "")
  if ! echo "$TOOL_SUBAGENT_TYPE" | grep -qiE "decision-agent|decision\.agent"; then
    GUARD_RESULT=$(mc_python "$PLUGIN_DIR/lib/lifecycle_checkpoint_guard.py" \
        --mission-dir "$LATEST_MISSION" 2>/dev/null || echo '{"allow": true}')
    GUARD_ALLOW=$(echo "$GUARD_RESULT" | jq -r 'if .allow == false then "false" else "true" end' 2>/dev/null || echo "true")
    if [ "$GUARD_ALLOW" = "false" ]; then
      GUARD_MSG=$(echo "$GUARD_RESULT" | jq -r '.message // "Lifecycle checkpoint required before stage dispatch."' 2>/dev/null)
      GUARD_JSON=$(echo "$GUARD_MSG" | jq -Rs . 2>/dev/null || echo '"Lifecycle checkpoint required."')
      echo "{\"allow\": false, \"message\": $GUARD_JSON}"
      exit 0
    fi
  fi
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
