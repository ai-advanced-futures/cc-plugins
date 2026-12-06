#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""work_list_probe.py — reports shape, never content, of a stage's fan-out artifact.

ADR-062 (workflow stage delegation). Row 25c: the probe's stdout carries
exactly four keys — `exists`, `parses`, `record_count`, `bytes` — and never
any record content. `bytes` bounds what section 14.1's step-5 `Read` costs
the main session; the count alone cannot, because nothing constrains the
record shape. Row 25e/25f: the probe is bound by its own per-process
timeout (`PROBE_TIMEOUT_SECONDS`, overridable via `MC_WORK_LIST_PROBE_TIMEOUT`
for tests), so one hung read never stalls the others in the same wave.

Bare imports only — stdlib. No import of any other mission-control lib
module (dispatch-sensitive; see lib/schema_version.py DISPATCH_SENSITIVE_PATHS).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from pathlib import Path

PROBE_TIMEOUT_SECONDS = 5.0
EXIT_TIMEOUT = 3


class ProbeTimeout(Exception):
    """Raised when the open-and-parse of the artifact exceeds the bound."""


def _shape(exists: bool, parses: bool, record_count: int | None, size: int | None) -> dict:
    """The probe's whole vocabulary. Four scalars, never a record.

    `bytes` is the artifact's size on disk — what the main session's step-5
    `Read` will actually pay — and it is reported even when the JSON does not
    parse, because an unreadable file costs its bytes all the same.
    """
    return {"exists": exists, "parses": parses, "record_count": record_count, "bytes": size}


def _read_and_parse(path: str, result_holder: dict) -> None:
    """Always set `result_holder["value"]`, whatever happens.

    The guarantee is UNCONDITIONAL, not a list of the exception types anyone
    has hit so far. It was written as one — `OSError`, then `UnicodeDecodeError`
    added after it escaped, then `json.JSONDecodeError` — and each spelling was
    added only after the previous omission had already shipped. A
    deeply-nested JSON array raises `RecursionError`, which is none of them: it
    killed the worker, `probe_work_list` then raised `KeyError('value')`, and
    `evaluate_wave` catches only `ProbeTimeout`, so one malformed artifact took
    down the gate for the entire wave.

    Anything this function cannot parse is an unparseable artifact, which is a
    verdict the caller already knows how to act on.
    """
    try:
        _read_and_parse_inner(path, result_holder)
    except BaseException:  # noqa: BLE001 - the whole point is that nothing escapes
        result_holder["value"] = _shape(True, False, None, None)


def _read_and_parse_inner(path: str, result_holder: dict) -> None:
    p = Path(path)
    if not p.exists():
        result_holder["value"] = _shape(False, False, None, None)
        return

    # Measured before the read, so a file that cannot be decoded still reports
    # what it would cost. `stat` failing here falls to the catch-all above.
    size = p.stat().st_size

    try:
        text = p.read_text()
    except (OSError, UnicodeDecodeError):
        # A binary / non-UTF-8 artifact is unparseable, not a probe crash.
        # UnicodeDecodeError is a ValueError, not an OSError, so it must be
        # named here or it escapes the worker thread and probe_work_list
        # raises KeyError('value') instead of returning a shape.
        result_holder["value"] = _shape(True, False, None, size)
        return

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        result_holder["value"] = _shape(True, False, None, size)
        return

    if isinstance(data, list):
        result_holder["value"] = _shape(True, True, len(data), size)
    else:
        result_holder["value"] = _shape(True, False, None, size)


def probe_work_list(path: str) -> dict:
    """Return {"exists", "parses", "record_count", "bytes"} for `path`.

    Never returns record content. Bounded by PROBE_TIMEOUT_SECONDS (or the
    MC_WORK_LIST_PROBE_TIMEOUT env override) — raises ProbeTimeout if the
    open-and-parse does not finish inside the bound. The read runs on a
    daemon worker thread so a blocking open (e.g. a FIFO with no writer)
    cannot hang the calling process past the bound.
    """
    timeout = float(os.environ.get("MC_WORK_LIST_PROBE_TIMEOUT", PROBE_TIMEOUT_SECONDS))
    result_holder: dict = {}
    worker = threading.Thread(target=_read_and_parse, args=(path, result_holder), daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise ProbeTimeout(f"probe exceeded {timeout}s reading {path}")
    return result_holder["value"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", required=True)
    ns = parser.parse_args()

    try:
        result = probe_work_list(ns.path)
    except ProbeTimeout as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(EXIT_TIMEOUT)

    print(json.dumps(result))
