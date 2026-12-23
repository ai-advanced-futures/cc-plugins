#!/usr/bin/env bash
# Dual-mode Layer A enforcement for DPO lifecycle state.
#
# Branches on `hook_event_name` in the payload (default: PostToolUse for
# test-backward-compat — test fixtures omit the field):
#
#   - PreToolUse + schema_version >= 3.14.0 → wide-scope block (v3.14 path).
#     Blocks writes to .mission-NNN/dpo-N/* unless a signed
#     dpo-lifecycle-state.json exists.
#
#   - PostToolUse:Write + schema_version < 3.14.0 → narrow completion-flag
#     quarantine (v3.13 C1 path). Only fires on completion_flags/dpoN.done
#     files. Renames file to .rejected + writes refusal_reason.json if the
#     signed state file is missing or tampered.
#
#   - All other combinations (legacy missions, non-matching tools, etc.) → no-op.
#
# schema_version gate: v3.13 missions preserve the narrow PostToolUse path;
# v3.14+ missions use the wide PreToolUse path. Missing schema_version →
# no-op (preserve in-flight missions per ADR-026 I-3 and spec §2.2).
#
# v3.24.0 (ADR-046 / Task 20): writes to .mission-NNN/dpo-N/stages/synthesis-discipline/
# (Category B promotion repo writes per spec §4.5) and
# .mission-NNN/dpo-N/synthesis-discipline/iter-*/ (Category A iteration-suffixed
# stage scratch per ADR-045 I-7) are covered by the existing dpo-N/* allow rule —
# no per-stage allow-list is required. The signed dpo-lifecycle-state.json IS the
# authorization; once it exists the synthesis-discipline-stage-agent can write
# into its working folder freely.

set -euo pipefail

PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# Python: MISSION_CONTROL_PYTHON, else uv run --quiet, else python3 (python-runner.bash).
. "$(dirname "${BASH_SOURCE[0]}")/python-runner.bash"

INPUT=$(cat)

# Extract hook event name. When absent (e.g. in test payloads that omit the
# field), we run BOTH branches below — the PreToolUse branch guards v3.14
# dpo-N/* writes, and the PostToolUse branch guards v3.13 completion-flag
# writes. Their matchers are disjoint (dpo-N/* vs completion_flags/dpoN.done),
# so running both is safe and preserves test-backward-compat.
HOOK_EVENT=$(MC_INPUT="$INPUT" mc_python -c "
import os, json
print(json.loads(os.environ.get('MC_INPUT','') or '{}').get('hook_event_name', ''))
" 2>/dev/null || echo "")

TOOL_NAME=$(MC_INPUT="$INPUT" mc_python -c "
import os, json
print(json.loads(os.environ.get('MC_INPUT','') or '{}').get('tool_name',''))
" 2>/dev/null || echo "")

# ── PreToolUse (explicit or absent): v3.14 wide-scope path ─────────
if [ "$HOOK_EVENT" = "PreToolUse" ] || [ -z "$HOOK_EVENT" ]; then
    if [[ ! "$TOOL_NAME" =~ ^(Write|Edit|MultiEdit|Bash)$ ]]; then exit 0; fi

    # Extract candidate write targets — pass input via env var to avoid heredoc/stdin conflicts.
    TARGETS=$(MC_INPUT="$INPUT" PLUGIN_DIR="$PLUGIN_DIR" mc_python -c "
import os, json, sys
sys.path.insert(0, os.path.join(os.environ['PLUGIN_DIR'], 'lib'))
from extract_write_targets import extract_targets
payload = json.loads(os.environ.get('MC_INPUT','') or '{}')
print(json.dumps(extract_targets(payload.get('tool_name',''), payload.get('tool_input',{}))))
" 2>/dev/null || echo "[]")

    # Resolve each target, check against DPO-dir pattern. Env vars only, no heredoc interpolation.
    # Python exits 3 to block; the shell turns 3 into 2. uv uses exit 2 for its own errors.
    rc=0
    TARGETS="$TARGETS" PLUGIN_DIR="$PLUGIN_DIR" mc_python - <<'PYEOF' || rc=$?
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml"]
# ///
import json, os, re, sys
from pathlib import Path

plugin_dir = os.environ["PLUGIN_DIR"]
sys.path.insert(0, os.path.join(plugin_dir, "lib"))
from lifecycle_runner import verify_signature  # type: ignore
from session_folder import session_path
from dpo_path_resolver import (
    extract_dpo_n_from_path,
    resolve_dpo_dir,
    DPONotFoundError,
)
import yaml

targets = json.loads(os.environ.get("TARGETS", "[]"))
root_exempt = {"MISSION-LEDGER.md", "execution-state.yaml", "pre-flight.yaml",
               "mission-status.json", "mission-snapshot.json", "mission-summary.md",
               "mission-control-handoff.json"}
mission_root_re = re.compile(r"(.*/\.mission-\d{3})/([^/]+)$")

for t in targets:
    if not t or not re.search(r"/\.mission-\d+/", t):
        continue
    mr = mission_root_re.match(t)
    if mr and mr.group(2) in root_exempt:
        continue
    dpo_n = extract_dpo_n_from_path(t)
    if dpo_n is None:
        continue
    mission_dir = session_path(t.split(".mission-")[0] + ".mission-" + t.split(".mission-")[1].split("/")[0])

    # schema_version gate
    esy = mission_dir / "execution-state.yaml"
    sv = None
    if esy.exists():
        try:
            sv = (yaml.safe_load(esy.read_text()) or {}).get("schema_version")
        except Exception:
            sv = None
    if not sv or not re.match(r"^\d+\.\d+\.\d+$", str(sv)):
        continue
    major, minor, _ = str(sv).split(".")
    if (int(major), int(minor)) < (3, 14):
        continue

    # Check signed state file
    try:
        dpo_dir = resolve_dpo_dir(mission_dir, dpo_n)
        state_path = dpo_dir / "dpo-lifecycle-state.json"
    except DPONotFoundError:
        # Bootstrap exemption per ADR-045: folder doesn't exist yet; init_signed_state
        # will create it.
        continue

    # The messages name a relative target with its relative folder.
    shown = dpo_dir if Path(t).is_absolute() else dpo_dir.relative_to(session_path())

    # Bootstrap exemption (consolidated) per ADR-045: the triggering write IS the
    # state-file creation itself, and the file doesn't exist yet.
    if not state_path.exists() and str(session_path(t).resolve()) == str(state_path.resolve()):
        continue

    if not state_path.exists():
        print(f"BLOCKED: write to {t} requires dpo-lifecycle-state.json for DPO {dpo_n}.", file=sys.stderr)
        print(f"Cause: no signed lifecycle state exists in {shown}/.", file=sys.stderr)
        print(f"Fix: run Phase A for DPO {dpo_n} (init-state) before a write in its folder.", file=sys.stderr)
        print(f"See: ADR-023 (Universal DPO Lifecycle Enforcement)", file=sys.stderr)
        sys.exit(3)
    try:
        if not verify_signature(state_path):
            print(f"BLOCKED: tampered state file at {shown / state_path.name}", file=sys.stderr)
            sys.exit(3)
    except Exception as e:
        print(f"BLOCKED: unreadable state file at {shown / state_path.name}: {e}", file=sys.stderr)
        sys.exit(3)

sys.exit(0)
PYEOF
    case "$rc" in
      0) ;;
      3) exit 2 ;;
      *) echo "enforce-lifecycle-state: the check could not run (exit $rc), so it does not block. Fix: install uv, or set MISSION_CONTROL_PYTHON." >&2; exit 1 ;;
    esac
    # If hook_event_name was explicitly PreToolUse, exit now (don't run PostToolUse path).
    if [ "$HOOK_EVENT" = "PreToolUse" ]; then exit 0; fi
fi

# ── PostToolUse (explicit or absent): v3.13 narrow completion-flag quarantine ─────
if [ "$HOOK_EVENT" = "PostToolUse" ] || [ -z "$HOOK_EVENT" ]; then
    if [ "$TOOL_NAME" != "Write" ]; then exit 0; fi

    MC_INPUT="$INPUT" PLUGIN_DIR="$PLUGIN_DIR" mc_python - <<'PYLEGACY'
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml"]
# ///
import os, json, sys, re

plugin_dir = os.environ["PLUGIN_DIR"]
sys.path.insert(0, os.path.join(plugin_dir, "lib"))
from lifecycle_runner import verify_signature  # type: ignore
from session_folder import session_path
import yaml

payload = json.loads(os.environ.get("MC_INPUT", "") or "{}")
file_path = payload.get("tool_input", {}).get("file_path", "")
if not file_path:
    sys.exit(0)

# Narrow scope: only dpo-N/completion_flags/dpoN.done files (production nested path).
# The backreference \1 ensures the dpo-N dir number matches the dpoN.done number.
m = re.search(r".*/\.mission-\d{3}/dpo-(\d+)/completion_flags/dpo\1\.done$", file_path)
if not m:
    sys.exit(0)
dpo_n = m.group(1)

# Locate mission dir
mission_dir = session_path(
    file_path.split(".mission-")[0]
    + ".mission-"
    + file_path.split(".mission-")[1].split("/")[0]
)

# schema_version gate — narrow path only active on < 3.14
esy = mission_dir / "execution-state.yaml"
if not esy.exists():
    sys.exit(0)
try:
    sv = (yaml.safe_load(esy.read_text()) or {}).get("schema_version")
except Exception:
    sys.exit(0)
if not sv or not re.match(r"^\d+\.\d+\.\d+$", str(sv)):
    # Legacy mission (no schema_version or malformed) — C1 tolerance, no-op
    sys.exit(0)
major, minor, _ = str(sv).split(".")
if (int(major), int(minor)) >= (3, 14):
    # v3.14+ handled by PreToolUse path
    sys.exit(0)

# Check signed state
state_path = mission_dir / f"dpo-{dpo_n}" / "dpo-lifecycle-state.json"
file_p = session_path(file_path)
flags_dir = file_p.parent


def quarantine(reason):
    rejected = file_p.with_name(file_p.name + ".rejected")
    try:
        file_p.rename(rejected)
    except Exception:
        pass
    refusal = flags_dir / "refusal_reason.json"
    try:
        refusal.write_text(
            json.dumps(
                {"reason": reason, "dpo_index": int(dpo_n), "file": str(file_path)},
                indent=2,
            )
        )
    except Exception:
        pass
    print(f"REJECTED: {reason}", file=sys.stderr)
    sys.exit(1)


if not state_path.exists():
    quarantine("missing dpo-lifecycle-state.json (Layer A v3.13)")

try:
    if not verify_signature(state_path):
        quarantine("tampered state file — integrity_marker invalid")
except Exception as e:
    quarantine(f"unreadable state file: {e}")

sys.exit(0)
PYLEGACY
    exit 0
fi

# Any other hook event → no-op
exit 0
