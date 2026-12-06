#!/bin/bash
# Mission Control UserPromptSubmit Hook
# Detects mission-like prompts and injects activation context for Claude
#
# Triggers when the user's message contains keywords indicating a complex,
# multi-step goal that would benefit from mission-control orchestration.
# Skips if: an active mission already exists, or the user is already
# invoking a /mission-control command directly.

set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Read JSON input from stdin
INPUT=$(cat)
PROMPT=$(echo "$INPUT" | jq -r '.prompt // empty' 2>/dev/null || echo "")
CWD=$(echo "$INPUT" | jq -r '.cwd // empty' 2>/dev/null || echo "$(pwd)")

# Nothing to check if no prompt
if [ -z "$PROMPT" ]; then
  echo '{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit"}}'
  exit 0
fi

# Skip if user is already invoking mission-control directly.
# Guards against re-triggering on:
#   /mission-control:<cmd>   — canonical invocation
#   /mission:<cmd>           — short alias
#   First word is "mission-control" — already-activated prompt
if echo "$PROMPT" | grep -qiE '^[[:space:]]*/mission(-control)?:' || \
   echo "$PROMPT" | grep -qiE '^[[:space:]]*mission-control[[:space:]]'; then
  echo '{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit"}}'
  exit 0
fi

# Skip only if an ACTIVELY EXECUTING mission exists — completed/aborted missions must not block new ones.
# session-start.sh handles the resume banner for in-progress missions.
# Find the latest active mission directory (.mission-NNN/)
LATEST_MISSION_DIR=$(ls -td "$CWD"/.mission-[0-9][0-9][0-9] 2>/dev/null | head -1 || echo "")
if [ -n "$LATEST_MISSION_DIR" ]; then
  STATE_FILE="$LATEST_MISSION_DIR/execution-state.yaml"
  MISSION_STATUS=$(mc_python - "$STATE_FILE" <<'PYTHON_EOF'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys, os
import yaml  # outside the try: a missing module must reach python-runner.bash
path = sys.argv[1]
try:
    if os.path.isfile(path):
        with open(path) as f:
            data = yaml.safe_load(f)
        print((data or {}).get("status", ""))
    else:
        print("")
except Exception:
    print("")
PYTHON_EOF
  ) || MISSION_STATUS=""
  case "$MISSION_STATUS" in
    executing_dpo|paused_checkpoint|awaiting_checkpoint_review|executing)
      # Inject grounding block (BF-2 fix — P4: hooks reinforce)
      HEARTBEAT_FILE="$LATEST_MISSION_DIR/.heartbeat"
      GROUNDING_RESULT=$(mc_python "$PLUGIN_DIR/lib/hook_mission_grounding.py" \
          "$STATE_FILE" "$HEARTBEAT_FILE" "grounding" 2>/dev/null || echo "UNKNOWN||||")
      GROUNDING_TEXT=$(echo "$GROUNDING_RESULT" | mc_python -c \
          "import sys; parts = sys.stdin.read().split('|', 3); print(parts[3].split('||', 1)[0].rsplit('|', 1)[0].strip() if len(parts) > 3 else '')" 2>/dev/null || echo "")

      if [ -n "$GROUNDING_TEXT" ]; then
        GROUNDING_JSON=$(echo "$GROUNDING_TEXT" | jq -Rs . 2>/dev/null || echo '""')
        echo "{\"additionalContext\": $GROUNDING_JSON}"
      else
        echo '{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit"}}'
      fi
      exit 0 ;;
  esac
fi

# --- Prompt Classification (via Python module for testable pattern matching) ---
# hook_prompt_classifier.py centralises all resume + new-mission regex patterns.
# Returns JSON: {"type": "resume"|"new_mission"|"none", "detected": true|false}
CLASSIFY_RESULT=$(mc_python "$PLUGIN_DIR/lib/hook_prompt_classifier.py" "$PROMPT" 2>/dev/null || echo '{"type":"none","detected":false}')
CLASSIFY_TYPE=$(echo "$CLASSIFY_RESULT" | jq -r '.type // "none"' 2>/dev/null || echo "none")

if [ "$CLASSIFY_TYPE" = "resume" ]; then
  # Check if there's actually an active mission to resume
  ACTIVE_MISSION="$LATEST_MISSION_DIR"
  if [ -n "$ACTIVE_MISSION" ]; then
    RESUME_CTX="MISSION RESUME DETECTED\n"
    RESUME_CTX+="========================\n\n"
    RESUME_CTX+="The user wants to resume or continue an existing mission.\n\n"
    RESUME_CTX+="REQUIRED ACTION:\n"
    RESUME_CTX+="  Invoke Skill(\"mission-control:execute\") to resume the mission.\n"
    RESUME_CTX+="  The execute command will detect existing state and resume automatically.\n\n"
    RESUME_CTX+="DO NOT run pre-flight (that starts a new mission).\n"
    RESUME_CTX+="DO NOT ask clarifying questions — just invoke execute to resume.\n\n"
    RESUME_CTX+="Active mission directory: $ACTIVE_MISSION\n"

    echo "" >&2
    echo "🔄 Mission Control: resume intent detected — invoking execute" >&2
    echo "" >&2

    jq -n --arg ctx "$RESUME_CTX" '{
      "hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit",
        "additionalContext": $ctx
      }
    }'
    exit 0
  fi
  # No active mission found — fall through: resume intent with no mission dir is a no-op
  echo '{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit"}}'
  exit 0
fi

if [ "$CLASSIFY_TYPE" != "new_mission" ]; then
  echo '{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit"}}'
  exit 0
fi

# --- Build Context Message ---
CONTEXT="MISSION CONTROL ACTIVATION RECOMMENDED\n"
CONTEXT+="=======================================\n\n"
CONTEXT+="The user's message contains signals of a complex multi-step goal.\n"
CONTEXT+="Mission Control is PURPOSE-BUILT for this — it breaks goals into trackable\n"
CONTEXT+="DPOs, scans installed plugins, and gives the user full control over execution.\n\n"
CONTEXT+="REQUIRED ACTION:\n"
CONTEXT+="  Invoke Skill(\"mission-control:pre-flight\") BEFORE doing any other work.\n\n"
CONTEXT+="DO NOT start working on the goal directly. DO NOT ask clarifying questions\n"
CONTEXT+="before running pre-flight. The pre-flight command handles goal analysis.\n\n"
CONTEXT+="WHY MISSION CONTROL:\n"
CONTEXT+="  - Breaks the goal into DPOs (Duration-Pathway-Outcome milestones)\n"
CONTEXT+="  - Scans installed plugins to find the right tool for each DPO\n"
CONTEXT+="  - Lets user choose: Sequential, Parallel Agent Teams, or YOLO\n"
CONTEXT+="  - Creates a trackable plan with milestone checkpoints\n"
CONTEXT+="  - Maintains state across sessions (resumable if context runs out)\n\n"
CONTEXT+="EXCEPTION: If the user explicitly says 'skip mission-control', 'just do it',\n"
CONTEXT+="or 'without mission-control' — proceed with direct execution instead."

# Output user-visible notification to stderr
echo "" >&2
echo "🎯 Mission Control: complex goal detected — activating pre-flight" >&2
echo "" >&2

# Output JSON context for Claude to stdout
jq -n --arg ctx "$CONTEXT" '{
  "hookSpecificOutput": {
    "hookEventName": "UserPromptSubmit",
    "additionalContext": $ctx
  }
}'

exit 0
