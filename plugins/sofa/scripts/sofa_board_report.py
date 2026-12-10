"""The roadmap report of hitl (STORY-391): the text of a title message and of its thread, from the Plan records.

No I/O except the file writes of `write_files`. The window is (since, now]. The counts use only the Plan events that
have an `action`, in the order of the list. `sofa-board report` is the command line.
"""
import datetime as dt
import os
import re

TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$")
KINDS = (("Story", "stories", "📘", "Stories"), ("Feature", "features", "🧩", "Features"),
         ("Milestone", "milestones", "🏁", "Milestones"))
DONE = ("done", "released")
CLOSED = ("done", "released", "cancelled")
FILES = ("title.txt", "totals.txt", "created.txt", "completed.txt")
LIMIT = 3900
TITLE_MAX = 80
MILESTONE_API = re.compile(r"^https://api\.github\.com/repos/([^/\s]+)/([^/\s]+)/milestones/(\d+)$")
ISSUE = re.compile(r"^https://github\.com/[^/\s]+/[^/\s]+/issues/\d+$")


class ReportError(Exception):
    pass


def parse_arg(name, text):
    """A time of the form YYYY-MM-DDTHH:MMZ (UTC, to the minute)."""
    if not isinstance(text, str) or not TIME_RE.match(text):
        raise ReportError("--%s must have the form YYYY-MM-DDTHH:MMZ" % name)
    try:
        return dt.datetime.strptime(text, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise ReportError("--%s is not a time" % name) from None


def parse_at(text):
    try:
        return dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def show(t):
    return t.strftime("%Y-%m-%d %H:%M UTC")


def clean(text):
    text = re.sub(r"`{3,}", "'", str(text or ""))
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def short(title):
    title = str(title or "")
    return clean(title if len(title) <= TITLE_MAX else title[:TITLE_MAX] + "…")


def link(rec):
    url = ((rec.get("fields") or {}).get("github") or {}).get("url") or ""
    m = MILESTONE_API.match(url)
    if m:
        return "https://github.com/%s/%s/milestone/%s" % m.groups()
    return url if ISSUE.match(url) else None


def moves(rec):
    """(at, from state, to state) for each event with an action and a state.

    The state before the first event is open.
    """
    out, cur = [], None
    for e in rec.get("events") or []:
        if "action" not in e:
            continue
        to = (e.get("result") or {}).get("state")
        if not isinstance(to, str) or not to:
            continue
        out.append((parse_at(e.get("at")), cur, to))
        cur = to
    return out


def is_open(state):
    return state not in CLOSED


def in_window(t, since, now):
    return t is not None and since < t <= now


def created_at(rec):
    for e in rec.get("events") or []:
        if e.get("action") == "new":
            return parse_at(e.get("at"))
    return None


def completed_at(rec):
    """The time of the last move from an open state into done or released, when the item is done now."""
    if rec.get("effective_state") not in DONE:
        return None
    last = None
    for at, before, to in moves(rec):
        if to in DONE and is_open(before):
            last = at
    return last


def milestone_completed_at(rec, by_id):
    p = rec.get("progress") or {}
    if not (p.get("total") or 0) > 0 or p.get("percent") != 100:
        return None
    last = None
    for c in rec.get("children") or []:
        for at, before, to in moves(by_id.get(c) or {}):
            if to in CLOSED and is_open(before) and at is not None and (last is None or at > last):
                last = at
    return last


def link_ids(records):
    """A function that gives the ID of a Plan link: the ID of the item whose `path` is the link, else the link."""
    by_path = {r["path"]: r.get("id") for r in records if isinstance(r, dict) and r.get("path")}
    return lambda x: by_path.get(x, x)


def is_item(r):
    return isinstance(r, dict) and (r.get("fields") or {}).get("type") in ("Story", "Feature")


def person_causes(records, store_rows):
    """{item ID: [cause, ...]} for each open story or feature with an open ask or chore of the state store. A row
    ties to the item that its target names, or to the longest item ID that starts it with `-`. The row text is
    never used."""
    ids = [r["id"] for r in records if is_item(r) and r.get("effective_state") not in CLOSED and r.get("id")]
    out = {}
    for row in store_rows or []:
        t = str(row.get("target") or "")
        hits = [i for i in ids if t == i or t.startswith(i + "-")]
        if not hits:
            continue
        best = max(hits, key=len)
        word = "card" if row.get("kind") == "ask" else "user step"
        out.setdefault(best, []).append("%s %s" % (word, clean(row.get("id"))))
    return out


def needs_person(records, causes):
    """Each item with a person cause, in the order of the records: work for a person now, with no window."""
    return [{"id": r["id"], "causes": causes[r["id"]]} for r in records if is_item(r) and r.get("id") in causes]


def blocked(records, since, now, person):
    """Each story and feature that is `blocked` now, moved into `blocked` in the window (a `link` event too), and
    has no person cause, with its direct open blockers."""
    ids = link_ids(records)
    by_id = {r.get("id"): r for r in records if isinstance(r, dict)}
    out = []
    for r in records:
        if not is_item(r) or r.get("effective_state") != "blocked" or r.get("id") in person:
            continue
        last = None
        for at, before, to in moves(r):
            if to == "blocked" and before != "blocked":
                last = at
        if not in_window(last, since, now):
            continue
        links = list((r.get("fields") or {}).get("blocked_by") or [])
        links += [x.get("target") or x.get("id") for x in r.get("relationships") or []
                  if isinstance(x, dict) and x.get("type") == "blocked_by"]
        by = sorted({ids(x) for x in links if isinstance(x, str) and x})
        by = [b for b in by if b not in by_id or by_id[b].get("effective_state") not in CLOSED]
        out.append({"id": r["id"], "by": by})
    return out


def build(records, since, now, store_rows=(), store_ok=True):
    recs = [r for r in records if isinstance(r, dict) and (r.get("fields") or {}).get("type") in
            ("Story", "Feature", "Milestone")]
    by_id = {r.get("id"): r for r in records if isinstance(r, dict)}
    created = {k[1]: [] for k in KINDS}
    completed = {k[1]: [] for k in KINDS}
    for order, r in enumerate(recs):
        kind = {k[0]: k[1] for k in KINDS}[r["fields"]["type"]]
        t = created_at(r)
        if in_window(t, since, now):
            created[kind].append((t, order, r))
        t = milestone_completed_at(r, by_id) if kind == "milestones" else completed_at(r)
        if in_window(t, since, now):
            completed[kind].append((t, order, r))
    for d in (created, completed):
        for k in d:
            d[k] = [r for _, _, r in sorted(d[k], key=lambda x: (x[0], x[1]))]
    stories = [r for r in recs if r["fields"]["type"] == "Story"]
    total = sum(1 for r in stories if r.get("effective_state") != "cancelled")
    done = sum(1 for r in stories if r.get("effective_state") in DONE)
    open_ms = sorted((r for r in recs if r["fields"]["type"] == "Milestone"
                      and ((r.get("progress") or {}).get("total") or 0) > 0
                      and (r.get("progress") or {}).get("percent", 0) < 100), key=lambda r: str(r.get("id")))
    hours = max(1, int((now - since).total_seconds() / 3600 + 0.5))
    return {"since": since, "now": now, "hours": hours, "created": created, "completed": completed,
            "attain": (done, total, done * 100 // total if total else 0), "milestones": open_ms,
            "store_ok": store_ok, **person_lists(records, since, now, store_rows),
            "empty": not any(created[k] or completed[k] for k in created)}


def person_lists(records, since, now, store_rows):
    causes = person_causes(records, store_rows)
    return {"needs_person": needs_person(records, causes), "blocked": blocked(records, since, now, causes)}


def count(d):
    return {k: len(v) for k, v in d.items()}


def title_text(rep):
    c, k = count(rep["created"]), count(rep["completed"])
    done, total, pct = rep["attain"]
    lines = ["📊 *Roadmap attainment* · %s to %s" % (show(rep["since"]), show(rep["now"])),
             "📘 Stories: %d of %d done (%d%%) · ✅ +%d done · 🆕 +%d new"
             % (done, total, pct, k["stories"], c["stories"])]
    if rep["empty"]:
        lines.append("No change in the last %d h." % rep["hours"])
    else:
        lines.append("🧩 Features: ✅ +%d done · 🆕 +%d new · 🏁 Milestones: ✅ +%d done · 🆕 +%d new"
                     % (k["features"], c["features"], k["milestones"], c["milestones"]))
    if not rep["store_ok"]:
        lines.append("🙋 Needs a person: not known (the state store cannot be read)")
    elif rep["needs_person"]:
        lines.append("🙋 Needs a person: %s" % ", ".join(
            "%s (%s)" % (clean(x["id"]), ", ".join(x["causes"])) for x in rep["needs_person"]))
    if rep["blocked"]:
        lines.append("⛔ Blocked: %s" % ", ".join(
            "%s (%s)" % (clean(x["id"]), "by " + ", ".join(clean(b) for b in x["by"]) if x["by"]
                         else "no open blocker in Plan") for x in rep["blocked"]))
    return "\n".join(lines) + "\n"


def totals_text(rep):
    c, k = count(rep["created"]), count(rep["completed"])
    done, total, pct = rep["attain"]
    rows = ["%-10s %10s %10s" % ("", "Created", "Completed")]
    for _, key, _, label in KINDS:
        rows.append("%-10s %10d %10d" % (label, c[key], k[key]))
    rows += ["", "Stories done  %d of %d (%d%%)" % (done, total, pct)]
    for m in rep["milestones"]:
        p = m["progress"]
        rows.append("%s  %d of %d (%d%%)  %s" % (clean(m["id"]), p.get("done", 0), p["total"], p["percent"],
                                                short(m["fields"].get("title"))))
    text = "📈 *Totals* · %s to %s (%d h)\n```\n%s\n```\n" % (show(rep["since"]), show(rep["now"]), rep["hours"],
                                                            "\n".join(rows))
    return text


def item_line(rec):
    url = link(rec)
    ref = "<%s|%s>" % (url, clean(rec["id"])) if url else clean(rec["id"])
    return "• %s %s" % (ref, short(rec["fields"].get("title")))


def list_text(head, groups):
    """The cut: each subsection keeps its header; the items share the characters that the headers leave."""
    n = sum(len(v) for v in groups.values())
    first = "%s (%d)" % (head, n)
    subs = [(emoji, label, [item_line(r) for r in groups[key]]) for _, key, emoji, label in KINDS if groups[key]]
    headers = ["%s *%s* (%d)" % (emoji, label, len(lines)) for emoji, label, lines in subs]
    left = LIMIT - len(first) - 1 - sum(len(h) + 1 for h in headers)
    out = [first]
    for i, (_emoji, _label, lines) in enumerate(subs):
        part = left // (len(subs) - i)
        need = sum(len(x) + 1 for x in lines)
        out.append(headers[i])
        if need <= part:
            out += lines
            left -= need
            continue
        used, written = 0, 0
        for x in lines:
            more = "… and %d more" % (len(lines) - written - 1)
            if used + len(x) + 1 + len(more) + 1 > part:
                break
            out.append(x)
            used += len(x) + 1
            written += 1
        more = "… and %d more" % (len(lines) - written)
        out.append(more)
        used += len(more) + 1
        left -= used
    return "\n".join(out) + "\n"


def write_files(rep, folder):
    os.makedirs(folder, exist_ok=True)
    texts = {"title.txt": title_text(rep)}
    if not rep["empty"]:
        texts["totals.txt"] = totals_text(rep)
        texts["created.txt"] = list_text("🆕 *Created*", rep["created"])
        texts["completed.txt"] = list_text("✅ *Completed*", rep["completed"])
    for name in FILES:
        path = os.path.join(folder, name)
        if name in texts:
            with open(path, "w", encoding="utf-8") as f:
                f.write(texts[name])
        elif os.path.exists(path):
            os.remove(path)
    return [n for n in FILES if n in texts]


def summary(rep, files):
    return {"since": rep["since"].strftime("%Y-%m-%dT%H:%MZ"), "now": rep["now"].strftime("%Y-%m-%dT%H:%MZ"),
            "hours": rep["hours"], "empty": rep["empty"], "files": files,
            "created": count(rep["created"]), "completed": count(rep["completed"]),
            "needs_person": rep["needs_person"], "blocked": rep["blocked"],
            "store": "ok" if rep["store_ok"] else "unavailable"}
