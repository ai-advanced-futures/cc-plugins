# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Load mission sources.yaml + merge per-DPO source overrides.

A mission may declare a per-mission source registry at `{mission_dir}/sources.yaml`
with four categories: primary (authoritative specs/contracts), reference
(supporting material), generated (outputs from earlier DPOs), and brains (pages
of the brains of the project, by id `<graph>:/<path>.md`, as
`scripts/brain_read.py find` prints them). Each DPO descriptor can override the
registry with:
  - `sources.use: [primary, reference, ...]` — filter to specific categories
  - `sources.extend: [path, path, ...]` — append additional sources

With no `sources.use`, a DPO gets the three file categories (DEFAULT_CATEGORIES),
not `brains`: grounded synthesis reads each source as a file, and a brain id is
not a file. A DPO that names `brains` in `sources.use` gets the ids, with
`type: brains`; the synthesis dispatcher leaves them out of `source_paths`.

Resolution is LAZY — paths are returned as strings without existence-checking.
A brain id is never checked on disk.
The grounding caller validates paths at dispatch time so missing files don't
block planning.

Public API:
  resolve_sources(mission_dir, dpo_descriptor) -> SourceLoadResult

CLI (for stage-agent Bash dispatch):
  python3 lib/mission_sources.py --mission-dir <path> [--descriptor <yaml>]
  Prints SourceLoadResult as JSON to stdout. Exit 0.

Stdlib + pyyaml (yaml is already a project dep — bootstrapped in CI).
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

ALL_CATEGORIES = ("primary", "reference", "generated", "brains")
# The categories a DPO gets when its descriptor has no `sources.use`.
DEFAULT_CATEGORIES = ("primary", "reference", "generated")


@dataclass
class SourceLoadResult:
    """Result of loading + merging mission sources for a DPO."""
    status: str  # "ok" | "absent" | "invalid"
    sources: list = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _entry_dict(entry, default_category: str) -> dict:
    """Normalize a raw entry into the canonical {path, type, confidence} shape."""
    if isinstance(entry, str):
        return {"path": entry, "type": default_category, "confidence": 1.0}
    if isinstance(entry, dict):
        return {
            "path": entry.get("path", ""),
            "type": entry.get("type", default_category),
            "confidence": entry.get("confidence", 1.0),
        }
    # Unknown shape — return path-only fallback
    return {"path": str(entry), "type": default_category, "confidence": 1.0}


def resolve_sources(*, mission_dir: Path, dpo_descriptor: dict) -> SourceLoadResult:
    """Load + merge sources for a single DPO dispatch.

    Args:
        mission_dir: Path to the mission directory containing sources.yaml.
        dpo_descriptor: parsed DPO descriptor (descriptor.yaml). The
            descriptor.sources field may have `use` (list of category names
            to include — defaults to DEFAULT_CATEGORIES) and `extend` (list of
            extra paths to append).

    Returns:
        SourceLoadResult:
          - status="absent" if sources.yaml does not exist
          - status="invalid" with error message if sources.yaml is unparseable
          - status="ok" with merged + filtered sources list otherwise
    """
    mission_dir = Path(mission_dir)
    sources_path = mission_dir / "sources.yaml"

    if not sources_path.is_file():
        return SourceLoadResult(status="absent")

    try:
        raw = yaml.safe_load(sources_path.read_text()) or {}
    except yaml.YAMLError as e:
        return SourceLoadResult(status="invalid", error=str(e))

    if not isinstance(raw, dict):
        return SourceLoadResult(
            status="invalid",
            error=f"sources.yaml must be a mapping, got {type(raw).__name__}",
        )

    # Read DPO override
    dpo_sources_block = (dpo_descriptor or {}).get("sources") or {}
    use_filter = dpo_sources_block.get("use") or list(DEFAULT_CATEGORIES)
    extend = dpo_sources_block.get("extend") or []

    # Wave 1 code-reviewer M-4 fix: validate use_filter against ALL_CATEGORIES
    # so typos surface as status=invalid instead of silently returning zero sources.
    unknown = [c for c in use_filter if c not in ALL_CATEGORIES]
    if unknown:
        return SourceLoadResult(
            status="invalid",
            error=f"unknown category(ies) in sources.use: {unknown!r} "
                  f"(valid: {list(ALL_CATEGORIES)!r})",
        )

    # Collect entries from selected categories
    collected: list[dict] = []
    for category in use_filter:
        entries = raw.get(category) or []
        if not isinstance(entries, list):
            continue
        for e in entries:
            collected.append(_entry_dict(e, default_category=category))

    # Append extend paths as new entries (treated as generated/extra)
    for p in extend:
        collected.append({"path": p, "type": "extend", "confidence": 1.0})

    return SourceLoadResult(status="ok", sources=collected)


def _main() -> int:
    parser = argparse.ArgumentParser(description="Load + merge mission sources for a DPO.")
    parser.add_argument("--mission-dir", required=True, type=Path)
    parser.add_argument(
        "--descriptor", type=Path, default=None,
        help="Optional DPO descriptor.yaml path to apply use/extend overrides.",
    )
    args = parser.parse_args()

    descriptor: dict = {}
    if args.descriptor and args.descriptor.is_file():
        try:
            descriptor = yaml.safe_load(args.descriptor.read_text()) or {}
        except yaml.YAMLError as e:
            print(json.dumps({"status": "invalid", "error": str(e), "sources": []}))
            return 1

    result = resolve_sources(mission_dir=args.mission_dir, dpo_descriptor=descriptor)
    print(json.dumps(result.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_main())
