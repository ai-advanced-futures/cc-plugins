"""The engine of the sofa Board (slice C of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`,
ADR-0024). It is the generic form of `build_board_data.py`, `slack_forms.py` and `check_page.py` of the Close Conductor
status board. The standard library only. `sofa-board` is the command line of this module.

It reads: the Plan roadmap (through `sofa_plan`), GitHub (`gh`), git and the state store (with `open_read` of
`sofa_store.py`). It writes the data file that the caller names, and
nothing else: no Plan write, no GitHub write, no change of the repository.

The pure part (`build_data`) takes the inputs as values, so a test runs it with made-up Plan and GitHub answers.
"""
from __future__ import annotations

import collections
import copy
import datetime as dt
import functools
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import sqlite3
import statistics

HERE = os.path.dirname(os.path.realpath(__file__))


def _load(name, file):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(HERE, file))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=1)
def store_code():
    """The module of `sofa-state`, loaded 1 time, so its limit of the `ps` time holds for the process of `sofa-board serve`."""
    return _load("sofa_state", "sofa-state")


sofa_board_forecast = _load("sofa_board_forecast", "sofa_board_forecast.py")
sofa_store = _load("sofa_store", "sofa_store.py")

CONFIG_PATH = ".claude/sofa-board.json"
SCHEMA_VERSION = 1
REQUEST_DAYS = 14   # a closed request stays on the board this many days
REQUEST_ROWS = 50   # at most this many request rows
PLAN_ID = re.compile(r"\bPLAN-(?:STORY|FEATURE|EPIC|MILESTONE|TASK)-\d+\b")
ISSUE_URL = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+$")
OFFSET = re.compile(r"^([+-])(\d{2}):(\d{2})$")
# the key form of claim_token in a JSON text, a JSON text in a JSON string, or a Python repr (PLAN-STORY-1053)
TOKEN_KEY_TEXT = re.compile(r'\\*["\']claim_token\\*["\']\s*:')
GUARD_MIN_CHARS = 4


class BoardError(Exception):
    """A stop with a message that holds no private value."""


# ---------------------------------------------------------------- the configuration

DEFAULTS: dict = {
    "schema_version": SCHEMA_VERSION,
    "title": None,
    "timezone": "+00:00",
    "history_days": 30,
    "source": {"requests_label": "sofa:request", "request_form": None, "e2e_pattern": None},
    "forecast": {"enabled": True, "min_done": 5, "implementers": [1, 2, 4], "weights": [1, 2, 3, 5],
                 "focus_story": None, "gated_milestones": {}, "after_milestone": {}, "outside": {},
                 "gate_opens_after_h": 72},
    "gates": {"file": None},
    "waiting": {"file": None},
    "refresh": {"server_s": 10, "artifact_min": 1},
}


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _is_num(x):
    return (isinstance(x, (int, float)) and not isinstance(x, bool)) and x == x and x not in (float("inf"), float("-inf"))


def _text(x):
    return isinstance(x, str) and x.strip() != ""


def _opt_text(x):
    return x is None or _text(x)


def _text_map(x):
    return isinstance(x, dict) and all(_text(k) and _text(v) for k, v in x.items())


def _num_list(x, integer=False):
    ok = _is_int if integer else _is_num
    return isinstance(x, list) and len(x) > 0 and all(ok(v) and v > 0 for v in x)


def _in_range(lo, hi):
    return lambda x: _is_int(x) and lo <= x <= hi


# key -> (test, what the value must be). The nested objects list their keys the same way.
SCHEMA = {
    "schema_version": (lambda x: x == SCHEMA_VERSION, "1"),
    "title": (_opt_text, "a text or null"),
    "timezone": (lambda x: isinstance(x, str) and bool(OFFSET.match(x)) and offset_of(x) is not None,
                 "an offset like -05:00"),
    "history_days": (_in_range(1, 3650), "a whole number from 1 to 3650"),
    "source": {"requests_label": (_opt_text, "a text or null"),
               "request_form": (lambda x: x is None or (isinstance(x, str) and x.startswith("https://")),
                                "an https URL or null"),
               "e2e_pattern": (lambda x: x is None or (_text(x) and "{n}" in x),
                               "a path pattern that holds {n} (the number of the story), or null")},
    "forecast": {"enabled": (lambda x: isinstance(x, bool), "true or false"),
                 "min_done": (_in_range(0, 100000), "a whole number from 0"),
                 "implementers": (lambda x: _num_list(x, True) and all(v <= 16 for v in x), "a list of whole numbers from 1 to 16"),
                 "weights": (_num_list, "a list of numbers above 0"),
                 "focus_story": (_opt_text, "a story id or null"),
                 "gated_milestones": (_text_map, "an object of milestone id to the reason in words"),
                 "after_milestone": (_text_map, "an object of milestone id to the milestone it follows"),
                 "outside": (_text_map, "an object of story id to the reason in words"),
                 "gate_opens_after_h": (_in_range(1, 8760), "a whole number of hours from 1 to 8760")},
    "gates": {"file": (_opt_text, "a path or null")},
    "waiting": {"file": (_opt_text, "a path or null")},
    "refresh": {"server_s": (_in_range(5, 3600), "a whole number of seconds from 5 to 3600"),
                "artifact_min": (_in_range(1, 1440), "a whole number of minutes from 1 to 1440")},
}


def offset_of(text):
    m = OFFSET.match(text or "")
    if not m:
        return None
    h, mi = int(m.group(2)), int(m.group(3))
    if h > 14 or mi > 59:
        return None
    return dt.timezone((1 if m.group(1) == "+" else -1) * dt.timedelta(hours=h, minutes=mi))


def _check_object(doc, schema, where, errors):
    for key in doc:
        if key not in schema:
            errors.append("%s: unknown key %r" % (where or "file", key))
    for key, rule in schema.items():
        if key not in doc:
            continue
        place = "%s.%s" % (where, key) if where else key
        if isinstance(rule, dict):
            if not isinstance(doc[key], dict):
                errors.append("%s: must be an object" % place)
            else:
                _check_object(doc[key], rule, place, errors)
        else:
            test, what = rule
            if not test(doc[key]):
                errors.append("%s: must be %s" % (place, what))


def parse_config(text):
    """The configuration from the text of the file, with the defaults filled in. Raises BoardError with each problem."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise BoardError("%s is not JSON" % CONFIG_PATH) from None
    if not isinstance(doc, dict):
        raise BoardError("%s must hold a JSON object" % CONFIG_PATH)
    errors = []
    _check_object(doc, SCHEMA, "", errors)
    if errors:
        raise BoardError("%s: %s" % (CONFIG_PATH, "; ".join(errors)))
    cfg = json.loads(json.dumps(DEFAULTS))
    for key, value in doc.items():
        if isinstance(value, dict) and isinstance(cfg[key], dict):
            cfg[key].update(value)
        else:
            cfg[key] = value
    return cfg


def read_config(root):
    """The configuration of the repository. With no file the Board is not set up: raise BoardError."""
    path = os.path.join(root, CONFIG_PATH)
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        raise BoardError("%s does not exist; run /sofa:setup (step 5.8), which asks the questions and writes it" % CONFIG_PATH) from None
    except OSError:
        raise BoardError("cannot read %s" % CONFIG_PATH) from None
    return parse_config(text)


def check_against_roadmap(cfg, items):
    """The ids that the file names must be in the roadmap. Returns the list of problems (empty: all good)."""
    ids = {}
    for i in items:
        ids.setdefault(i["fields"].get("type"), set()).add(i["id"])
    miles, stories = ids.get("Milestone", set()), ids.get("Story", set())
    fc, errors = cfg["forecast"], []
    for key in ("gated_milestones",):
        errors += ["forecast.%s: %r is not a milestone of the roadmap" % (key, m) for m in fc[key] if m not in miles]
    for m, pre in fc["after_milestone"].items():
        for x in (m, pre):
            if x not in miles:
                errors.append("forecast.after_milestone: %r is not a milestone of the roadmap" % x)
    errors += ["forecast.outside: %r is not a story of the roadmap" % s for s in fc["outside"] if s not in stories]
    if fc["focus_story"] and fc["focus_story"] not in stories:
        errors.append("forecast.focus_story: %r is not a story of the roadmap" % fc["focus_story"])
    return errors


def proposal(root, items, labels=(), form_exists=False, repo_url=None):
    """What `sofa-board init` proposes, from the roadmap and the repository. It is a config dict, not yet written."""
    name = os.path.basename(os.path.realpath(root)) or "Repository"
    cfg = {"schema_version": SCHEMA_VERSION, "title": "%s Board" % name, "timezone": "+00:00", "history_days": 30,
           "source": {"requests_label": "sofa:request" if "sofa:request" in labels else None,
                      "request_form": (repo_url + "/issues/new?template=factory-request.yml") if (form_exists and repo_url) else None,
                      "e2e_pattern": None},
           "forecast": {"enabled": True, "min_done": 5, "implementers": [1, 2, 4], "weights": [1, 2, 3, 5],
                        "focus_story": None, "gated_milestones": {}, "after_milestone": {}, "outside": {},
                        "gate_opens_after_h": 72},
           "gates": {"file": None}, "waiting": {"file": None}, "refresh": {"server_s": 10, "artifact_min": 1}}
    return cfg


def milestones_of(items):
    return sorted(({"id": i["id"], "title": i["fields"].get("title")} for i in items if i["fields"].get("type") == "Milestone"),
                  key=lambda m: m["id"])


# ---------------------------------------------------------------- the scrub (no login, no Slack form, no token, no `<`)

MEMBER_ID = r"[UW]0[0-9A-Z]{8,}"
_TAIL = r"(?:/(?:[^\s<>|()\[\]]*[^\s<>|()\[\].,;:!?'\"])?)?"
SLACK_URL = r"(?:(?:https?://)?(?:[A-Za-z0-9-]+\.)*slack\.com\b" + _TAIL + r"|slack://[^\s<>|()\[\]]*[^\s<>|()\[\].,;:!?'\"])"
SLACK_FORMS = (
    (re.compile(r"<" + SLACK_URL + r"\|([^<>]*)>", re.I), lambda m: m.group(1) or "(Slack link)"),
    (re.compile(r"<" + SLACK_URL + r">", re.I), lambda m: "(Slack link)"),
    (re.compile(r"\[([^\]]*)\]\(" + SLACK_URL + r"\)", re.I), lambda m: m.group(1) or "(Slack link)"),
    (re.compile(r"<@[UW][0-9A-Z]{8,}(?:\|[^<>]*)?>"), lambda m: "(Slack member)"),
    (re.compile(SLACK_URL, re.I), lambda m: "(Slack link)"),
    (re.compile(MEMBER_ID), lambda m: "(Slack member)"),
)
SLACK_CHECKS = (
    ("slack.com", re.compile(r"slack\.com", re.I)),
    ("slack://", re.compile(r"slack://", re.I)),
    ("a Slack member ID", re.compile(MEMBER_ID)),
)


def strip_text(text):
    for pattern, repl in SLACK_FORMS:
        text = pattern.sub(repl, text)
    return text


def slack_hits(text):
    return [name for name, pattern in SLACK_CHECKS if pattern.search(text)]


def strip_tokens(obj):
    """Remove each claim token."""
    if isinstance(obj, dict):
        return {k: strip_tokens(v) for k, v in obj.items() if k != "claim_token"}
    if isinstance(obj, list):
        return [strip_tokens(v) for v in obj]
    return obj


def strip_slack(obj):
    """Change each Slack link and member ID in the strings of OBJ. A dict key stays: the check finds an ID in a key."""
    if isinstance(obj, dict):
        return {k: strip_slack(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [strip_slack(v) for v in obj]
    if isinstance(obj, str):
        return strip_text(obj)
    return obj


def strings(x):
    """Each key and each string value of parsed JSON."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, str):
        yield x


def private_found(data, values):
    """The kinds of the private values that the strings of DATA hold (a letter case does not matter). No value leaves."""
    texts = [t.lower() for t in strings(data)]
    kinds = []
    for kind, value in values:
        v = value.lower()
        if len(v) >= GUARD_MIN_CHARS and any(v in t for t in texts) and kind not in kinds:
            kinds.append(kind)
    return kinds


def serialize(data):
    """The data file text: each `<` is its JSON escape, so the text never holds a tag."""
    return json.dumps(strip_slack(data), indent=1).replace("<", "\\u003c")


# ---------------------------------------------------------------- the data

def parse_ts(ts):
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def story_created(item, evs, now):
    """The create time of a story and its source (PLAN-STORY-993): the first `new` event, else
    `fields.generated.at` (not after NOW), else the first event with an action, else (None, "timeline-start")."""
    new = [e["at"] for e in evs if e["action"] == "new"]
    if new:
        return new[0], "plan-new"
    gen = (item["fields"].get("generated") or {}).get("at") if isinstance(item["fields"].get("generated"), dict) else None
    if isinstance(gen, str):
        try:
            if parse_ts(gen) <= now:
                return gen, "generated"
        except (ValueError, TypeError):
            pass
    if evs:
        return evs[0]["at"], "first-action"
    return None, "timeline-start"


def median_hours(deltas):
    h = [d.total_seconds() / 3600 for d in deltas]
    return round(statistics.median(h), 1) if h else None


TITLE = re.compile(r"^(\w+)(?:\(([^)]*)\))?!?:")


def pr_kind(pr):
    m = TITLE.match(pr["title"])
    typ, scope = (m.group(1), m.group(2)) if m else ("?", None)
    if scope == "scratch" or "never merged" in pr["title"] or "do not merge" in pr["title"]:
        return "scratch"
    if typ == "test":
        return "test"
    if typ == "docs" and scope == "spec":
        return "spec"
    if typ in ("feat", "fix", "refactor", "perf", "ci", "build"):
        return "code"
    return "other"


CLAIMED_STATES = ("claimed", "in_progress")
CODE_KINDS = ("code", "test")


def open_pr_moves(state, ev):
    """True when an open PR moves a story of this Plan state to In review."""
    if state in CLAIMED_STATES:
        return bool(ev["open"])
    return state == "ready" and any(row.get("k") in CODE_KINDS for row in ev["open"])


def story_column(state, ev):
    """The board column of a story from its Plan state and its PR evidence.

    The Plan state decides. An open PR moves a story to In review only from a state that work can be on: a claimed or
    in-progress story with any open PR, a ready story with an open code or test PR. A backlog, blocked or cancelled
    story stays in Backlog, and a blocked story is not in Ready.
    """
    if state in ("done", "released"):
        return "released" if state == "released" else "done"
    if state == "in_review" or open_pr_moves(state, ev):
        return "review"
    if state in CLAIMED_STATES and ev["merged_code"]:
        return "merged"
    if state in CLAIMED_STATES:
        return "implementing"
    if state == "ready":
        return "ready"
    return "backlog"


def id_pattern(kind_of):
    """A pattern for the ids of the stories and features of the roadmap, as whole words (an imported id too).
    An id that is the start of a longer id does not match: `S-1` is not in `S-10`."""
    ids = sorted((i for i, k in kind_of.items() if k in ("Story", "Feature")), key=len, reverse=True)
    if not ids:
        return None
    return re.compile(r"(?<![A-Za-z0-9_-])(?:%s)(?![A-Za-z0-9_-])" % "|".join(re.escape(i) for i in ids))


def build_requests(issues, comments_of, team_login, now, label_days=REQUEST_DAYS):
    """The requests channel from the issue list. COMMENTS_OF(number) gives the comments of an issue.
    The board shows no login: only the number, the title, the stage, the Plan ids and the link."""
    team = (team_login or "").lower()
    since = (now - dt.timedelta(days=label_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for i in issues:
        if i.get("pull_request") is not None:
            continue
        if i["state"] == "closed" and (i.get("closed_at") or "") < since:
            continue
        user = i.get("user") or {}
        if i.get("author_association") not in ("MEMBER", "COLLABORATOR") or user.get("type") != "User":
            continue
        if (user.get("login") or "").lower() == team:
            continue
        comments = comments_of(i["number"]) if i.get("comments") else []
        own = [c for c in comments if (c.get("user") or {}).get("login", "").lower() == team]
        taken = any((c.get("body") or "").startswith("REQUEST · ") for c in own)
        ids = sorted({m for c in own for m in PLAN_ID.findall(c.get("body") or "")})
        if i["state"] == "open":
            stage = "clarifying" if taken else ("answered" if own else "open")
        elif i.get("state_reason") == "completed":
            stage = "planned" if ids else "closed"
        else:
            stage = "not planned"
        url = i.get("html_url") or ""
        out.append({"n": int(i["number"]), "t": i["title"], "u": url if ISSUE_URL.match(url) else "",
                    "stage": stage, "ids": ids, "createdAt": i["created_at"], "closedAt": i.get("closed_at")})
    return sorted(out, key=lambda r: -r["n"])[:REQUEST_ROWS]


# The form of a station name, the same as `_NAME` of sofa-state (issue 3619).
STATION_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


def board_owner(value):
    """The owner in the data: None for no owner, an `agent:<station>` owner as it is when <station> is a
    station name, and `person` for each other form (issue 3619)."""
    if not value:
        return None
    text = str(value)
    if text.startswith("agent:") and STATION_NAME.fullmatch(text[len("agent:"):]):
        return text
    return "person"


def has_key(obj, key):
    """True when a dict at any depth of OBJ has the key KEY."""
    if isinstance(obj, dict):
        return key in obj or any(has_key(v, key) for v in obj.values())
    return isinstance(obj, list) and any(has_key(v, key) for v in obj)


def plan_date(value):
    """VALUE when it is a date YYYY-MM-DD, else None. A Plan date is a UTC date, used as it is (PLAN-STORY-837)."""
    try:
        return value if isinstance(value, str) and len(value) == 10 and dt.date.fromisoformat(value) else None
    except ValueError:
        return None


# The fields that sofa_board_forecast.simulate reads (also with .get()). The forecast gets only these, so its memo key
# does not change when another field (a title, an owner, a pull request) changes (PLAN-STORY-900, decision 1).
FORECAST_FIELDS = {
    "story": ("id", "col", "milestone", "feature", "blockedBy", "hasSpec"),
    "feature": ("id", "specDir", "stories", "blockedBy", "milestone"),
    "milestone": ("id",),
}


def forecast_inputs(stories, features, miles):
    """The projection of the records that the forecast reads: new dicts and lists, so a later change of the records
    does not change it."""
    pick = lambda rows, kind: [{k: copy.deepcopy(r[k]) for k in FORECAST_FIELDS[kind]} for r in rows]
    return pick(stories, "story"), pick(features, "feature"), pick(miles, "milestone")


def run_forecast(args):
    """Run the forecast on ARGS, the tuple that build_data gives to `forecast_later`."""
    stories, features, miles, durations, spec_rates, now, rules, held = args
    return sofa_board_forecast.simulate(stories, features, miles, durations, spec_rates, now, rules, outside_extra=held)


def link_ids(items):
    """A function that gives the id of a Plan link: the id of the item whose `path` is the link, else the link as it is."""
    by_path = {i["path"]: i["id"] for i in items if i.get("path")}
    return lambda link: by_path.get(link, link)


def build_data(cfg, items, prs, desc, reqs, *, now, head, head_time, repo_url, gate=None, gates_doc=None,
               waiting_rows=None, title_default="Board", forecast_memo=None, store_rows=None, repo_files=None, forecast_later=None,
               release=None):
    """The data of the Board, as a dict, from made-up or real inputs. It reads no file and runs no command.

    STORE_ROWS are the open asks and chores of the state store (they join the waiting rows), REPO_FILES the paths of the
    main branch (for the e2e pattern), RELEASE what the ADLC says about a release (`release_of`).
    FORECAST_MEMO is a dict that the caller keeps between calls: the forecast is the slow part, so it is run again only
    when its inputs changed (the memo keeps the last result, and its `startedAt` is the time of this call)."""
    tz = offset_of(cfg["timezone"])
    local_day = lambda ts: ts.astimezone(tz).strftime("%Y-%m-%d")
    typ = lambda i: i["fields"].get("type")
    rel = lambda i, t: [r["target"] for r in i.get("relationships", []) if r["type"] == t]
    fc = cfg["forecast"]
    # Plan writes a link as a bare id or as the path of the item (`/stories/S-1.md`): read both as the id
    to_id = link_ids(items)
    items = [dict(i, fields=dict(i["fields"], **{k: to_id(i["fields"][k]) for k in ("milestone", "parent")
                                                 if i["fields"].get(k)},
                                 **({"blocked_by": [to_id(b) for b in i["fields"]["blocked_by"]]}
                                    if i["fields"].get("blocked_by") else {})),
                  relationships=[dict(r, target=to_id(r["target"])) for r in i.get("relationships", [])])
             for i in items]

    story_prs, feature_spec_prs = collections.defaultdict(list), collections.defaultdict(list)
    kind_of = {i["id"]: i["fields"].get("type") for i in items}
    named = id_pattern(kind_of)
    for p in prs:
        k = pr_kind(p)
        if k == "scratch":
            continue
        for sid in set(named.findall(p["title"])) if named else ():
            if kind_of[sid] == "Story":
                story_prs[sid].append((k, p))
            elif kind_of[sid] == "Feature" and k == "spec":
                feature_spec_prs[sid].append(p)

    def evidence(story_id):
        ev = {"open": [], "merged_code": [], "merged_test": [], "merged_spec": []}
        for k, p in story_prs.get(story_id, []):
            row = {"n": p["number"], "t": p["title"], "u": p["url"], "m": p["mergedAt"], "k": k}
            if p["state"] == "OPEN" and k in ("code", "test", "other"):
                ev["open"].append(row)
            elif p["state"] == "MERGED":
                key = {"code": "merged_code", "test": "merged_test", "spec": "merged_spec"}.get(k)
                if key:
                    ev[key].append(row)
        return ev

    stories = []
    for i in items:
        if typ(i) != "Story":
            continue
        # only the events with an action count; the tracker writes `github-binding` events with no action
        f, state = i["fields"], i["effective_state"]
        evs = [e for e in i.get("events", []) if "action" in e]
        status = lambda s: [parse_ts(e["at"]) for e in evs if e["action"] == "status" and e["result"].get("state") == s]
        t_ready, t_done = status("ready"), status("done")
        t_claim = [parse_ts(e["at"]) for e in evs if e["action"] == "claim"]
        ev = evidence(i["id"])
        merged = [parse_ts(r["m"]) for r in ev["merged_code"] + ev["merged_test"] if r["m"]]
        completed = max(merged) if (state in ("done", "released") and merged) else (t_done[-1] if t_done else None)
        done_day = None
        if state in ("done", "released"):
            # the day of the done line: the day of completedAt, else the Plan date actual_end_date (PLAN-STORY-837)
            # a Plan date after the local today counts on the local today: the timeline ends there (PLAN-STORY-998)
            done_day = local_day(completed) if completed else plan_date(f.get("actual_end_date"))
            if done_day and not completed:
                done_day = min(done_day, now.astimezone(tz).date().isoformat())
        created_at, created_from = story_created(i, evs, now)
        stories.append({
            "id": i["id"], "title": f["title"], "feature": f.get("parent"), "milestone": f.get("milestone"),
            "state": state, "col": story_column(state, ev), "owner": board_owner(f.get("owner")),
            "blockedBy": sorted(set(rel(i, "blocked_by")) | set(f.get("blocked_by") or [])),
            "hasSpec": bool(f.get("spec")), "spec": f.get("spec"),
            "createdAt": created_at, "createdFrom": created_from,
            "readyAt": t_ready[0].isoformat() if t_ready else None,
            "claimedAt": t_claim[0].isoformat() if t_claim else None,
            "completedAt": completed.isoformat() if completed else None,
            "doneDay": done_day,
            "openPrs": ev["open"], "mergedPrs": ev["merged_code"] + ev["merged_test"],
            "criteria": len(i.get("criteria") or []),
        })
    S = {s["id"]: s for s in stories}

    epics = {i["id"]: i["fields"]["title"] for i in items if typ(i) == "Epic"}
    features = []
    for i in items:
        if typ(i) != "Feature":
            continue
        f = i["fields"]
        features.append({
            "id": i["id"], "title": f["title"], "epic": epics.get(f.get("parent")), "milestone": f.get("milestone"),
            "owner": board_owner(f.get("owner")), "blockedBy": rel(i, "blocked_by"), "specDir": f.get("spec"),
            "specMergedAt": min((p["mergedAt"] for p in feature_spec_prs.get(i["id"], []) if p["mergedAt"]), default=None),
            "stories": sorted(s["id"] for s in stories if s["feature"] == i["id"]),
            "tags": f.get("tags") or [],
        })
    miles = [{"id": i["id"], "title": i["fields"]["title"], "target": i["fields"].get("target_date"),
              "planProgress": i.get("progress")} for i in items if typ(i) == "Milestone"]
    for m in miles:
        m["stories"] = sum(1 for s in stories if s["milestone"] == m["id"])
        m["featuresN"] = sum(1 for f in features if f["milestone"] == m["id"])
    miles.sort(key=lambda m: m["id"])

    # history: throughput and scope, from the first day that has any event to today
    done_by_day = collections.Counter(s["doneDay"] for s in stories
                                      if s["doneDay"] and s["col"] in ("done", "released"))
    spec_by_day = collections.Counter(local_day(parse_ts(f["specMergedAt"])) for f in features if f["specMergedAt"])
    today = now.astimezone(tz).date()

    # the scope day of a story: the earlier of its create day and the day it counts as done (PLAN-STORY-993)
    def scope_day(s):
        d = [local_day(parse_ts(s["createdAt"]))] if s["createdAt"] else []
        if s["doneDay"] and s["col"] in ("done", "released"):
            d.append(s["doneDay"])
        return min(d) if d else None
    scoped = [scope_day(s) for s in stories]
    created_by_day = collections.Counter(d for d in scoped if d)
    days = sorted(set(done_by_day) | set(created_by_day) | set(spec_by_day))
    if stories and None in scoped:
        # a story with no create time counts on the first day of the timeline, else on today
        start = days[0] if days else today.isoformat()
        created_by_day[start] += scoped.count(None)
        days = sorted(set(days) | {start})
    timeline, cum_done, cum_scope = [], 0, 0
    if days:
        day = dt.date.fromisoformat(days[0])
        while day <= today:
            k = day.isoformat()
            cum_done += done_by_day.get(k, 0)
            cum_scope += created_by_day.get(k, 0)
            timeline.append({"day": k, "done": done_by_day.get(k, 0), "cumDone": cum_done,
                             "created": created_by_day.get(k, 0), "cumScope": cum_scope,
                             "specsMerged": spec_by_day.get(k, 0)})
            day += dt.timedelta(days=1)
    today_k = today.isoformat()
    first_done = min(done_by_day) if done_by_day else None
    # complete days (not today) from the first done story: the days the team could have finished work
    rates = [t["done"] for t in timeline if first_done and first_done <= t["day"] < today_k] or [0]
    lead = {
        "readyToDoneHours": median_hours([parse_ts(s["completedAt"]) - parse_ts(s["readyAt"]) for s in stories
                                          if s["readyAt"] and s["completedAt"] and s["col"] == "done"]),
        "claimToDoneHours": median_hours([parse_ts(s["completedAt"]) - parse_ts(s["claimedAt"]) for s in stories
                                          if s["claimedAt"] and s["completedAt"] and s["col"] == "done"]),
    }

    n_done = sum(1 for s in stories if s["col"] in ("done", "released"))
    waiting = list(waiting_rows or []) + waiting_from_store(store_rows or [], stories, features, miles)
    if not fc["enabled"]:
        forecast = {"enabled": False, "reason": "the forecast is off in %s" % CONFIG_PATH}
    elif n_done < fc["min_done"]:
        forecast = {"enabled": False, "reason": "not enough history yet", "done": n_done, "minDone": fc["min_done"]}
    else:
        sample = [s for s in stories if s["col"] == "done" and s["claimedAt"] and s["completedAt"]]
        durations = [max((parse_ts(s["completedAt"]) - parse_ts(s["claimedAt"])).total_seconds() / 3600, 0.5)
                     for s in sample] or [4.0]
        first_spec = min(spec_by_day) if spec_by_day else None
        spec_rates = [t["specsMerged"] for t in timeline if first_spec and first_spec <= t["day"] <= today_k] or [1]
        held = {}
        for w in waiting:
            if w.get("status") == "open":
                for x in w.get("blocks", []):
                    held.setdefault(x, w.get("team"))
        rules = dict(fc, base_milestone=miles[0]["id"] if miles else None)
        held = {k: v for k, v in held.items() if v}
        p_stories, p_features, p_miles = forecast_inputs(stories, features, miles)
        memo_key = None
        if forecast_memo is not None:
            memo_key = hashlib.sha256(json.dumps([p_stories, p_features, p_miles, durations, spec_rates, rules, held],
                                                 sort_keys=True, default=str).encode("utf-8")).hexdigest()
        args = (p_stories, p_features, p_miles, durations, spec_rates, now, rules, held)
        if memo_key is not None and memo_key in forecast_memo:
            forecast = dict(forecast_memo[memo_key], startedAt=now.isoformat())
        elif memo_key is not None and forecast_later is not None and forecast_memo:
            # the last forecast now, the new one later (serve runs it in its worker)
            forecast = dict(list(forecast_memo.values())[-1], startedAt=now.isoformat())
            forecast_later(memo_key, args)
        elif memo_key is not None and forecast_later is not None:
            # the first build (PLAN-STORY-839): the data now, the first forecast from the worker
            forecast = {"enabled": False, "pending": True, "reason": "the forecast is running"}
            forecast_later(memo_key, args)
        else:
            forecast = run_forecast(args)
            if memo_key is not None:
                forecast_memo.clear()
                forecast_memo[memo_key] = forecast
        # The history that the draws come from, for the note of the Forecast tab. It is the whole record: no older story is
        # dropped. It is added after the memo, so the memo key and the simulation do not change.
        first_day = min((local_day(parse_ts(s["claimedAt"])) for s in sample), default=None)
        last_day = max((local_day(parse_ts(s["completedAt"])) for s in sample), default=None)
        span = max((dt.date.fromisoformat(last_day) - dt.date.fromisoformat(first_day)).days + 1, 1) if sample else 0
        forecast = dict(forecast, history={"stories": len(sample), "from": first_day, "to": last_day, "days": span,
                                           "specFrom": first_spec})

    path = []
    if fc["focus_story"] and fc["focus_story"] in S:
        chain, seen = [], set()

        def walk(x):
            if x in seen or x not in S:
                return
            seen.add(x)
            for b in S[x]["blockedBy"]:
                walk(b)
            chain.append(x)
        walk(fc["focus_story"])
        path = [x for x in chain if S[x]["col"] not in ("done", "released")]

    # a done story that is older than history_days leaves the rows, and stays in the counts and the timeline
    cutoff = (today - dt.timedelta(days=cfg["history_days"])).isoformat()
    kept = [s for s in stories if not (s["col"] in ("done", "released") and s["doneDay"]
                                       and s["doneDay"] < cutoff)]
    hidden = len(stories) - len(kept)
    keep_ids = {s["id"] for s in kept}
    for f in features:
        f["storiesHidden"] = sum(1 for x in f["stories"] if x not in keep_ids)
        f["stories"] = [x for x in f["stories"] if x in keep_ids]

    last_push = ((desc or {}).get("backup") or {}).get("last_push_at")
    form = cfg["source"]["request_form"]
    data = {
        "asOf": now.isoformat(), "mainHead": head, "mainHeadTime": head_time, "planLastPush": last_push,
        "title": cfg["title"] or title_default, "timezone": cfg["timezone"],
        "counts": {"milestones": len(miles), "epics": len(epics), "features": len(features), "stories": len(stories),
                   "storiesHidden": hidden,
                   "doneUndated": sum(1 for s in stories if s["col"] in ("done", "released") and not s["doneDay"]),
                   "prsMerged": sum(1 for p in prs if p["state"] == "MERGED"),
                   "prsOpen": sum(1 for p in prs if p["state"] == "OPEN")},
        "milestones": miles,
        "features": sorted(features, key=lambda f: f["id"]),
        "stories": sorted(kept, key=lambda s: s["id"]),
        "timeline": timeline, "rates": rates, "lead": lead,
        "forecast": forecast,
        "demo": {"story": fc["focus_story"], "path": path},
        "waiting": waiting,
        "gates": gates_doc,
        "requests": [dict(r, u=r.get("u") if (r.get("u") or "").startswith((repo_url or "") + "/issues/")
                          and ISSUE_URL.match(r.get("u") or "") else "") for r in reqs][:REQUEST_ROWS],
        "requestForm": form, "requestLabel": cfg["source"]["requests_label"],
        "mergeGate": gate, "release": release,
    }
    if cfg["source"]["e2e_pattern"]:
        data["e2e"] = e2e_stories(cfg["source"]["e2e_pattern"], repo_files or [], [s["id"] for s in stories])
    return data


# ---------------------------------------------------------------- the running merge gates (state store, `open_read`)

GATES_MAX = 40
GATE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
GATE_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def load_gate(root, status=False):
    """The value of `running_gate`, or None when the store cannot be read. It does not raise an error of SQLite, because the
    live server reads all parts of a tick in 1 statement. With `status`, it returns `(gate, error)`: `error` is None or the
    text of the SQLite error."""
    gate = error = None
    try:
        gate = running_gate(root)
    except sqlite3.Error as e:
        error = str(e)
    return (gate, error) if status else gate


def running_gate(root):
    """The running merge gates, from the tables `gate_results` and `merge_lease` of the state store (with `open_read`).

    A `started` row is a running merge gate only with the 4 conditions of `gate_state` in `sofa_state.py`: the merge lease
    did not expire, the row has the holder of the merge lease, the row has its generation, and the holder process runs or
    is unknown (`ps` gives no answer, PLAN-STORY-1318).
    `gate_state` runs `ps` for each row, so this function calls `gate_runs` of that file and runs `ps` 1 time.

    Only values with a strict form leave this function: `pr` is an integer from 1 to 999999999, `gate` matches GATE_NAME and
    `started_at` matches GATE_TIME, each in full. A row with another value is dropped. The holder, the inputs and the detail
    never leave it. At most GATES_MAX gates leave it, the ones with the latest starts.

    The value is `{"gates": [{"pr", "gate", "since"}]}`. It holds no age, because the local server builds the page again when
    the value changes. It is None with no state store, a store without the 2 tables, or no running merge gate. Each
    `sqlite3.Error` goes to `load_gate`.
    """
    db = os.path.join(root, ".sofa", "state.db")
    if not os.path.exists(db):
        return None
    con = sofa_store.open_read(db)
    try:
        con.row_factory = sqlite3.Row
        tables = con.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                             "AND name IN ('gate_results', 'merge_lease')").fetchall()
        if len(tables) < 2:
            return None  # an older store: not an error
        rows = con.execute("SELECT pr, gate, started_at, holder, lease_generation FROM gate_results "
                           "WHERE result = 'started'").fetchall()
        if not rows:
            return None
        state = store_code()
        lease = state.lease_row(con)
    finally:
        con.close()
    if lease is None:
        return None
    try:
        live = state.lease_live(lease, state.now_iso())
    except (TypeError, ValueError):  # an `expires_at` that is not a time
        return None
    if not live:
        return None
    start = state.process_start(lease["holder_pid"])
    latest: dict = {}
    for row in rows:
        pr, gate, since = row["pr"], row["gate"], row["started_at"]
        if not (_is_int(pr) and 1 <= pr <= 999999999 and isinstance(gate, str) and GATE_NAME.fullmatch(gate)
                and isinstance(since, str) and GATE_TIME.fullmatch(since)):
            continue
        if not state.gate_runs(row, lease, start):
            continue
        latest[pr, gate] = max(since, latest.get((pr, gate), ""))
    # The gates of 1 PR often start in the same second: `pr` and `gate` keep the cut the same at each read.
    kept = sorted(sorted(latest), key=latest.__getitem__, reverse=True)[:GATES_MAX]
    if not kept:
        return None
    return {"gates": [{"pr": pr, "gate": gate, "since": latest[pr, gate]} for pr, gate in sorted(kept)]}


TITLE_MAX = 300


def load_store_rows(root, status=False):
    """The open asks and the open chores of the state store (with `open_read`), for the Waiting tab.

    A row is `{"kind": "ask"|"chore", "id", "target", "text", "priority"}`. The text is the question of an ask or the
    words of a chore; it is None when the store has no `question` column. Never the person, the channel or a login.
    With no state store, or one that cannot be read, it returns no rows. With `status`, it returns `(rows, ok)`:
    `ok` is false only when the store file exists and cannot be read (the roadmap report says "not known").
    """
    db = os.path.join(root, ".sofa", "state.db")
    if not os.path.exists(db):
        return ([], True) if status else []
    out = []
    try:
        con = sofa_store.open_read(db)
        try:
            cols = {r[1] for r in con.execute("pragma table_info(asks)")}
            q = "question" if "question" in cols else "null"
            for rid, story, prio, text in con.execute(
                    "select id, story, priority, %s from asks where closed_at is null order by opened_at, id" % q):
                out.append({"kind": "ask", "id": rid, "target": story, "text": text, "priority": prio})
            for rid, item, words in con.execute(
                    "select id, item, words from chores where state = 'open' order by opened_at, id"):
                out.append({"kind": "chore", "id": rid, "target": item, "text": words, "priority": None})
        finally:
            con.close()
    except sqlite3.Error:
        return ([], False) if status else []
    return (out, True) if status else out


MENTION = re.compile(r"(?<![\w.])@[A-Za-z0-9][A-Za-z0-9_-]{0,38}")


def hide_values(rows, values):
    """Copies of the rows with each private value of `values` ((kind, value) pairs, as guard_values gives them)
    replaced by `[hidden]` in the text. A value under GUARD_MIN_CHARS characters is not searched. Each `@name` is
    hidden too, because the store knows only the logins that it recorded, and a person named in a question may be
    none of them (an e-mail address is not an `@name`)."""
    pats = [re.compile(re.escape(v), re.I) for _kind, v in values if isinstance(v, str) and len(v) >= GUARD_MIN_CHARS]
    out = []
    for r in rows:
        r = dict(r)
        if isinstance(r.get("text"), str):
            for p in pats:
                r["text"] = p.sub("[hidden]", r["text"])
            r["text"] = MENTION.sub("@[hidden]", r["text"])
        out.append(r)
    return out


def waiting_from_store(rows, stories, features, milestones):
    """The Waiting rows of the open asks and chores. A row ties to the Plan item equal to its target, else to the story
    whose id and `-` start it (a work order). A row with no match gives no row. The team is a role, never a person."""
    story_ids = sorted((s["id"] for s in stories), key=len, reverse=True)
    by_story = {s["id"]: s for s in stories}
    feature_ids = {f["id"] for f in features}
    milestone_ids = {m["id"] for m in milestones}
    out = []
    for r in rows:
        t = r.get("target") or ""
        story = t if t in by_story else next((i for i in story_ids if t.startswith(i + "-")), None)
        blocks, feature, ms = [], None, []
        if story:
            blocks, feature = [story], by_story[story].get("feature")
        elif t in feature_ids:
            feature = t
            blocks = [s["id"] for s in stories if s.get("feature") == t and s.get("col") not in ("done", "released")]
        elif t in milestone_ids:
            ms = [t]
        else:
            continue
        first = (r.get("text") or "").strip().split("\n")[0].strip()[:TITLE_MAX]
        ask = r["kind"] == "ask"
        out.append({"id": "%s:%s" % (r["kind"], r["id"]),
                    "title": first or ("A question for a person" if ask else "A step for a person"),
                    "status": "open",
                    "severity": "critical" if r.get("priority") == "blocks code now" else "important",
                    "team": "A person, via hitl" if ask else "A person, via the chores station",
                    "origin": "factory", "source": "state store: " + r["kind"], "note": None, "text": "",
                    "feature": feature, "milestones": ms, "blocks": blocks, "stories": list(blocks)})
    return out


def optional_json(root, rel_path, what):
    """The JSON of a file that the configuration names, from inside the repository. None when no path is set."""
    if not rel_path:
        return None
    full = os.path.realpath(os.path.join(root, rel_path))
    if os.path.commonpath([full, os.path.realpath(root)]) != os.path.realpath(root):
        raise BoardError("%s file is outside the repository" % what)
    try:
        with open(full, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        raise BoardError("cannot read the %s file" % what) from None
    except ValueError:
        raise BoardError("the %s file is not JSON" % what) from None


DONE_MAX_BYTES = 200000
DONE_MAX_ROWS = 40
DONE_SKIP_DIRS = ("node_modules/", ".git/", "vendor/", ".export/", "dist/", "build/")
DONE_TEXT_TYPES = (".md", ".json", ".yml", ".yaml", ".txt", ".rst")
DONE_NAME_STRONG = re.compile(r"definition[-_ ]?of[-_ ]?done|(^|[^a-z])dod([^a-z]|$)")
# the weak names match the file name without its extension, never a folder: a product that is about checklists has a folder of them
DONE_NAME_WEAK = re.compile(r"(^|[-_ ])checklist$|^acceptance|^pull[-_]request[-_]template$|^contributing$|quality[-_ ]?gate|exit[-_ ]criteria|^gates?$")
DONE_TEXT = re.compile(r"definition of done|done means|exit criteria|quality gate", re.I)
DONE_WORKFLOW = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")


def done_candidates(files, read):
    """The files of a repository that may hold a Definition of done, strongest first, at most DONE_MAX_ROWS:
    `[{"path", "why"}]`. FILES are the tracked paths; READ(path) gives the text of a file or None. A file name that
    says it, a name of a checklist or a template, a text that says it (only a text file of at most DONE_MAX_BYTES), and
    the CI workflows. A change log, a vendor folder and a file that cannot be read by its text are not searched."""
    rows = []
    for path in files:
        low = path.lower()
        if any(("/" + d) in "/" + low for d in DONE_SKIP_DIRS) or os.path.basename(low).startswith("changelog"):
            continue
        if DONE_NAME_STRONG.search(low):
            rows.append((0, path, "the file name says it"))
        elif DONE_NAME_WEAK.search(os.path.splitext(os.path.basename(low))[0]):
            rows.append((1, path, "the file name says it"))
        elif DONE_WORKFLOW.match(path):
            rows.append((2, path, "a CI workflow (the checks that run)"))
        elif low.endswith(DONE_TEXT_TYPES):
            text = read(path)
            if text is not None and len(text) <= DONE_MAX_BYTES and DONE_TEXT.search(text):
                rows.append((3, path, "the text says Definition of done"))
    rows.sort(key=lambda r: (r[0], r[1].count("/"), r[1]))
    return [{"path": p, "why": w} for _, p, w in rows[:DONE_MAX_ROWS]]


def story_number(story_id):
    """The number at the end of a story id as a whole number, or None when the id has no trailing digits."""
    m = re.search(r"([0-9]+)$", story_id)
    return int(m.group(1)) if m else None


def e2e_regex(pattern, number):
    """The pattern of `source.e2e_pattern` as a regular expression for 1 story number (use it with `fullmatch`).
    `{n}` is the number with any leading zeros and never a longer number, `*` is any text without `/`, `?` is 1 character."""
    out = []
    for part in re.split(r"(\{n\}|\*|\?)", pattern):
        if part == "{n}":
            out.append(r"(?<![0-9])0*%d(?![0-9])" % number)
        elif part == "*":
            out.append("[^/]*")
        elif part == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(part))
    return re.compile("".join(out))


def e2e_stories(pattern, files, story_ids):
    """The sorted ids of the stories that have 1 or more file of FILES that the pattern names."""
    found = set()
    for sid in story_ids:
        number = story_number(sid)
        if number is None:
            continue
        rx = e2e_regex(pattern, number)
        if any(rx.fullmatch(f) for f in files):
            found.add(sid)
    return sorted(found)


ADLC_PATH = "docs/adlc.md"


def adlc_row(root, name):
    """The value of the row NAME of the table of section 1 of docs/adlc.md: the first text in backticks of its cell, else the
    whole cell. None with no file, no such row or an empty cell."""
    try:
        with open(os.path.join(root, ADLC_PATH), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r"^\|\s*%s\s*\|\s*(.*?)\s*\|\s*$" % re.escape(name), text, re.M)
    if not m:
        return None
    tick = re.search(r"`([^`]*)`", m.group(1))
    return ((tick.group(1) if tick else m.group(1)).strip()) or None


def checklist_path(cfg, root):
    """Where the Definition of done checklist is: (path, "config") when `gates.file` of the Board file names it (an
    override), else (path, "adlc") from the row `Done checklist file` of docs/adlc.md, else (None, None). `none` and a
    missing row mean no file; a `<...>` placeholder is an error."""
    if cfg["gates"]["file"]:
        return cfg["gates"]["file"], "config"
    value = adlc_row(root, "Done checklist file")
    if value is None or value.lower() == "none":
        return None, None
    if "<" in value or ">" in value:
        raise BoardError("the row `Done checklist file` of %s is a placeholder" % ADLC_PATH)
    if re.search(r"\s", value):
        raise BoardError("the row `Done checklist file` of %s must be a path in backticks, or none" % ADLC_PATH)
    return value, "adlc"


def load_gates_doc(root, cfg):
    """The checked gates file of the repository (see CHECKLIST_PATH), or None."""
    return gates_doc_of(optional_json(root, checklist_path(cfg, root)[0], "gates"))


def release_of(root):
    """What the ADLC says about a release: the `Healthy window` row, and whether the `Environments` row is `none`.
    None when the ADLC has neither row."""
    window, env = adlc_row(root, "Healthy window"), adlc_row(root, "Environments")
    if window is None and env is None:
        return None
    return {"healthyWindow": window, "environments": "none" if env and env.lower() == "none" else "set"}


WAITING_STATUS = ("open", "done", "conditional")
WAITING_SEVERITY = ("important", "critical")
GATE_STATUS = ("met", "partial", "planned", "decided", "exempt", "waiting", "notdefined")
STAGE_KEYS = ("backlog", "ready", "implementing", "review", "done", "released")
CHECK_KINDS = ("tool", "rule", "planned", "open")
TARGET_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _is_date(value):
    """A real calendar date in the form YYYY-MM-DD, with ASCII digits and nothing after it."""
    if not (isinstance(value, str) and TARGET_DATE.fullmatch(value)):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def waiting_rows_of(doc):
    """The rows of the waiting file: a list, or an object with the list under `rows`. Each row is an object with
    `id`, `title` and `team` (texts), and optional `status`, `severity`, `blocks`, `stories`, `milestones`, `note`."""
    if doc is None:
        return []
    rows = doc.get("rows") if isinstance(doc, dict) else doc
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise BoardError("the waiting file must hold a list of objects, or an object with the list under `rows`")
    out, seen = [], set()
    for n, r in enumerate(rows, 1):
        for key in ("id", "title", "team"):
            if not _text(r.get(key)):
                raise BoardError("waiting row %d: `%s` must be a text" % (n, key))
        if r["id"] in seen:
            raise BoardError("waiting row %d: the id is used twice" % n)
        seen.add(r["id"])
        row = dict({"status": "open", "severity": "important", "note": None, "text": "", "feature": None,
                    "milestones": [], "blocks": [], "stories": []}, **r)
        row["origin"] = "file"
        if row["status"] not in WAITING_STATUS:
            raise BoardError("waiting row %d: `status` must be one of %s" % (n, ", ".join(WAITING_STATUS)))
        if row["severity"] not in WAITING_SEVERITY:
            raise BoardError("waiting row %d: `severity` must be one of %s" % (n, ", ".join(WAITING_SEVERITY)))
        for key in ("blocks", "stories", "milestones"):
            if not isinstance(row[key], list) or not all(_text(x) for x in row[key]):
                raise BoardError("waiting row %d: `%s` must be a list of texts" % (n, key))
        out.append(row)
    return out


def gates_doc_of(doc):
    """The gates file: None, or an object with the list `gates`. Each gate has `level`, `n`, `name` and `status`;
    the page shows the optional `today`, `source`, `stage`, `human`, `stories` and `waits` of a gate, and the optional
    `companyDone`, `factoryDone`, `notice`, `exemptRule`, `sources` and `levels` of the file."""
    if doc is None:
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("gates"), list) or not all(isinstance(g, dict) for g in doc["gates"]):
        raise BoardError("the gates file must hold an object with the list `gates`")
    for n, g in enumerate(doc["gates"], 1):
        for key in ("level", "name"):
            if not _text(g.get(key)):
                raise BoardError("gate %d: `%s` must be a text" % (n, key))
        if g.get("status") not in GATE_STATUS:
            raise BoardError("gate %d: `status` must be one of %s" % (n, ", ".join(GATE_STATUS)))
        if not (_is_int(g.get("n")) or _text(g.get("n"))):
            raise BoardError("gate %d: `n` must be a number or a text" % n)
    for key in ("companyDone", "factoryDone", "notice", "exemptRule", "sources"):
        if key in doc and not isinstance(doc[key], str):
            raise BoardError("the gates file: `%s` must be a text" % key)
    if "levels" in doc and not (isinstance(doc["levels"], dict) and all(isinstance(v, dict) for v in doc["levels"].values())):
        raise BoardError("the gates file: `levels` must be an object of objects")
    for n, g in enumerate(doc["gates"], 1):
        if "target" in g and not _is_date(g["target"]):
            raise BoardError("gate %d: `target` must be a date like 2026-12-31" % n)
    if "stages" in doc:
        _check_stages(doc["stages"])
    if "panels" in doc:
        _check_panels(doc["panels"])
    return doc


def _check_stages(stages):
    if not isinstance(stages, dict):
        raise BoardError("the gates file: `stages` must be an object of stage keys")
    for key, stage in stages.items():
        if key not in STAGE_KEYS:
            raise BoardError("the gates file: `stages` holds a key that is not one of %s" % ", ".join(STAGE_KEYS))
        if not isinstance(stage, dict):
            raise BoardError("the gates file: `stages.%s` must be an object" % key)
        if "what" in stage and not _text(stage["what"]):
            raise BoardError("the gates file: `stages.%s.what` must be a text" % key)
        if "checks" in stage:
            checks = stage["checks"]
            if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
                raise BoardError("the gates file: `stages.%s.checks` must be a list of objects" % key)
            for c in checks:
                if c.get("kind") not in CHECK_KINDS:
                    raise BoardError("the gates file: a check of `stages.%s` has a `kind` that is not one of %s"
                                     % (key, ", ".join(CHECK_KINDS)))
                if not _text(c.get("text")):
                    raise BoardError("the gates file: a check of `stages.%s` needs a `text`" % key)


def _check_panels(panels):
    if not isinstance(panels, list) or not all(isinstance(p, dict) for p in panels):
        raise BoardError("the gates file: `panels` must be a list of objects")
    for n, p in enumerate(panels, 1):
        if not _text(p.get("title")):
            raise BoardError("panel %d: `title` must be a text" % n)
        for key in ("lead",):
            if key in p and not _text(p[key]):
                raise BoardError("panel %d: `%s` must be a text" % (n, key))
        if "collapsed" in p and not isinstance(p["collapsed"], bool):
            raise BoardError("panel %d: `collapsed` must be true or false" % n)
        rows = p.get("rows")
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise BoardError("panel %d: `rows` must be a list of objects" % n)
        for r in rows:
            if not _text(r.get("name")):
                raise BoardError("panel %d: each row needs a `name`" % n)
            for key in ("tag", "today"):
                if key in r and not _text(r[key]):
                    raise BoardError("panel %d: `%s` of a row must be a text" % (n, key))


# ---------------------------------------------------------------- the page

TEMPLATE_PATH = os.path.join(os.path.dirname(HERE), "templates", "board.html")
STAMP_MARKER = '<meta name="claude:viewport-fit-sides" content="cover">'
ADAPTER_META = '<meta name="board:adapter" content="file">'
ADAPTERS = ("file", "events", "artifact")
AS_OF = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)")
MAIN_HEAD = re.compile(r"[0-9a-f]{7,40}")


def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def data_lines(data):
    """The data file text with 1 record on each line (each top-level key, each item of a top-level list or object), so a
    reader can read the first lines or 1 record without the rest. Each `<` is its JSON escape."""
    out, keys = [], list(data)
    for i, k in enumerate(keys):
        v, end = data[k], "," if i < len(keys) - 1 else ""
        if isinstance(v, list) and v:
            out.append(json.dumps(k) + ":[\n" + ",\n".join(compact(x) for x in v) + "\n]" + end)
        elif isinstance(v, dict) and v:
            out.append(json.dumps(k) + ":{\n" + ",\n".join(json.dumps(sk) + ":" + compact(sv) for sk, sv in v.items()) + "\n}" + end)
        else:
            out.append(json.dumps(k) + ":" + compact(v) + end)
    return ("{\n" + "\n".join(out) + "\n}\n").replace("<", "\\u003c")


def build_page(data, template=None, adapter="file"):
    """The page text for DATA: the template with the stamp of the data (asOf and mainHead, checked), the title and the
    adapter. The page holds no other value of the data, so it needs no escape of it."""
    import html
    if adapter not in ADAPTERS:
        raise BoardError("the adapter must be one of %s" % ", ".join(ADAPTERS))
    as_of, head = str(data.get("asOf", "")), str(data.get("mainHead", ""))
    if not AS_OF.fullmatch(as_of) or not MAIN_HEAD.fullmatch(head):
        raise BoardError("the data has no valid asOf or mainHead")
    if template is None:
        with open(TEMPLATE_PATH, encoding="utf-8") as f:
            template = f.read()
    for needle in (STAMP_MARKER, ADAPTER_META, "<title>Board</title>"):
        if template.count(needle) != 1:
            raise BoardError("the template must hold %r once" % needle)
    stamp = '<meta name="board:as-of" content="%s">\n<meta name="board:main-head" content="%s">' % (as_of, head)
    page = template.replace(STAMP_MARKER, STAMP_MARKER + "\n" + stamp, 1)
    page = page.replace(ADAPTER_META, '<meta name="board:adapter" content="%s">' % adapter, 1)
    return page.replace("<title>Board</title>", "<title>%s</title>" % html.escape(str(data.get("title") or "Board")), 1)


# ---------------------------------------------------------------- the check of a built page

PAGE_LIMIT = 100_000
STAMP = re.compile(r'<meta name="board:as-of" content="([^"]+)">\s*<meta name="board:main-head" content="([0-9a-f]{7,40})">')


def check_page(page_path, node=None):
    """The problems of a built page and of the data.json beside it (empty list: it passes)."""
    import pathlib
    import shutil
    import subprocess
    import tempfile
    page_path = pathlib.Path(page_path)
    page = page_path.read_text(encoding="utf-8")
    fails = []
    if "window.__BOARD_DATA__" in page:
        fails.append("the page has inlined data")
    size = len(page.encode("utf-8"))
    if size > PAGE_LIMIT:
        fails.append("the page is %d bytes, more than %d: the data must stay in data.json" % (size, PAGE_LIMIT))
    if "claim_token" in page:
        fails.append("the page holds a claim_token")
    fails += ["the page holds %s" % n for n in slack_hits(page)]
    stamp = STAMP.search(page)
    if not stamp:
        fails.append("the page has no board:as-of and board:main-head stamp")
    scripts = re.findall(r"<script>\n(\(function \(\) \{.*?)</script>", page, re.S)
    if len(scripts) != 1:
        fails.append("expected 1 main script, found %d" % len(scripts))
    elif (node or shutil.which("node")):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(scripts[0])
        r = subprocess.run([node or "node", "--check", f.name], capture_output=True, text=True)
        pathlib.Path(f.name).unlink()
        if r.returncode:
            fails.append("the main script does not parse")
    data_path = page_path.parent / "data.json"
    if not data_path.is_file():
        fails.append("no data.json beside the page")
        return fails
    text = data_path.read_text(encoding="utf-8")
    if "<" in text:
        fails.append("data.json holds '<'")
    try:
        data = json.loads(text)
    except ValueError:
        # a token can only leak as a key (strip_tokens removes keys), so match the key form, not the word (PLAN-STORY-998)
        if re.search(r'(?<!\\)"claim_token"\s*:', text):
            fails.append("data.json holds a claim_token")
        fails.append("data.json is not JSON")
        return fails
    if has_key(data, "claim_token") or any(TOKEN_KEY_TEXT.search(s) for s in strings(data)):
        fails.append("data.json holds a claim_token")
    fails += ["data.json holds %s" % n for n in slack_hits("\n".join(strings(data)))]
    if not isinstance(data, dict):
        fails.append("data.json is not a JSON object")
    elif stamp and (data.get("asOf"), data.get("mainHead")) != stamp.groups():
        fails.append("the stamp of the page is not the asOf and mainHead of data.json")
    return fails
