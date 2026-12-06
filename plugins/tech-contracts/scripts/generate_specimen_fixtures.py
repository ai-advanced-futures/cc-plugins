#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic>=2.5,<3", "jsonschema>=4.17,<5", "rfc3339-validator>=0.1.4", "pyyaml>=6.0", "pytest>=7"]
# ///
"""Helper: regenerate the pinned fixture JSON files for all 6 specimens.

Maintainer tool. It reads test constants from tests/conftest.py, to keep round-trip Gate 1 in
sync, so it runs only in a checkout: tests/ does not ship.

Usage, from the plugin folder:
    uv run --quiet scripts/generate_specimen_fixtures.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from scripts.clause_package_serializer import serialize_clause_package  # noqa: E402
from tests.conftest import TEST_ENGAGEMENT_ID, TEST_PRODUCED_AT  # noqa: E402

PATTERN_IDS = ["P3", "P4", "P9", "P12", "P12-Light", "P15"]
CLAUSE_LIB = _PLUGIN_ROOT / "clause-library" / "agentic-pricing"
FIXTURE_DIR = _PLUGIN_ROOT / "tests" / "fixtures" / "agentic-pricing"


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for pattern_id in PATTERN_IDS:
        result = serialize_clause_package(
            [CLAUSE_LIB / f"{pattern_id}.yaml"],
            engagement_id=TEST_ENGAGEMENT_ID,
            produced_at=TEST_PRODUCED_AT,
        )
        out = FIXTURE_DIR / f"{pattern_id}.example.json"
        out.write_text(json.dumps(result, indent=2))
        print(f"Generated: {out.relative_to(_PLUGIN_ROOT)}")
    print("All fixtures generated.")


if __name__ == "__main__":
    main()
