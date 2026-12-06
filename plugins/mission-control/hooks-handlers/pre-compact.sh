#!/bin/bash
# Mission Control PreCompact Hook
# Fires before Claude Code compacts the context window.
# Saves critical mission state and injects a COMPACT SNAPSHOT into the post-compact context.
# Always exits 0 — never blocks compaction.

set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Read stdin JSON; extract CWD with error suppression (stop-handler.sh pattern)
INPUT=$(cat)
CWD=$(echo "$INPUT" | jq -r '.cwd // empty' 2>/dev/null || echo "")
if [ -z "$CWD" ]; then
    CWD="$(pwd)"
fi

# Iterate mission dirs in mtime-descending order; pick the first with a non-terminal status.
# [0-9]* matches one-or-more digits (future-proofs for 4-digit missions). Do NOT use nullglob
# here — ls would list CWD itself on no matches; 2>/dev/null silences the ls error instead.
# Pattern mirrors stop-handler.sh.
EXEC_STATE=""
for candidate in $(ls -dt "$CWD"/.mission-[0-9]* 2>/dev/null); do
    state_file="$candidate/execution-state.yaml"
    [ -f "$state_file" ] || continue
    status=$(mc_python - "$state_file" <<'PYTHON_EOF'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys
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
            EXEC_STATE="$state_file"
            break
            ;;
    esac
done

# No active mission — exit silently (D-3: stop-handler pattern)
if [ -z "$EXEC_STATE" ]; then
    exit 0
fi

STATE_DIR=$(dirname "$EXEC_STATE")

# Write belt-and-suspenders snapshot (write failure must not block context injection)
mc_python "$PLUGIN_DIR/lib/hook_pre_compact.py" "$EXEC_STATE" "$STATE_DIR" \
    2>/dev/null || echo "[pre-compact] snapshot write failed: $EXEC_STATE" >&2

# Build additionalContext string by importing the lib module
# Paths passed as argv (not interpolated into quoted heredoc) — avoids injection risk
CONTEXT=$(mc_python - "$EXEC_STATE" "$PLUGIN_DIR/lib" <<'PYTHON_EOF'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys
sys.path.insert(0, sys.argv[2])
from hook_pre_compact import build_pre_compact_context
result = build_pre_compact_context(sys.argv[1])
if result:
    sys.stdout.write(result)
PYTHON_EOF
) || CONTEXT=""

if [ -z "$CONTEXT" ]; then
    echo "[pre-compact] no context to inject" >&2
    exit 0
fi

# Emit JSON for Claude Code to inject into the compacted context
CONTEXT_JSON=$(echo "$CONTEXT" | jq -Rs .) || exit 0
jq -n --argjson ctx "$CONTEXT_JSON" '{
    "hookSpecificOutput": {
        "hookEventName": "PreCompact",
        "additionalContext": $ctx
    }
}'

exit 0
