#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic>=2.5,<3", "jsonschema>=4.17,<5", "rfc3339-validator>=0.1.4", "pyyaml>=6.0"]
# ///
"""Clause package serializer for Charter §8 agentic-pricing handoff schema.

Produces a clause-package.json handoff artifact from N YAML specimen files.
No LLM in the path. Pure Python + PyYAML + jsonschema.

CLI: uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/clause_package_serializer.py" \\
     --pattern-ids P3 P9 P15 \\
     --engagement-id 11111111-2222-3333-4444-555555555555 \\
     --produced-at 2026-05-20T12:00:00Z \\
     --output .tech-contracts/clause-package.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

# ---------------------------------------------------------------------------
# Module-level constants — bootstrap script fills sha256 pins.
# ---------------------------------------------------------------------------

_CHARTER_CLAUSE_PACKAGE_SCHEMA_VERSION: str = "1.0.0"
_CHARTER_CLAUSE_PACKAGE_SCHEMA_SHA256_PINNED: str = "9af84b7cb7192f598754a3e09b532891f934fff7d4549d434681f543358911e6"  # noqa: E501  # bootstrap fills

_CHARTER_PATTERN_CATALOGUE_YAML_SHA256_PINNED: str = "ca268549e36f7a758912f6f005167744019e72cea270ff5f58c58f0f64f4eca2"  # noqa: E501  # bootstrap fills

# The plugin's own copy of the 2 charter files (ADR-004 decision 4).
_SCHEMA_PATH: Path = Path(__file__).resolve().parent.parent / "schemas" / "clause-package.schema.json"

_PATTERN_CATALOGUE_PATH: Path = Path(__file__).resolve().parent.parent / "schemas" / "pattern_catalogue.yaml"

_CLAUSE_LIBRARY_DIR: Path = (
    Path(__file__).resolve().parent.parent / "clause-library" / "agentic-pricing"
)


# ---------------------------------------------------------------------------
# Pydantic models — field order MUST mirror Charter schema properties order.
# Gate 7 (test_pydantic_field_order.py) pins this contract.
# ---------------------------------------------------------------------------


class GraduatedRemedy(BaseModel):
    """One band in a graduated remedy schedule. Half-open [low, high) semantics."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    miss_band_pct_low: float = Field(ge=0, le=100)
    # 101 = sentinel upper bound for the terminal half-open band [x, 101) — allows 100% exactly.
    miss_band_pct_high: float = Field(ge=0, le=101)
    remedy_type: Literal["credit", "termination_right", "both"]
    remedy_value: float | None  # required; explicit null for termination_right-only bands
    notes: str

    @model_validator(mode="after")
    def _high_strictly_greater_than_low(self) -> "GraduatedRemedy":
        if self.miss_band_pct_high <= self.miss_band_pct_low:
            raise ValueError(
                f"miss_band_pct_high ({self.miss_band_pct_high}) must be > "
                f"miss_band_pct_low ({self.miss_band_pct_low})"
            )
        return self


class ClauseSpec(BaseModel):
    """One pattern-specimen clause loaded from YAML.

    audience is NOT a per-clause field — it lives only on ClausePackageEnvelope.
    Charter per-clause schema has additionalProperties:false — audience here
    would cause Gate 5 (jsonschema.validate) to fail.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    clause_id: str = Field(min_length=1)
    pattern_id: str = Field(pattern=r"^P[1-9][0-9]*(?:-Light)?$")
    title: str = Field(min_length=1)
    redline_or_baseline: str = Field(min_length=1)
    graduated_remedy_schedule: list[GraduatedRemedy]
    jurisdiction_notes: str

    @model_validator(mode="after")
    def _bands_sorted_contiguous_non_overlapping(self) -> "ClauseSpec":
        bands = self.graduated_remedy_schedule
        for i in range(len(bands) - 1):
            cur, nxt = bands[i], bands[i + 1]
            if cur.miss_band_pct_low >= nxt.miss_band_pct_low:
                raise ValueError(
                    f"graduated_remedy_schedule band {i} miss_band_pct_low "
                    f"({cur.miss_band_pct_low}) must be < band {i + 1} "
                    f"miss_band_pct_low ({nxt.miss_band_pct_low})"
                )
            if cur.miss_band_pct_high != nxt.miss_band_pct_low:
                raise ValueError(
                    f"graduated_remedy_schedule bands {i} and {i + 1} not contiguous: "
                    f"band {i}.miss_band_pct_high ({cur.miss_band_pct_high}) != "
                    f"band {i + 1}.miss_band_pct_low ({nxt.miss_band_pct_low}). "
                    f"Half-open [low, high) semantics require equality."
                )
        return self


class ClausePackageEnvelope(BaseModel):
    """Envelope wrapper. Field order mirrors Charter schema top-level properties.

    audience is LAST (after clauses) and is a fixed const "mixed".
    Pydantic model_dump(mode='json') preserves declaration order.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    engagement_id: str = Field(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
    )
    produced_at: str  # ISO 8601; validated in serialize_clause_package
    schema_version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    clauses: list[ClauseSpec]
    audience: Literal["mixed"] = "mixed"


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------


def _load_pattern_catalogue() -> set[str]:
    """Return set of valid pattern_ids from the shared pattern_catalogue.yaml."""
    data = yaml.safe_load(_PATTERN_CATALOGUE_PATH.read_text())
    return {p["pattern_id"] for p in data["patterns"]}


def load_specimen(path: Path, valid_ids: set[str] | None = None) -> ClauseSpec:
    """Load and Pydantic-validate one specimen YAML. Raises on schema violation."""
    raw = yaml.safe_load(path.read_text())
    clause = ClauseSpec.model_validate(raw)
    ids = valid_ids if valid_ids is not None else _load_pattern_catalogue()
    if clause.pattern_id not in ids:
        raise ValueError(
            f"unknown pattern_id: {clause.pattern_id} in {path.name}. "
            f"Valid ids: {sorted(ids)}"
        )
    return clause


def serialize_clause_package(
    specimen_paths: Iterable[Path],
    engagement_id: str,
    produced_at: str,
    schema_version: str = _CHARTER_CLAUSE_PACKAGE_SCHEMA_VERSION,
) -> dict:
    """Load N specimens, validate, build envelope, return model_dump(mode='json') dict.

    Preserves specimen order. Raises ValueError on duplicate clause_id.
    """
    try:
        datetime.fromisoformat(produced_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"produced_at is not valid ISO 8601: {produced_at!r}") from exc

    valid_ids = _load_pattern_catalogue()  # load once for all specimens
    clauses: list[ClauseSpec] = []
    seen_ids: set[str] = set()
    for path in specimen_paths:
        clause = load_specimen(path, valid_ids=valid_ids)
        if clause.clause_id in seen_ids:
            raise ValueError(f"duplicate clause_id: {clause.clause_id}")
        seen_ids.add(clause.clause_id)
        clauses.append(clause)

    envelope = ClausePackageEnvelope(
        engagement_id=engagement_id,
        produced_at=produced_at,
        schema_version=schema_version,
        clauses=clauses,
    )
    return envelope.model_dump(mode="json")


def emit_to_json(package: dict, output_path: Path) -> None:
    """Validate package against Charter schema (with format-checker for uuid/date-time)
    then write to disk as indented JSON."""
    import jsonschema

    schema = json.loads(_SCHEMA_PATH.read_text())
    jsonschema.validate(
        instance=package,
        schema=schema,
        cls=jsonschema.Draft7Validator,
        format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(package, indent=2))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serialize agentic-pricing YAML specimens into a clause-package.json."
    )
    parser.add_argument("--pattern-ids", nargs="+", required=True,
                        help="Pattern IDs to include, e.g. P3 P9 P15")
    parser.add_argument("--engagement-id", required=True,
                        help="UUID engagement identifier")
    parser.add_argument("--produced-at", required=True,
                        help="ISO 8601 timestamp, e.g. 2026-05-20T12:00:00Z")
    parser.add_argument("--output", required=True,
                        help="Output path for clause-package.json")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    paths = [_CLAUSE_LIBRARY_DIR / f"{pid}.yaml" for pid in args.pattern_ids]
    package = serialize_clause_package(
        paths,
        engagement_id=args.engagement_id,
        produced_at=args.produced_at,
    )
    emit_to_json(package, Path(args.output))
    print(f"Written: {args.output}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    main()
