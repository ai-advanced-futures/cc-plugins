"""workflow_result_shaping.py — the size ceiling and the per-item budget for
a dynamic Workflow-stage delegation result (ADR-062, rows 22, 22c, 31, 30,
30b, 20c).

`workflows/dpo-stage-fanout.js` runs on the workflow runtime, not on node,
so pytest cannot execute it directly. This module is its pure-Python
reference for the shaping logic (rows 22, 30) plus two named predicates,
`ceiling_guard_present` and `followup_guard_present`, that pytest runs
against the shipped script's own text — each mutation-tested against a
mutated copy, never only against the shipped file (section 14.1).

Bare imports only — stdlib.
"""
from __future__ import annotations

import json
import re

# Section 9.1.1 / 10 / 14.1. The 32,768-byte ceiling, less the JSON envelope
# and the separators, over the 40-item maximum (max_items.maximum in
# schemas/dpo-descriptor.schema.yaml) leaves 816 bytes/item — see the
# derivation below. The naive quotient — the ceiling divided by the cap with
# nothing subtracted — is what that derivation exists to correct, and it
# stood in thirteen places across five files for a while.
#
# The superseded figure is deliberately not written here: a doc-contract
# test bans it from every surface, with no exemption for a mention that
# means to disown it. An exemption is how the figure gets back in.
RESULT_CEILING_BYTES = 32_768

# The item cap, from `max_items.maximum` in schemas/dpo-descriptor.schema.yaml.
# `workflow_eligibility.MAX_ITEMS_CEILING` is the same number for the same
# reason. They are not imported from one another — this module takes bare
# imports only — so each is pinned to the SCHEMA by its own test, and they
# agree transitively rather than by coincidence.
MAX_ITEMS = 40

# The result is not a bare list of records — it is `{"records": [...]}`, with a
# `, ` between every pair. A budget of `RESULT_CEILING_BYTES // MAX_ITEMS`
# ignored all of that, so 40 items each sitting exactly at the published budget
# serialised to 32,853 bytes: 85 over the ceiling. A run that respected the
# budget in full was still refused as oversized, after billing every leaf.
#
# Measured rather than estimated: an empty envelope is the wrapper's own bytes,
# and the separators are two bytes for each gap between items.
_ENVELOPE_BYTES = len(json.dumps({"records": []}))
_SEPARATOR_BYTES = len(", ") * (MAX_ITEMS - 1)
PER_ITEM_BUDGET_BYTES = (
    RESULT_CEILING_BYTES - _ENVELOPE_BYTES - _SEPARATOR_BYTES
) // MAX_ITEMS

# Row 20c: caps each verdict's `reason` field so three verdicts plus a
# finding fit inside PER_ITEM_BUDGET_BYTES.
VERDICT_REASON_MAX_WORDS = 10


def shape_result(result: dict) -> dict:
    """Return `result` unchanged if it fits RESULT_CEILING_BYTES once
    serialized; otherwise return `{"oversized": True, "bytes": N}` — the
    stub, never the oversized payload.
    """
    nbytes = len(json.dumps(result).encode("utf-8"))
    if nbytes > RESULT_CEILING_BYTES:
        return {"oversized": True, "bytes": nbytes}
    return result


def should_run_followups(item: dict) -> bool:
    """True only when the leaf read succeeded — a failed leaf ends that
    item; there is no finding to refute or judge. Reference predicate the
    JS mirrors; row 30b is pinned by followup_guard_present, not this
    function (section 14.1).
    """
    return bool(item.get("ok"))


# --- the two text predicates over the shipped script -----------------------

# Every spelling of the ceiling below is DERIVED from RESULT_CEILING_BYTES.
# The number used to be written four times. All three derived forms fail
# CLOSED on a mismatch, so a lone edit to the constant broke loudly rather
# than silently — but it still broke, and pointed at a text predicate rather
# than at the constant that moved.
_CEILING_LITERAL = str(RESULT_CEILING_BYTES)

# The band that catches a SECOND, different ceiling hiding in the script:
# same digit count, same leading digit. It is a heuristic, and deriving it
# does not make it principled — it makes it track the constant instead of a
# shape someone typed once against 32768 and never revisited.
_STRAY_CEILING_RE = re.compile(
    rf"\b{_CEILING_LITERAL[0]}\d{{{len(_CEILING_LITERAL) - 1}}}\b"
)
# The ceiling is a BYTE ceiling. An earlier form of this pattern accepted any
# `.length` comparison, which passed a script measuring `String.length` —
# UTF-16 code units, letting a non-ASCII result through at roughly three times
# the ceiling. The measurement must name TextEncoder, and the value compared
# must be the one it produced.
_BYTE_MEASURE_RE = re.compile(
    r"(?:const|let)\s+(\w+)\s*=\s*new TextEncoder\(\)\.encode\([\w.]+\)\.length"
)
_UTF16_COMPARISON_RE = re.compile(
    rf"(?<!encode\()\b\w+\.length\s*[<>]=?\s*{re.escape(_CEILING_LITERAL)}"
)
_RETURN_OVERSIZED_RE = re.compile(
    r"return\s*\{[^{}]{0,200}oversized[^{}]{0,200}bytes[^{}]{0,200}\}", re.DOTALL
)
_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_LINE_COMMENT_RE = re.compile(r"//[^\n]*")


def _strip_js_comments(script_text: str) -> str:
    """Strip /* ... */ and // comments so a comment mentioning a numeric
    range (e.g. documentation prose about the ceiling) cannot masquerade
    as a second, different ceiling literal in code.
    """
    without_block = _BLOCK_COMMENT_RE.sub("", script_text)
    return _LINE_COMMENT_RE.sub("", without_block)


def ceiling_guard_present(script_text: str) -> bool:
    """True if `script_text` carries the RESULT_CEILING_BYTES byte-ceiling
    guard: the literal constant, a `JSON.stringify`, a UTF-8 byte measurement
    whose result is the value compared against the constant, a `return` of an
    object carrying `oversized` and `bytes`, no raw `String.length` comparison
    against the constant, and no other numeric literal in the stray-ceiling
    band, so a second and different ceiling cannot hide. `_STRAY_CEILING_RE`
    derives that band from the constant rather than spelling it out.

    The byte requirement is the point. `String.length` counts UTF-16 code
    units, so a script that compares it passes a result of CJK or emoji text
    at roughly three times the ceiling this function claims to enforce.
    """
    code_only = _strip_js_comments(script_text)
    if _CEILING_LITERAL not in code_only:
        return False
    if "JSON.stringify" not in code_only:
        return False
    if _UTF16_COMPARISON_RE.search(code_only):
        return False
    measure = _BYTE_MEASURE_RE.search(code_only)
    if measure is None:
        return False
    # The value compared must be the one the encoder produced, or the guard
    # decides on one quantity and reports another.
    name = re.escape(measure.group(1))
    if not re.search(rf"\b{name}\s*[<>]=?\s*{_CEILING_LITERAL}", code_only):
        return False
    if not _RETURN_OVERSIZED_RE.search(code_only):
        return False
    for match in _STRAY_CEILING_RE.finditer(code_only):
        if match.group(0) != _CEILING_LITERAL:
            return False
    return True


_FOLLOWUP_INTENT_RE = re.compile(r"refut|judg", re.IGNORECASE)
_AGENT_CALL_RE = re.compile(r"agent\(")
_GUARD_RE = re.compile(r"if\s*\(\s*!\s*\w+\.ok\s*\)")


def followup_guard_present(script_text: str) -> bool:
    """True if `script_text` guards its followup (checker/judge) `agent()`
    calls: the first `agent(` call whose prompt text names a refutation or
    a judgment is preceded, at a lower index in the same fan-out loop, by a
    `if (!x.ok)`-shaped guard.

    Comments are stripped before either search — a docstring that quotes
    the guard's own shape (as this file's header does, to document the
    constraint) must not be mistaken for the guard itself, and a comment
    that happens to mention "judge" must not be mistaken for the prompt
    text of a real followup call.
    """
    code = _strip_js_comments(script_text)

    followup_call = None
    for match in _AGENT_CALL_RE.finditer(code):
        # Bound the window to this call's own argument list — up to its
        # closing `);` — so code that follows the call (e.g. the next
        # branch's "judge-panel" literal) cannot masquerade as this call's
        # own prompt text.
        close = code.find(");", match.end())
        window_end = close if close != -1 else match.end() + 400
        window = code[match.end():window_end]
        if _FOLLOWUP_INTENT_RE.search(window):
            followup_call = match
            break
    if followup_call is None:
        return False

    guard_match = _GUARD_RE.search(code)
    if guard_match is None:
        return False

    return guard_match.start() < followup_call.start()
