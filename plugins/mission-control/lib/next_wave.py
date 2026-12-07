# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""The next wave of a mission (ADR-071, decision 9).

usage: uv run --quiet "<plugin root>/lib/next_wave.py" next --plan <plan file> --mission-dir <mission folder> [--resume]
       uv run --quiet "<plugin root>/lib/next_wave.py" run-anyway --plan <plan file> --mission-dir <mission folder> [--dpo N]...

`next` reads the plan's `dpos` and the folder of each DPO, and prints one JSON object:

  wave     the ids to dispatch now, in plan order
  blocked  the DPOs that cannot run: [{"id", "waits_for", "reason"}]
  stalled  true when `wave` is empty and a DPO is blocked: the session must act
  summary  the id of the Mission Summary DPO, or null
  done     true when nothing is left to run and nothing is stalled

The rules, which `next_wave` holds:

- DPO N has ended when its folder holds `completion_flags/dpo{N}.done`. No folder: not ended.
  It has ended well when its folder holds no `rejected.json` and no `escalated.json`.
- A DPO runs when it has not ended and each DPO in its `depends_on` has ended well. The key
  is read by `plan_entry.depends_on`: the older spelling `dependencies`, and an item such as
  "DPO 1 (requires …)", give a `WARN:` line.
- A remediation DPO names the DPO it repairs in `remediates` and does not depend on it. The
  latest remediation DPO of DPO A decides for A: the DPOs that depend on A wait for it, and
  count A as ended well when it has ended well.
- `run-anyway` records the person's choice to go on past each DPO that holds the others back:
  a stuck DPO, and a DPO that others wait for and that is not blocked itself. It writes
  `run-anyway.json` in the folder of each, and prints their ids. Each DPO that depends on one
  of them then counts it as ended well, so the same cause stops no later wave. `--dpo N`,
  which can come more than once, limits the choice to those DPOs. It never goes past the
  Mission Summary DPO: when only a stuck summary blocks, it gives an `ERROR:` line. It refuses
  a DPO that is not in the plan.
- A DPO that was dispatched (`dpos.<N>.lifecycle_dispatch_verified` in `execution-state.yaml`)
  and has no completion flag is stuck. It joins no wave and is blocked, "no completion flag".
  With `--resume`, for the first call of a resumed session, such a DPO was interrupted and not
  stuck: it runs again. `next-wave-resumed.json` in the mission folder lists each DPO that
  `--resume` excused, and a later `--resume` does not excuse it again.
- The Mission Summary DPO is never blocked and does not wait on its `depends_on`. It is the
  wave only when each other DPO has ended and no DPO is blocked. `find_summary` is its one
  finder: the entry whose `objective` holds "Mission Summary", else whose `name` or `title`
  does, else the summary the planner injects (`source: standard_injection` and the name that
  `gate-protocol.yaml` gives it). When none matches in a plan of more than one DPO, `next`
  prints a `WARN:` line.

Exit 0 with the JSON object. Exit 1 with one `ERROR:` line for data it cannot read, for
example two folders for one DPO. Exit 2 for wrong arguments.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dpo_path_resolver import DPONotFoundError, DPOPathError, canonical_dpo_dir, resolve_dpo_dir  # noqa: E402
from dpo_plan_validator import _SUMMARY_PATTERN as SUMMARY_PATTERN  # noqa: E402
from plan_entry import depends_on  # noqa: E402

BAD_END_FILES = ("rejected.json", "escalated.json")
RUN_ANYWAY_FILE = "run-anyway.json"
RESUMED_FILE = "next-wave-resumed.json"
DISPATCHED_FIELD = "lifecycle_dispatch_verified"
NO_FLAG = "no completion flag"


def _number(value):
    """An id as a number. An all-digit string is one, as `dpo_descriptor.py` reads it."""
    return int(value) if isinstance(value, str) and value.isdigit() else value


def injected_summary_name() -> str | None:
    """The name of the summary DPO that the planner injects: the `always` entry of
    `standard_dpo_injections` in `gate-protocol.yaml`."""
    import yaml  # noqa: PLC0415

    protocol = Path(__file__).resolve().parent.parent / "gate-protocol.yaml"
    try:
        entries = (yaml.safe_load(protocol.read_text(encoding="utf-8")) or {}).get("standard_dpo_injections") or []
    except (OSError, yaml.YAMLError):
        return None
    names = [e.get("name") for e in entries if isinstance(e, dict) and str(e.get("trigger", "")).startswith("always")]
    return names[0] if len(names) == 1 else None


def find_summary(dpos) -> tuple:
    """(the id of the Mission Summary DPO or None, a warning or None). The last entry whose
    `objective` holds the words; else whose `name` or `title` does; else the injected summary."""
    entries = [(_number(d.get("id")), d) for d in dpos]

    def last(test):
        found = [i for i, d in entries if test(d)]
        return found[-1] if found else None

    injected = injected_summary_name()
    for test in (lambda d: SUMMARY_PATTERN.search(str(d.get("objective") or "")),
                 lambda d: any(SUMMARY_PATTERN.search(str(d.get(k) or "")) for k in ("name", "title")),
                 lambda d: injected is not None and d.get("source") == "standard_injection"
                 and str(d.get("name") or d.get("title") or "").strip().lower() == injected.lower()):
        found = last(test)
        if found is not None:
            return found, None
    if len(entries) > 1:
        return None, ('no Mission Summary DPO: no entry has "Mission Summary" in its `objective`, `name` or '
                      '`title`, and none is the summary the planner injects; no DPO is held back to run last')
    return None, None


def next_wave(dpos, ended, ended_well, dispatched=(), run_anyway=(), excused=()) -> dict:
    """The next wave, from the plan entries and what is known of each DPO. Reads no file.

    `excused`: dispatched DPOs with no flag that were interrupted, not stuck."""
    dispatched = set(dispatched) - set(excused)
    entries = {_number(d.get("id")): d for d in dpos}
    summary = find_summary(dpos)[0]
    others = [i for i in entries if i != summary]
    stuck = {i for i in entries if i in dispatched and i not in ended}
    latest = {}  # the DPO a remediation DPO repairs -> its latest remediation DPO
    for i in others:
        repaired = _number(entries[i].get("remediates"))
        if repaired is not None and repaired != i:
            latest[repaired] = i

    def outcome(i):
        """(how DPO i counts for a DPO that depends on it, the DPO that decides)."""
        seen = set()
        while i not in run_anyway and i in latest and i not in seen:
            seen.add(i)
            i = latest[i]
        if i in run_anyway or (i in ended and i in ended_well):
            return "well", i
        if i in ended or i in stuck or i not in entries:
            return "bad", i
        return "pending", i

    def deps(i):
        return depends_on(entries[i])[0]

    can_run: set = set()  # can run now, or later with no help

    def met(dep):
        state, decider = outcome(dep)
        return state == "well" or (state == "pending" and decider in can_run)

    grew = True
    while grew:
        grew = False
        for i in others:
            if i not in ended and i not in stuck and i not in can_run and all(met(d) for d in deps(i)):
                can_run.add(i)
                grew = True

    wave = [i for i in others if i in can_run and all(outcome(d)[0] == "well" for d in deps(i))]
    blocked = []
    for i in others:
        if i in ended or i in can_run or (i in stuck and i in run_anyway):
            continue
        waits_for = [] if i in stuck else [d for d in deps(i) if not met(d)]
        reason = NO_FLAG if i in stuck else "waits for DPO " + ", ".join(map(str, waits_for))
        blocked.append({"id": i, "waits_for": waits_for, "reason": reason})
    summary_open = summary is not None and summary not in ended
    if summary_open and summary in stuck:
        blocked.append({"id": summary, "waits_for": [], "reason": NO_FLAG})
    elif summary_open and not wave and not blocked:
        wave = [summary]
    stalled = not wave and bool(blocked) and (summary is None or summary_open)
    return {"wave": wave, "blocked": blocked, "stalled": stalled, "summary": summary,
            "done": not wave and not stalled}


def _load(path: Path):
    import yaml  # noqa: PLC0415

    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise ValueError(f"cannot read {path}: {' '.join(str(e).split())}") from e


def read_mission(plan: Path, mission_dir: Path) -> tuple:
    """(dpos, ended, ended_well, dispatched, run_anyway), from the plan and the mission folder."""
    data = _load(plan)
    dpos = data.get("dpos") if isinstance(data, dict) else None
    if not isinstance(dpos, list) or not all(isinstance(d, dict) for d in dpos):
        raise ValueError(f"{plan} has no `dpos` list of entries")
    ids = [_number(d.get("id")) for d in dpos]
    if not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
        raise ValueError(f"{plan} has a DPO whose `id` is not a whole number")
    ended, ended_well, run_anyway = set(), set(), set()
    for n in sorted(set(ids) | {x for d in dpos for x in depends_on(d)[0]}):
        try:
            folder = resolve_dpo_dir(mission_dir, n)
        except DPONotFoundError:
            continue  # the DPO has not started
        if (folder / RUN_ANYWAY_FILE).is_file():
            run_anyway.add(n)
        if (folder / "completion_flags" / f"dpo{n}.done").is_file():
            ended.add(n)
            if not any((folder / name).exists() for name in BAD_END_FILES):
                ended_well.add(n)
    dispatched = set()
    state_path = mission_dir / "execution-state.yaml"
    state = _load(state_path) if state_path.is_file() else None
    state_dpos = state.get("dpos") if isinstance(state, dict) else None
    if isinstance(state_dpos, dict):
        state_dpos = [{"id": key, **value} for key, value in state_dpos.items() if isinstance(value, dict)]
    for entry in state_dpos or []:
        if isinstance(entry, dict) and entry.get(DISPATCHED_FIELD):
            dispatched.add(_number(str(entry.get("id"))))
    return dpos, ended, ended_well, dispatched, run_anyway


def excuse_once(mission_dir: Path, dispatched: set, ended: set) -> set:
    """The dispatched DPOs with no flag that `--resume` treats as interrupted: those not in
    `next-wave-resumed.json` yet. Adds them to the file. A file that cannot be read counts as
    empty, with one `WARN:` line."""
    path = mission_dir / RESUMED_FILE
    before = set()
    if path.is_file():
        try:
            listed = json.loads(path.read_text(encoding="utf-8")).get("dpos", [])
            if not isinstance(listed, list) or not all(isinstance(n, int) for n in listed):
                raise ValueError("`dpos` is not a list of ids")
            before = set(listed)
        except (ValueError, AttributeError, OSError) as e:
            print(f"WARN: {path} cannot be read ({' '.join(str(e).split())}); it counts as empty", file=sys.stderr)
    excused = (dispatched - ended) - before
    path.write_text(json.dumps({"dpos": sorted(before | excused)}) + "\n", encoding="utf-8")
    return excused


def causes(result: dict) -> list:
    """The DPOs that hold the blocked ones back: each stuck DPO, and each DPO that another
    waits for and that is not blocked itself. In a dependency cycle, each DPO of the cycle.
    Never the Mission Summary DPO: it cannot be passed over, so a stuck one stays stuck."""
    blocked = {b["id"] for b in result["blocked"]}
    stuck = [b["id"] for b in result["blocked"] if b["reason"] == NO_FLAG]
    named = [d for b in result["blocked"] for d in b["waits_for"]]
    found = set(stuck + ([d for d in named if d not in blocked] or named))
    return sorted(found - {result["summary"]})


def chosen(result: dict, plan_ids: set, passed: set, named: list | None) -> list:
    """The DPOs to go past: each cause, or the named ones. Raises ValueError for a DPO that is
    not in the plan, and for a named DPO that does not hold another back."""
    found = causes(result)
    for n in named or []:
        if n in plan_ids and n not in found and n not in passed:
            raise ValueError(f"DPO {n} does not hold another DPO back; the DPOs that do: {found}")
    picked = [n for n in found if n in named] if named else found
    for n in [*(named or []), *picked]:
        if n not in plan_ids:
            raise ValueError(f"DPO {n} is not in the plan, so no choice can go past it: correct the plan")
    return picked


def record_run_anyway(mission_dir: Path, ids: list) -> None:
    for n in ids:
        try:
            folder = resolve_dpo_dir(mission_dir, n)
        except DPONotFoundError:
            folder = canonical_dpo_dir(mission_dir, n)
            folder.mkdir(parents=True)
        (folder / RUN_ANYWAY_FILE).write_text(
            json.dumps({"chosen_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}) + "\n",
            encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    nxt = sub.add_parser("next", help="print the next wave")
    nxt.add_argument("--plan", required=True, type=Path)
    nxt.add_argument("--mission-dir", required=True, type=Path)
    nxt.add_argument("--resume", action="store_true", help="the first call of a resumed session")
    anyway = sub.add_parser("run-anyway", help="record the choice to go on past what blocks the mission")
    anyway.add_argument("--plan", required=True, type=Path)
    anyway.add_argument("--mission-dir", required=True, type=Path)
    anyway.add_argument("--dpo", type=int, action="append", help="go past this DPO only; can repeat")
    args = parser.parse_args(argv)
    try:
        state = read_mission(args.plan, args.mission_dir)
        excused = excuse_once(args.mission_dir, state[3], state[1]) if getattr(args, "resume", False) else ()
        result = next_wave(*state, excused=excused)
        for warning in (w for d in state[0] for w in depends_on(d)[1]):
            print(f"WARN: {warning}", file=sys.stderr)
        if args.command == "next":
            no_summary = find_summary(state[0])[1]
            if no_summary:
                print(f"WARN: {no_summary}", file=sys.stderr)
            print(json.dumps(result))
        else:
            picked = chosen(result, {_number(d.get("id")) for d in state[0]}, state[4], args.dpo)
            summary = result["summary"]
            if not picked and {"id": summary, "waits_for": [], "reason": NO_FLAG} in result["blocked"]:
                raise ValueError(f"the Mission Summary DPO {summary} is stuck ({NO_FLAG}), and run-anyway "
                                 "cannot go past it: re-dispatch it by the Re-dispatch Protocol")
            record_run_anyway(args.mission_dir, picked)
            print(json.dumps({"ok": True, "dpos": picked}))
    except (ValueError, OSError, DPOPathError) as e:
        print(f"ERROR: {' '.join(str(e).split())}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
