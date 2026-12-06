# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Append per-DPO 'Subagents dispatched' block to MISSION-LEDGER.md.

Reads .mission-NNN/dpo-<N>/subagent-events.jsonl, aggregates start/stop pairs
into a summary table, appends to MISSION-LEDGER.md.

Concurrency: uses ``locked_append`` from ``state_file_writer`` to serialize
writes. Two DPO-completion invocations that fire close together would otherwise
interleave their appends and corrupt the ledger — this script violated the
v3.14.0 fcntl.flock concurrency invariant by using a bare ``ledger.open("a")``.

Robustness: starts without a matching stop event are emitted with
``exit_status="interrupted"`` so crashed/interrupted subagents surface in the
post-mission audit trail instead of being silently dropped.
"""
import argparse
import json
import sys
from pathlib import Path

# lib/ is a sibling of scripts/ inside the plugin.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
from state_file_writer import locked_append  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mission-dir", required=True)
    ap.add_argument("--dpo-index", required=True, type=int)
    args = ap.parse_args()

    md = Path(args.mission_dir)
    events_path = md / f"dpo-{args.dpo_index}" / "subagent-events.jsonl"
    ledger = md / "MISSION-LEDGER.md"

    if not events_path.exists():
        return

    starts = {}
    rows = []
    for line in events_path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            evt = json.loads(line)
        except json.JSONDecodeError:
            continue
        key = (evt.get("subagent"), evt.get("stage"))
        if evt.get("event") in ("start", "skill_invoke_start", "stream_start"):
            starts[key] = evt
        elif evt.get("event") in ("stop", "skill_invoke_stop", "stream_stop"):
            s = starts.pop(key, None)
            rows.append({
                "subagent": key[0],
                "stage": key[1],
                "model": (s or {}).get("model", "-"),
                "exit_status": evt.get("exit_status", "-"),
            })

    # Starts without a matching stop — surface as interrupted so crashed or
    # killed subagents don't disappear from the audit trail.
    for key, start_evt in starts.items():
        rows.append({
            "subagent": key[0],
            "stage": key[1],
            "model": start_evt.get("model", "-"),
            "exit_status": "interrupted",
        })

    block = [f"\n### DPO {args.dpo_index} — Subagents dispatched\n",
             "| Stage | Subagent | Model | Status |",
             "|---|---|---|---|"]
    for r in rows:
        block.append(f"| {r['stage']} | {r['subagent']} | {r['model']} | {r['exit_status']} |")

    with locked_append(ledger) as f:
        f.write("\n".join(block) + "\n")


if __name__ == "__main__":
    main()
