"""Substantive-creation classifier. `synthesis_producing.py` uses it.

Spec Section 7.1: 5-signal heuristic. A DPO is "substantive creation" if ANY of:
  Signal 1: >=100 net-new markdown lines under docs/, specs/, architecture/, adr/
            (includes edits to EXISTING files - per spec S-3, the canonical
            CON-007 regression mode is an edit, not a new file)
  Signal 2: New file matching *.adr*.md, *spec*.md, *architecture*.md, *design*.md
  Signal 3: Any artifact emits closure frontmatter
  Signal 4: New files under plugins/*/agents|skills|lib
  Signal 5: DPO descriptor sets review_class: substantive (planner override)

Trivial DPOs (version bumps, config edits, retro-only) fail all 5 -> SKIP stage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DOC_LINE_THRESHOLD = 100
DOC_DIRS = ("docs/", "specs/", "architecture/", "adr/")
DOC_FILE_PATTERNS = (".adr.", ".spec.", ".architecture.", ".design.", "adr-", "spec-", "design-")
PLUGIN_NEW_FILE_PREFIXES = ("plugins/",)
PLUGIN_NEW_FILE_DIRS = ("/agents/", "/skills/", "/lib/")


@dataclass
class ArtifactBundle:
    """Captures the diff between execute-stage-start and execute-stage-end.

    Computed by the stage agent (caller-side) and consumed by classify().
    """
    new_files: list[str] = field(default_factory=list)
    modified_files_with_added_lines: dict[str, int] = field(default_factory=dict)
    file_has_closure_frontmatter: dict[str, bool] = field(default_factory=dict)
    dpo_descriptor: dict = field(default_factory=dict)


def _is_doc_path(path: str) -> bool:
    return any(d in path for d in DOC_DIRS)


def _is_doc_filename(filename: str) -> bool:
    name = filename.lower()
    return any(p in name for p in DOC_FILE_PATTERNS)


def _is_plugin_code_path(path: str) -> bool:
    return (
        any(path.startswith(p) for p in PLUGIN_NEW_FILE_PREFIXES)
        and any(d in path for d in PLUGIN_NEW_FILE_DIRS)
    )


def classify(bundle: ArtifactBundle) -> bool:
    """Return True iff bundle satisfies any of the 5 substantive-creation signals."""
    # Signal 5: planner override (cheapest)
    if bundle.dpo_descriptor.get("review_class") == "substantive":
        return True

    # Signal 3: closure frontmatter
    if any(bundle.file_has_closure_frontmatter.values()):
        return True

    # Signal 2: new doc-like file
    if any(_is_doc_filename(Path(f).name) for f in bundle.new_files):
        return True

    # Signal 4: new plugin code file
    if any(_is_plugin_code_path(f) for f in bundle.new_files):
        return True

    # Signal 1: doc-line threshold across modified files in doc paths.
    # (New doc files already trigger Signal 2; this counts modified-doc-line contributions.)
    total = 0
    for f, added in bundle.modified_files_with_added_lines.items():
        if _is_doc_path(f):
            total += added
    if total >= DOC_LINE_THRESHOLD:
        return True

    return False
