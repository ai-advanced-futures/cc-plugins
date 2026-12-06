# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""workflow_staging.py — the per-stage staging file for dynamic Workflow-stage
delegation.

ADR-062, spec section 9.2. One file per DPO per stage, written once and
atomically, at `{mission_dir}/workflow-staging/dpo-{N}/{stage}.json`. Never a
field on `dpo-lifecycle-state.json` (init_state rebuilds that file at step 10)
and never a shared mission-level ledger (two DPOs in one wave would race on
the same file).

Bare imports only: `import atomic_write`, `import schema_version`,
`import time_utils` — never `from lib.X import Y` outside a try/except
ImportError (test_lib_import_convention.py).
"""
from __future__ import annotations

import glob
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import atomic_write
import schema_version
import time_utils

# {mission_dir} is the mission directory path the caller passes in — absolute
# when the caller has an absolute mission_dir, mission-relative when it does
# not. Section 9.2.
STAGING_PATH_TEMPLATE = "{mission_dir}/workflow-staging/dpo-{dpo_index}/{stage}.json"

# {mission_dir_name} is the mission-relative `.mission-NNN` directory name,
# never an absolute path (section 9.3 correction).
STAGING_ALLOWLIST_TEMPLATE = "{mission_dir_name}/workflow-staging/dpo-*/*.json"

_DPO_STAGE_RE = re.compile(r"dpo-(\d+)/([^/]+)\.json$")


@dataclass(frozen=True)
class StageDecision:
    schema_version: str
    strategy: str
    recorded_at: str
    reason: str | None = None
    spent: bool = False
    result: dict | None = None
    consumed_at: str | None = None


def _staging_path(mission_dir, dpo_index, stage) -> Path:
    return Path(
        STAGING_PATH_TEMPLATE.format(
            mission_dir=str(mission_dir), dpo_index=dpo_index, stage=stage
        )
    )


def record_decision(
    mission_dir,
    *,
    dpo_index,
    stage,
    strategy: str,
    reason: str | None = None,
    spent: bool = False,
    result: dict | None = None,
) -> None:
    """Write the per-stage staging file once, atomically.

    Raises FileExistsError if a decision has already been recorded for this
    DPO and stage — section 9.2 says the file is written once.
    """
    path = _staging_path(mission_dir, dpo_index, stage)
    if path.exists():
        raise FileExistsError(f"staging decision already recorded at {path}")

    record: dict[str, Any] = {
        "schema_version": schema_version.CURRENT_SCHEMA_VERSION,
        "strategy": strategy,
        "spent": spent,
        "consumed_at": None,
        "recorded_at": time_utils.utc_now_iso(),
    }
    if reason is not None:
        record["reason"] = reason
    if result is not None or strategy == "workflow":
        # A `workflow` record carries the key even when the value is null. The
        # prose branches on "`result` is null", and an ABSENT key is a
        # different question from a null one — a model can resolve the two
        # either way, and the branch decides whether a billed run counts as
        # this stage's output.
        record["result"] = result

    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write.atomic_write_json(path, record)


def finalize_decision(
    mission_dir,
    *,
    dpo_index,
    stage,
    strategy: str,
    reason: str | None = None,
    spent: bool | None = None,
    result: dict | None = None,
    consumed_at: str | None = None,
) -> None:
    """Complete a record that `record_decision` already staged.

    `record_decision` is write-once on purpose: the step-6 write happens BEFORE
    the `Workflow` call so a crash after billing is never mistaken for a stage
    that never ran. But the flow prescribes a second write (the result, or the
    oversized verdict) and a third (`consumed_at`), and the module offered no
    way to make them. Without this, step 9 either raised FileExistsError and
    left `result: null` standing, or the model bypassed the module with a raw
    `Write` and lost the atomicity the module exists to provide.

    `recorded_at` is carried forward unchanged: it marks when the stage was
    staged — the moment it became billable — not when the record was completed.
    Fields left as None keep their staged values, so finalizing consumption
    does not drop the result being consumed.
    """
    path = _staging_path(mission_dir, dpo_index, stage)
    if not path.exists():
        raise FileNotFoundError(
            f"nothing staged at {path}; finalize completes a record that "
            f"record_decision wrote before the call"
        )

    record = json.loads(path.read_text())
    if record.get("strategy") == "declined" and strategy != "declined":
        # The decline guarantee — a stage the user declined is never re-offered
        # — rested on nobody calling this on a declined record. This is the only
        # write path that can rewrite a decision, so it says so itself.
        raise ValueError(
            f"refusing to finalize a `declined` record to {strategy!r} at {path}"
        )
    record["schema_version"] = schema_version.CURRENT_SCHEMA_VERSION
    record["strategy"] = strategy
    if reason is not None:
        record["reason"] = reason
    if spent is not None:
        record["spent"] = spent
    if result is not None:
        record["result"] = result
    if consumed_at is not None:
        record["consumed_at"] = consumed_at

    atomic_write.atomic_write_json(path, record)


def read_stage_decision(mission_dir, dpo_index, stage) -> StageDecision | None:
    """Read the staging file for one DPO/stage, or None if absent."""
    path = _staging_path(mission_dir, dpo_index, stage)
    if not path.exists():
        return None
    record = json.loads(path.read_text())
    return StageDecision(
        schema_version=record["schema_version"],
        strategy=record["strategy"],
        recorded_at=record["recorded_at"],
        reason=record.get("reason"),
        spent=record.get("spent", False),
        result=record.get("result"),
        consumed_at=record.get("consumed_at"),
    )


EXIT_LEDGER_UNREADABLE = 4


class LedgerUnreadable(Exception):
    """A staging file exists but could not be read as a decision record.

    Its own type, deliberately. An unreadable file is NOT "no prior decision":
    the staging files are model-written, so a truncated or mangled one is
    reachable, and treating it as absent re-offers DECLINED stages and re-bills
    stages that already ran. The read fails CLOSED — same rule the probe
    follows when it cannot report a size.
    """


# The keys the ledger's readers actually use, and their defaults. ONE list:
# it was three — a six-key tuple, three `setdefault` calls, and four keys
# re-spelled in `__main__` — and no two agreed. `result` is deliberately
# absent: see `scan_ledger`. `schema_version` and `recorded_at` are absent too,
# because no reader of this dict touches them and carrying them would put bytes
# in the main session to be discarded one function later.
_LEDGER_DEFAULTS = {"strategy": None, "spent": False, "reason": None, "consumed_at": None}


def _project(record: dict) -> dict:
    """Reduce a staging record to what a ledger reader needs."""
    return {k: record.get(k, default) for k, default in _LEDGER_DEFAULTS.items()}


def scan_ledger(mission_dir) -> dict[tuple[int, str], dict]:
    """Glob `{mission_dir}/workflow-staging/dpo-*/*.json` and return a dict
    keyed by (dpo_index, stage) -> the PROJECTED decision record.

    Projected, not whole. This read happens in the main session, once per wave,
    and `record_decision` writes the script's entire result into the file — up
    to the 32 KB ceiling, about 1.45x that on disk once `atomic_write_json`
    indents it. Returning the record whole put four billed stages' payloads
    back into the session on every later wave, including waves after the
    per-mission budget is spent, while spec section 7.1 stated the read as
    "one enum value per recorded DPO/stage" and section 14.1 had no row for it.

    Every reader of this dict uses `strategy` and `spent` only. The consumer
    that genuinely needs the payload calls `read_stage_decision`, which runs in
    the DPO's own context rather than the main session's.

    An absent `workflow-staging/` directory is not an error — it returns an
    empty dict, meaning no prior decision for any stage.
    """
    pattern = str(Path(str(mission_dir)) / "workflow-staging" / "dpo-*" / "*.json")
    ledger: dict[tuple[int, str], dict] = {}
    for match in glob.glob(pattern):
        m = _DPO_STAGE_RE.search(match.replace(os.sep, "/"))
        if not m:
            continue
        dpo_index = int(m.group(1))
        stage = m.group(2)
        try:
            with open(match) as f:
                record = json.load(f)
        except (OSError, ValueError) as exc:  # ValueError covers JSONDecodeError
            raise LedgerUnreadable(f"{match}: {exc}") from exc
        if not isinstance(record, dict):
            raise LedgerUnreadable(
                f"{match}: expected a decision record, got {type(record).__name__}"
            )
        ledger[(dpo_index, stage)] = _project(record)
    return ledger


def coverage_gate_passes(decision: StageDecision | None) -> bool:
    """True only for a recorded `workflow` decision — declined, disqualified
    and no-decision-at-all all fail the coverage gate.
    """
    return decision is not None and decision.strategy == "workflow"


def should_consume(decision: StageDecision | None) -> bool:
    """True only for an unconsumed `workflow` decision that carries a payload.

    Three terms, matching `agents/dpo-worker.md` Step 0b, which is the gate
    that actually runs. The `result is not None` term was missing, so a
    record with `strategy: workflow`, `consumed_at: null` and `result: null`
    answered True where the prose says take the normal path from Step 1.

    That record is not a corner case. `commands/execute.md` step 6 writes
    exactly it before the `Workflow(` call, so a crash between billing and
    step 9 stays distinguishable — a billed run that produced nothing.
    Consuming it would report a completed stage with no findings after a full
    fan-out.

    Step 0's `coverage_gate_passes` deliberately does NOT check the result:
    a billed-but-empty run was still delegated, so it must not fall back to
    `plugin_skills_to_invoke`. The two gates ask different questions.
    """
    return (
        decision is not None
        and decision.strategy == "workflow"
        and decision.consumed_at is None
        and decision.result is not None
    )


if __name__ == "__main__":
    # The door `commands/execute.md` step 1.6 uses. The probe is reached through
    # `Bash` so the work list's bytes never enter the session; the ledger needs
    # the same treatment for the same reason, and without this block the only
    # way to learn what is recorded was to `Read` every staging file.
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True, help="mission directory")
    ns = parser.parse_args()

    # `_project` is the only place the key set and its defaults live; spreading
    # the entry keeps this from becoming a second copy that drifts.
    if not Path(ns.ledger).is_dir():
        # More reachable than the corrupt-file case: this path is substituted on
        # every call, so an unsubstituted `{mission_dir}` or the wrong root
        # globbed to nothing and exited 0 — re-offering every DECLINED stage and
        # re-billing every stage that had already run. An absent
        # `workflow-staging/` INSIDE a real mission dir stays the empty case.
        print(json.dumps({
            "error": "mission_dir_not_found",
            "detail": f"{ns.ledger} is not a directory",
        }))
        raise SystemExit(EXIT_LEDGER_UNREADABLE)

    try:
        ledger = scan_ledger(ns.ledger)
    except LedgerUnreadable as exc:
        # Legible and non-zero. execute.md step 1.6 stops the wave on this —
        # an empty row set and a failed read must not look alike to the reader.
        print(json.dumps({"error": "ledger_unreadable", "detail": str(exc)}))
        raise SystemExit(EXIT_LEDGER_UNREADABLE) from exc

    rows = [
        {"dpo_index": dpo_index, "stage": stage, **entry}
        for (dpo_index, stage), entry in sorted(ledger.items())
    ]
    print(json.dumps(rows))
