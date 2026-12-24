# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""cleanup_missions.py — Repo health scan and archiver for mission-control.

Invariants sourced from ADR-008 §5 (malformed state definition).

CLI usage:
    python3 cleanup_missions.py --scan --cwd <path>
    python3 cleanup_missions.py --archive --cwd <path> --mission-ids mission-001,mission-002
    python3 cleanup_missions.py --archive --cwd <path> --mc-files SESSION-HANDOFF.md,RESUME.md
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

# ---------------------------------------------------------------------------
# Constants (ADR-008)
# ---------------------------------------------------------------------------

ABANDONED_THRESHOLD_DAYS: int = 7

VALID_STATUSES: set[str] = {"EXECUTING", "COMPLETE", "PAUSED", "FAILED"}

# Files prohibited in .mission-control/ (belong only in per-mission dirs)
PROHIBITED_MC_FILES: set[str] = {
    "execution-state.yaml",
    "MISSION-LEDGER.md",
    "dpo-anchors.yaml",
}
# discovery-*.yaml is also prohibited — checked by pattern in scan_mission_control

# Deprecated pre-v3.1.0 pre-flight.yaml keys
DEPRECATED_PREFLIGHT_FIELDS: set[str] = {"quick_mode", "execution_mode"}

# Transient files that are orphaned when no active mission exists
TRANSIENT_MC_FILES: set[str] = {"SESSION-HANDOFF.md", "RESUME.md"}

# Pattern for valid per-mission directory names
_MISSION_DIR_PATTERN = re.compile(r"^\.mission-\d{3}$")

# Regex patterns for MISSION-LEDGER.md fields
_STATUS_RE = re.compile(r"\*\*Status:\*\*\s*(\S+)", re.MULTILINE)
_GOAL_RE = re.compile(r"\*\*Goal:\*\*\s*(.+)", re.MULTILINE)

# DPO ordering invariants
_DA_RE = re.compile(r"devil'?s?\s+advocate", re.IGNORECASE)
_SUMMARY_RE = re.compile(r"mission\s+summary", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _read_ledger(mission_dir: Path) -> tuple[str | None, str | None, list[str]]:
    """Parse MISSION-LEDGER.md; return (status, goal, error_reasons)."""
    ledger = mission_dir / "MISSION-LEDGER.md"
    reasons: list[str] = []
    try:
        text = ledger.read_text()
    except FileNotFoundError:
        return None, None, ["MISSION-LEDGER.md is missing (condition 1)"]

    status_match = _STATUS_RE.search(text)
    goal_match = _GOAL_RE.search(text)

    status = status_match.group(1).strip() if status_match else None
    goal = goal_match.group(1).strip() if goal_match else None

    if status is None:
        reasons.append("**Status:** field missing from MISSION-LEDGER.md (condition 2)")
    elif status not in VALID_STATUSES:
        reasons.append(
            f"**Status:** value '{status}' is not valid — must be one of "
            f"{sorted(VALID_STATUSES)} (condition 3)"
        )
        status = None  # treat as unknown

    if goal is None:
        reasons.append("**Goal:** field missing from MISSION-LEDGER.md (condition 4)")

    return status, goal, reasons


def _read_discovery(mission_dir: Path) -> tuple[dict | None, list[str]]:
    """Find and parse discovery-*.yaml; return (data, error_reasons)."""
    discovery_path = next(mission_dir.glob("discovery-*.yaml"), None)
    if discovery_path is None:
        return None, []  # absence itself is not an error — caller decides

    try:
        with discovery_path.open() as f:
            data = yaml.safe_load(f)
    except Exception as exc:
        return None, [f"discovery YAML unreadable: {exc} (condition 6)"]

    if not isinstance(data, dict):
        return None, ["discovery YAML is not a mapping (condition 6)"]

    return data, []


def _validate_discovery_content(data: dict) -> list[str]:
    """Check discovery YAML structure per ADR-008 §5 conditions 6-9."""
    reasons: list[str] = []

    if "goal" not in data:
        reasons.append("discovery YAML missing 'goal' key (condition 6)")

    if "dpos" not in data:
        reasons.append("discovery YAML missing 'dpos' key (condition 6)")
        return reasons  # can't validate further without dpos

    dpos = data["dpos"]
    if not dpos:
        reasons.append("'dpos' list is empty (condition 7)")
        return reasons

    for i, dpo in enumerate(dpos):
        if not isinstance(dpo, dict):
            reasons.append(f"DPO[{i}] is not a mapping (condition 8)")
            continue
        if "id" not in dpo:
            reasons.append(f"DPO[{i}] missing 'id' field (condition 8)")
        if "objective" not in dpo:
            reasons.append(f"DPO[{i}] missing 'objective' field (condition 8)")

    # Conditions 9: DA second-to-last, Mission Summary last
    if len(dpos) >= 2:
        objectives = [
            d.get("objective", "") if isinstance(d, dict) else ""
            for d in dpos
        ]
        last_obj = objectives[-1]
        second_last_obj = objectives[-2]

        if not _SUMMARY_RE.search(last_obj):
            reasons.append(
                "Last DPO must be 'Mission Summary' — ordering invariant violated (condition 9)"
            )
        if not _DA_RE.search(second_last_obj):
            reasons.append(
                "Second-to-last DPO must be 'Devil's Advocate' — DA not second-to-last (condition 9)"
            )

    return reasons


def _past_discover_phase(mission_dir: Path) -> bool:
    """Return True if execution-state.yaml exists (signals past discover phase)."""
    try:
        (mission_dir / "execution-state.yaml").stat()
        return True
    except FileNotFoundError:
        return False


def _archive_dest(
    archive_root: Path,
    base_name: str,
    status_label: str,
    now: datetime,
) -> Path:
    """Compute a collision-free archive destination path."""
    date_str = now.strftime("%Y%m%d")
    dest = archive_root / f"{base_name}-{status_label}-{date_str}"
    if not dest.exists():
        return dest
    # Collision avoidance: append numeric suffix
    i = 1
    while True:
        candidate = archive_root / f"{base_name}-{status_label}-{date_str}-{i}"
        if not candidate.exists():
            return candidate
        i += 1


# ---------------------------------------------------------------------------
# classify_mission
# ---------------------------------------------------------------------------


def classify_mission(mission_dir: Path, now: datetime | None = None) -> dict[str, Any]:
    """Classify a .mission-NNN directory per ADR-008 §5.

    Returns a dict with keys:
        status: "active" | "abandoned" | "complete" | "malformed"
        goal: str | None
        malformed_reasons: list[str]
        archive_recommendation: "safe" | "review" | "skip"
    """
    if now is None:
        now = datetime.now(tz=timezone.utc)

    reasons: list[str] = []

    # Condition 10: directory name pattern
    if not _MISSION_DIR_PATTERN.match(mission_dir.name):
        reasons.append(
            f"Directory name '{mission_dir.name}' does not match .mission-NNN naming pattern (condition 10)"
        )

    ledger_status, goal, ledger_reasons = _read_ledger(mission_dir)
    reasons.extend(ledger_reasons)

    # Check discovery YAML
    discovery_data, discovery_errors = _read_discovery(mission_dir)
    reasons.extend(discovery_errors)

    # Condition 5: discovery YAML required if past discover phase
    if discovery_data is None and not discovery_errors:
        if _past_discover_phase(mission_dir):
            reasons.append(
                "discovery-*.yaml missing but execution-state.yaml present — "
                "discovery YAML required after discover phase (condition 5)"
            )
    elif discovery_data is not None:
        reasons.extend(_validate_discovery_content(discovery_data))

    if reasons:
        return {
            "status": "malformed",
            "goal": goal,
            "malformed_reasons": reasons,
            "archive_recommendation": "review",
        }

    # No structural errors — determine lifecycle status
    if ledger_status == "COMPLETE":
        return {
            "status": "complete",
            "goal": goal,
            "malformed_reasons": [],
            "archive_recommendation": "safe",
        }

    # EXECUTING or PAUSED — check staleness
    ledger_path = mission_dir / "MISSION-LEDGER.md"
    try:
        mtime = ledger_path.stat().st_mtime
    except FileNotFoundError:
        mtime = 0.0

    mtime_dt = datetime.fromtimestamp(mtime, tz=timezone.utc)
    age_days = (now - mtime_dt).total_seconds() / 86400

    if age_days > ABANDONED_THRESHOLD_DAYS:
        return {
            "status": "abandoned",
            "goal": goal,
            "malformed_reasons": [],
            "archive_recommendation": "safe",
        }

    return {
        "status": "active",
        "goal": goal,
        "malformed_reasons": [],
        "archive_recommendation": "skip",
    }


# ---------------------------------------------------------------------------
# scan_mission_control
# ---------------------------------------------------------------------------


def scan_mission_control(mc_dir: Path, has_active_mission: bool) -> dict[str, Any]:
    """Scan .mission-control/ for invariant violations.

    Returns a dict with keys:
        prohibited_files: list[str]
        deprecated_preflight_fields: list[str]
        orphaned_transient_files: list[str]
    """
    prohibited: list[str] = []
    deprecated: list[str] = []
    orphaned: list[str] = []

    if not mc_dir.exists():
        return {
            "prohibited_files": prohibited,
            "deprecated_preflight_fields": deprecated,
            "orphaned_transient_files": orphaned,
        }

    for child in mc_dir.iterdir():
        name = child.name

        # Prohibited exact-match files
        if name in PROHIBITED_MC_FILES:
            prohibited.append(name)
            continue

        # Prohibited discovery-*.yaml pattern
        if re.match(r"discovery-.*\.yaml$", name):
            prohibited.append(name)
            continue

        # Deprecated pre-flight.yaml fields
        if name == "pre-flight.yaml":
            try:
                with child.open() as f:
                    data = yaml.safe_load(f) or {}
                for field in DEPRECATED_PREFLIGHT_FIELDS:
                    if field in data:
                        deprecated.append(field)
            except Exception:
                pass
            continue

        # Orphaned transient files (only orphaned when no active mission)
        if name in TRANSIENT_MC_FILES and not has_active_mission:
            orphaned.append(name)

    return {
        "prohibited_files": prohibited,
        "deprecated_preflight_fields": deprecated,
        "orphaned_transient_files": orphaned,
    }


# ---------------------------------------------------------------------------
# scan_repo
# ---------------------------------------------------------------------------


def scan_repo(repo_root: Path, now: datetime | None = None) -> dict[str, Any]:
    """Scan a repository for all mission-control state.

    Returns a dict with keys:
        missions: list[dict]  — one entry per .mission-NNN dir
        mission_control: dict — scan_mission_control result
        summary: dict         — counts by status + total_archivable
    """
    if now is None:
        now = datetime.now(tz=timezone.utc)

    missions: list[dict] = []

    # Find all .mission-<digits> directories
    for child in sorted(repo_root.iterdir()):
        if not child.is_dir():
            continue
        name = child.name
        if not re.fullmatch(r"\.mission-\d+", name):
            continue  # not .mission-control, .mission-archive or .mission-tmp
        result = classify_mission(child, now=now)
        result["id"] = name.lstrip(".")  # e.g. "mission-001"
        result["path"] = str(child)
        missions.append(result)

    # Determine if any active mission exists (for transient file check)
    has_active = any(m["status"] == "active" for m in missions)

    mc_dir = repo_root / ".mission-control"
    mc_result = scan_mission_control(mc_dir, has_active_mission=has_active)

    # Build summary
    counts: dict[str, int] = {"complete": 0, "abandoned": 0, "active": 0, "malformed": 0}
    for m in missions:
        s = m["status"]
        counts[s] = counts.get(s, 0) + 1

    archivable = sum(
        1 for m in missions if m["archive_recommendation"] in ("safe", "review")
    )

    summary = {**counts, "total_archivable": archivable}

    return {
        "missions": missions,
        "mission_control": mc_result,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# archive_missions
# ---------------------------------------------------------------------------


def archive_missions(
    repo_root: Path,
    mission_ids: list[str],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Archive one or more .mission-NNN directories.

    Args:
        repo_root: Repository root containing .mission-NNN dirs.
        mission_ids: List like ["mission-001", "mission-002"].
        now: Override current time (for deterministic tests).

    Returns:
        {"archived": [...], "errors": [...]}
    """
    if now is None:
        now = datetime.now(tz=timezone.utc)

    archive_root = repo_root / ".mission-archive"
    archive_root.mkdir(exist_ok=True)
    archived: list[dict] = []
    errors: list[dict] = []

    for mid in mission_ids:
        mission_dir = repo_root / f".{mid}"
        classification = classify_mission(mission_dir, now=now)

        if classification["status"] == "active":
            errors.append({
                "id": mid,
                "reason": "Mission is active — archive requires user confirmation",
            })
            continue

        status_label = classification["status"]  # complete / abandoned / malformed
        dest = _archive_dest(archive_root, f".{mid}", status_label, now)

        try:
            shutil.copytree(mission_dir, dest)
            shutil.rmtree(mission_dir)
            archived.append({"id": mid, "destination": str(dest), "status": status_label})
        except Exception as exc:
            errors.append({"id": mid, "reason": str(exc)})

    return {"archived": archived, "errors": errors}


# ---------------------------------------------------------------------------
# archive_mission_control_files
# ---------------------------------------------------------------------------


def archive_mission_control_files(
    repo_root: Path,
    filenames: list[str],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Archive specific files from .mission-control/ into .mission-archive/.

    All files in one call share the same timestamped backup directory.

    Args:
        repo_root: Repository root.
        filenames: Filenames within .mission-control/ to archive.
        now: Override current time.

    Returns:
        {"archived": [...], "errors": [...]}
    """
    if now is None:
        now = datetime.now(tz=timezone.utc)

    mc_dir = repo_root / ".mission-control"
    archive_root = repo_root / ".mission-archive"

    # All files in this call share one collision-safe backup dir
    backup_dir = _archive_dest(archive_root, ".mission-control-backup", "files", now)
    archive_root.mkdir(exist_ok=True)
    backup_dir.mkdir(exist_ok=True)

    archived: list[dict] = []
    errors: list[dict] = []

    for filename in filenames:
        src = mc_dir / filename
        dest = backup_dir / filename
        try:
            shutil.copy2(src, dest)
            src.unlink()
            archived.append({"filename": filename, "destination": str(dest)})
        except FileNotFoundError:
            errors.append({"filename": filename, "reason": f"{filename} does not exist in .mission-control/"})
        except Exception as exc:
            errors.append({"filename": filename, "reason": str(exc)})

    return {"archived": archived, "errors": errors}


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="mission-control repo health scanner and archiver")
    parser.add_argument("--cwd", default=".", help="Repository root to scan")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scan", action="store_true", help="Scan repo and print JSON report")
    mode.add_argument("--archive", action="store_true", help="Archive specified missions or mc files")
    parser.add_argument("--mission-ids", help="Comma-separated mission IDs to archive, e.g. mission-001,mission-002")
    parser.add_argument("--mc-files", help="Comma-separated .mission-control filenames to archive")
    args = parser.parse_args()

    repo_root = Path(args.cwd).resolve()

    if args.scan:
        result = scan_repo(repo_root)
        print(json.dumps(result, indent=2))
    elif args.archive:
        if args.mission_ids:
            ids = [mid.strip() for mid in args.mission_ids.split(",")]
            result = archive_missions(repo_root, ids)
            print(json.dumps(result, indent=2))
        elif args.mc_files:
            files = [f.strip() for f in args.mc_files.split(",")]
            result = archive_mission_control_files(repo_root, files)
            print(json.dumps(result, indent=2))
        else:
            print("--archive requires --mission-ids or --mc-files", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    main()
