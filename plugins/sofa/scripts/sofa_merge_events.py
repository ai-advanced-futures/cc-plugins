"""The merge events of the merger (PLAN-STORY-972): the log scan and the timing split.

`sofa-state` owns the tables and the commands. This module holds the pure parts: it reads the Claude Code session
logs of a station, finds the evidence of the spec (section 2), and computes the timing split (section 4). It writes no
row and makes no network call.
"""

import hashlib
import json
import os
import re
import shlex
from datetime import datetime, timezone

SCHEMA = """
-- PLAN-STORY-972: append-only events of merge, gate and helper attempts. No command updates or deletes a row.
CREATE TABLE IF NOT EXISTS merge_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, kind TEXT, source TEXT, at TEXT,
    log_file TEXT, log_line INTEGER, end_at TEXT, pr INTEGER, head TEXT, base TEXT, gate TEXT, result TEXT,
    session TEXT, station TEXT, holder TEXT, lease_generation INTEGER, agent_id TEXT, sofa_version TEXT,
    detail TEXT, recorded_at TEXT);
CREATE INDEX IF NOT EXISTS merge_events_pr_head ON merge_events (pr, head);
CREATE INDEX IF NOT EXISTS merge_events_session ON merge_events (session);
CREATE INDEX IF NOT EXISTS merge_events_kind_at ON merge_events (kind, at);
-- The read offset and the line count of each log that `merge scan` read (the sha256 of the path).
CREATE TABLE IF NOT EXISTS merge_scan_files (file TEXT PRIMARY KEY, offset INTEGER, line INTEGER);
"""

COLUMNS = ["key", "kind", "source", "at", "log_file", "log_line", "end_at", "pr", "head", "base", "gate", "result",
           "session", "station", "holder", "lease_generation", "agent_id", "sofa_version", "detail"]

HELPER_SKILL = "sofa:merge-gate-check"
HOLD = 2000
GATE_SCRIPTS = {"merge-only": "merge-only", "version-line": "version-line", "rebuild": "rebuild",
                "fix-only": "fix-only", "file-class": "file-class", "merge-gate-ci-wait": "ci-wait",
                "document-fix": "document-fix"}
LEASE_VERBS = {"take": re.compile(r"^generation [0-9]+ expires \S+$", re.M),
               "renew": re.compile(r"^generation [0-9]+ expires \S+$", re.M),
               "check": re.compile(r"^generation [0-9]+ ok$", re.M),
               "release": re.compile(r"^released$", re.M)}
LINE_TYPES = {"user", "assistant", "system", "attachment"}
# A task notification that comes while the session is busy is an `attachment` line of the type `queued_command`
# (2 of 22 helper ends in the probe log of 2026-12-07); only its notification is read.
_HEX40 = re.compile(r"[0-9a-f]{40}")
_VERSION = re.compile(r"/sofa/([0-9]+\.[0-9]+\.[0-9]+)/")
_NOTE = re.compile(r"<task-notification>.*?</task-notification>", re.S)
_TASK_ID = re.compile(r"<task-id>\s*([^<\s]+)\s*</task-id>")
_STATUS = re.compile(r"<status>\s*([^<\s]+)\s*</status>")
_PULLS = re.compile(r"(?:^|/)pulls/([0-9]+)(?:/|$)")
_SEPARATORS = {"&&", "||", ";", "|", "&", ";;", "|&"}
# Bytes that a line must hold to be read as JSON: the filter of the fast path (as read_old of sofa-state).
_WANT = (b'"tool_use"', b'"tool_result"', b"task-notification", b"isCompactSummary", b"compact_boundary")


def path_key(path):
    return hashlib.sha256(str(path).encode("utf-8", "surrogateescape")).hexdigest()


def log_time(text):
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return ""
    if t.tzinfo is None:
        return ""
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"


def sofa_version(*texts):
    for text in texts:
        m = _VERSION.search(text or "")
        if m:
            return m.group(1)
    return "unavailable"


def text_of(content):
    """The text of a message content or of a tool_result content (a string or a list of text blocks)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


_HEREDOC = re.compile(r"(?<!<)<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def strip_heredocs(command):
    """COMMAND with the body of each heredoc removed, so a body line is never read as a command. A `<<<` is a string. A
    `<<WORD` with no closing line is a text in quotes or a number (`$((1 << n))`), so the lines after it stay."""
    out, rest = [], command.split("\n")
    while rest:
        out.append(rest.pop(0))
        for mark in _HEREDOC.finditer(out[-1]):
            end = next((i for i, line in enumerate(rest) if line.strip() == mark.group(2)), None)
            if end is not None:
                del rest[:end + 1]
    return "\n".join(out)


def words_of(command):
    """The shell words of COMMAND, with each separator as its own word; None when the shell text does not parse."""
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return None


_ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", re.S)
_VAR = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")


def simple_commands(command):
    """The simple commands of 1 Bash call, as word lists, with `cd`, the `VAR=value` prefixes and the plain
    assignments removed, and each `$VAR` of an earlier assignment of the call put in place. None when the shell text
    does not parse. A text that only names a command (an echo, a heredoc, a grep pattern) gives no simple command
    that starts with it, because only the first word of a command counts."""
    if not isinstance(command, str):
        return None
    words = words_of(strip_heredocs(command).replace("\\\n", " ").replace("\n", " ; "))
    if words is None:
        return None
    out, cur, env = [], [], {}
    for w in words + [";"]:
        if w not in _SEPARATORS:
            cur.append(w)
            continue
        while cur and _ASSIGN.match(cur[0]):
            m = _ASSIGN.match(cur.pop(0))
            env[m.group(1)] = _VAR.sub(lambda v: env.get(v.group(1) or v.group(2), v.group(0)), m.group(2))
        if cur and cur[0] != "cd":
            out.append([_VAR.sub(lambda v: env.get(v.group(1) or v.group(2), v.group(0)), x) for x in cur])
        cur = []
    return out


def gh_words(words):
    """The words after `gh` when the command is `gh ...` or `<path>/sofa-github gh ...`, else None."""
    if not words:
        return None
    if os.path.basename(words[0]) == "gh":
        return words[1:]
    if os.path.basename(words[0]) == "sofa-github" and len(words) > 1 and words[1] == "gh":
        return words[2:]
    return None


def _merge_of(words):
    rest = gh_words(words)
    if not rest:
        return None
    if len(rest) >= 3 and rest[0] == "pr" and rest[1] == "merge" and rest[2].isdigit():
        return int(rest[2])
    if rest[0] == "api":
        method = None
        for i, w in enumerate(rest):
            if w in ("-X", "--method") and i + 1 < len(rest):
                method = rest[i + 1].upper()
            elif w.startswith("--method="):
                method = w.split("=", 1)[1].upper()
            elif w.startswith("-X") and len(w) > 2:
                method = w[2:].upper()
        for w in rest[1:]:
            m = re.search(r"(?:^|/)pulls/([0-9]+)/merge$", w)
            if m and method == "PUT":
                return int(m.group(1))
    return None


def merge_pr(command):
    """The PR number of the merge command of the call (`gh pr merge <n>` or `gh api -X PUT .../pulls/<n>/merge`,
    with or without `sofa-github` first), else None."""
    for words in simple_commands(command) or []:
        pr = _merge_of(words)
        if pr is not None:
            return pr
    return None


def api_pr(command):
    """(True, PR or None) when the first simple command of the call is a GitHub API call (`gh api`, `gh pr`), else
    (False, None). A call with a merge command is not an API call."""
    cmds = simple_commands(command) or []
    rest = gh_words(cmds[0]) if cmds else None
    if not rest or rest[0] not in ("api", "pr") or merge_pr(command) is not None:
        return False, None
    if rest[0] == "pr" and len(rest) >= 3 and rest[2].isdigit():
        return True, int(rest[2])
    for w in rest[1:]:
        m = _PULLS.search(w)
        if m:
            return True, int(m.group(1))
    return True, None


def lease_verbs(command):
    """The verbs of each simple command `<path>/sofa-state ... lease <verb>` of the call, in order."""
    out = []
    for words in simple_commands(command) or []:
        if not words or not words[0].endswith("/sofa-state"):
            continue
        for i, w in enumerate(words[1:-1], 1):
            if w == "lease" and words[i + 1] in LEASE_VERBS:
                out.append(words[i + 1])
                break
    return out


def lease_verb(command):
    verbs = lease_verbs(command)
    return verbs[0] if verbs else None


def gate_of(command):
    """The gate name when a simple command of the call starts with a gate script of the check helper, else None."""
    for words in simple_commands(command) or []:
        gate = GATE_SCRIPTS.get(os.path.basename(words[0]))
        if gate:
            return gate
    return None


def bash_result(result_text, is_error):
    """The exit code of a Bash tool_result: 0 with no error, else the number of `Exit code N`, else None."""
    if not is_error:
        return 0
    m = re.match(r"\s*Exit code ([0-9]+)", result_text or "")
    return int(m.group(1)) if m else None


def gate_result(gate, code, text):
    if gate == "ci-wait" and code is not None and code != 0:
        last = [x for x in (text or "").strip().splitlines() if x.strip()]
        if last and last[-1].rstrip().endswith("start ci-wait again"):
            return "pending"
    if code == 0:
        return "pass"
    if code == 1:
        return "fail"
    return "uncertain"


def _int(text):
    return int(text) if isinstance(text, str) and text.isdigit() else None


def read_lines(path, offset, line_no):
    """The full lines of PATH after byte OFFSET as (line number, byte offset of the line, bytes), and the end.

    A file that is shorter than OFFSET was cut or replaced, so it is read again from 0."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size < offset:
            offset, line_no = 0, 0
        f.seek(offset)
        data = f.read(size - offset)
    end = data.rfind(b"\n") + 1
    out, pos = [], offset
    for raw in data[:end].split(b"\n")[:-1] if end else []:
        line_no += 1
        out.append((line_no, pos, raw))
        pos += len(raw) + 1
    return out, offset + end, line_no


def scan_log(path, offset, line_no, session, station, helper_of=None, known_agents=frozenset()):
    """The events of 1 log after OFFSET.

    HELPER_OF is the agent ID when PATH is the log of a check helper; then only `gate-call` events come from it.
    KNOWN_AGENTS are the agent IDs of the dispatches that the store already has, so a notification in a later scan
    still matches. Return (events, agents, safe offset, safe line count). A tool_use with no tool_result yet keeps the
    safe offset before its line, so the next scan reads it again (the key keeps each event 1 time)."""
    lines, end, last_line = read_lines(path, offset, line_no)
    file_key = path_key(path)
    uses, events, agents = {}, [], set(known_agents)
    safe = (end, last_line)
    pending = {}
    for n, pos, raw in lines:
        if not any(w in raw for w in _WANT):
            continue
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") not in LINE_TYPES:
            continue
        at = log_time(d.get("timestamp"))
        msg = d.get("message") if isinstance(d.get("message"), dict) else {}
        content = msg.get("content")
        base = {"source": "log", "log_file": file_key, "log_line": n, "session": session, "station": station}
        if helper_of is None and (d.get("isCompactSummary") is True
                                  or (d.get("type") == "system" and d.get("subtype") == "compact_boundary")):
            events.append(dict(base, key=f"log:{session}:compact:{d.get('uuid') or n}", kind="compaction", at=at,
                               sofa_version="unavailable"))
        if d.get("type") == "assistant" and isinstance(content, list):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("id"), str):
                    kind = _use_kind(b, helper_of)
                    if kind:
                        uses[b["id"]] = (n, pos, at, b, kind)
                        pending[b["id"]] = (pos, n - 1)
        if d.get("type") == "attachment":
            att = d.get("attachment") if isinstance(d.get("attachment"), dict) else {}
            content = att.get("prompt") if att.get("type") == "queued_command" else None
        elif d.get("type") != "user":
            continue
        if helper_of is None:
            for note in _NOTE.findall(text_of(content)):
                tid, status = _TASK_ID.search(note), _STATUS.search(note)
                if tid and tid.group(1) in agents:
                    events.append(dict(base, key=f"log:{session}:end:{tid.group(1)}", kind="helper-end", at="",
                                       end_at=at, agent_id=tid.group(1), result=status.group(1) if status else "",
                                       sofa_version="unavailable"))
        if not isinstance(content, list):
            continue
        for b in content:
            if not (isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in uses):
                continue
            un, upos, uat, use, kind = uses.pop(b["tool_use_id"])
            pending.pop(b["tool_use_id"], None)
            text = text_of(b.get("content"))
            ev = _event(kind, use, d, text, b.get("is_error") is True, at, uat, dict(base, log_line=un), session,
                        helper_of)
            for e in ev:
                events.append(e)
                if e["kind"] == "helper-dispatch" and e.get("agent_id"):
                    agents.add(e["agent_id"])
    # A tool_use with no tool_result holds the offset, so the next scan pairs it. A use more than HOLD lines before
    # the end never gets its result (an interrupted call), so it does not hold the offset.
    held = [v for v in pending.values() if last_line - v[1] <= HOLD]
    if held:
        safe = min(held)
    return events, agents - set(known_agents), safe[0], safe[1]


def _use_kind(b, helper_of):
    name, inp = b.get("name"), b.get("input") if isinstance(b.get("input"), dict) else {}
    if helper_of is not None:
        return "gate" if name == "Bash" and gate_of(str(inp.get("command", ""))) else None
    if name == "Skill" and inp.get("skill") == HELPER_SKILL:
        return "dispatch"
    if name != "Bash":
        return None
    cmd = str(inp.get("command", ""))
    return "bash" if merge_pr(cmd) is not None or lease_verbs(cmd) or api_pr(cmd)[0] else None


def _event(kind, use, d, text, is_error, at, uat, base, session, helper_of):
    inp = use.get("input") or {}
    tid = use["id"]
    cmd = str(inp.get("command", ""))
    version = sofa_version(cmd, str(inp.get("args", "")), text)
    if kind == "dispatch":
        r = d.get("toolUseResult") if isinstance(d.get("toolUseResult"), dict) else {}
        agent = r.get("agentId") if isinstance(r.get("agentId"), str) else ""
        w = str(inp.get("args", "")).split()
        pr = _int(w[0]) if w else None
        head = w[1] if len(w) > 1 and _HEX40.fullmatch(w[1]) else ""
        bc = w[3] if len(w) > 3 and _HEX40.fullmatch(w[3]) else ""
        out = [dict(base, key=f"log:{session}:{tid}", kind="helper-dispatch",
                    at=at if "background" in r else uat, pr=pr, head=head, base=bc,
                    agent_id=agent, result=str(r.get("status") or ""), sofa_version=version,
                    detail="background" if "background" in r else "foreground")]
        # A helper with no `background` key ran in the foreground: its tool_result is its end (probe L3).
        if agent and "background" not in r and r.get("status") == "forked":
            out.append(dict(base, key=f"log:{session}:end:{agent}", kind="helper-end", at="", end_at=at,
                            agent_id=agent, pr=pr, head=head, base=bc, result="completed", sofa_version=version))
        return out
    code = bash_result(text, is_error)
    if kind == "gate":
        gate = gate_of(cmd)
        fc = _CLASS_LINE.search(text or "") if gate == "file-class" else None
        return [dict(base, key=f"log:{helper_of}:{tid}", kind="gate-call", at=uat, end_at=at, gate=gate,
                     result=gate_result(gate, code, text), agent_id=helper_of, sofa_version=version,
                     detail=f"class {fc.group(1)}" if fc else "")]
    out = []
    # 1 call can hold more than 1 of these commands (`$S/sofa-state lease check && gh pr merge <n>`); the merge-call
    # keeps the key of the spec, and each lease-call adds its place in the call.
    for i, verb in enumerate(lease_verbs(cmd)):
        ok = LEASE_VERBS[verb].search(text or "") is not None and (code == 0 or merge_pr(cmd) is not None)
        out.append(dict(base, key=f"log:{session}:{tid}" + (f":lease:{i}" if i or merge_pr(cmd) else ""),
                        kind="lease-call", at=uat, end_at=at, detail=verb, result="ok" if ok else "error",
                        sofa_version=version))
    pr = merge_pr(cmd)
    if pr is not None:
        out.append(dict(base, key=f"log:{session}:{tid}", kind="merge-call", at=uat, end_at=at, pr=pr,
                        result="ok" if code == 0 else "error", sofa_version=version))
    elif not out:
        hexes = _HEX40.findall(strip_heredocs(cmd))
        out.append(dict(base, key=f"log:{session}:{tid}", kind="api-call", at=uat, end_at=at, pr=api_pr(cmd)[1],
                        head=hexes[0] if len(set(hexes)) == 1 else "",
                        result="ok" if code == 0 else "error", sofa_version=version))
    return out


_CLASS_LINE = re.compile(r"^class (code|docs|test|workflow)\s*$", re.M)
FILE_CLASSES = ["code", "docs", "test", "workflow"]


def file_class(files):
    """The class of a PR from its changed files, with the rules of the gate scripts/merge-gates/file-class."""
    if not files:
        return None
    doc = lambda f: f.startswith("docs/") or f.endswith(".md")
    test = lambda f: f.startswith("tests/") or "/tests/" in f
    if any(f.startswith(".github/workflows/") for f in files):
        return "workflow"
    if all(doc(f) for f in files):
        return "docs"
    if all(doc(f) or test(f) for f in files):
        return "test"
    return "code"


# --- the timing split (spec section 4) ---

CLASSES = ["merge", "integration", "API wait", "CI wait", "helper run"]


def secs(text):
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def union(spans):
    """The spans as a sorted list of disjoint (start, end) pairs."""
    out = []
    for s, e in sorted((s, e) for s, e in spans if e > s):
        if out and s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def length(spans):
    return sum(e - s for s, e in union(spans))


def minus(spans, taken):
    """The parts of SPANS (disjoint) that are not in TAKEN (disjoint)."""
    out = []
    for s, e in spans:
        cur = s
        for ts, te in taken:
            if te <= cur or ts >= e:
                continue
            if ts > cur:
                out.append((cur, ts))
            cur = max(cur, te)
        if cur < e:
            out.append((cur, e))
    return out


def split(start, end, spans):
    """The seconds of the cycle [START, END] in each class. SPANS maps a class to its (start, end) pairs; a pair with
    end None is an open span. Return {class: seconds or "not measured"}, with "queue wait" for the rest."""
    out, taken = {}, []
    for cls in CLASSES:
        pairs = spans.get(cls, [])
        if any(e is None or s is None for s, e in pairs):
            out[cls] = "not measured"
        closed = [(max(s, start), min(e, end)) for s, e in pairs if s is not None and e is not None]
        mine = minus(union(closed), taken)
        if out.get(cls) != "not measured":
            out[cls] = round(length(mine), 3)
        taken = union(taken + mine)
    out["queue wait"] = round((end - start) - length(taken), 3)
    return out


def helper_numbers(spans):
    """The helper union, the helper sum and the largest concurrency of the closed helper SPANS."""
    closed = [(s, e) for s, e in spans if s is not None and e is not None and e >= s]
    points = sorted([(s, 1) for s, _ in closed] + [(e, -1) for _, e in closed], key=lambda p: (p[0], p[1]))
    most = cur = 0
    for _, step in points:
        cur += step
        most = max(most, cur)
    return {"helper_union": round(length(closed), 3), "helper_sum": round(sum(e - s for s, e in closed), 3),
            "max_concurrency": most}
