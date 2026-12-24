# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
JTBD session state management — file-based I/O for orchestrator pattern.

Keeps orchestrator context window lean by persisting all phase data to disk.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

PHASE_NAMES = {
    1: "1_job_identification",
    2: "2_job_decomposition",
    3: "3_need_generation",
    4: "4_effort_quantification",
    5: "5_survey_design",
    6: "6_opportunity_scoring",
    7: "7_evc_calculation",
    8: "8_segmentation",
    9: "9_wtp_validation",
    10: "10_output_generation",
}


NEW_ROOT = ".jtbd-market-discovery"
RESULT_NAME = "result.json"  # the result file of a run, in its session folder (STORY-113)
OLD_ROOT = ".jtbd"
FINAL_PHASE = PHASE_NAMES[10]


def get_default_session_dir() -> Path:
    """Return .jtbd-market-discovery/{timestamp} relative to cwd."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return Path(NEW_ROOT) / ts


def create_session(
    session_dir: Path, run_id: str | None = None, case: str | None = None
) -> dict:
    """Create a new session state and write state.json."""
    session_dir = Path(session_dir)
    session_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "session_id": session_dir.name,
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "case": case,
        "current_phase": 0,
        "phases": {
            name: {"status": "pending"}
            for name in PHASE_NAMES.values()
        },
    }
    _write_state(state, session_dir)
    return state


def _started_at(state: dict) -> datetime | None:
    """Parse started_at ("+00:00" or "Z"); None when it is absent or unreadable."""
    raw = state.get("started_at")
    if not isinstance(raw, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _newest_plain_session(root: Path, needs: tuple[str, ...] = ()) -> Path | None:
    """Newest person's session in `root` (no run_id and no case) that holds each file in
    `needs`, by started_at; never by folder name. A session with a case is a coach run's."""
    best: tuple[datetime, Path] | None = None
    if not root.is_dir():
        return None
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        try:
            state = load_session(folder)
        except RuntimeError:
            continue
        if state is None or state.get("run_id") is not None or state.get("case") is not None:
            continue
        if not all((folder / name).is_file() for name in needs):
            continue
        started = _started_at(state)
        if started is not None and (best is None or started > best[0]):
            best = (started, folder)
    return best[1] if best else None


def latest_session_dir(base: Path = Path(".")) -> Path | None:
    """Newest person's session (no run_id, no case): under NEW_ROOT first, then OLD_ROOT."""
    base = Path(base)
    return _newest_plain_session(base / NEW_ROOT) or _newest_plain_session(base / OLD_ROOT)


def finished_session_dir(base: Path = Path(".")) -> Path | None:
    """Newest session without a run_id whose discover run wrote p7.json and p8.json."""
    base = Path(base)
    needs = ("p7.json", "p8.json")
    return _newest_plain_session(base / NEW_ROOT, needs) or _newest_plain_session(base / OLD_ROOT, needs)


def new_wtp_folder(base: Path = Path(".")) -> Path:
    """A new, empty folder for a person's wtp-check run. It has no state.json, so no session
    lookup ever resumes it."""
    stem = Path(base) / NEW_ROOT / ("wtp-check-" + get_default_session_dir().name)
    folder, n = stem, 1
    while folder.exists():
        n += 1
        folder = stem.with_name("%s-%d" % (stem.name, n))
    folder.mkdir(parents=True)
    return folder


def _is_unfinished(session_dir: Path) -> bool:
    state = load_session(session_dir)
    return (
        state is not None
        and (state.get("phases") or {}).get(FINAL_PHASE, {}).get("status") != "complete"
    )


def select_session_dir(base: Path, run_id: str | None, case: str | None = None) -> Path:
    """Pick the session for this run. `base` is the git root of the run's working directory.

    With a run_id: base/NEW_ROOT/<run_id>, created when absent and reused only when its
    state.json holds the same run_id. It never returns another session.
    Without one: the latest person's session (no run_id, no case) when it is unfinished,
    else a new one under NEW_ROOT. It never resumes a session that has a case.
    """
    base = Path(base)
    if run_id is None:
        latest = latest_session_dir(base)
        if latest is not None and _is_unfinished(latest):
            return latest
        folder = base / get_default_session_dir()
        create_session(folder)
        return folder
    if not run_id or run_id in (".", "..") or "/" in run_id or "\\" in run_id:
        raise ValueError(f"run_id {run_id!r} is not a folder name")
    folder = base / NEW_ROOT / run_id
    state = load_session(folder)
    if state is None:
        create_session(folder, run_id, case)
    elif state.get("run_id") != run_id:
        raise ValueError(
            f"{folder} belongs to run_id {state.get('run_id')!r}, not {run_id!r}"
        )
    return folder


def load_session(session_dir: Path) -> dict | None:
    """Load existing state.json or return None."""
    path = Path(session_dir) / "state.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Corrupt state.json in {session_dir}: {e}") from e


def mark_phase_complete(phase: int, session_dir: Path) -> None:
    """Mark phase as complete and advance current_phase."""
    if phase not in PHASE_NAMES:
        raise ValueError(f"Invalid phase: {phase}. Must be 1-10.")
    session_dir = Path(session_dir)
    state = load_session(session_dir)
    if state is None:
        raise RuntimeError(f"No session state found in {session_dir}")
    phase_key = PHASE_NAMES[phase]
    state["phases"][phase_key]["status"] = "complete"
    state["phases"][phase_key]["completed_at"] = datetime.now(timezone.utc).isoformat()
    state["current_phase"] = min(phase + 1, 10)
    _write_state(state, session_dir)


def is_phase_complete(phase: int, session_dir: Path) -> bool:
    """Return True if phase is marked complete."""
    if phase not in PHASE_NAMES:
        raise ValueError(f"Invalid phase: {phase}. Must be 1-10.")
    state = load_session(Path(session_dir))
    if state is None:
        return False
    return state["phases"][PHASE_NAMES[phase]]["status"] == "complete"


def replace_text(path: Path, text: str) -> None:
    """Write the text to a new file beside `path`, then move it to `path`. After an error, `path` is as it was."""
    path = Path(path)
    part = path.with_name(f"{path.name}.{secrets.token_hex(8)}.part")
    handle = open(part, "x", encoding="utf-8")  # "x": always a new file, with the permissions of a normal new file
    try:
        with handle:
            handle.write(text)
        part.replace(path)
    except BaseException:
        part.unlink(missing_ok=True)  # only the file of this call
        raise


def write_phase_output(phase: int, data: dict, session_dir: Path) -> None:
    """Write phase output to pN.json (atomic write)."""
    if phase not in PHASE_NAMES:
        raise ValueError(f"Invalid phase: {phase}. Must be 1-10.")
    replace_text(Path(session_dir) / f"p{phase}.json", json.dumps(data, indent=2))


def read_phase_output(phase: int, session_dir: Path) -> dict | None:
    """Read phase output from pN.json or return None."""
    if phase not in PHASE_NAMES:
        raise ValueError(f"Invalid phase: {phase}. Must be 1-10.")
    path = Path(session_dir) / f"p{phase}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _write_state(state: dict, session_dir: Path) -> None:
    replace_text(Path(session_dir) / "state.json", json.dumps(state, indent=2))


def merge_needs(session_dir: Path, batches: int = 4) -> int:
    """Merge p3-batch-1.json to p3-batch-<batches>.json into p3.json. Returns the number of needs.

    The needs keep their order: batch 1 first. Each need gets the id N001, N002, and so on; the id
    that the batch gave goes to `source_id`. Raises ValueError for a missing or bad batch file.
    """
    session_dir = Path(session_dir)
    needs: list[dict] = []
    for number in range(1, batches + 1):
        path = session_dir / f"p3-batch-{number}.json"
        if not path.is_file():
            raise ValueError(f"{path.name} not found in {session_dir}")
        try:
            batch = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            raise ValueError(f"{path.name} is not JSON: {err}") from err
        items = batch.get("needs") if isinstance(batch, dict) else None
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError(f"{path.name} has no list of needs")
        needs.extend(items)
    merged = []
    for index, item in enumerate(needs, start=1):
        merged.append({"need_id": f"N{index:03d}", "source_id": item.get("need_id"),
                       **{k: v for k, v in item.items() if k != "need_id"}})
    p1 = read_phase_output(1, session_dir) or {}
    data = {"job": p1.get("job_statement"), "validation": p1.get("validation"),
            "total_needs": len(merged), "needs": merged}
    write_phase_output(3, {k: v for k, v in data.items() if v is not None}, session_dir)
    return len(merged)


# The 4 costs of p4.json. Each one is calculated, so no change names it.
COSTS = ("effort_baseline.labor_cost_per_execution", "error_baseline.error_cost_per_execution",
         "total_cost_per_execution", "annual_cost_per_customer")
RISK_COST = "risk_baseline.risk_cost_per_execution"
FREQUENCY_WORDS = {"daily": 365, "weekly": 52, "monthly": 12, "quarterly": 4, "multiple times per day": None}
# A new value at one of these paths sets `<path>_source` to "person".
SOURCED = ("effort_baseline.hourly_rate", "error_baseline.cost_per_error")
# A number or a text that copies a calculated cost under a name of the helper.
_COPY = re.compile(r"annual_|cost_breakdown|total_cost|labor_cost|error_cost|person_hours|\w+_formula$")
_RATE = re.compile(r"(\w+_)?hourly_rate")
_CHANGE = re.compile(r"([+*-]?)(\d+(?:\.\d+)?)")


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _at(data, path: str):
    """The value at a path with dots, or None. A part of digits is an index in a list."""
    for part in path.split("."):
        if isinstance(data, list):
            data = data[int(part)] if part.isdigit() and int(part) < len(data) else None
        else:
            data = data.get(part) if isinstance(data, dict) else None
    return data


def _put(data: dict, path: str, value) -> None:
    parent, _, key = path.rpartition(".")
    holder = _at(data, parent) if parent else data
    holder[int(key) if isinstance(holder, list) else key] = value


def _tidy(value: float, digits: int = 4) -> int | float:
    value = round(value, digits)
    return int(value) if value == int(value) else value


def _remove_keys(node, match, path: str = "") -> list[str]:
    """Remove each key for which match(path, key) is true, at each depth. Returns the paths."""
    gone = []
    if isinstance(node, dict):
        for key in list(node):
            here = f"{path}.{key}" if path else key
            if match(here, key):
                del node[key]
                gone.append(here)
            else:
                gone += _remove_keys(node[key], match, here)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            gone += _remove_keys(item, match, f"{path}.{index}")
    return gone


def _numbers(node) -> list[float]:
    """The numbers of a map or of a list of maps of minutes."""
    if isinstance(node, dict):
        node = list(node.values())
    return [n for item in node for n in (_numbers(item) if isinstance(item, (dict, list)) else [item]) if _is_number(n)]


def _costs(data: dict) -> tuple:
    """The 4 costs of COSTS, calculated from the estimates of p4.json."""
    risk = _at(data, RISK_COST)
    labor = _tidy(data["time_baseline"]["total_minutes"] / 60 * data["effort_baseline"]["hourly_rate"])
    error = _tidy(data["error_baseline"]["error_rate_percent"] / 100 * data["error_baseline"]["cost_per_error"])
    total = _tidy(labor + error + (risk if _is_number(risk) else 0))
    return labor, error, total, _tidy(total * data["frequency"]["numeric"], 2)


def refine_p4(session_dir: Path, changes: list[str]) -> list[str]:
    """Apply the changes of the person to p4.json. Returns the lines to print.

    A change is `path=value`. The value is a number (`90`), or a change of the old number (`+4`, `-4`, `*2`).
    `frequency.value` takes a word of FREQUENCY_WORDS. The changes apply in their order. Only the named
    estimates change. The 4 costs and the parts of the breakdown are calculated again. Raises ValueError,
    with no write, for a bad file, an unknown path, a calculated path or a bad value.
    """
    try:
        data = read_phase_output(4, session_dir)
    except json.JSONDecodeError as err:
        raise ValueError(f"p4.json is not JSON: {err}") from err
    if not isinstance(data, dict):
        raise ValueError(f"p4.json not found in {session_dir}")
    needed = ("time_baseline.total_minutes", "effort_baseline.hourly_rate", "error_baseline.error_rate_percent",
              "error_baseline.cost_per_error", "frequency.numeric")
    missing = [path for path in needed if not _is_number(_at(data, path))]
    if missing:
        raise ValueError(f"p4.json has no number at {', '.join(missing)}")
    old = json.loads(json.dumps(data))
    named: list[str] = []
    for change in changes:
        path, sign, value = change.partition("=")
        path, value = path.strip(), value.strip()
        if not sign or not path or not value:
            raise ValueError(f"{change!r} is not path=value")
        if path in COSTS or _COPY.match(path.rpartition(".")[2]):
            raise ValueError(f"{path} is a calculated cost: change the estimate behind it")
        if path == "frequency.value":
            word = value.lower()
            if word not in FREQUENCY_WORDS:
                raise ValueError(f"frequency.value takes one of: {', '.join(FREQUENCY_WORDS)}; "
                                 "for another frequency, set frequency.numeric")
            data["frequency"]["value"] = word
            if FREQUENCY_WORDS[word]:
                data["frequency"]["numeric"] = FREQUENCY_WORDS[word]
        else:
            before = _at(data, path)
            if not _is_number(before):
                raise ValueError(f"p4.json has no number at {path}")
            match = _CHANGE.fullmatch(value)
            if not match:
                raise ValueError(f"{value!r} is not a number, +number, -number or *number")
            number = float(match[2])
            after = {"": number, "+": before + number, "-": before - number, "*": before * number}[match[1]]
            if after < 0 or (path in ("time_baseline.total_minutes", "frequency.numeric") and after == 0):
                raise ValueError(f"{path} cannot be {_tidy(after)}")
            if path.endswith("_percent") and after > 100:
                raise ValueError(f"{path} cannot be more than 100")
            _put(data, path, _tidy(after))
            if path.startswith("time_baseline.breakdown."):
                parts = data["time_baseline"]["breakdown"]
                data["time_baseline"]["total_minutes"] = _tidy(sum(_numbers(parts)))
            elif path == "time_baseline.total_minutes" and isinstance(data["time_baseline"].get("breakdown"), dict):
                ratio = after / before if before else 0
                parts = data["time_baseline"]["breakdown"]
                if ratio and all(_is_number(n) for n in parts.values()):
                    for key in parts:
                        parts[key] = _tidy(parts[key] * ratio)
            elif path == "frequency.numeric":
                data["frequency"]["value"] = f"{_tidy(after)} times per year"
        if path not in named:
            named.append(path)
        if path in SOURCED:
            _put(data, f"{path}_source", "person")

    removed = []
    if _at(old, "effort_baseline.hourly_rate") != _at(data, "effort_baseline.hourly_rate"):
        removed += _remove_keys(data["effort_baseline"],
                                lambda path, key: path.count(".") > 1 and bool(_RATE.fullmatch(key)), "effort_baseline")
    minutes, old_minutes = data["time_baseline"]["total_minutes"], old["time_baseline"]["total_minutes"]
    if minutes != old_minutes:
        for key, part in list(data["time_baseline"].items()):
            if key != "breakdown" and isinstance(part, (dict, list)) and _numbers(part):
                was = sum(_numbers(old["time_baseline"][key]))
                if abs(was - old_minutes) < 0.01 and abs(sum(_numbers(part)) - minutes) >= 0.01:
                    del data["time_baseline"][key]
                    removed.append(f"time_baseline.{key}")
    removed += _remove_keys(data, lambda path, key: path not in COSTS and bool(_COPY.match(key)))

    probability, event = _at(data, "risk_baseline.probability_percent"), _at(data, "risk_baseline.cost_per_event")
    if _is_number(probability) and _is_number(event) and {"risk_baseline.probability_percent",
                                                          "risk_baseline.cost_per_event"} & set(named):
        _put(data, RISK_COST, _tidy(probability / 100 * event))
    for path, value in zip(COSTS, _costs(data)):
        _put(data, path, value)
    warnings = [f"warning {path}: the file had {_at(old, path)}, but its own estimates gave {value} before this change"
                for path, value in zip(COSTS, _costs(old))
                if _is_number(_at(old, path)) and abs(_at(old, path) - value) > max(0.01, value * 0.005)]

    log = data.setdefault("checkpoint_changes", [])
    shown = named + [p for p in ("time_baseline.total_minutes", "frequency.value", "frequency.numeric", RISK_COST)
                     if p not in named and _at(old, p) != _at(data, p)]
    log += [{"path": p, "before": _at(old, p), "after": _at(data, p)} for p in shown]
    write_phase_output(4, data, session_dir)
    return ([f"changed {p}: {_at(old, p)} -> {_at(data, p)}" for p in shown]
            + [f"calculated {p}: {_at(old, p)} -> {_at(data, p)}" for p in COSTS]
            + [f"removed {p}: a copy that is out of date" for p in removed] + warnings)


def _load_result_name():
    """The module result_name.py beside this file (a byte copy in each producer plugin)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("result_name", Path(__file__).with_name("result_name.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class NameTaken(Exception):
    """The result file name of a run with a run_id exists already."""


def place_result(draft_path: Path, base: Path, session_dir: Path | None = None) -> Path:
    """Set run.finished_at to the UTC time now and write the result file. Returns the path.

    With a session folder, the file is `result.json` in it. When the folder holds that file, the next file is
    `result-2.json`, then `result-3.json`, and so on (a resumed run). No name is refused.
    With no session folder (a halt), the file goes to base/.jtbd-market-discovery/, with the name that
    result_name.py gives. When the draft is in that folder, the draft goes away, so the halt file is the only file.

    Raises ValueError for a bad draft, and NameTaken for a halt file when the name is taken and the run has a run_id.
    A halt of a run without a run_id gets -2, -3, and so on before .json. A file is never overwritten.
    """
    try:
        draft = json.loads(Path(draft_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise ValueError(f"cannot read the draft: {err}") from err
    run = draft.get("run") if isinstance(draft, dict) else None
    if not isinstance(run, dict) or not isinstance(run.get("subject"), str) or not run["subject"]:
        raise ValueError("the draft needs run.subject")
    if not isinstance(draft.get("command"), str) or not draft["command"]:
        raise ValueError("the draft needs command")
    run["finished_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    run_id = run.get("run_id") or None
    text = json.dumps(draft, indent=2) + "\n"
    if session_dir is not None:
        folder = Path(session_dir)
        if not folder.is_dir():
            raise ValueError(f"the session folder {folder.name} is not a folder")
        names = (RESULT_NAME if n == 1 else f"result-{n}.json" for n in itertools.count(1))
    else:
        name = _load_result_name().result_name(run["finished_at"], draft["command"], run["subject"], run_id)
        folder = Path(base) / NEW_ROOT
        folder.mkdir(parents=True, exist_ok=True)
        stem = name[: -len(".json")]
        names = (name if n == 1 else f"{stem}-{n}.json" for n in itertools.count(1))
    for target_name in names:
        target = folder / target_name
        try:
            with open(target, "x", encoding="utf-8") as handle:  # "x": never overwrite
                handle.write(text)
            break
        except FileExistsError:
            if session_dir is None and run_id:
                raise NameTaken(f"{target.name} exists, and run_id {run_id!r} is set") from None
    if session_dir is None and Path(draft_path).resolve().parent == folder.resolve():
        Path(draft_path).unlink()
    return target.resolve()


def main(argv: list[str] | None = None) -> int:
    """`select --base <git root> [--run-id X] [--case Y]`: print the absolute session_dir.
    `latest --base <git root>`: print the newest session without a run_id; exit 1 when none.
    `finished --base <git root>`: print the newest session without a run_id that holds p7.json
    and p8.json; exit 1 when none.
    `wtp-folder --base <git root>`: make and print a new folder for a person's wtp-check run.
    `now`: print the UTC time to the second, as `YYYY-MM-DDTHH:MM:SSZ`.
    `merge-needs --session-dir <dir> [--batches 4]`: merge p3-batch-1.json to p3-batch-N.json into
    p3.json with the ids N001, N002, ...; print `needs=<n>`. Exit 1 for a missing or bad batch file.
    `refine-p4 --session-dir <dir> --set path=value [--set ...]`: change only the named estimates of p4.json,
    calculate its costs again, and print each change. Exit 1, with no write, for a bad file or a bad change.
    `place-result --draft <file> --base <git root> [--session-dir <dir>]`: set run.finished_at to now
    and write the result file, then print its path. With `--session-dir` the file is `result.json` in
    that folder (`result-2.json`, `result-3.json` when the name is taken). Without it (a halt) the file
    goes into `.jtbd-market-discovery/` and a draft in that folder goes away. Exit 0 placed, 1 bad draft,
    3 name taken (a halt file of a run with a run_id). Each command: exit 2 for wrong use or an unknown caller folder."""
    parser = argparse.ArgumentParser(prog="jtbd_state.py")
    sub = parser.add_subparsers(dest="command", required=True)
    pick = sub.add_parser("select", help="print the session folder for this run")
    pick.add_argument("--base", required=True, type=Path)
    pick.add_argument("--run-id", default=None)
    pick.add_argument("--case", default=None)
    newest = sub.add_parser("latest", help="print the newest session without a run_id")
    newest.add_argument("--base", required=True, type=Path)
    done = sub.add_parser("finished", help="print the newest session with p7.json and p8.json")
    done.add_argument("--base", required=True, type=Path)
    own = sub.add_parser("wtp-folder", help="make a new folder for a person's wtp-check run")
    own.add_argument("--base", required=True, type=Path)
    sub.add_parser("now", help="print the UTC time to the second")
    merge = sub.add_parser("merge-needs", help="merge the p3 batch files into p3.json")
    merge.add_argument("--session-dir", required=True, type=Path)
    merge.add_argument("--batches", type=int, default=4)
    refine = sub.add_parser("refine-p4", help="change the named estimates of p4.json and calculate its costs again")
    refine.add_argument("--session-dir", required=True, type=Path)
    refine.add_argument("--set", required=True, action="append", dest="changes", metavar="PATH=VALUE")
    place = sub.add_parser("place-result", help="name and write the result file of a run")
    place.add_argument("--draft", required=True, type=Path)
    place.add_argument("--base", required=True, type=Path)
    place.add_argument("--session-dir", default=None, type=Path)
    args = parser.parse_args(argv)
    if args.command == "merge-needs":
        try:
            print(f"needs={merge_needs(args.session_dir, args.batches)}")
        except ValueError as err:
            print(f"jtbd_state.py: {err}", file=sys.stderr)
            return 1
        return 0
    if args.command == "refine-p4":
        try:
            print("\n".join(refine_p4(args.session_dir, args.changes)))
        except ValueError as err:
            print(f"jtbd_state.py: {err}", file=sys.stderr)
            return 1
        return 0
    if args.command == "place-result":
        try:
            print(place_result(args.draft, args.base, args.session_dir))
        except NameTaken as err:
            print(f"jtbd_state.py: {err}", file=sys.stderr)
            return 3
        except ValueError as err:
            print(f"jtbd_state.py: {err}", file=sys.stderr)
            return 1
        return 0
    if args.command == "now":
        print(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        return 0
    if args.command == "finished":
        folder = finished_session_dir(args.base)
        if folder is None:
            print(f"jtbd_state.py: no finished session under {args.base}", file=sys.stderr)
            return 1
        print(folder.resolve())
        return 0
    if args.command == "wtp-folder":
        print(new_wtp_folder(args.base).resolve())
        return 0
    if args.command == "latest":
        folder = latest_session_dir(args.base)
        if folder is None:
            print(f"jtbd_state.py: no session under {args.base}", file=sys.stderr)
            return 1
        print(folder.resolve())
        return 0
    try:
        folder = select_session_dir(args.base, args.run_id, args.case)
    except ValueError as err:
        print(f"jtbd_state.py: {err}", file=sys.stderr)
        return 1
    print(folder.resolve())
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    sys.path.append(str(Path(__file__).resolve().parent))  # Python with -I does not look in this folder
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
