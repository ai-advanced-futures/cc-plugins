# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Cross-DPO aggregation of synthesis-discipline stage signals.

Walks `{mission_dir}/dpo-N(-slug)/stages/synthesis-discipline/stage-signal.json`
for every DPO in the mission, aggregates the results into a
MissionSynthesisRollup, and surfaces totals that the synthesizer-agent
consumes in its Step 1b extension (per spec §5.5).

Public API:
  compute_rollup(mission_dir) -> MissionSynthesisRollup

CLI (for synthesizer-agent's Bash dispatch):
  python3 lib/synthesis_discipline_rollup.py --mission-dir <path>
  Prints MissionSynthesisRollup as JSON to stdout. Exit 0.

Per the R4 fix to spec §5.5, the rollup carries BOTH a flat list of unplaced
artifact paths (still_unplaced_artifacts) AND a per-DPO breakdown
(still_unplaced_details) so the synthesizer-agent can both summarize
("3 artifacts still unplaced") and drill down ("dpo-3 produced
strategy-2026.md, falls into the conflict bucket").

Stdlib + dpo_path_resolver (folder pattern for iteration).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

_LIB_DIR = Path(__file__).resolve().parent
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

# DPO folder name pattern (mirrors dpo_path_resolver — kept local to avoid
# coupling rollup to the resolver's import shape).
_DPO_FOLDER_RE = re.compile(r"^dpo-(\d+)(?:-[a-z][a-z0-9-]*)?$")


@dataclass
class MissionSynthesisRollup:
    """Cross-DPO aggregation of synthesis-discipline signals.

    Spec §5.5 schema (with R4 fix for still_unplaced fields):
      dpo_count                 — total DPOs with a synthesis-discipline signal
      proceed_count             — DPOs that decided PROCEED
      loop_back_count           — DPOs that decided LOOP_BACK
      missing_count             — DPOs that decided MISSING
      cap_reached_count         — DPOs that hit cap_reached=True
      still_missing_facts       — total facts_missing across all DPOs
      still_unplaced_artifacts  — flat list of unplaced artifact paths
      still_unplaced_details    — per-DPO breakdown of unplaced artifacts
    """
    dpo_count: int = 0  # synthesis-producing DPOs that actually ran (excludes SKIP)
    proceed_count: int = 0
    loop_back_count: int = 0
    missing_count: int = 0
    # Wave 1 semantic-review T2-2 fix: SKIP signals (kill-switch fires) are
    # tracked separately so they don't inflate dpo_count.
    skip_count: int = 0
    cap_reached_count: int = 0
    still_missing_facts: int = 0
    still_unplaced_artifacts: list[str] = field(default_factory=list)
    still_unplaced_details: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _iter_dpo_dirs(mission_dir: Path):
    """Yield dpo-N(-slug)/ directories in the mission, sorted by N."""
    if not mission_dir.is_dir():
        return
    candidates = []
    for entry in mission_dir.iterdir():
        if not entry.is_dir():
            continue
        m = _DPO_FOLDER_RE.match(entry.name)
        if m:
            candidates.append((int(m.group(1)), entry))
    candidates.sort(key=lambda t: t[0])
    for _, path in candidates:
        yield path


def _load_signal(dpo_dir: Path) -> dict | None:
    """Load synthesis-discipline stage-signal.json for a DPO, or None if absent."""
    signal_path = dpo_dir / "stages" / "synthesis-discipline" / "stage-signal.json"
    if not signal_path.is_file():
        return None
    try:
        return json.loads(signal_path.read_text())
    except json.JSONDecodeError:
        return None


def compute_rollup(*, mission_dir: Path) -> MissionSynthesisRollup:
    """Aggregate synthesis-discipline stage signals across all DPOs."""
    mission_dir = Path(mission_dir)
    rollup = MissionSynthesisRollup()

    for dpo_dir in _iter_dpo_dirs(mission_dir):
        signal = _load_signal(dpo_dir)
        if signal is None:
            continue  # DPO did not run synthesis-discipline

        decision = signal.get("decision", "")
        # Wave 1 semantic-review T2-2 fix: SKIP DPOs (kill-switch fires) don't
        # count as synthesis-producing; track separately as skip_count.
        if decision == "SKIP":
            rollup.skip_count += 1
            continue

        rollup.dpo_count += 1
        if decision == "PROCEED":
            rollup.proceed_count += 1
        elif decision == "LOOP_BACK":
            rollup.loop_back_count += 1
        elif decision == "MISSING":
            rollup.missing_count += 1

        if signal.get("cap_reached"):
            rollup.cap_reached_count += 1

        # Sum facts_missing across DPOs (per-DPO field may be facts_missing or
        # nested under summary.facts_missing depending on signal shape)
        facts_missing = signal.get("facts_missing", 0)
        if not facts_missing:
            summary = signal.get("summary") or {}
            facts_missing = summary.get("facts_missing", 0)
        rollup.still_missing_facts += int(facts_missing or 0)

        # Still-unplaced artifacts: surface per-DPO breakdown
        unplaced_paths = signal.get("unplaced_artifact_paths") or []
        if signal.get("still_unplaced") or unplaced_paths:
            # Extract dpo_n from folder name for the detail row
            m = _DPO_FOLDER_RE.match(dpo_dir.name)
            dpo_n = int(m.group(1)) if m else None
            rollup.still_unplaced_artifacts.extend(unplaced_paths)
            rollup.still_unplaced_details.append({
                "dpo_n": dpo_n,
                "dpo_dir": str(dpo_dir),
                "unplaced_artifact_paths": unplaced_paths,
                "still_unplaced_flag": bool(signal.get("still_unplaced")),
            })

    return rollup


def _main() -> int:
    parser = argparse.ArgumentParser(
        description="Aggregate synthesis-discipline signals across all DPOs."
    )
    parser.add_argument("--mission-dir", required=True, type=Path)
    args = parser.parse_args()

    rollup = compute_rollup(mission_dir=args.mission_dir)
    print(json.dumps(rollup.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    sys.exit(_main())
