#!/usr/bin/env python3
"""Read-only measure of the API stall watchdog pilot (PLAN-STORY-999, stage 1).

Reads Claude Code transcripts (JSONL) and prints counts and times only, never
message text. One stall episode (spec Decision 3) starts at the first API error
or retry record of a request, and ends at the next verified progress: a tool
result, or assistant text or a tool call of a successful response (D-11340).
Retries and respawns in the same episode do not start a new episode.

Usage: sofa_watchdog_measure.py TRANSCRIPT [TRANSCRIPT ...]
Output: 1 JSON object for each transcript, 1 for each line.
Exit 0: all files read. Exit 2: no file given, or a file that cannot be read.
"""
import json
import sys
from datetime import datetime, timezone


def _ts(rec):
    t = rec.get("timestamp")
    if not isinstance(t, str):
        return None
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        return None
    # A timestamp with no time zone is read as UTC.
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _is_error(rec):
    if rec.get("type") == "system" and rec.get("subtype") == "api_error":
        return True
    return rec.get("type") == "assistant" and bool(rec.get("isApiErrorMessage"))


def _content(rec):
    msg = rec.get("message")
    if isinstance(msg, dict):
        c = msg.get("content")
        if isinstance(c, list):
            return c
    return []


def _is_progress(rec):
    t = rec.get("type")
    if t == "user":
        return any(isinstance(b, dict) and b.get("type") == "tool_result" for b in _content(rec))
    if t == "assistant" and not rec.get("isApiErrorMessage"):
        return any(isinstance(b, dict) and b.get("type") in ("text", "tool_use") for b in _content(rec))
    return False


def measure(lines):
    out = {"requests": 0, "episodes": 0, "open_episode": False, "blocked_ms": 0,
           "api_errors": 0, "watchdog_aborts": 0, "watchdog_aborts_after_output": 0,
           "stale_connection_aborts": 0, "timed_out_aborts": 0}
    request_ids = set()
    start = None
    last = None
    in_episode = False
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict) or rec.get("isSidechain"):
            continue
        ts = _ts(rec)
        if ts is not None:
            last = ts
        if rec.get("type") == "assistant":
            if rec.get("isApiErrorMessage"):
                out["requests"] += 1
            elif rec.get("requestId"):
                request_ids.add(rec["requestId"])
            cause = rec.get("streamCutCause")
            if cause == "watchdog":
                out["watchdog_aborts"] += 1
                if rec.get("truncatedAfterOutput") is True:
                    out["watchdog_aborts_after_output"] += 1
            elif cause == "stale_connection":
                out["stale_connection_aborts"] += 1
            elif cause == "timed_out":
                out["timed_out_aborts"] += 1
        if _is_error(rec):
            out["api_errors"] += 1
            if not in_episode:
                in_episode = True
                start = ts
                out["episodes"] += 1
        elif in_episode and _is_progress(rec):
            in_episode = False
            if start is not None and ts is not None:
                out["blocked_ms"] += int((ts - start).total_seconds() * 1000)
            start = None
    if in_episode:
        out["open_episode"] = True
        if start is not None and last is not None:
            out["blocked_ms"] += int((last - start).total_seconds() * 1000)
    out["requests"] += len(request_ids)
    return out


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    rc = 0
    for i, path in enumerate(argv):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                res = measure(fh)
        except OSError as exc:
            print(f"sofa_watchdog_measure: cannot read file {i + 1}: {exc.strerror}", file=sys.stderr)
            rc = 2
            continue
        res = {"file": i + 1, **res}
        print(json.dumps(res, sort_keys=True))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
