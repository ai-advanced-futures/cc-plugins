#!/bin/bash
# SubagentStop hook: a stage agent of mission-control stops only with its artifact (ADR-070).
#
# Reads the SubagentStop input on stdin and gives it to lib/completion_artifact.py --hook.
# The script acts only on the stage agents of this plugin that write their own
# stage signal (OWN_STAGE_AGENTS), and only in an active mission. The dispatch
# line in the transcript names the DPO and the stage (ADR-072); with no line, the
# script acts only when the stop maps to exactly one open stage.
#
#   artifact there and valid, or nothing to check   exit 0
#   artifact missing, stale or invalid              exit 2, the reason on stderr
#   the script cannot run                           exit 1, the cause and the fix on stderr
#
# The script asks for a block with exit 3, because uv uses exit 2 for its own errors.
# Python: MISSION_CONTROL_PYTHON when set (the tests set it), else uv run --quiet, else python3
# (python-runner.bash).
set -uo pipefail

# The agents of OWN_STAGE_AGENTS, without the plugin name (a test holds them equal).
own_agents="sim-agent eval-agent"

input="$(cat)"
agent="$(printf '%s' "$input" | sed -n 's/.*"agent_type"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
agent="${agent#mission-control:}"
case " $own_agents " in
  *" $agent "*) [ -n "$agent" ] || exit 0 ;;
  *) exit 0 ;;
esac

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
script="$plugin_root/lib/completion_artifact.py"

. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

code=0
printf '%s' "$input" | mc_python "$script" --hook || code=$?
case "$code" in
  0) exit 0 ;;
  3) exit 2 ;;
  *)
    echo "require-completion-artifact: $script exited $code. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2
    exit 1
    ;;
esac
