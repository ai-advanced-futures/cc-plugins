# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Detect mergeable file patterns in a DPO's produced-artifact list.

Groups artifact paths by shared stem-pattern: a "base" file plus its
"variant" files (e.g., `git-history-analysis.md` + `git-history-analysis-ari.md`
+ `git-history-analysis-crm.md` → one merge group).

Edge-case-guard contract (per spec §3.6):
  - Empty list short-circuits with status="no_merge_needed".
  - Single artifact (< MIN_GROUP_MEMBERS=2) skips grouping.
  - Version-suffix files (-v\\d+, -archived) are NOT grouped with their base —
    they're versioned snapshots, not addenda.
  - Addendum-like suffixes (-addendum, -supplementary, -follow-on) ARE grouped
    with their base. So is any free-form discriminator (e.g., -ari, -crm).

Public API:
  detect_groups(artifact_paths: list[str]) -> dict — in-process Python API.

CLI (for stage-agent Bash dispatch):
  python3 lib/consolidation_detector.py --dpo-dir <path>
  Prints the result dict as JSON to stdout. Exit 0 on success, 1 on error.

Stdlib-only (no external dependencies — per spec §8.5 / ADR-046).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MIN_GROUP_MEMBERS = 2

# Suffixes that mark a file as a VERSION SNAPSHOT — exclude from merge groups.
# Match form: stem ends in "-vN" (vN = v followed by one or more digits) or
# stem ends in "-archived". These are independent files, not variants of a base.
VERSION_SUFFIX_RE = re.compile(r"-v\d+$|-archived$")

# Documented addendum-like patterns. The detector does NOT need these to group
# (any non-version suffix triggers grouping) — they're listed for documentation
# and to make the contract explicit in the agent prose contract.
ADDENDUM_PATTERNS = ("-addendum", "-supplementary", "-follow-on")


def _is_version_suffix_stem(stem: str) -> bool:
    """True if the stem ends in a version-snapshot suffix."""
    return bool(VERSION_SUFFIX_RE.search(stem))


def detect_groups(artifact_paths: list[str]) -> dict:
    """Group artifact paths by shared stem-pattern.

    Returns:
        {
          "status": "merge_required" | "no_merge_needed",
          "groups": [
            {"base_stem": "...", "members": [...path strings...], "confidence": float},
            ...
          ]
        }

    A "group" requires at least MIN_GROUP_MEMBERS (=2) matching files where one
    file's stem is a prefix of the other(s), separated by '-'. Version-suffix
    files are excluded from groups (treated as solo). Confidence is computed
    from the prefix-length-to-stem ratio and member count.
    """
    if not artifact_paths:
        return {"status": "no_merge_needed", "groups": []}

    if len(artifact_paths) < MIN_GROUP_MEMBERS:
        return {"status": "no_merge_needed", "groups": []}

    # Compute stems (filename without extension) for each path.
    stems: dict[str, str] = {p: Path(p).stem for p in artifact_paths}

    # Sort by stem length ascending so potential bases are processed first.
    sorted_paths = sorted(artifact_paths, key=lambda p: (len(stems[p]), stems[p]))

    groups: list[dict] = []
    used: set[str] = set()

    for base_path in sorted_paths:
        if base_path in used:
            continue
        base_stem = stems[base_path]
        if _is_version_suffix_stem(base_stem):
            # Version-snapshot base — cannot anchor a merge group
            continue

        members = [base_path]
        for other_path in artifact_paths:
            if other_path == base_path or other_path in used:
                continue
            other_stem = stems[other_path]
            if not other_stem.startswith(base_stem + "-"):
                continue
            # Compute the discriminator/suffix after base_stem + "-"
            suffix = other_stem[len(base_stem) + 1:]
            # Reject the WHOLE other_stem (e.g., "foo-v2") if it matches version pattern
            if _is_version_suffix_stem(other_stem):
                continue
            # Reject if the suffix itself is version-pattern (defensive)
            if re.match(r"^v\d+$", suffix) or suffix == "archived":
                continue
            members.append(other_path)

        if len(members) >= MIN_GROUP_MEMBERS:
            for m in members:
                used.add(m)
            # Confidence: 0.7 baseline for a 2-member group, +0.1 per additional member,
            # capped at 0.95. Tests assert > 0.7 for a 3-member match.
            confidence = min(0.95, 0.7 + 0.1 * (len(members) - 1))
            groups.append({
                "base_stem": base_stem,
                "members": members,
                "confidence": confidence,
            })

    status = "merge_required" if groups else "no_merge_needed"
    return {"status": status, "groups": groups}


def _main() -> int:
    parser = argparse.ArgumentParser(
        description="Detect mergeable file groups in a DPO directory."
    )
    parser.add_argument(
        "--dpo-dir", required=True, type=Path,
        help="DPO directory to scan for .md artifacts.",
    )
    args = parser.parse_args()

    if not args.dpo_dir.is_dir():
        print(json.dumps({
            "status": "error",
            "error": f"dpo-dir does not exist or is not a directory: {args.dpo_dir}",
        }))
        return 1

    artifact_paths = [str(p) for p in sorted(args.dpo_dir.glob("*.md"))]
    result = detect_groups(artifact_paths)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    sys.exit(_main())
