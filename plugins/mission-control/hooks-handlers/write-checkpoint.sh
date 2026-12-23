#!/bin/bash
# PostToolUse hook: Validates state files and writes CHECKPOINT.yaml backup
# Triggered after Write tool calls that match state file patterns
set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

INPUT=$(cat)
TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // empty')
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')

# Only process Write tool calls to state files
if [ "$TOOL_NAME" != "Write" ] || [ -z "$FILE_PATH" ]; then
  echo '{"allow": true}'
  exit 0
fi

# Python runs in the plugin folder, so it needs an absolute path.
case "$FILE_PATH" in /*|[A-Za-z]:*) ;; *) FILE_PATH="$PWD/$FILE_PATH" ;; esac

# Check if the written file is a state file we care about
FILENAME=$(basename "$FILE_PATH")
case "$FILENAME" in
  execution-state.yaml)
    # Validate the written file using CLI interface (paths passed as argv, not interpolated)
    if ! VALIDATION_RESULT=$(mc_python "$PLUGIN_DIR/lib/state_validator.py" "$FILE_PATH" 2>&1); then
      if echo "$VALIDATION_RESULT" | grep -q "^ERROR:"; then
        # Validation failed — report but allow (agent should fix)
        ERRORS=$(echo "$VALIDATION_RESULT" | grep "^ERROR:" | sed 's/^ERROR: //' | tr '\n' '; ')
        echo "{\"allow\": true, \"message\": \"State validation warnings: $ERRORS\"}" >&2
      fi
    fi

    STATE_DIR=$(dirname "$FILE_PATH")
    if [ -f "$FILE_PATH" ]; then
      CHECKPOINT_PATH="$STATE_DIR/CHECKPOINT.yaml"

      # HE-1 Step 1: Run DPO gate check BEFORE overwriting CHECKPOINT.yaml
      GATE_WARNING=""
      if [ -f "$CHECKPOINT_PATH" ]; then
        GATE_RESULT=$(mc_python "$PLUGIN_DIR/lib/hook_dpo_gate.py" \
            "$FILE_PATH" "$CHECKPOINT_PATH" "$STATE_DIR" 2>/dev/null || echo "")
        GATE_WARNING=$(echo "$GATE_RESULT" | mc_python -c \
          "import sys; raw = sys.stdin.read().strip(); parts = raw.rsplit('|', 2); print(parts[0].split('|', 1)[1] if len(parts) == 3 and '|' in parts[0] else '')" \
          2>/dev/null || echo "")
      fi

      # HE-1 Step 2: Write CHECKPOINT.yaml backup
      CHECKPOINT_EXIT=0
      mc_python "$PLUGIN_DIR/lib/hook_checkpoint_writer.py" "$FILE_PATH" "$STATE_DIR" \
        || CHECKPOINT_EXIT=$?
      if [ "$CHECKPOINT_EXIT" -ne 0 ]; then
        echo "write-checkpoint: hook_checkpoint_writer.py exited $CHECKPOINT_EXIT" >&2
        touch "$STATE_DIR/.checkpoint-failed" 2>/dev/null || true
      fi

      # HE-1 Step 3: Build Tier 1 radio check message
      RADIO_MSG=$(mc_python "$PLUGIN_DIR/lib/hook_dpo_gate.py" \
          --radio-check "$FILE_PATH" 2>/dev/null) || RADIO_MSG="[MC] Mission state active"

      # Append gate warning to radio message if needed
      if [ -n "$GATE_WARNING" ]; then
        RADIO_MSG="$RADIO_MSG
$GATE_WARNING"
      fi

      # Escape for JSON
      RADIO_JSON=$(echo "$RADIO_MSG" | jq -Rs . 2>/dev/null || echo '""')
      echo "{\"allow\": true, \"message\": $RADIO_JSON}"
    else
      echo '{"allow": true}'
    fi
    ;;
  CHECKPOINT.yaml|MISSION-REGISTRY.yaml|ACTIVE-MISSION.yaml)
    # Validate but don't create backup of backup
    echo '{"allow": true}'
    ;;

  stage-signal.json)
    # Validate required fields per stage-signal.schema.yaml (ADR-021)
    VALID=$(mc_python - "$FILE_PATH" <<'PYTHON_EOF'
import json, sys
try:
    data = json.loads(open(sys.argv[1]).read())
    required = {"stage", "decision", "artifacts_written"}
    missing = required - set(data.keys())
    if missing:
        print(f"INVALID: missing fields: {', '.join(missing)}")
    elif data["decision"] not in ("PROCEED", "PARTIAL", "REJECT", "SKIP", "LOOP_BACK"):
        print(f"INVALID: decision must be PROCEED|PARTIAL|REJECT|SKIP|LOOP_BACK, got: {data['decision']}")
    elif data["decision"] == "LOOP_BACK" and not data.get("target_stage"):
        print("INVALID: LOOP_BACK requires target_stage")
    else:
        print("OK")
except Exception as e:
    print(f"INVALID: {e}")
PYTHON_EOF
    ) || VALID="INVALID: python error"
    # I5 fix: emit message on stdout (hooks read stdout, not stderr)
    if [ "$VALID" != "OK" ]; then
      VALID_JSON=$(echo "$VALID" | jq -Rs . 2>/dev/null || echo '"stage-signal validation failed"')
      echo "{\"allow\": true, \"message\": $VALID_JSON}"
    else
      echo '{"allow": true}'
    fi
    ;;

  execution_strategy.json)
    # Validate required fields per execution-strategy.schema.yaml (ADR-021)
    VALID=$(mc_python - "$FILE_PATH" <<'PYTHON_EOF'
import json, sys
try:
    data = json.loads(open(sys.argv[1]).read())
    required = {"mode", "yolo_safe", "streams"}
    missing = required - set(data.keys())
    if missing:
        print(f"INVALID: missing fields: {', '.join(missing)}")
    elif not isinstance(data.get("streams"), list) or len(data["streams"]) < 1:
        print("INVALID: streams must be a non-empty array")
    else:
        for stream in data["streams"]:
            if not all(k in stream for k in ("stream_id", "plugin", "depends_on", "declared_output_paths")):
                print("INVALID: stream missing required fields")
                break
        else:
            print("OK")
except Exception as e:
    print(f"INVALID: {e}")
PYTHON_EOF
    ) || VALID="INVALID: python error"
    # I5 fix: emit message on stdout (hooks read stdout, not stderr)
    if [ "$VALID" != "OK" ]; then
      VALID_JSON=$(echo "$VALID" | jq -Rs . 2>/dev/null || echo '"execution_strategy validation failed"')
      echo "{\"allow\": true, \"message\": $VALID_JSON}"
    else
      echo '{"allow": true}'
    fi
    ;;

  *)
    echo '{"allow": true}'
    ;;
esac

exit 0
