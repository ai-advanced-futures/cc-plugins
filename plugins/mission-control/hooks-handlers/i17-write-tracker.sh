#!/usr/bin/env bash
# plugins/mission-control/hooks-handlers/i17-write-tracker.sh
#
# PostToolUse handler for Write|Edit|MultiEdit during execute stage.
# Records each write to {dpo_dir}/stages/execute/i17-write-tracker.jsonl.
# Cannot block (PostToolUse contract per Anthropic) — observability only.
#
# Flow per spec §Data flow:
#   A1: resolve mission_dir + dpo_dir from $TARGET_PATH via dpo_path_resolver
#   A2: read current_stage from dpo-lifecycle-state.json; skip if != "execute"
#   A3: bash-level path filter (skip .git/, *.tmp, node_modules/, etc.)
#   A4: invoke Python via heredoc (matches enforce-lifecycle-state.sh pattern)
set -euo pipefail

PLUGIN_DIR="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

# Read JSON payload from stdin
INPUT="$(cat)"

# C-4 fix: bash short-circuit BEFORE any Python invocation. Use grep/sed on the
# JSON payload to extract tool_name; this keeps non-mission writes
# under the spec's hot-path target. A uv run cold start costs
# 80-300ms — invoking it for extraction would defeat the short-circuit.
# Payload shape is stable: {"tool_name": "...", "tool_input": {"file_path": "..."}, ...}
#
# Pipeline-review hot-path optimization (T17 Pass 4): extract TOOL_NAME first,
# defer TARGET_PATH extraction until AFTER the tool-name short-circuit. ~99%
# of writes are non-mission and ~most of those are not Write/Edit/MultiEdit,
# so skipping the second sed for SKIP-path saves ~3ms per invocation.
TOOL_NAME=$(printf '%s' "$INPUT" | sed -n 's/.*"tool_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -1)

# A3: bash short-circuit on tool name (hot-path optimization)
case "$TOOL_NAME" in
    Write|Edit|MultiEdit) ;;
    *) exit 0 ;;
esac

# Tool name matched — extract target path.
# R1C T2-4 fix: the previous sed-based extraction stopped at the first `"`,
# silently dropping the write record when file_path contained backslash-
# escaped quotes (e.g., a file named '/path/to/file"name.txt' arrives as
# '"/path/to/file\"name.txt"' in JSON). Bash short-circuit by substring
# FIRST (no parsing needed — `.mission-NNN/` literal is intact even when
# quotes are escaped, since JSON only escapes `"` `\` and control chars),
# then defer authoritative JSON parsing to Python below.
#
# Cheapest possible mission-membership check on the raw stdin payload:
case "$INPUT" in
    *"/.mission-"*) ;;  # might be in-mission — fall through to Python parse
    *) exit 0 ;;        # definitely NOT in-mission, short-circuit
esac

# A1+A2: resolve dpo_dir; read current_stage; only proceed if stage == "execute".
# Python invoked ONCE here for the in-mission record path only. JSON payload
# parsing happens inside Python — R1C T2-4 fix: the previous sed-based
# extraction of file_path from the payload stopped at the first unescaped `"`,
# silently dropping writes when file_path contained backslash-escaped quotes
# (legal POSIX filenames). json.loads handles this correctly.
#
# CRITICAL (semantic-review Scanner C A-4 fix): 'PYEOF' MUST stay quoted (single
# quotes around the marker). Quoted heredoc disables shell-expansion inside the
# Python body — so `os.environ['HOOK_PAYLOAD']` etc. resolve at Python runtime,
# not at shell-expand time. An unquoted heredoc would shell-expand every `$var`
# BEFORE Python sees it, silently breaking the handler.
PLUGIN_DIR="$PLUGIN_DIR" HOOK_TOOL="$TOOL_NAME" HOOK_PAYLOAD="$INPUT" \
    mc_python - <<'PYEOF' 2>/dev/null || true
import json
import os
import re
import sys

plugin_dir = os.environ["PLUGIN_DIR"]
sys.path.insert(0, os.path.join(plugin_dir, "lib"))

from dpo_path_resolver import (
    extract_dpo_n_from_path,
    resolve_dpo_dir,
    DPONotFoundError,
    MultipleDPOFoldersError,
)
from i17_write_tracker import record_write
from session_folder import session_path

# R1C T2-4 fix: authoritative JSON parse — robust against backslash-escaped
# quotes (and any other valid JSON escapes) in file_path.
try:
    payload = json.loads(os.environ["HOOK_PAYLOAD"])
except (json.JSONDecodeError, KeyError):
    sys.exit(0)

tool = os.environ["HOOK_TOOL"]
target = ""
ti = payload.get("tool_input")
if isinstance(ti, dict):
    target = ti.get("file_path") or ""
if not target:
    sys.exit(0)

# Path filter — skip transient/uninteresting writes (was in bash; moved here
# so Python sees the JSON-decoded target_path).
_TRANSIENT_RE = re.compile(
    r"/(?:\.git|node_modules|\.venv|dist|build|__pycache__)/|\.tmp$"
)
if _TRANSIENT_RE.search(target):
    sys.exit(0)

# Tighten mission-path check (was in bash with `.mission-NNN/` regex).
if not re.search(r"/\.mission-[0-9]+/", target):
    sys.exit(0)

# A1: extract DPO number
dpo_n = extract_dpo_n_from_path(target)
if dpo_n is None:
    sys.exit(0)

# Derive mission_dir using the enforce-lifecycle-state.sh line-96 split idiom
try:
    mission_dir = session_path(
        target.split(".mission-")[0]
        + ".mission-"
        + target.split(".mission-")[1].split("/")[0]
    )
except (IndexError, AttributeError):
    sys.exit(0)

# Resolve dpo_dir via ADR-045 single-source-of-truth helper.
# R1A T2-A fix: also tolerate MultipleDPOFoldersError. An ADR-045 I-5
# violation must NOT crash the PostToolUse hook (Anthropic contract forbids
# hook crashes). Surfacing the violation is the job of Op 3A canonical-suffix
# enforcement, not this observability hook.
try:
    dpo_dir = resolve_dpo_dir(mission_dir, dpo_n)
except (DPONotFoundError, MultipleDPOFoldersError):
    sys.exit(0)

# A2: read current_stage; only record during execute stage
state_path = dpo_dir / "dpo-lifecycle-state.json"
if not state_path.is_file():
    sys.exit(0)
try:
    state = json.loads(state_path.read_text())
except (json.JSONDecodeError, OSError):
    sys.exit(0)
if state.get("current_stage") != "execute":
    sys.exit(0)

# A4: record the write
record_write(dpo_dir=str(dpo_dir), tool=tool, target_path=target)
PYEOF

exit 0
