#!/bin/bash
# Mission Control SessionStart Hook
# Detects active missions and provides context for session continuity
#
# 3-Source Recovery:
#   1. Primary: execution-state.yaml (structured, authoritative)
#   2. Backup:  CHECKPOINT.yaml (compact backup)
#   3. Ledger:  MISSION-LEDGER.md (human-readable, approximate)

set -euo pipefail

# Resolve plugin directory (one level up from hooks-handlers/)
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Read JSON input from stdin
INPUT=$(cat)
CWD=$(echo "$INPUT" | jq -r '.cwd // empty')
SOURCE=$(echo "$INPUT" | jq -r '.source // "startup"')

# Default to current directory if CWD not provided
if [ -z "$CWD" ]; then
  CWD="$(pwd)"
fi

# --- 3-Source Recovery Logic ---
# Try structured state files before falling back to ledger parsing

STATE_DIR="$CWD/.mission-control/state"  # legacy path (kept for backward compat)
MISSION_DIR_GLOB="$CWD/.mission-[0-9][0-9][0-9]"
RECOVERY_SOURCE=""
RECOVERY_STATUS=""
RECOVERY_WARNINGS=""
MISSION_GOAL=""
STATUS=""
OVERALL_PROGRESS=""
ACTIVE_PLAN=""
DPO_PROGRESS="0"
COMPLETED_DPOS="0"

# Find the latest state directory
LATEST_STATE=""
LATEST_STATE_DIR_PATH=""
# Check .mission-NNN/ directories first (canonical per ADR-008)
LATEST_MISSION=$(ls -td "$CWD"/.mission-[0-9][0-9][0-9] 2>/dev/null | head -1 || echo "")
if [ -n "$LATEST_MISSION" ]; then
  LATEST_STATE_DIR_PATH="$LATEST_MISSION"
  LATEST_STATE=$(basename "$LATEST_MISSION")
fi

if [ -n "$LATEST_STATE" ]; then
  LATEST_STATE_DIR="${LATEST_STATE_DIR_PATH:-$STATE_DIR/$LATEST_STATE}"
  PRIMARY_FILE="$LATEST_STATE_DIR/execution-state.yaml"
  BACKUP_FILE="$LATEST_STATE_DIR/CHECKPOINT.yaml"
  HEARTBEAT_FILE="$LATEST_STATE_DIR/.heartbeat"

  # Use extracted testable module to read YAML files and determine recovery source
  # All file paths passed as argv — no string interpolation into Python code
  # Output: pipe-delimited source|status|goal|mission_status|progress|plan_id|dpos_completed|dpos_total|warnings
  RECOVERY_DATA=$(mc_python "$PLUGIN_DIR/lib/hook_session_recovery.py" "$PRIMARY_FILE" "$BACKUP_FILE" "$HEARTBEAT_FILE") || RECOVERY_DATA="none|clean|||||||"

  # Parse the pipe-delimited recovery data
  IFS='|' read -r REC_SOURCE REC_STATUS REC_GOAL REC_MISSION_STATUS REC_PROGRESS REC_PLAN_ID REC_DPOS_COMPLETED REC_DPOS_TOTAL REC_WARNINGS <<< "$RECOVERY_DATA"

  if [ "$REC_SOURCE" = "primary" ] || [ "$REC_SOURCE" = "backup" ]; then
    RECOVERY_SOURCE="$REC_SOURCE"
    RECOVERY_STATUS="$REC_STATUS"
    RECOVERY_WARNINGS="$REC_WARNINGS"
    MISSION_GOAL="$REC_GOAL"
    STATUS="$REC_MISSION_STATUS"
    ACTIVE_PLAN="$LATEST_STATE"
    if [ -n "$REC_PROGRESS" ]; then
      OVERALL_PROGRESS="$REC_PROGRESS"
    fi
    COMPLETED_DPOS="$REC_DPOS_COMPLETED"
    DPO_PROGRESS="$REC_DPOS_TOTAL"
  fi
fi

# --- Ledger Fallback ---
# If no structured state was recovered, fall back to MISSION-LEDGER.md parsing
LEDGER_FILE=$(ls -t "$CWD"/.mission-control/MISSION-LEDGER.md "$CWD"/.mission-[0-9][0-9][0-9]/MISSION-LEDGER.md 2>/dev/null | head -1 || echo "")
CONTEXT=""

if [ -z "$RECOVERY_SOURCE" ] && [ -f "$LEDGER_FILE" ]; then
  RECOVERY_SOURCE="ledger"
  RECOVERY_STATUS="approximate"

  # Extract mission goal - support both old and new formats
  # New format: # MISSION LEDGER\n## Goal
  MISSION_GOAL=$(grep -A 1 "^# MISSION LEDGER$" "$LEDGER_FILE" 2>/dev/null | grep "^## " | head -1 | sed 's/^## //' || echo "")

  # Old format: # MISSION LEDGER: Goal (inline)
  if [ -z "$MISSION_GOAL" ]; then
    MISSION_GOAL=$(grep "^# MISSION LEDGER:" "$LEDGER_FILE" 2>/dev/null | head -1 | sed 's/^# MISSION LEDGER: //' || echo "")
  fi

  # Fallback: Look for **Goal:** field
  if [ -z "$MISSION_GOAL" ]; then
    MISSION_GOAL=$(grep "^\*\*Goal:\*\*" "$LEDGER_FILE" 2>/dev/null | head -1 | sed 's/^\*\*Goal:\*\* //' || echo "")
  fi

  # Extract status line
  STATUS=$(grep -E "^\*\*Status:\*\*" "$LEDGER_FILE" 2>/dev/null | head -1 | sed 's/\*\*Status:\*\* //' | cut -d'|' -f1 | xargs || echo "unknown")

  # Extract DPO progress from table
  DPO_PROGRESS=$(grep -E "^\| [0-9]+ \|" "$LEDGER_FILE" 2>/dev/null | wc -l | xargs || echo "0")
  COMPLETED_DPOS=$(grep -E "^\| [0-9]+ \|.*\| (Completed|COMPLETE)" "$LEDGER_FILE" 2>/dev/null | wc -l | xargs || echo "0")

  # Extract overall progress (new format: "- **DPOs:** 7.85/12...")
  OVERALL_PROGRESS=$(grep -E "^- \*\*DPOs:\*\*" "$LEDGER_FILE" 2>/dev/null | head -1 | sed 's/^- \*\*DPOs:\*\* //' || echo "")

  # Fallback to old format if new format not found
  if [ -z "$OVERALL_PROGRESS" ]; then
    OVERALL_PROGRESS=$(grep -E "^- DPOs:" "$LEDGER_FILE" 2>/dev/null | head -1 || echo "")
  fi

  # Check for execution state files (for display in context)
  if [ -z "$ACTIVE_PLAN" ]; then
    ACTIVE_PLAN=$(ls -td "$CWD"/.mission-[0-9][0-9][0-9] 2>/dev/null | head -1 | xargs -I{} basename {} || echo "")
  fi
fi

# For completed/aborted missions: preserve MISSION_GOAL but flag for lightweight card.
# Clearing MISSION_GOAL prevents jq output from being reached (dark behavior -- F9).
MISSION_COMPLETED=false
case "$STATUS" in
  completed|aborted|MISSION_COMPLETE*)
    MISSION_COMPLETED=true
    RECOVERY_SOURCE=""  # suppress recovery source indicator for completed missions
    ;;
esac

# --- Lightweight completed-mission card ---
# Fires when MISSION_COMPLETED=true and MISSION_GOAL is preserved.
# Produces visible output without injecting full recovery context.
if [ "$MISSION_COMPLETED" = true ] && [ -n "$MISSION_GOAL" ]; then
  CONTEXT="MISSION COMPLETED\n"
  CONTEXT+="Goal: $MISSION_GOAL\n"
  CONTEXT+="No active missions -- run /mission-control:pre-flight to start a new mission.\n"
fi

# --- Build Context ---
# Build context message if we have mission info from any source
if [ -n "$MISSION_GOAL" ] && [ "$MISSION_COMPLETED" = false ]; then
  CONTEXT="ACTIVE MISSION DETECTED\n"
  CONTEXT+="========================\n\n"
  CONTEXT+="Mission Goal: $MISSION_GOAL\n"
  CONTEXT+="Status: $STATUS\n"

  if [ -n "$OVERALL_PROGRESS" ]; then
    CONTEXT+="Progress: $OVERALL_PROGRESS\n"
  else
    CONTEXT+="DPO Progress: $COMPLETED_DPOS of $DPO_PROGRESS completed\n"
  fi

  if [ -n "$ACTIVE_PLAN" ]; then
    CONTEXT+="\nActive Plan: $ACTIVE_PLAN\n"
  fi

  # Show recovery source
  case "$RECOVERY_SOURCE" in
    primary)
      CONTEXT+="\nRecovery Source: primary state\n"
      ;;
    backup)
      CONTEXT+="\nRecovery Source: backup checkpoint\n"
      ;;
    ledger)
      CONTEXT+="\nRecovery Source: mission ledger (approximate)\n"
      ;;
  esac

  # Show recovery warnings
  # RECOVERY_WARNINGS uses "||" as delimiter (safe: warnings will not contain "||").
  # We split by replacing "||" with a newline, then iterate line-by-line.
  if [ -n "$RECOVERY_WARNINGS" ]; then
    while IFS= read -r WARN; do
      if [ -n "$WARN" ]; then
        CONTEXT+="WARNING: $WARN\n"
      fi
    done <<< "${RECOVERY_WARNINGS//\|\|/$'\n'}"
  fi

  # Write .session-started anchor for drift detection (HE-2)
  # hook_mission_grounding.py uses this to detect HIGH confidence drift
  # (new session started but orchestrator hasn't re-grounded yet)
  if [ -n "$LATEST_MISSION" ]; then
    mc_python - "$LATEST_MISSION/.session-started" <<'PYTHON_EOF'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import sys, yaml
from datetime import datetime, timezone
with open(sys.argv[1], 'w') as f:
    yaml.dump({"timestamp": datetime.now(timezone.utc).isoformat()}, f)
PYTHON_EOF
  fi

  if [ "$STATUS" = "executing_dpo" ] && [ "$SOURCE" = "compact" ]; then
    # A compaction does not stop the agents that run in the background. The path of a new
    # session (step --reissue) would give each open start out again (ADR-072).
    CONTEXT+="\nMISSION IN PROGRESS — the context was compacted. The agents you started still run.\n"
    CONTEXT+="Run: uv run --quiet --directory \"$PLUGIN_DIR\" \"$PLUGIN_DIR/lib/dpo_step.py\" status --mission-dir \"$LATEST_MISSION\"\n"
    CONTEXT+="Then: uv run --quiet --directory \"$PLUGIN_DIR\" \"$PLUGIN_DIR/lib/next_wave.py\" next --plan <plan file> --mission-dir \"$LATEST_MISSION\"\n"
    CONTEXT+="Go on with Phase B of $PLUGIN_DIR/agents/orchestrator.md: wait for the completion notice of each start that is out.\n"
  elif [ "$STATUS" = "executing_dpo" ]; then
    CONTEXT+="\nMISSION IN PROGRESS — Action required.\n"
    CONTEXT+="Invoke the Skill tool immediately: Skill(\"mission-control:execute\")\n"
    CONTEXT+="If unsure of current state: Skill(\"mission-control:recover\")\n"
  else
    CONTEXT+="\nTo resume this mission, use: Skill(\"mission-control:execute\")\n"
  fi
  CONTEXT+="To view full ledger: Read .mission-NNN/MISSION-LEDGER.md\n"

  # Check for SESSION-HANDOFF.md
  if [ -f "$CWD/.mission-control/SESSION-HANDOFF.md" ]; then
    CONTEXT+="\nSession handoff notes available: .mission-control/SESSION-HANDOFF.md\n"
  fi

  # Check for RESUME.md
  if [ -f "$CWD/.mission-control/RESUME.md" ]; then
    CONTEXT+="Quick resume guide: .mission-control/RESUME.md\n"
  fi
fi

# Inject mission history (ADR-032) — last 5 entries from .claude/mission-history.md
# Appended to CONTEXT regardless of active/no-mission state. Non-fatal.
HISTORY_FILE="$CWD/.claude/mission-history.md"
if [ -f "$HISTORY_FILE" ]; then
  HISTORY_SNIPPET=$(mc_python - "$HISTORY_FILE" <<'PYTHON_EOF'
import sys, re

MAX_ENTRIES = 5
path = sys.argv[1]
try:
    content = open(path).read()
    # Only inject if file is managed by mission-control
    if "managed by mission-control" not in content:
        sys.exit(0)
    entries = re.findall(
        r"(## mission-\d+ \| \d{4}-\d{2}-\d{2} \| \w+\nGoal: .*\nWHY: .*)",
        content,
    )
    if not entries:
        sys.exit(0)
    snippet = "\n\nMISSION HISTORY (last completed missions):\n"
    for e in entries[:MAX_ENTRIES]:
        snippet += e + "\n"
    print(snippet, end="")
except Exception:
    pass
PYTHON_EOF
  ) || HISTORY_SNIPPET=""
  if [ -n "$HISTORY_SNIPPET" ]; then
    CONTEXT+="$HISTORY_SNIPPET"
  fi
fi

# ── Discovery-gap detection (v3.23.0+) ──────────────────────────
# Per spec §5.2: detect missions with discovery complete but no
# execution-state.yaml; surface a reminder to /mission-control:execute.
#
# Pipefail safety: || echo "" so a discovery_gap_detector error cannot
# kill the entire session-start hook.

DISCOVERY_GAP_TEXT=$(MC_REPO="$CWD" PLUGIN_DIR="$PLUGIN_DIR" mc_python - <<'PYGAP' 2>/dev/null || echo ""
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import os, sys
sys.path.insert(0, os.path.join(os.environ['PLUGIN_DIR'], 'lib'))
from discovery_gap_detector import scan_for_gaps
gaps = scan_for_gaps(os.environ['MC_REPO'])
if gaps:
    out = ['', '⚠️  Mission(s) with completed discovery but no /mission-control:execute run:']
    for m in gaps:
        line = '  - ' + m['mission_dir']
        if m.get('truncated'):
            line += ' [scan truncated; additional missions may exist]'
        out.append(line)
    out.append('→ Run /mission-control:execute to engage the orchestrator and lifecycle hooks.')
    out.append('')
    print('\n'.join(out))
PYGAP
)

CONTEXT="${CONTEXT}${DISCOVERY_GAP_TEXT}"

# --- Post-Mission Validation Overdue Check (ADR-036) ---
# Scans last 5 missions for overdue validation-needed.yaml markers.
VALIDATION_REMINDERS=""
for mission_dir in $(ls -td "$CWD"/.mission-[0-9][0-9][0-9] 2>/dev/null | head -5); do
  marker="$mission_dir/validation-needed.yaml"
  if [ -f "$marker" ]; then
    validate_by=$(awk -F': ' '/^validate_by:/{print $2; exit}' "$marker" 2>/dev/null || true)
    status=$(awk -F': ' '/^status:/{print $2; exit}' "$marker" 2>/dev/null || true)
    today=$(date +%Y-%m-%d)
    if [[ -n "$validate_by" && "$status" == "pending" && "$validate_by" < "$today" ]]; then
      mission_name=$(basename "$mission_dir")
      reminder="⚠️  $mission_name validation overdue (due: $validate_by). Review mission-summary.md Open Validation Questions."
      VALIDATION_REMINDERS+="$reminder"$'\n'
      echo "$reminder" >&2
    fi
  fi
done

# Output user-visible message to stderr if we found an active mission
if [ -n "$CONTEXT" ]; then
  # Branch 1: active or completed mission — full banner
  FULL_CONTEXT="${CONTEXT}${VALIDATION_REMINDERS}"
  echo "" >&2
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" >&2
  # Guard: only emit the mission-state banner when $MISSION_GOAL is set
  # (i.e. recovery actually found execution-state or ledger). Discovery-gap-only
  # scenarios populate $CONTEXT via the gap-detector but $MISSION_GOAL stays
  # empty, so they must not fire "ACTIVE MISSION DETECTED".
  if [ -n "$MISSION_GOAL" ]; then
    if [ "$MISSION_COMPLETED" = true ]; then
      echo "✅ MISSION COMPLETED" >&2
    else
      echo "🎯 ACTIVE MISSION DETECTED" >&2
    fi
  else
    echo "⚠️  DISCOVERY COMPLETE — EXECUTE PENDING" >&2
  fi
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" >&2
  echo "" >&2

  if [ -n "$MISSION_GOAL" ]; then
    echo "Mission: $MISSION_GOAL" >&2
    echo "Status:  $STATUS" >&2

    if [ -n "$OVERALL_PROGRESS" ]; then
      echo "Progress: $OVERALL_PROGRESS" >&2
    else
      echo "Progress: $COMPLETED_DPOS of $DPO_PROGRESS DPOs completed" >&2
    fi

    if [ -n "$ACTIVE_PLAN" ]; then
      echo "Active Plan: $ACTIVE_PLAN" >&2
    fi

    # Show recovery source in banner
    case "$RECOVERY_SOURCE" in
      primary)
        echo "Source:  primary state" >&2
        ;;
      backup)
        echo "Source:  backup checkpoint" >&2
        ;;
      ledger)
        echo "Source:  mission ledger (approximate)" >&2
        ;;
    esac

    # Show warnings in banner (same "||" delimiter as context build above)
    if [ -n "$RECOVERY_WARNINGS" ]; then
      while IFS= read -r WARN; do
        if [ -n "$WARN" ]; then
          echo "⚠️  $WARN" >&2
        fi
      done <<< "${RECOVERY_WARNINGS//\|\|/$'\n'}"
    fi

    echo "" >&2
    if [ "$MISSION_COMPLETED" = true ]; then
      echo "💡 Start new mission: /mission-control:pre-flight" >&2
    else
      echo "💡 Resume with: /mission-control:execute --resume" >&2
      echo "📖 View ledger: Read .mission-NNN/MISSION-LEDGER.md" >&2
    fi

    if [ -f "$CWD/.mission-control/SESSION-HANDOFF.md" ]; then
      echo "📝 Handoff notes: .mission-control/SESSION-HANDOFF.md" >&2
    fi

    if [ -f "$CWD/.mission-control/RESUME.md" ]; then
      echo "⚡ Quick resume: .mission-control/RESUME.md" >&2
    fi
  else
    # Discovery-gap-only: echo the gap text to stderr for visibility
    printf "%b" "$DISCOVERY_GAP_TEXT" >&2
  fi

  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" >&2
  echo "" >&2

  # Output JSON context for Claude (stdout)
  jq -n --arg ctx "$FULL_CONTEXT" '{
    "hookSpecificOutput": {
      "hookEventName": "SessionStart",
      "additionalContext": $ctx
    }
  }'
elif [ -n "$VALIDATION_REMINDERS" ]; then
  # Branch 2: no active mission but there are overdue validation reminders
  echo "" >&2
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" >&2
  echo "📋 VALIDATION REMINDERS" >&2
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" >&2
  printf "%b" "$VALIDATION_REMINDERS" >&2
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" >&2
  echo "" >&2
  jq -n --arg ctx "$VALIDATION_REMINDERS" '{
    "hookSpecificOutput": {
      "hookEventName": "SessionStart",
      "additionalContext": $ctx
    }
  }'
else
  # Branch 3: no active mission, no validation reminders
  echo '{"hookSpecificOutput": {"hookEventName": "SessionStart"}}'
fi

exit 0
