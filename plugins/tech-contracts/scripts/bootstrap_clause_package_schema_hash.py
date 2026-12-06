#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Maintainer tool: pins the sha256 of the 2 files in schemas/ into clause_package_serializer.py.

Run it after you copy a new version of the files from plugins/pricing.

Usage (first-time pin, empty default):
    uv run --quiet scripts/bootstrap_clause_package_schema_hash.py

Usage (re-pin over existing value — requires explicit audit confirmation):
    uv run --quiet scripts/bootstrap_clause_package_schema_hash.py --confirm-audited <new-sha256-hex>
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
SERIALIZER_PATH = PLUGIN_ROOT / "scripts" / "clause_package_serializer.py"
SCHEMA_PATH = PLUGIN_ROOT / "schemas" / "clause-package.schema.json"
PATTERN_CATALOGUE_PATH = PLUGIN_ROOT / "schemas" / "pattern_catalogue.yaml"

_SHA_PATTERN_CLAUSE = re.compile(
    r'(_CHARTER_CLAUSE_PACKAGE_SCHEMA_SHA256_PINNED: str = )"(?P<sha>[^"]*)"'
    r'(  # noqa: E501  # bootstrap fills)'
)
_SHA_PATTERN_CATALOGUE = re.compile(
    r'(_CHARTER_PATTERN_CATALOGUE_YAML_SHA256_PINNED: str = )"(?P<sha>[^"]*)"'
    r'(  # noqa: E501  # bootstrap fills)'
)


def _compute_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _current_pin(source: str, pattern: re.Pattern) -> str:
    m = pattern.search(source)
    return m.group("sha") if m else ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Pin Charter schema sha256 hashes.")
    parser.add_argument(
        "--confirm-audited",
        metavar="SHA256HEX",
        help="Required when re-pinning over a non-empty existing hash.",
    )
    args = parser.parse_args()

    new_clause_sha = _compute_sha256(SCHEMA_PATH)
    new_catalogue_sha = _compute_sha256(PATTERN_CATALOGUE_PATH)

    source = SERIALIZER_PATH.read_text()
    existing_clause = _current_pin(source, _SHA_PATTERN_CLAUSE)
    existing_catalogue = _current_pin(source, _SHA_PATTERN_CATALOGUE)

    # Idempotency: if both pins are already current, exit successfully without modification.
    if (
        existing_clause == new_clause_sha
        and existing_catalogue == new_catalogue_sha
        and existing_clause and existing_catalogue
    ):
        print("[bootstrap] Pins already current — no changes needed.")
        print(f"  Clause-package schema sha256:  {new_clause_sha}")
        print(f"  Pattern catalogue yaml sha256: {new_catalogue_sha}")
        return

    # Require explicit confirmation when re-pinning over non-empty value
    if existing_clause and existing_clause != new_clause_sha:
        print("[bootstrap] Clause-package schema sha256 has CHANGED.")
        print(f"  Old: {existing_clause}")
        print(f"  New: {new_clause_sha}")
        print(f"  Audit the diff against the old copy of {SCHEMA_PATH.name}.")
        if args.confirm_audited != new_clause_sha:
            print(
                f"\nERROR: Re-pinning requires --confirm-audited={new_clause_sha}\n"
                f"       Copy the NEW sha256 above and pass it as the flag value."
            )
            sys.exit(1)

    # Substitute sha256 values in serializer source
    new_source = _SHA_PATTERN_CLAUSE.sub(
        lambda m: f'{m.group(1)}"{new_clause_sha}"{m.group(3)}', source
    )
    new_source = _SHA_PATTERN_CATALOGUE.sub(
        lambda m: f'{m.group(1)}"{new_catalogue_sha}"{m.group(3)}', new_source
    )

    if new_source == source:
        print(
            "ERROR: regex substitution did not match — "
            "has the constant declaration shape changed?"
        )
        print("       Check that _CHARTER_CLAUSE_PACKAGE_SCHEMA_SHA256_PINNED and")
        print(
            "       _CHARTER_PATTERN_CATALOGUE_YAML_SHA256_PINNED "
            "use plain `str` type annotation."
        )
        sys.exit(1)

    SERIALIZER_PATH.write_text(new_source)

    # Self-test: re-read and verify pins are now correct
    reread = SERIALIZER_PATH.read_text()
    pinned_clause = _current_pin(reread, _SHA_PATTERN_CLAUSE)
    pinned_catalogue = _current_pin(reread, _SHA_PATTERN_CATALOGUE)
    assert pinned_clause == new_clause_sha, (
        "Self-test FAILED: clause sha256 not written correctly"
    )
    assert pinned_catalogue == new_catalogue_sha, (
        "Self-test FAILED: catalogue sha256 not written correctly"
    )

    print(f"[bootstrap] Pinned clause-package schema sha256:  {new_clause_sha}")
    print(f"[bootstrap] Pinned pattern_catalogue.yaml sha256: {new_catalogue_sha}")
    print()
    print("Next steps:")
    gate2_cmd = (
        "pytest tests/unit/test_charter_clause_package_schema_sha256.py -v"
    )
    print(f"  1. Re-run Gate 2:  {gate2_cmd}")


if __name__ == "__main__":
    main()
