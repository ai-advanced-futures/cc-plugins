#!/usr/bin/env python3
"""Count how often the sessions of the team read a rule file of docs/adlc/rules/ before the action of that file.

usage: python3 sofa_rule_reads.py --repo <main folder> [--days N] [--json]

Section 2 of `docs/adlc.md` has a table "Before you | Read in full", so a session reads a rule file only just before its
action. This script shows if that is true. It reads the logs of the sessions of the store, and of their subagents. A context
starts with a session, with a subagent and after each compaction, because the text of a file does not stay after it. For each
rule file, the script counts the contexts that do its action, and the contexts that had the text of the file before their
first action. It looks for the text and not for the call, because a plugin can cut the text of a result with no error, and
because a session can read a file in many ways. Half of the lines are sufficient: the file can change in these days.
A context that is older than the rule file does not count. A result below SHARE, of MIN contexts or more, is `below`: then the
limits of the file go into the line of section 2, or a hook keeps the action. The updater runs the script (its role file).

The hook `push-rule-guard` imports this file before each push of a station, so it imports only small modules before `main`.
It only reads. Exit 0: counted, or `docs/adlc.md` names no rule file. Exit 2: usage, or a file that cannot be read.
"""
import glob
import io
import json
import os
import re
import sys

from sofa_merge_events import secs, strip_heredocs, text_of

FOLDER = "docs/adlc/rules/"
SHARE, MIN = 0.9, 10

# A part of a command starts at the start of the text, after an operator, or after a word such as `then`. Before its program
# can come `NAME=value` words, and a program that runs another program, with its options, a number, a name or a text.
START = (r"(?:^|[;&|(){\n!]|\b(?:then|do|else|if|elif|while|until)\s)\s*(?:(?:[A-Za-z_]\w*=\S*"
         r"|(?:\S*/)?(?:rtk|sofa-github|env|command|exec|time|timeout|nohup|nice|caffeinate|bash|sh|zsh|perl)|bypass|proxy"
         r"|-\S+|\d+\w?|[A-Z][A-Z0-9_]+|''|\$\{?\w+\}?)\s+)*(?:\S*/)?")
# A push is the git subcommand `push` (PLAN-BUG-52): `git stash push`, `git config push.default` and `git help push` are none.
# A dry run (`--dry-run`, or `n` in a group of short options) pushes nothing.
PUSH_HEAD = START + r"git(?:\s+(?:-C|-c|--git-dir|--work-tree|--namespace)(?:=|\s+)\S+|\s+--?[\w-]+(?:=\S+)?)*\s+push(?=[\s;&|)]|$)"
PUSH = re.compile(PUSH_HEAD + r"(?![^|;&\n]*\s(?:--dry-run|-[a-zA-Z0-9]*n[a-zA-Z0-9]*)(?=\s|$))")
OPERATOR = re.compile(r"(?:^|-)orchestrator(?:-\d+)?$")
STARTER = re.compile(r"(?:^|-)(?:orchestrator|updater)(?:-\d+)?$")
# The action of each rule file: the tool, the text of the call, and the sessions that do it (None: each session and its
# subagents). A command is searched as `plain` gives it. A rule file that is not here has an action that no text shows.
ACTIONS = {
    "push.md": ("Bash", PUSH, None),
    "pr-text.md": ("Bash", re.compile(
        START + r"(?:gh\s+pr\s+(?:create|edit|merge)\b|sofa-post-verdict\s+--"
        r"|gh\s+api\b(?=[^|;&\n]*/pulls\b)(?=[^|;&\n]*\s(?:(?:-X|--method)[ =]?(?:POST|PATCH|PUT)\b|-[fF]\s|--input\b)))"), None),
    "live-run.md": ("Bash", re.compile(START + r"(?:claude\b[^|;&\n]*\s(?:-p|--print)(?=\s|$)|tmux\s+-L\s)"), None),
    "plan-and-store.md": ("Bash", re.compile(
        START + r"sofa-plan\s(?:[^|;&\n]*\s)??(?:claim|expire|link|new|release|set"
                      r"|(?<!publication )status)(?=\s|$)"), None),
    "chat.md": ("Bash", re.compile(START + r"sofa-(?:chat|slack)\s(?:[^|;&\n]*\s)??post(?=\s|$)"), None),
    "cards.md": ("SendMessage", re.compile(
        r"\s*(?:ASK ·|BLOCKED ·[^\n]*·\s*(?:user step|decision)\b"
        r"|BLOCKED ·(?:[^\n]*\n){1,5}[^\w\n]*[Tt]ag:\s*(?:user step|decision)\b)"), None),
    "start-and-resume.md": ("SendMessage", re.compile(r"\s*DONE ·[^·\n]*· ready\b"), None),
    "flows.md": ("SendMessage", re.compile(r"\s*TASK ·"), OPERATOR),
    "start-a-session.md": ("Bash", re.compile(
        START + r"(?:dispatch\.sh\s(?:[^|;&\n]*\s)??--role\b|claude\s+stop\s)"), STARTER),
}
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", re.S)
WORD = re.compile(r"[\w./:=@%+,${}~-]+")


def plain(command):
    """COMMAND with no body of a heredoc and no text in quotes, because a shell runs no program that is only named there. A
    text in quotes that is 1 plain word, for example a path, stays with no quotes."""
    return QUOTED.sub(lambda m: m[0][1:-1] if WORD.fullmatch(m[0][1:-1]) else "''", strip_heredocs(command.replace("\\\n", " ")))


def pushes(command):
    """True when COMMAND pushes with git."""
    return bool(PUSH.search(plain(command)))


def acts(call, name, who, subagent):
    """True when the tool call CALL is the action of the rule file NAME, in the session WHO or in its subagent."""
    tool, pattern, only = ACTIONS[name]
    if call.get("name") != tool or (only and (subagent or not only.search(who))):
        return False
    given = call.get("input") or {}
    if tool == "Bash":
        return bool(pattern.search(plain(str(given.get("command") or ""))))
    return bool(pattern.match(str(given.get("message") or given.get("content") or "")))


def parsed(line):
    """The log line LINE as an object. A line that is not complete yet gives {}."""
    try:
        row = json.loads(line)
    except ValueError:
        return {}
    return row if isinstance(row, dict) else {}


def blocks(row, kind):
    """The blocks of the message in the log line ROW, when the line has the type KIND: `assistant` is a message of the model, and
    `user` is a message to it. Other lines can hold a copy of a message, for example `api-request-blob`."""
    message = row.get("message") if row.get("type") == kind else None
    content = message.get("content") if isinstance(message, dict) else None
    content = [{"type": "text", "text": content}] if isinstance(content, str) else content
    return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []


def compaction(line):
    """The log line LINE as an object when it is the mark of a compaction, else {}."""
    row = parsed(line) if b"compact_boundary" in line else {}
    return row if row.get("type") == "system" and row.get("subtype") == "compact_boundary" else {}


def kept_from(data, mark, end):
    """The place in the log DATA of the first message that stays after the compaction MARK. A compaction keeps the newest
    messages word for word, and they are just before its mark, so the search goes back from it: `preservedSegment` names the
    first one. END is the place after the mark, and the answer when the compaction keeps nothing."""
    meta = mark.get("compactMetadata")
    segment = meta.get("preservedSegment") if isinstance(meta, dict) else None
    head = segment.get("headUuid") if isinstance(segment, dict) else None
    at = data.rfind(b'"uuid":"%s"' % str(head).encode(), 0, end) if head else -1
    return data.rfind(b"\n", 0, at) + 1 if at >= 0 else end


def context_now(data):
    """The part of the log DATA (bytes, or a map of its file) that its session still has after its last compaction."""
    end = len(data)
    while True:
        at = data.rfind(b"compact_boundary", 0, end)
        if at < 0:
            return data[:]  # the bytes of a map
        first, last = data.rfind(b"\n", 0, at) + 1, data.find(b"\n", at)
        last = len(data) if last < 0 else last + 1
        mark = compaction(data[first:last])
        if mark:
            return data[kept_from(data, mark, last):]
        end = first


def shown(data):
    """The text that the model got in the log DATA (bytes): its prompts and the results of its tools. It leaves out the other
    fields of a line, because `toolUseResult` can hold text that the model did not get: the output of a command that was too
    large for a result, or the full file of an edit."""
    texts = []
    for line in data.split(b"\n"):
        for block in blocks(parsed(line), "user") if b'"user"' in line else []:
            texts.append(text_of(block.get("content") if block.get("type") == "tool_result" else block.get("text")))
    return "\n".join(texts)


def held(data, text):
    """Yield, for each line of TEXT, if the model got it in the log DATA (bytes)."""
    given = shown(data)
    for line in map(str.strip, text.split("\n")):
        if line:
            yield line in given


def contexts(data, texts, who, subagent=False):
    """Yield (start, {name: (time of the first action, True when the context had the text before)}) of each context of the log
    DATA. TEXTS is {name: text of the rule file}."""
    start, begin, at, did = 0.0, 0, 0, {}  # the time and the place of the start of the context, the place of the line, the actions
    for line in io.BytesIO(data):
        if not start:
            start = secs(parsed(line).get("timestamp")) or 0.0
        if b'"tool_use"' in line:
            row = parsed(line)
            for call in blocks(row, "assistant"):
                for name, text in texts.items():
                    if name not in did and acts(call, name, who, subagent):
                        lines = list(held(data[begin:at], text))
                        did[name] = (secs(row.get("timestamp")) or 0.0, 2 * sum(lines) >= len(lines))
        elif mark := compaction(line):
            yield start, did
            begin = kept_from(data, mark, at + len(line))
            start, did = secs(mark.get("timestamp")) or 0.0, {}
        at += len(line)
    yield start, did


def subagent_logs(log, name=None):
    """The logs of the subagents of the session with the log LOG, or only the one of the subagent NAME. They are below the
    folder of the session, and a workflow has 1 more folder there."""
    return glob.glob(os.path.join(glob.escape(os.path.splitext(log)[0]), "subagents", "**", (glob.escape(name) if name else "*") + ".jsonl"),
                     recursive=True)


def logs(root, sessions):
    """Yield (path, name of the session, True for a subagent) of each log below ROOT of SESSIONS {id: name}. It walks ROOT
    1 time, because a search for each id is slow with many project folders."""
    for path in root.glob("*/*.jsonl"):
        if path.stem in sessions:
            yield path, sessions[path.stem], False
            for sub in subagent_logs(path):
                yield type(path)(sub), sessions[path.stem], True


def state_of(name, actions, read):
    if name not in ACTIONS:
        return "no pattern"
    return "few" if actions < MIN else "below" if read < SHARE * actions else "ok"


def main(argv=None):
    import argparse
    import sqlite3
    import subprocess
    import time
    from pathlib import Path

    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--repo", required=True, help="the main folder of the team")
    parser.add_argument("--days", type=float, default=7, help="count the actions of the last DAYS days (default: 7)")
    parser.add_argument("--json", action="store_true", help="print 1 JSON object")
    args = parser.parse_args(argv)
    import sofa_state
    import sofa_store
    from story_station import rule_files

    repo = Path(args.repo).resolve()
    try:
        files = [path[len(FOLDER):] for path in rule_files((repo / "docs/adlc.md").read_text(encoding="utf-8"))]
        texts = {name: (repo / FOLDER / name).read_text(encoding="utf-8") for name in files if name in ACTIONS}
        store = sofa_store.open_read(repo / ".sofa/state.db")
        sessions = dict(store.execute("SELECT id, name FROM usage_logs ORDER BY at, id").fetchall())
        store.close()
    except (OSError, UnicodeDecodeError, sqlite3.Error) as error:
        print(f"sofa_rule_reads: {error}", file=sys.stderr)
        return 2
    since = time.time() - args.days * 86400
    born = {}
    for name in files:
        # --no-show-signature: with log.showSignature=true, git prints the lines of gpg before the time.
        found = subprocess.run(["git", "-C", str(repo), "log", "-1", "--no-show-signature", "--diff-filter=A", "--format=%ct", "--",
                                FOLDER + name], capture_output=True, text=True, timeout=60, start_new_session=True)
        born[name] = float(found.stdout.strip() or 0)
    counts = {name: [0, 0] for name in files}
    total = 0
    for path, who, subagent in logs(sofa_state.logs_root(), sessions):
        try:
            if path.stat().st_mtime < since:
                continue
            data = path.read_bytes()
        except OSError:  # Claude Code removes an old log
            continue
        for start, did in contexts(data, texts, who, subagent):
            new = {name: read for name, (at, read) in did.items() if at >= since and start >= born[name]}
            total += 1 if new else 0
            for name, read in new.items():
                counts[name][0] += 1
                counts[name][1] += read
    rows = [{"file": name, "actions": n, "read": k, "share": k * 100 // n / 100 if n else None, "state": state_of(name, n, k)}
            for name, (n, k) in sorted(counts.items())]
    if args.json:
        print(json.dumps({"days": args.days, "contexts": total, "files": rows}))
        return 0
    if not rows:
        print("docs/adlc.md names no rule file, so there is nothing to count.")
        return 0
    print(f"Contexts of the last {args.days:g} days that read the rule file before its first action ({total} contexts):")
    for row in rows:
        result = row["state"] if row["state"] == "no pattern" else f"{row['read']} of {row['actions']}"
        share = f"{row['share'] or 0:.0%}"
        note = {"below": f"{share}, below {SHARE:.0%}", "ok": share, "few": "few"}.get(row["state"], "")
        print(f"{row['file']:<24} {result:>12}  {note}".rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
