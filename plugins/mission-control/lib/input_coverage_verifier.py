# plugins/mission-control/lib/input_coverage_verifier.py
"""Deterministic input-coverage gate (F3 / spec §5.13).

Algorithm per §5.13 table:
  read_type=full      → Read-call OR (filename match AND n-gram overlap >= 5)
  read_type=summary   → Read-call OR (filename match AND n-gram overlap >= 3)
  read_type=reference → reference pattern literal (case-insensitive)

Directory inputs: Read-call acceptance tests any file whose path starts with
the directory; content-proof tests the union of *.md files in the directory.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable  # noqa: UP035

_NGRAM_K = 4
_NGRAM_THRESHOLD_FULL = 5
_NGRAM_THRESHOLD_SUMMARY = 3
_WS = re.compile(r"\s+")


def _tokens(s: str) -> list[str]:
    return [t for t in _WS.split(s.strip().lower()) if t]


def _kgrams(tokens: list[str], k: int) -> set[tuple]:
    if len(tokens) < k:
        return set()
    return {tuple(tokens[i:i + k]) for i in range(len(tokens) - k + 1)}


def _filename_token_match(artifact: str, input_basename: str) -> bool:
    """Case-insensitive whitespace-bounded token match."""
    if not input_basename:
        return False
    # Use word-like boundary that respects filename punctuation.
    pattern = r"(?:^|[\s'\"\(\[{<])" + re.escape(input_basename.lower()) \
              + r"(?=[\s'\"\)\]}>.,:;!?]|$)"
    return re.search(pattern, artifact.lower()) is not None


def _ngram_overlap(artifact: str, input_content: str, k: int = _NGRAM_K) -> int:
    a_grams = _kgrams(_tokens(artifact), k)
    i_grams = _kgrams(_tokens(input_content), k)
    return len(a_grams & i_grams)


def _reference_pattern_match(artifact: str, ref: str) -> bool:
    """Case-insensitive literal."""
    if not ref:
        return False
    return ref.lower() in artifact.lower()


def _trace_read_matches(trace: Iterable[dict], path_or_ref: str) -> bool:
    """Accept a Read call whose path equals the input OR starts with a
    directory input's path."""
    p = Path(path_or_ref)
    is_dir = p.exists() and p.is_dir()
    target_str = str(p)
    for call in trace or []:
        if (call.get("tool") or "").lower() != "read":
            continue
        cpath = call.get("path") or call.get("file_path") or ""
        if not cpath:
            continue
        if is_dir:
            if cpath == target_str or cpath.startswith(target_str + "/"):
                return True
        else:
            if cpath == target_str:
                return True
    return False


def _dir_content_union(path: Path) -> str:
    if not path.exists() or not path.is_dir():
        return ""
    parts = []
    for f in sorted(path.glob("*.md")):
        try:
            parts.append(f.read_text())
        except Exception:
            continue
    return "\n".join(parts)


def _check_input(req: dict, trace: Iterable[dict],
                 artifact_content: str) -> dict:
    path_or_ref = req.get("path_or_ref", "")
    read_type = req.get("read_type", "full")
    detail = {
        "path_or_ref": path_or_ref,
        "read_type": read_type,
        "covered": False,
        "reason": "",
    }

    # reference type — only pattern literal matters
    if read_type == "reference":
        ok = _reference_pattern_match(artifact_content, path_or_ref)
        detail["covered"] = ok
        detail["reason"] = "reference-literal-missing" if not ok else "ok-reference"
        return detail

    # file / directory path types
    p = Path(path_or_ref)

    # Evidence 1: Read-tool call
    if _trace_read_matches(trace, path_or_ref):
        detail["covered"] = True
        detail["reason"] = "ok-read-tool-trace"
        return detail

    # Evidence 2: filename-token + n-gram overlap content-proof
    if p.exists():
        if p.is_dir():
            input_content = _dir_content_union(p)
            basename = p.name
        else:
            try:
                input_content = p.read_text()
            except Exception:
                input_content = ""
            basename = p.name

        filename_ok = _filename_token_match(artifact_content, basename)
        n = _ngram_overlap(artifact_content, input_content)
        threshold = _NGRAM_THRESHOLD_FULL if read_type == "full" \
            else _NGRAM_THRESHOLD_SUMMARY
        if filename_ok and n >= threshold:
            detail["covered"] = True
            detail["reason"] = f"ok-content-proof (ngrams={n})"
            return detail
        detail["reason"] = (f"content-proof-failed (filename={filename_ok}, "
                            f"ngrams={n}, threshold={threshold})")
    else:
        detail["reason"] = "input-path-does-not-exist"

    return detail


def verify_coverage(required_inputs: list[dict], trace: list[dict],
                    artifact_content: str) -> dict:
    """Returns {all_covered, missing: [path_or_ref], coverage_detail: [...]}.

    Per F3 / I-IC1: any input lacking evidence blocks the gated stage.
    """
    detail = []
    missing = []
    for req in required_inputs or []:
        d = _check_input(req, trace, artifact_content)
        detail.append(d)
        if not d["covered"]:
            missing.append(req.get("path_or_ref", ""))
    return {
        "all_covered": not missing,
        "missing": missing,
        "coverage_detail": detail,
    }
