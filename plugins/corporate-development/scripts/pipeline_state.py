#!/usr/bin/env python3
"""The dispatch list and the summary of /corporate-development:pipeline, from the handoff files only (STORY-161).

Reads files and writes no file. Uses the standard library only.

  pipeline_state.py dispatch <target folder>
  pipeline_state.py summary <target folder> [--questions <path of phase_<n>_questions.md>]

Exit 2, with 1 line on stderr, for a target folder that is not there, a handoff file that is not
valid JSON, a handoff whose phase_num is not the number of its file name, or a bad --questions path.
"""
import argparse
import json
import re
import sys
from pathlib import Path

NAMES = {
    0: "Phase 0: Acquisition Readiness",
    1: "Phase 1: Deal Sourcing",
    2: "Phase 2: Target Assessment",
    3: "Phase 3: Operational Due Diligence",
    4: "Phase 4: Financial Due Diligence",
    5: "Phase 5: Integration Planning",
    6: "Phase 6: Deal Decision",
}


def fail(text):
    print(f"pipeline_state: {text}", file=sys.stderr)
    sys.exit(2)


def handoffs(target):
    """Return {phase number: handoff dict} for each handoffs/phase_<n>_handoff.json of the target."""
    if not target.is_dir():
        fail(f"no target folder: {target}")
    found = {}
    for n in NAMES:
        path = target / "handoffs" / f"phase_{n}_handoff.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            fail(f"{path}: not valid JSON ({exc.__class__.__name__})")
        if not isinstance(data, dict) or data.get("phase_num") != n:
            fail(f"{path}: phase_num is not {n}")
        found[n] = data
    return found


def dispatch(target):
    done = sorted(handoffs(target))
    return {"dispatch": [n for n in NAMES if n not in done], "done": done}


def summary(target, questions=None):
    h = handoffs(target)
    asked = None
    if questions is not None:
        m = re.search(r"(?:^|/)phase_([0-6])_questions\.md$", questions)
        if not m:
            fail(f"--questions is not a phase_<n>_questions.md path: {questions}")
        asked = int(m.group(1))
    no_go = next((n for n in sorted(h) if h[n].get("gate") == "NO_GO"), None)
    if no_go is not None:
        last, stopped_at = no_go, h[no_go].get("phase_name", NAMES[no_go])
    elif asked is not None:
        last, stopped_at = asked, NAMES[asked]
    else:
        last, stopped_at = 6, None
    if no_go is not None:
        final_gate = "NO_GO"
    else:
        final_gate = h[6].get("gate") if 6 in h else None
    artifacts = {}
    for n in sorted(h):
        for key, path in (h[n].get("artifact_paths") or {}).items():
            artifacts[f"phase{n}_{key}"] = path
    return {
        "final_gate": final_gate,
        "stopped_at": stopped_at,
        "questions_path": questions,
        "phases_completed": len(h),
        "phase_gates": {h[n].get("phase_name", NAMES[n]): h[n].get("gate") for n in sorted(h)},
        "phase_scores": {
            h[n].get("phase_name", NAMES[n]): h[n]["score"] for n in sorted(h) if h[n].get("score") is not None
        },
        "artifact_paths": artifacts,
        "missing_phases": [n for n in range(last + 1) if n not in h and n != asked],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("dispatch").add_argument("target", type=Path)
    s = sub.add_parser("summary")
    s.add_argument("target", type=Path)
    s.add_argument("--questions")
    args = parser.parse_args()
    if args.command == "dispatch":
        out = dispatch(args.target)
    else:
        out = summary(args.target, args.questions)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
