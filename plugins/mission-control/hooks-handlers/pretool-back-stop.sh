#!/usr/bin/env bash
# plugins/mission-control/hooks-handlers/pretool-back-stop.sh
#
# v3.25.1 PreToolUse:Task universal back-stop hook (Theme 1).
# Closes L-108 RC4 direct-dispatch passivity by routing off-plan Task dispatches
# through validation_gate_router using ValidationGateStrength.
#
# Emits Anthropic-documented hookSpecificOutput.permissionDecision JSON
# (Context7-verified at code.claude.com/docs/en/hooks).
#
# Fail-open per Theme 1 governing deviation (Error handling section + ADR-052
# §asymmetry-rationale): any handler failure → exit 0 with empty stdout.
# This explicitly diverges from Theme 2's "fail-safe to v3.24.0" — the
# asymmetry is: back-stop false-positives (blocking valid work) cost more
# than honor-bypass false-negatives (missed enforcement).
set -uo pipefail

PLUGIN_DIR="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Read stdin JSON envelope.
STDIN_JSON="$(cat 2>/dev/null || true)"
if [ -z "$STDIN_JSON" ]; then
    exit 0  # No stdin → fail-open PROCEED.
fi

# /simplify FIX 1 (E-BLOCKER — hot path budget): pure-bash early-exits BEFORE
# paying the Python startup tax. Avoids spawning Python (and re-validating the
# uv workspace) on every Task dispatch in non-mission Claude Code sessions.
#
# (a) Defense-in-depth tool-name check — hooks.json matcher should restrict to
#     agent starts but explicit bash check is ~2 ops and protects against future
#     hooks.json regressions / handler re-use. The host names the tool Agent;
#     Task is its alias (ADR-072).
case "$STDIN_JSON" in
    *'"tool_name":"Task"'*|*'"tool_name":"Agent"'*) ;;
    *'"tool_name": "Task"'*|*'"tool_name": "Agent"'*) ;;
    *) exit 0 ;;
esac

# (b) No active mission YAML → exit 0 PROCEED without launching Python at all.
#     Spec D2c.1 single-active-mission scope: glob .mission-control/missions/active/*.yaml.
#     Prefer stdin `cwd`; fallback CLAUDE_PROJECT_DIR; fallback PWD.
_BACK_STOP_CWD=$(printf '%s' "$STDIN_JSON" | sed -n 's/.*"cwd":[[:space:]]*"\([^"]*\)".*/\1/p')
[ -z "$_BACK_STOP_CWD" ] && _BACK_STOP_CWD="${CLAUDE_PROJECT_DIR:-$PWD}"
shopt -s nullglob 2>/dev/null || true
_active_yamls=("$_BACK_STOP_CWD"/.mission-control/missions/active/*.yaml)
shopt -u nullglob 2>/dev/null || true
[ ${#_active_yamls[@]} -eq 0 ] && exit 0

# All parsing + routing in one Python invocation (hot-path latency: keep < ~30ms).
# CRITICAL (semantic-review Scanner C A-4 lesson from v3.25.0): 'PYEOF' MUST stay
# quoted (single quotes). Unquoted heredoc would shell-expand $vars before Python
# sees them.
PLUGIN_DIR="$PLUGIN_DIR" STDIN_JSON="$STDIN_JSON" CLAUDE_PROJECT_DIR="${CLAUDE_PROJECT_DIR:-}" \
    mc_python - <<'PYEOF' 2>/dev/null || exit 0
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
import json
import os
import re
import sys
from pathlib import Path

# Fail-open shield: any uncaught exception → exit 0 with empty stdout.
try:
    sys.path.insert(0, os.path.join(os.environ["PLUGIN_DIR"], "lib"))

    raw = os.environ.get("STDIN_JSON", "")
    if not raw:
        sys.exit(0)
    try:
        envelope = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(0)

    tool_name = envelope.get("tool_name", "")
    tool_input = envelope.get("tool_input") or {}

    # D2b: not an agent start → short-circuit (fast path — no mission resolution needed).
    if tool_name not in ("Task", "Agent"):
        sys.exit(0)

    # D2c: resolve project_dir from stdin cwd (per-invocation accurate) or env fallback.
    cwd = envelope.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR", "")
    if not cwd:
        sys.exit(0)
    project_root = Path(cwd)
    if not project_root.is_dir():
        sys.exit(0)

    # D2c top: list the .mission-<digits> directories (must exist for any back-stop to apply).
    mission_dirs = [p for p in project_root.iterdir() if p.is_dir() and re.fullmatch(r"\.mission-\d+", p.name)]
    if not mission_dirs:
        sys.exit(0)
    mission_dir = max(mission_dirs, key=lambda p: p.stat().st_mtime)

    # D2c.1: resolve active mission YAML (single-active-mission scope in v3.25.1).
    # Active mission YAML lives at project_root/.mission-control/missions/active/*.yaml
    # (project-level convention, NOT inside the .mission-* subdirectory).
    active_dir = project_root / ".mission-control" / "missions" / "active"
    if not active_dir.is_dir():
        sys.exit(0)
    active_yamls = sorted(
        active_dir.glob("*.yaml"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not active_yamls:
        sys.exit(0)
    active_yaml = active_yamls[0]

    # D2d: read user_preferences.control_mode (broad-catch per concurrent-partial-write
    # YAML race error path — yaml.YAMLError + OSError both → fail-open PROCEED).
    import yaml
    try:
        mission_state_yaml = yaml.safe_load(active_yaml.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, OSError, UnicodeError):
        sys.exit(0)
    if not isinstance(mission_state_yaml, dict):
        sys.exit(0)

    control_mode_raw = (
        mission_state_yaml.get("user_preferences", {}).get("control_mode")
        if isinstance(mission_state_yaml.get("user_preferences"), dict)
        else None
    )
    # Normalize: exact-match against canonical schema vocabulary (parallels
    # failure_handler._normalize_control_mode). Unrecognized values (including
    # partial-write YAML races that produce truncated tokens like "yolo_mo")
    # fail-open per Theme 1 governing deviation.
    _CONTROL_MODE_MAP = {
        "yolo_mode": "yolo",
        "yolo": "yolo",
        "full_control": "interactive",
        "control": "interactive",
        "milestone_review": "interactive",
        "milestone": "interactive",
    }
    if not isinstance(control_mode_raw, str):
        sys.exit(0)
    cm = control_mode_raw.strip().lower()
    if cm not in _CONTROL_MODE_MAP:
        sys.exit(0)  # unrecognized → fail-open PROCEED
    mode = _CONTROL_MODE_MAP[cm]

    # D2e: resolve current DPO agents block.
    # v3.25.1 fix (4th R1-T1-A trap echo): current_dpo in the active mission
    # YAML is an INTEGER (DPO index per mission-state.schema.yaml:19), NOT a
    # dict. The agents block lives in <dpo_dir>/descriptor.yaml::agents, an
    # object of primary/sequential/conditional {ref, ...} entries (ADR-038).
    # ADR-071: dpo_descriptor.py writes the file; descriptor_file.py flattens the refs. A
    # missing file leaves no planned agent, and the banner names the path.
    # ADR-072: a wave has several current DPOs, so the dispatch line names the DPO
    # when the prompt has one; else current_dpo.
    from dispatch_line import parse as parse_dispatch_line
    line = parse_dispatch_line(tool_input.get("prompt") or "") if isinstance(tool_input, dict) else None
    current_dpo_index = line["dpo"] if line and line["dpo"] is not None else mission_state_yaml.get("current_dpo")
    agents = []
    descriptor_problem = ""
    if isinstance(current_dpo_index, int):
        import descriptor_file
        try:
            agents = descriptor_file.agent_refs(
                descriptor_file.load_for_dpo(mission_dir, current_dpo_index))
        except descriptor_file.DescriptorError as exc:
            descriptor_problem = str(exc)

    # D2f: load validation_gate strengths from mission-config.yaml (reuse v3.25.0 loader).
    from validation_gate_config import load_validation_gate_strengths
    strengths = load_validation_gate_strengths(mission_dir)

    # D2g: call should_back_stop_dispatch.
    from pretool_back_stop import (
        _DEFAULT_WATCHED_SUBAGENT_PREFIXES,
        should_back_stop_dispatch,
    )
    decision = should_back_stop_dispatch(
        tool_name=tool_name,
        tool_input=tool_input,
        mission_state={"current_dpo": {"agents": agents, "descriptor_problem": descriptor_problem}},
        gate_strengths=strengths,
        watched_subagent_prefixes=list(_DEFAULT_WATCHED_SUBAGENT_PREFIXES),
        mode=mode,
    )

    # D2h: emit one of PROCEED / WARN / DENY.
    if decision.action == "PROCEED":
        sys.exit(0)

    if decision.action == "WARN":
        payload = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "additionalContext": decision.additional_context,
            }
        }
    else:  # DENY
        payload = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": decision.permission_decision_reason,
            }
        }
    print(json.dumps(payload))
    sys.exit(0)
except ModuleNotFoundError as exc:
    # Fail open, but name the module: python-runner.bash prints the fix.
    print(f"pretool-back-stop: ModuleNotFoundError: {exc}", file=sys.stderr)
    sys.exit(0)
except Exception:
    # Theme 1 governing deviation: fail-open PROCEED on any error.
    sys.exit(0)
PYEOF
