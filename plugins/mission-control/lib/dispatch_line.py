# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""The dispatch line: the first line of every prompt that the session hands to an agent (ADR-072).

    mc-dispatch: {"mission_dir": "...", "dpo": 2, "stage": "simulate", "start_id": "..."}

The host passes the first line of a prompt as it is. The PreToolUse hook reads the line from
`tool_input.prompt`, and the SubagentStop hook reads it from the agent's transcript. So the two
hooks can join a start and its stop by `start_id`.

A stage of STAGES_WITHOUT_A_DPO has `dpo` null.

Standard library only: the hooks run this file at every start and every stop.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from session_folder import session_path

PREFIX = "mc-dispatch: "
EVENTS_FILE = "subagent-events.jsonl"
REVALIDATION_DIR = "revalidation"
# The revalidation, and the starts the session makes outside a DPO: plan_revalidation.py line.
STAGES_WITHOUT_A_DPO = ("revalidation", "mission-end", "phase-a", "reconcile", "plan-audit")
FIELDS = ("mission_dir", "dpo", "stage", "start_id")

# In a JSON lines transcript the prompt is a JSON string, so the line is escaped there. It starts
# at the start of the string or after an escaped newline, and it ends at the next escaped newline
# or at the end of the string.
_ESCAPED = re.compile(r'(?:"|\\n)' + re.escape(PREFIX) + r'((?:[^"\\]|\\[^n])*)')


def render(mission_dir, dpo, stage: str, start_id: str) -> str:
    """One dispatch line, with no newline. `dpo` is None for a stage without a DPO."""
    fields = {"mission_dir": str(mission_dir), "dpo": dpo, "stage": stage, "start_id": start_id}
    return PREFIX + json.dumps(fields)


def events_file(line: dict, cwd=None) -> Path:
    """The events file of a dispatch line: dpo-<N>/, or revalidation/ for a stage without a DPO.
    The one rule of where the hooks write the events of a start."""
    mission = session_path(cwd, line["mission_dir"])
    if line["dpo"] is None or line["stage"] in STAGES_WITHOUT_A_DPO:
        return mission / REVALIDATION_DIR / EVENTS_FILE
    return mission / f"dpo-{line['dpo']}" / EVENTS_FILE


def _fields(text: str) -> dict | None:
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict) or any(k not in data for k in FIELDS):
        return None
    dpo = data["dpo"]
    if dpo is not None and (isinstance(dpo, bool) or not isinstance(dpo, int)):
        return None
    if not all(isinstance(data[k], str) and data[k] for k in ("mission_dir", "stage", "start_id")):
        return None
    return {k: data[k] for k in FIELDS}


def parse(text: str) -> dict | None:
    """The fields of the first line of `text` that starts with PREFIX and parses; else None."""
    for line in (text or "").splitlines():
        if line.startswith(PREFIX):
            found = _fields(line[len(PREFIX):])
            if found:
                return found
    return None


def parse_transcript(path, limit: int = 65536) -> dict | None:
    """The fields of the dispatch line in the first `limit` bytes of a transcript; else None.

    A missing or unreadable file gives None.
    """
    if not path:
        return None
    try:
        with open(session_path(path), "rb") as f:
            text = f.read(limit).decode("utf-8", errors="replace")
    except OSError:
        return None
    for match in _ESCAPED.finditer(text):
        try:
            line = json.loads('"' + match.group(1) + '"')
        except ValueError:
            continue
        found = _fields(line)
        if found:
            return found
    return parse(text)
