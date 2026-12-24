#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Migrate legacy dpoN-slug/ folders to canonical-suffix dpo-N-slug/.

Usage:
  uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/migrate_dpo_folders.py" \
      <repo_root> [--dry-run] [--mission MISSION_NNN] [--yes] [--rollback] \
      [--slug-override 'dpoN=slug' ...]

Per ADR-045 §Migration.

EXCLUSION: dpoN-sim/ folders are ACTIVE production cache convention (used by
lib/sim_agent_dispatcher, precondition_check, synthesizer_dispatcher,
and hook_dpo_gate's legacy fallback). They are
NOT legacy artifacts and MUST NOT be renamed. find_legacy_folders excludes
them; the existing fence test tests/integration/test_dpo_directory_naming.py
already excludes -sim via negative lookahead, and this migration respects
the same boundary.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

PLUGIN_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_DIR / "lib"))
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from dpo_path_resolver import SLUG_PATTERN  # type: ignore  # noqa: E402

LEGACY_RE = re.compile(r"^dpo(\d+)-([A-Za-z0-9][A-Za-z0-9-]*)$")
CANONICAL_RE = re.compile(r"^dpo-(\d+)(?:-([a-z0-9]+(?:-[a-z0-9]+)*))?$")
MISSION_RE = re.compile(r"^\.mission-(\d{3})$")
LEDGER_NAME = ".migration-3.23.0.json"
TARGET_SCHEMA_VERSION = "3.23.0"


def find_missions(repo_root: Path) -> list[Path]:
    return sorted(p for p in repo_root.iterdir() if p.is_dir() and MISSION_RE.match(p.name))


def find_legacy_folders(mission: Path) -> list[tuple[int, str, Path]]:
    """Return (dpo_n, legacy_slug, path) tuples. Excludes dpoN-sim/ (active cache)."""
    out = []
    for entry in mission.iterdir():
        if not entry.is_dir():
            continue
        m = LEGACY_RE.match(entry.name)
        if not m:
            continue
        if m.group(2) == "sim":
            continue
        out.append((int(m.group(1)), m.group(2), entry))
    return out


def find_canonical_folders_for(mission: Path, dpo_n: int) -> list[Path]:
    out = []
    for entry in mission.iterdir():
        if not entry.is_dir():
            continue
        m = CANONICAL_RE.match(entry.name)
        if m and int(m.group(1)) == dpo_n:
            out.append(entry)
    return out


def normalize_slug_or_none(raw: str) -> str | None:
    """Return slug if already valid kebab-case; return None if not.

    Per spec: no auto-normalize. The raw slug from the legacy folder name must
    already be valid kebab-case ([a-z0-9]+(-[a-z0-9]+)*). Mixed-case or
    uppercase slugs are rejected — caller must supply --slug-override.
    """
    if SLUG_PATTERN.match(raw):
        return raw
    return None


def parse_overrides(overrides: list[str]) -> dict[int, str]:
    out: dict[int, str] = {}
    for o in overrides or []:
        if "=" not in o:
            raise SystemExit(f"--slug-override must be 'dpoN=slug', got {o!r}")
        key, slug = o.split("=", 1)
        m = re.match(r"^dpo(\d+)$", key)
        if not m:
            raise SystemExit(f"--slug-override key must be 'dpoN', got {key!r}")
        if not SLUG_PATTERN.match(slug):
            raise SystemExit(f"--slug-override slug {slug!r} is not kebab-case")
        out[int(m.group(1))] = slug
    return out


def plan_for_mission(mission: Path, overrides: dict[int, str]) -> list[dict]:
    plan = []
    for dpo_n, raw_slug, src in find_legacy_folders(mission):
        canonical = find_canonical_folders_for(mission, dpo_n)
        if canonical:
            raise SystemExit(
                f"CONFLICT in {mission}: legacy {src.name}/ AND canonical "
                f"{canonical[0].name}/ both exist for dpo {dpo_n}. "
                f"Manual resolution required: rename or delete one."
            )
        slug: str | None
        if dpo_n in overrides:
            slug = overrides[dpo_n]
        else:
            slug = normalize_slug_or_none(raw_slug)
            if slug is None:
                raise SystemExit(
                    f"INVALID SLUG: legacy folder {src.name}/ contains slug "
                    f"{raw_slug!r} which is not kebab-case after lowercasing. "
                    f"Use --slug-override 'dpo{dpo_n}=<valid-slug>' to override."
                )
        target_name = f"dpo-{dpo_n}-{slug}"
        plan.append({
            "dpo_n": dpo_n,
            "from": src.name,
            "to": target_name,
            "slug": slug,
        })
    return plan


def apply_plan(mission: Path, plan: list[dict], dry_run: bool) -> None:
    if not plan:
        print(f"{mission.name}: no legacy folders — already migrated or no work needed.")
        return
    if dry_run:
        print(f"{mission.name} (DRY RUN):")
        for op in plan:
            print(f"  RENAME {op['from']}/ → {op['to']}/")
        return

    for op in plan:
        (mission / op["from"]).rename(mission / op["to"])
        print(f"  RENAMED {op['from']}/ → {op['to']}/")

    es_path = mission / "execution-state.yaml"
    if es_path.exists():
        es = yaml.safe_load(es_path.read_text()) or {}
        for op in plan:
            for d in es.get("dpo_assessments", []):
                if d.get("dpo_id") == op["dpo_n"]:
                    d["slug"] = op["slug"]
        es["schema_version"] = TARGET_SCHEMA_VERSION
        es_path.write_text(yaml.safe_dump(es, sort_keys=False))
        print(f"  UPDATED execution-state.yaml: schema_version={TARGET_SCHEMA_VERSION} + slugs injected into dpo_assessments")

    ledger = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "renames": [{"from": op["from"], "to": op["to"]} for op in plan],
        "rollback_command": (f'uv run --quiet --directory "{PLUGIN_DIR}" "{PLUGIN_DIR}/scripts/migrate_dpo_folders.py" '
                             "<repo_root> --rollback"),
    }
    (mission / LEDGER_NAME).write_text(json.dumps(ledger, indent=2))
    print(f"  WROTE ledger {LEDGER_NAME}")


def rollback_mission(mission: Path) -> None:
    ledger_path = mission / LEDGER_NAME
    if not ledger_path.exists():
        print(f"{mission.name}: no migration ledger — nothing to rollback.")
        return
    ledger = json.loads(ledger_path.read_text())
    for op in ledger["renames"]:
        src = mission / op["to"]
        if src.exists():
            src.rename(mission / op["from"])
            print(f"  REVERTED {op['to']}/ → {op['from']}/")
    ledger_path.unlink()
    print(f"  REMOVED ledger {LEDGER_NAME}")
    print("  NOTE: schema_version NOT reverted; manually edit execution-state.yaml if desired.")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("repo_root", type=Path)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--mission", help="restrict to MISSION_NNN")
    p.add_argument("--yes", action="store_true", help="skip per-mission confirmation")
    p.add_argument("--rollback", action="store_true")
    p.add_argument("--slug-override", action="append", default=[],
                   help="format: 'dpoN=slug' (repeatable)")
    args = p.parse_args()

    overrides = parse_overrides(args.slug_override)
    missions = find_missions(args.repo_root)
    if args.mission:
        missions = [m for m in missions if m.name == args.mission]

    for mission in missions:
        if args.rollback:
            rollback_mission(mission)
            continue
        try:
            plan = plan_for_mission(mission, overrides)
        except SystemExit as e:
            print(str(e), file=sys.stderr)
            return 1
        apply_plan(mission, plan, dry_run=args.dry_run)

    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    raise SystemExit(main())
