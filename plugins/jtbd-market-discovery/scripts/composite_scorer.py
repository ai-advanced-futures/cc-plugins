# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Composite Opportunity Scorer — Phase 10

Computes weighted composite scores for JTBD opportunities by combining:
  - ODI Score       (40%) — from p6.json opportunity_score (0-20 scale); odi_score in a session before the fix
  - Financial Score (35%) — from p7.json total_annual_evc (relative to max)
  - Segment Score   (25%) — from p8.json size_percent × p9.json confidence weight. With no
                    segment size, the score has no segment part: ODI 40/75 + Financial 35/75

Reads phase output files from a session directory and writes composite scores
to the file of --out (or to stdout as JSON, with no --out).  The skill discover
runs this script before it starts the output-assembler helper, which reads the file
and incorporates the result into final-output.json.

Usage:
    uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/composite_scorer.py --session-dir '<session_dir>' --out '<session_dir>/composite-scores.json'

Author: Luis F. Amadeo (Chief Agentic Officer)
License: MIT
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Confidence label → numeric weight
CONFIDENCE_WEIGHTS: dict[str, float] = {
    "high": 1.0,
    "medium": 0.5,
    "low": 0.25,
}

# Composite score dimension weights (must sum to 1.0)
WEIGHT_ODI: float = 0.40
WEIGHT_FINANCIAL: float = 0.35
WEIGHT_SEGMENT: float = 0.25

# The key of the ODI score (0-20) in each opportunity of p6.json. Each p6.json writer writes it
# (STORY-279). OLD_ODI_KEY is the key that the writers used before; read it when ODI_KEY is absent.
ODI_KEY: str = "opportunity_score"
OLD_ODI_KEY: str = "odi_score"


def odi_value(opp: dict[str, Any]) -> float:
    """The ODI score (0-20) of 1 opportunity: ODI_KEY, else OLD_ODI_KEY, else 0."""
    value = opp.get(ODI_KEY)
    if value is None:
        value = opp.get(OLD_ODI_KEY)
    return float(value or 0)


def _is_size(value: Any) -> bool:
    """True when value is a segment size: an int or a float, not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _load(session_dir: Path, filename: str) -> dict[str, Any]:
    path = session_dir / filename
    if not path.exists():
        raise FileNotFoundError(f"{filename} not found in {session_dir}")
    return json.loads(path.read_text())


def compute_composite_scores(session_dir: Path) -> list[dict[str, Any]]:
    """
    Compute composite scores for all top opportunities.

    Args:
        session_dir: Absolute path to .jtbd-market-discovery/SESSION/ directory.

    Returns:
        List of opportunity dicts with composite_score added, sorted descending.
    """
    p6 = _load(session_dir, "p6.json")
    p7 = _load(session_dir, "p7.json")
    p8 = _load(session_dir, "p8.json")
    p9 = _load(session_dir, "p9.json")

    # Build EVC lookup: need_id → total_annual_evc
    evc_by_need: dict[str, float] = {}
    for entry in p7.get("top_evc_opportunities", []):
        need_id = str(entry.get("need_id", ""))
        evc_by_need[need_id] = float(entry.get("total_annual_evc", 0))

    max_evc = max(evc_by_need.values(), default=1.0) or 1.0

    # Segment confidence weight from p9 overall confidence
    overall_confidence = p9.get("confidence", "medium")
    if isinstance(overall_confidence, dict):
        # Some schemas nest it under a key
        overall_confidence = overall_confidence.get("level", "medium")
    confidence_weight = CONFIDENCE_WEIGHTS.get(str(overall_confidence).lower(), 0.5)

    # Best segment size_percent from p8. A size is a number (0 is a size); null, a missing key or a
    # text is not. With no size, the segment part is not in the score (STORY-293, D-10594, D-10596).
    segments = p8.get("segments", [])
    sizes = [float(s["size_percent"]) for s in segments
             if isinstance(s, dict) and _is_size(s.get("size_percent"))]
    segment_basis = "measured" if sizes else "unknown"
    best_size_pct: float | None = max(sizes) if sizes else None

    # Score each opportunity from p6
    opportunities = p6.get("top_opportunities", p6.get("opportunities", []))
    scored: list[dict[str, Any]] = []

    for opp in opportunities:
        need_id = str(opp.get("need_id", ""))
        opportunity_score = odi_value(opp)

        # ODI Score: normalize 0-20 scale to 0-100
        odi_score = (opportunity_score / 20.0) * 100.0

        # Financial Score: relative to highest EVC need
        this_evc = evc_by_need.get(need_id, 0.0)
        financial_score = (this_evc / max_evc) * 100.0

        # Segment Score: best segment size × confidence weight. With no size, the composite uses
        # the ODI part and the financial part only, on their share of the weights.
        if best_size_pct is None:
            segment_score = None
            composite = (odi_score * WEIGHT_ODI + financial_score * WEIGHT_FINANCIAL) / (
                WEIGHT_ODI + WEIGHT_FINANCIAL)
        else:
            segment_score = (best_size_pct / 100.0) * confidence_weight * 100.0
            composite = (
                odi_score * WEIGHT_ODI
                + financial_score * WEIGHT_FINANCIAL
                + segment_score * WEIGHT_SEGMENT
            )

        scored.append({
            **opp,
            "odi_score_normalized": round(odi_score, 1),
            "financial_score": round(financial_score, 1),
            "segment_score": None if segment_score is None else round(segment_score, 1),
            "segment_basis": segment_basis,
            "composite_score": round(composite, 1),
        })

    scored.sort(key=lambda x: x["composite_score"], reverse=True)
    for rank, opp in enumerate(scored, start=1):
        opp["rank"] = rank

    return scored


def main() -> None:  # pragma: no cover
    parser = argparse.ArgumentParser(description="Compute composite opportunity scores")
    parser.add_argument(
        "--session-dir",
        required=True,
        help="Absolute path to .jtbd-market-discovery/SESSION/ directory",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Write the scores to this file and print one summary line; with no value, print the JSON",
    )
    args = parser.parse_args()

    session_dir = Path(args.session_dir)
    if not session_dir.is_dir():
        print(f"Error: {session_dir} is not a directory", file=sys.stderr)
        sys.exit(1)

    try:
        results = compute_composite_scores(session_dir)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    text = json.dumps(results, indent=2)
    if args.out is None:
        print(text)
        return
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"scored={len(results)}")


if __name__ == "__main__":  # pragma: no cover
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter(2)
    main()
