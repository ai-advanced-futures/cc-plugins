#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Cross-mission routing analyzer — §5.10.

Reads routing-telemetry.jsonl from all .mission-NNN directories under --root,
aggregates per-dpo_type stats (ratchet rate, outcome rate, mode distribution),
and prints a summary report.

With --suggest-memory, outputs MEMORY.md-formatted entries for dpo_types whose
ratchet_rate > 20% OR outcome_rate < 85%, per spec §5.16.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _load_events(root: Path) -> list[dict]:
    """Collect all routing-telemetry.jsonl events from .mission-NNN dirs."""
    events: list[dict] = []
    if not root.is_dir():
        return events
    for mission_dir in sorted(p for p in root.iterdir() if re.fullmatch(r"\.mission-\d+", p.name)):
        telemetry = mission_dir / "routing-telemetry.jsonl"
        if not telemetry.exists():
            continue
        for line in telemetry.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def _summarize(events: list[dict]) -> dict[str, dict]:
    """Return per-dpo_type stats dict.

    Keys per type:
      total       — number of DPOs seen (from mode_derived events)
      ratcheted   — count with mode_auditor_ratchet event
      outcomes    — count of dpo_outcome events
      achieved    — count with outcome_achieved == True
      modes       — counter of final modes (from mode_final events)
      ratchet_to  — most common ratchet target mode
    """
    # Track per-dpo_id metadata keyed by (mission, dpo_id)
    # We use a flat dict: key = (dpo_type, dpo_id_str) — unique enough across aggregation
    # but telemetry may reuse dpo_ids across missions, so we track sets per type

    # type -> set of dpo keys seen (for dedup of derived events)
    type_dpos: dict[str, set[str]] = defaultdict(set)
    # type -> set of dpo keys that were ratcheted
    type_ratcheted: dict[str, set[str]] = defaultdict(set)
    # type -> list of (outcome_achieved) bools
    type_outcomes: dict[str, list[bool]] = defaultdict(list)
    # type -> counter of final modes
    type_modes: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    # type -> counter of ratchet targets
    type_ratchet_to: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    # We need to resolve dpo_id -> dpo_type from mode_derived events
    # Use a global map; if same dpo_id seen under multiple types, last wins (edge case)
    dpo_type_map: dict[int, str] = {}

    for ev in events:
        event = ev.get("event", "")
        dpo_id = ev.get("dpo_id")

        if event == "mode_derived":
            dpo_type = (ev.get("inputs") or {}).get("dpo_type", "unknown")
            if dpo_id is not None:
                dpo_type_map[dpo_id] = dpo_type
            key = str(dpo_id)
            type_dpos[dpo_type].add(key)

        elif event == "mode_auditor_ratchet":
            dpo_type = dpo_type_map.get(dpo_id, "unknown")
            key = str(dpo_id)
            type_ratcheted[dpo_type].add(key)
            to_mode = ev.get("to", "unknown")
            type_ratchet_to[dpo_type][to_mode] += 1

        elif event == "dpo_outcome":
            dpo_type = dpo_type_map.get(dpo_id, "unknown")
            achieved = bool(ev.get("outcome_achieved", False))
            type_outcomes[dpo_type].append(achieved)

        elif event == "mode_final":
            dpo_type = dpo_type_map.get(dpo_id, "unknown")
            final_mode = ev.get("final", "unknown")
            type_modes[dpo_type][final_mode] += 1

    # Build result
    all_types = set(type_dpos) | set(type_ratcheted) | set(type_outcomes)
    stats: dict[str, dict] = {}
    for dpo_type in sorted(all_types):
        total = len(type_dpos.get(dpo_type, set()))
        ratcheted = len(type_ratcheted.get(dpo_type, set()))
        outcomes = type_outcomes.get(dpo_type, [])
        achieved = sum(1 for o in outcomes if o)
        modes = dict(type_modes.get(dpo_type, {}))
        ratchet_to_counts = dict(type_ratchet_to.get(dpo_type, {}))
        ratchet_to = (
            max(ratchet_to_counts, key=ratchet_to_counts.__getitem__)
            if ratchet_to_counts
            else None
        )

        ratchet_rate = (ratcheted / total * 100) if total > 0 else 0.0
        outcome_rate = (achieved / len(outcomes) * 100) if outcomes else 100.0

        stats[dpo_type] = {
            "total": total,
            "ratcheted": ratcheted,
            "ratchet_rate": ratchet_rate,
            "outcomes": len(outcomes),
            "achieved": achieved,
            "outcome_rate": outcome_rate,
            "modes": modes,
            "ratchet_to": ratchet_to,
        }
    return stats


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def _print_report(stats: dict[str, dict]) -> None:
    """Print human-readable routing analysis report."""
    print("=" * 60)
    print("Cross-Mission Routing Analysis")
    print("=" * 60)

    if not stats:
        print("No routing telemetry found.")
        return

    # Header
    print(f"{'dpo_type':<20} {'total':>6} {'ratcheted':>10} {'ratchet%':>10} "
          f"{'outcome%':>10} {'top_mode':<16}")
    print("-" * 78)

    for dpo_type, s in sorted(stats.items()):
        top_mode = (
            max(s["modes"], key=s["modes"].__getitem__)
            if s["modes"]
            else "n/a"
        )
        print(
            f"{dpo_type:<20} {s['total']:>6} {s['ratcheted']:>10} "
            f"{s['ratchet_rate']:>9.1f}% {s['outcome_rate']:>9.1f}% "
            f"{top_mode:<16}"
        )


# ---------------------------------------------------------------------------
# MEMORY.md suggestion — §5.16
# ---------------------------------------------------------------------------

_RATCHET_THRESHOLD = 20.0   # percent
_OUTCOME_THRESHOLD = 85.0   # percent


def _determine_stronger_mode(s: dict) -> str:
    """Infer the stronger mode to recommend from ratchet_to or modes."""
    if s.get("ratchet_to"):
        return s["ratchet_to"]
    modes = s.get("modes", {})
    if not modes:
        return "full"
    return max(modes, key=modes.__getitem__)


def _determine_current_default(s: dict) -> str:
    """Infer the current default mode from mode distribution."""
    modes = s.get("modes", {})
    if not modes:
        return "abbreviated"
    return max(modes, key=modes.__getitem__)


def _suggest_memory(stats: dict[str, dict]) -> None:
    """Output MEMORY.md-formatted entries for flagged dpo_types."""
    flagged = {
        dpo_type: s
        for dpo_type, s in stats.items()
        if s["ratchet_rate"] > _RATCHET_THRESHOLD or s["outcome_rate"] < _OUTCOME_THRESHOLD
    }

    if not flagged:
        print("\n(No dpo_types exceed thresholds — no MEMORY.md entries suggested.)")
        return

    print("\n" + "=" * 60)
    print("Suggested MEMORY.md entries")
    print("=" * 60)
    print("Add the following entries to your project MEMORY.md to guide")
    print("future DPO authoring for flagged dpo_types.\n")

    for dpo_type, s in sorted(flagged.items()):
        stronger_mode = _determine_stronger_mode(s)
        current_default = _determine_current_default(s)
        ratchet_rate = s["ratchet_rate"]
        outcome_rate = s["outcome_rate"]
        total = s["total"]

        entry = f"""\
---
name: routing-override-{dpo_type}
description: {dpo_type} DPOs should use {stronger_mode} — {ratchet_rate:.0f}% ratcheted up across {total} missions
type: feedback
---

{dpo_type} DPOs in this project consistently get ratcheted from {current_default} to {stronger_mode}.
**Why:** Ratchet rate {ratchet_rate:.0f}%, outcome-achieved {outcome_rate:.0f}% on current default.
**How to apply:** When authoring DPOs with dpo_type: {dpo_type}, planner should default to lifecycle_mode: {stronger_mode}.
"""
        print(entry)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Analyze cross-mission DPO routing telemetry (§5.10).",
    )
    ap.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Root directory to scan for .mission-NNN subdirectories (default: cwd).",
    )
    ap.add_argument(
        "--suggest-memory",
        action="store_true",
        default=False,
        help=(
            "After the normal report, output MEMORY.md-formatted entries for "
            "dpo_types with ratchet_rate > 20%% or outcome_rate < 85%% (§5.16)."
        ),
    )
    args = ap.parse_args(argv)

    events = _load_events(args.root)
    stats = _summarize(events)
    _print_report(stats)

    if args.suggest_memory:
        _suggest_memory(stats)

    return 0


if __name__ == "__main__":
    sys.exit(main())
