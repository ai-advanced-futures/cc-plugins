#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "jsonschema"]
# ///
"""CLI emitter for the agentic-pricing-engagement transition-phase-status (§7.8).

Reads an engagement context JSON (engagement_id, produced_at, target_phase),
reads inbound handoffs from --engagement-root, assembles the §7.8 dict via the lib,
validates it against the shipped schema (uuid/date-time enforced), and atomic-writes it
to <engagement_root>/.mission-control/agentic-pricing-transition-phase-status.json.

Exit codes: 0 success (advancement allowed) | 1 blocked (Phase-3 held at phase_2;
status still written) | 2 error (bad input, output schema-validation failure, or
an unknown caller folder).

Direct script path (mc scripts/ is not a package). Reaches lib + sibling scripts via
sys.path.insert + bare import.
"""
import argparse
import json
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PLUGIN_ROOT / "lib"))
sys.path.insert(0, str(_PLUGIN_ROOT / "scripts"))

import jsonschema  # noqa: E402
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from _jsonschema_formats import FORMAT_CHECKER, SCHEMAS_DIR  # noqa: E402
from agentic_pricing_engagement import (  # noqa: E402
    build_transition_phase_status,
    read_inbound_handoffs,
)
from atomic_write import atomic_write_json  # noqa: E402

_OUT_REL = Path(".mission-control") / "agentic-pricing-transition-phase-status.json"
_SCHEMA = SCHEMAS_DIR / "agentic-pricing-transition-phase-status.schema.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--engagement-root", required=True, type=Path)
    args = ap.parse_args()

    # Capture absolute engagement root BEFORE anything could cd (cwd-drift guard).
    engagement_root = args.engagement_root.resolve()

    try:
        ctx = json.loads(args.input.read_text())
        engagement_id = ctx["engagement_id"]
        produced_at = ctx["produced_at"]
        target_phase = ctx["target_phase"]
    except (FileNotFoundError, ValueError, KeyError, OSError) as e:
        print(f"ERROR: bad input context: {e}", file=sys.stderr)
        return 2

    inbound = read_inbound_handoffs(engagement_root)
    obj = build_transition_phase_status(
        engagement_id=engagement_id, produced_at=produced_at,
        target_phase=target_phase, inbound=inbound)

    schema = json.loads(_SCHEMA.read_text())
    try:
        jsonschema.validate(obj, schema, format_checker=FORMAT_CHECKER)
    except jsonschema.ValidationError as e:
        print(f"ERROR: output failed §7.8 schema validation: {e.message}", file=sys.stderr)
        return 2

    out_path = engagement_root / _OUT_REL
    # atomic_write requires the parent dir to exist (NamedTemporaryFile(dir=path.parent)).
    out_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out_path, obj)

    blocked = (target_phase == "phase_3_new_sales_default"
               and obj["agentic_pricing_transition_phase"] != target_phase)
    if blocked:
        print(f"BLOCKED: Phase-3 gate not satisfied; held at {obj['agentic_pricing_transition_phase']}",
              file=sys.stderr)
        return 1
    print(f"OK: wrote {out_path}")
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
