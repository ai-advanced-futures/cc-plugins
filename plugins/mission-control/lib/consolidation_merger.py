# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Merge grouped member files into a consolidated source-of-truth artifact.

Baseline merge strategy (per spec §4.6):
  - Ordered concatenation by input list (caller decides ordering)
  - Section-header separation (`## from <filename>`) before each member's content
  - Exact-paragraph dedup (split by blank-line; drop subsequent occurrences)

Failure modes:
  - Any source file unreadable / missing → status="error" with error message;
    output file is NOT written (caller can retry without cleanup).

Public API:
  merge(member_paths: list[str], output_path: str) -> dict

CLI (for stage-agent Bash dispatch):
  python3 lib/consolidation_merger.py --output <path> -- <member-path> [<member-path>...]
  Prints result dict as JSON to stdout. Exit 0 on success, 1 on error.

Stdlib-only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _split_paragraphs(text: str) -> list[str]:
    """Split text into paragraphs by blank-line separator (preserves trailing whitespace)."""
    # Split on \n\n+ to collapse multiple blank lines
    parts = text.split("\n\n")
    return [p for p in parts if p.strip()]


def merge(*, member_paths: list[str], output_path: str) -> dict:
    """Merge member files into a single consolidated artifact.

    Args:
        member_paths: ordered list of source file paths. Files are concatenated
            in this order. Caller is responsible for the ordering (typically
            sorted by filename or detector-assigned).
        output_path: path to write the consolidated artifact. Overwritten if exists.

    Returns:
        On success: {"status": "merged", "consolidated_path": <str>,
                     "source_files_consumed": [<str>...]}
        On failure: {"status": "error", "error": <str>}.
                    Output file is NOT written on error.
    """
    # First pass: read all sources. If any fail, error out without writing.
    sources: list[tuple[str, str]] = []  # (path, content)
    for p in member_paths:
        path_obj = Path(p)
        if not path_obj.is_file():
            return {
                "status": "error",
                "error": f"Source file not found: {p}",
            }
        try:
            content = path_obj.read_text()
        except OSError as e:
            return {
                "status": "error",
                "error": f"Failed to read {p}: {e}",
            }
        sources.append((p, content))

    # Second pass: build merged body with section headers + exact-paragraph dedup
    seen_paragraphs: set[str] = set()
    parts: list[str] = []
    for path, content in sources:
        # Section header (filename only, not full path — keeps merged file portable)
        filename = Path(path).name
        parts.append(f"## from {filename}")
        # Dedup at paragraph granularity
        for para in _split_paragraphs(content):
            key = para.strip()
            if key in seen_paragraphs:
                continue
            seen_paragraphs.add(key)
            parts.append(para)

    body = "\n\n".join(parts) + "\n"

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(body)

    return {
        "status": "merged",
        "consolidated_path": str(out_path),
        "source_files_consumed": [p for p, _ in sources],
    }


def _main() -> int:
    parser = argparse.ArgumentParser(
        description="Merge grouped files into a consolidated SoT artifact."
    )
    parser.add_argument("--output", required=True, help="Output file path.")
    parser.add_argument(
        "members", nargs="+",
        help="Member file paths (ordered). Use `--` to separate flags from positional args.",
    )
    args = parser.parse_args()

    result = merge(member_paths=args.members, output_path=args.output)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "merged" else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    sys.exit(_main())
