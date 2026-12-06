"""DPO folder resolution — single source of truth per ADR-045.

Canonical form: dpo-N(-slug)?/  where slug is kebab-case [a-z0-9]+(-[a-z0-9]+)* (optional).
Legacy form:   dpoN-slug/       (rejected as of v3.23.0; migrate via
                                 scripts/migrate_dpo_folders.py).

This module is the SINGLE point where the canonical DPO directory pattern is
defined. All consumers (hook, lib helpers, migration script) must import from
here rather than duplicating the regex.
"""
from __future__ import annotations

import re
from pathlib import Path

# Matches anywhere in a path that has a .mission-NNN/ ancestor followed by a
# canonical dpo-N or dpo-N-slug/ directory. Used by the hook to extract DPO
# number from arbitrary write paths.
DPO_DIR_RE = re.compile(r".*/\.mission-\d{3}/dpo-(\d+)(?:-[a-z0-9]+(?:-[a-z0-9]+)*)?/")

# Strict folder name pattern (no leading path). Used by resolve_dpo_dir.
DPO_FOLDER_NAME_RE = re.compile(r"^dpo-(\d+)(?:-[a-z0-9]+(?:-[a-z0-9]+)*)?$")

# Strict kebab-case slug pattern — lockstep with dpo-descriptor.schema.yaml's
# `slug.pattern` field. Doc-contract test asserts both literally match (Phase C).
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# Stop-word list per spec §4.7 (literal — do not extend without spec update).
SLUG_STOP_WORDS = frozenset({
    "a", "an", "the", "of", "for", "to", "and", "or",
    "in", "on", "at", "with", "by", "from", "into",
})

_NON_SLUG_CHAR_RE = re.compile(r"[^a-z0-9 ]+")
_MAX_SLUG_LEN = 30


class DPOPathError(Exception):
    """Base for DPO-path resolution errors."""


class MultipleDPOFoldersError(DPOPathError):
    """Two or more folders match dpo-N(-slug)?/ for the same N in one mission dir.
    Violates ADR-045 invariant I-5."""


class DPONotFoundError(DPOPathError):
    """No folder matching dpo-N(-slug)?/ exists in mission dir."""


def extract_dpo_n_from_path(path: str) -> int | None:
    """Return DPO number embedded in path, or None if path is not a DPO write target.

    Used by enforce-lifecycle-state.sh to identify writes that may require lifecycle
    enforcement. Matches both canonical `dpo-N/` and canonical-suffix `dpo-N-slug/`;
    rejects legacy `dpoN-slug/` (no hyphen-before-digit) and `dpo_N/` (underscore).
    """
    m = DPO_DIR_RE.match(path)
    if not m:
        return None
    return int(m.group(1))


def resolve_dpo_dir(mission_dir: Path, dpo_n: int) -> Path:
    """Find the unique dpo-N(-slug)?/ folder for dpo_n in mission_dir.

    Raises DPONotFoundError if no folder exists (caller decides whether to bootstrap).
    Raises MultipleDPOFoldersError if multiple folders match (ADR-045 I-5 violation).

    A bare directory name match must be a directory (not a regular file).
    """
    mission_dir = Path(mission_dir)
    matches: list[Path] = []
    for entry in mission_dir.iterdir() if mission_dir.is_dir() else ():
        if not entry.is_dir():
            continue
        m = DPO_FOLDER_NAME_RE.match(entry.name)
        if m and int(m.group(1)) == dpo_n:
            matches.append(entry)
    if not matches:
        raise DPONotFoundError(
            f"No folder matching dpo-{dpo_n}(-slug)?/ in {mission_dir}"
        )
    if len(matches) > 1:
        joined = ", ".join(str(p) for p in matches)
        raise MultipleDPOFoldersError(
            f"Multiple folders for dpo-{dpo_n} in {mission_dir}: {joined}. "
            f"Manual resolution required: rename or delete one."
        )
    return matches[0]


def canonical_dpo_dir(mission_dir: Path, dpo_n: int, slug: str | None = None) -> Path:
    """Construct the canonical path for a NEW DPO folder. Does NOT check existence.

    - Returns mission_dir/dpo-N/ if slug is None or empty.
    - Returns mission_dir/dpo-N-slug/ if slug is provided.
    - Slug must match SLUG_PATTERN (strict kebab-case: lowercase alphanumeric
      segments joined by single dashes; no leading/trailing dash; no consecutive
      dashes). The strict pattern matches the YAML schema in
      dpo-descriptor.schema.yaml — one validation rule, two enforcement points.
    - Slug length must be <= 30 chars, matching the schema maxLength constraint.
    - Raises ValueError on invalid slug.
    """
    mission_dir = Path(mission_dir)
    if not slug:
        return mission_dir / f"dpo-{dpo_n}"
    if not SLUG_PATTERN.match(slug):
        raise ValueError(
            f"slug {slug!r} is not kebab-case "
            f"(must match {SLUG_PATTERN.pattern!r})"
        )
    if len(slug) > 30:
        raise ValueError(
            f"slug {slug!r} exceeds 30-char limit "
            f"(matches dpo-descriptor.schema.yaml maxLength constraint)"
        )
    return mission_dir / f"dpo-{dpo_n}-{slug}"


def derive_slug_from_objective(objective: str) -> str | None:
    """Auto-derive a kebab-case slug from a DPO objective per spec §4.7 algorithm.

    Algorithm:
    1. Lowercase.
    2. Strip non-[a-z0-9 ] characters.
    3. Split on whitespace.
    4. Drop stop words.
    5. Take first N tokens until joined-with-dash length <= 30.
    6. Ensure no trailing dash.
    7. Validate against SLUG_PATTERN; drop trailing tokens until it matches; if
       empty, return None.

    Returns the slug or None if no valid slug can be derived.
    Caller: planner-side Python (writes execution-state.yaml DPO descriptors).
    """
    if not objective:
        return None
    s = objective.lower()
    s = _NON_SLUG_CHAR_RE.sub(" ", s)
    tokens = [t for t in s.split() if t and t not in SLUG_STOP_WORDS]
    while tokens:
        candidate = "-".join(tokens)
        if len(candidate) <= _MAX_SLUG_LEN and SLUG_PATTERN.match(candidate):
            return candidate
        tokens.pop()
    return None
