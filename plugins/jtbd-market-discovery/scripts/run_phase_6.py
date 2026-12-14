# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas==3.1.1"]
# ///
"""Phase 6: score the needs of an ODI-mapped survey file.

usage: uv run ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_6.py --input '<session_dir>/survey-odi.csv' --out '<session_dir>/p6-scores.json'

The input is the file that `survey_adapter.py apply` wrote: a CSV with the columns `importance` and
`satisfaction`. The script calls `score_needs_dataframe`, `categorize_opportunities` and
`get_top_opportunities(n=20)` of `scripts/opportunity_scorer.py` and writes
`{"scored": [...], "top_opportunities": [...]}` to --out. Exit 0: the file is written, and one line
`rows=<n> top=<n>` is on stdout. Exit 1: an input error (1 line on stderr, no file). Exit 2: usage.

usage: uv run ${CLAUDE_PLUGIN_ROOT}/scripts/run_phase_6.py --categories '<session_dir>/p6.json'

The second form runs after the helper `opportunity-scorer`. It sets the `category` of each need of `scored` and
`top_opportunities` from its `opportunity_score`, with the cuts of `categorize_opportunities`, and counts
`distribution` again. It changes no score. Exit 0: 1 line `rows=<n> changed=<n>`. Exit 1: the file does not change.
"""
import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):  # run by path: uv run ${CLAUDE_PLUGIN_ROOT}/scripts/<file>.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # its own package, never the cwd

import pandas as pd  # noqa: E402

from scripts.opportunity_scorer import (  # noqa: E402
    CATEGORIES,
    categorize_opportunities,
    get_top_opportunities,
    score_needs_dataframe,
)

TOP_N = 20


def _records(frame):
    """The rows of a frame as plain JSON values (NaN becomes null)."""
    return json.loads(frame.to_json(orient="records"))


def run(input_path, out_path):
    """Score the file and write the result. Returns (rows, top)."""
    df = pd.read_csv(input_path)
    scored = categorize_opportunities(score_needs_dataframe(df))
    top = get_top_opportunities(scored, n=TOP_N)
    payload = {"scored": _records(scored), "top_opportunities": _records(top)}
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(scored), len(top)


def set_categories(path):
    """Set the category of each scored need of p6.json, and the distribution, from its score. Returns (rows, changed)."""
    target = Path(path)
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("scored"), list) or not data["scored"]:
        raise ValueError("%s has no list `scored`" % path)
    changed = 0
    for name in ("scored", "top_opportunities"):
        needs = data.get(name) or []
        if not isinstance(needs, list) or not all(isinstance(need, dict) for need in needs):
            raise ValueError("%s: `%s` is not a list of needs" % (path, name))
        scores = pd.to_numeric(pd.Series([need.get("opportunity_score") for need in needs], dtype=object))
        if not scores.map(math.isfinite).all():
            raise ValueError("%s: a need of `%s` has no finite opportunity_score" % (path, name))
        if not needs:
            continue
        frame = pd.DataFrame({"importance": 0, "satisfaction": 0, "opportunity_score": scores})
        labels = [str(label) for label in categorize_opportunities(frame)["category"]]
        for need, label in zip(needs, labels):
            changed += need.get("category") != label
            need["category"] = label
    counts = Counter(need["category"] for need in data["scored"])
    data["distribution"] = {label.lower().replace(" ", "_"): counts[label] for label in reversed(CATEGORIES)}
    part = target.with_name(target.name + ".part")
    try:
        part.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)  # it stays only after a write that failed
    return len(data["scored"]), changed


def main(argv=None):
    parser = argparse.ArgumentParser(prog="run_phase_6.py", description=__doc__.splitlines()[0])
    parser.add_argument("--input", help="the ODI-mapped survey CSV")
    parser.add_argument("--out", help="the result file")
    parser.add_argument("--categories", help="the p6.json of the helper: set each category from its score")
    args = parser.parse_args(argv)  # exits 2 on a usage error
    if bool(args.categories) == bool(args.input or args.out) or bool(args.input) != bool(args.out):
        parser.error("give --input and --out, or only --categories")
    try:
        if args.categories:
            print("rows=%d changed=%d" % set_categories(args.categories))
            return 0
        rows, top = run(args.input, args.out)
    except (OSError, OverflowError, TypeError, ValueError, KeyError, pd.errors.ParserError) as err:
        print("run_phase_6.py: %s" % err, file=sys.stderr)
        return 1
    print("rows=%d top=%d" % (rows, top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
