"""Build the dispatch context for the grounded-synthesis Task call.

Constructs the YAML-shaped dispatch dict that the synthesis-discipline-stage-agent
passes to grounded-synthesis (PR-2 / ADR-007 in that plugin). Output the
dispatch context plus a status enum:
  ok      — context is buildable; agent should dispatch
  skip    — synthesis artifact is ambiguous; executor must consolidate first
  missing — infrastructure failure (DPO folder not found, descriptor malformed)

ADR-045 I-7: output_dir_override uses an iteration-suffixed audit folder
(`{dpo_dir}/synthesis-discipline/iter-N/`) so re-dispatches don't clobber
prior iteration artifacts.

Public API:
  build_dispatch_context(*, mission_dir, dpo_n, iteration, dpo_descriptor=None,
                         draft_path=None) -> ConsolidationDispatchContext

Stdlib + pyyaml + lib/dpo_path_resolver + lib/mission_sources.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

# Local imports (lib/ is on sys.path via conftest in tests; from CLI we need
# this module's directory on path too).
_LIB_DIR = Path(__file__).resolve().parent
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

from dpo_path_resolver import (  # noqa: E402
    DPONotFoundError,
    MultipleDPOFoldersError,
    resolve_dpo_dir,
)
from mission_sources import resolve_sources  # noqa: E402

@dataclass
class ConsolidationDispatchContext:
    """Result of building a dispatch context for grounded-synthesis."""
    status: str  # "ok" | "skip" | "missing"
    context: dict | None = None
    reason: str | None = None


def _select_draft_path(dpo_dir: Path) -> tuple[str | None, str | None]:
    """Pick the unambiguous synthesis draft to ground.

    Selection priority:
      1. A file named `consolidated*.md` (single).
      2. The single .md file in the DPO folder root.

    Returns (draft_path, ambiguity_reason). If draft_path is None,
    ambiguity_reason explains why.
    """
    md_files = sorted(p for p in dpo_dir.glob("*.md") if p.is_file())
    if not md_files:
        return (None, "no_md_artifacts_in_dpo_dir")

    consolidated = [p for p in md_files if p.name.lower().startswith("consolidated")]
    if len(consolidated) == 1:
        return (str(consolidated[0]), None)
    if len(consolidated) > 1:
        return (None, "multiple_consolidated_drafts")

    # No "consolidated" prefix — fall back to the single .md if exactly one
    if len(md_files) == 1:
        return (str(md_files[0]), None)

    # Multiple unmerged drafts — executor must consolidate first
    return (None, "multiple_unmerged_drafts")


def build_dispatch_context(
    *,
    mission_dir: Path,
    dpo_n: int,
    iteration: int,
    dpo_descriptor: dict | None = None,
    draft_path: str | None = None,
) -> ConsolidationDispatchContext:
    """Build the grounded-synthesis dispatch context for one DPO iteration.

    Args:
        mission_dir: mission directory containing dpo-N(-slug)/ subfolders.
        dpo_n: DPO number to dispatch.
        iteration: synthesis-discipline iteration counter (1-based).
        dpo_descriptor: optional pre-loaded descriptor (otherwise loaded from
            {dpo_dir}/descriptor.yaml).
        draft_path: optional explicit draft path (overrides auto-detection).

    Returns:
        ConsolidationDispatchContext with status, optional context dict, reason.
        On status=="ok" the context dict is JSON-serializable and contains:
          mission_dir, dpo_n, draft_path, source_paths, output_dir_override,
          iteration.

        Per ADR-049: key_facts_per_source is INTENTIONALLY OMITTED from the
        context dict — grounded-synthesis falls back to its documented default
        of 12 (FACTS_PER_SOURCE_BOUNDS = [8, 20]) per
        grounded-synthesis-orchestrator.md Dispatch Parameters. Future callers
        may add the key as a positive int in [8, 20] if a non-default count
        is required; the contract test `test_3b_dispatcher_docstring_matches_dict_literal`
        in tests/unit/test_doc_contracts.py enforces that this Returns: list
        stays in lockstep with the actual dict literal.
    """
    mission_dir = Path(mission_dir)

    # 1. Resolve DPO folder
    try:
        dpo_dir = resolve_dpo_dir(mission_dir, dpo_n)
    except (DPONotFoundError, MultipleDPOFoldersError) as e:
        return ConsolidationDispatchContext(
            status="missing", reason=f"dpo_path_resolver: {e}"
        )

    # 2. Resolve draft_path (auto-detect if not provided)
    if not draft_path:
        draft_path, reason = _select_draft_path(dpo_dir)
        if not draft_path:
            return ConsolidationDispatchContext(status="skip", reason=reason)

    # 3. Load descriptor if not provided
    if dpo_descriptor is None:
        descriptor_path = dpo_dir / "descriptor.yaml"
        if descriptor_path.is_file():
            try:
                dpo_descriptor = yaml.safe_load(descriptor_path.read_text()) or {}
            except yaml.YAMLError as e:
                return ConsolidationDispatchContext(
                    status="missing", reason=f"descriptor_malformed: {e}"
                )
        else:
            dpo_descriptor = {}

    # 4. Resolve sources via mission_sources
    sources_result = resolve_sources(
        mission_dir=mission_dir, dpo_descriptor=dpo_descriptor
    )

    # 5. Compute output_dir_override per ADR-045 I-7 (iteration-suffixed audit folder)
    output_dir = dpo_dir / "synthesis-discipline" / f"iter-{iteration}"

    # ADR-049: key_facts_per_source is OMITTED — grounded-synthesis falls back
    # to its documented default (12) per grounded-synthesis-orchestrator.md
    # v0.3.0 Dispatch Parameters. v3.24.0 incorrectly passed {} (empty dict)
    # with a misleading comment claiming gs would populate it; that comment
    # was author confusion (this field is dispatch INPUT, not return data),
    # and {} crashes gs's Step 3 fact-count clamping against [8, 20] bounds.
    # If a future caller needs a non-default value, set it to a positive int
    # in [8, 20] per grounded-synthesis/lib/constants.py FACTS_PER_SOURCE_BOUNDS.
    context = {
        "mission_dir": str(mission_dir),
        "dpo_n": dpo_n,
        "draft_path": draft_path,
        # A brain page id (type `brains`) is not a file, and grounded synthesis reads each
        # source path as a file, so no brain id goes there.
        "source_paths": [s["path"] for s in sources_result.sources if s.get("type") != "brains"],
        "output_dir_override": str(output_dir),
        "iteration": iteration,
    }

    return ConsolidationDispatchContext(status="ok", context=context)
