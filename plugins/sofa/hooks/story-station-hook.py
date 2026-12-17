#!/usr/bin/env python3
"""story-station-hook: the PreToolUse hook of a story station session (ADR-0039).

`dispatch.sh --role story-station --story <id>` puts this hook into the `--settings` of the story station session
only. It is not in `hooks.json`.

The caller of a call is its `agent_type` (a role subagent or a helper subagent), or `station` when the input has no
`agent_type` key (the station session itself). The rule set of the caller in `references/story-station-rules.json`
gives the tools, the subagent types, the write paths and the Bash rules of the caller. The variable
`SOFA_STORY_STATION_RULES` names another rules file (for tests).

Allow: exit 0 with no output. Refuse: 1 line on stderr that names the caller, the tool and the rule, then exit 2.
The hook fails closed: bad JSON, a missing or bad rules file, an unknown input shape, a caller with no rule set, or
any exception gives a refusal.

The Bash rules match the text of the command. A command that hides its text passes: this is not a full boundary
(accepted risk, ADR-0008). The hook does not parse shell. It cuts the text at the shell operators, normalizes each
part, and matches each part and the full text. A normalized part has no shell quote; after a wrapper, an interpreter
or a shell keyword (`bash -c`, `timeout`, `then`) each later word can start the command; git has no option before its
subcommand, and gh has no `-R`/`--repo`.

A judge set (contract contracts-10) has a deny list for programs in general, so a judge runs its tests, linters and
scanners, and an allow list (`program_allow`) for each program of the team and of the system that can write: a
command that starts with such a program must match an allow rule of that program. The only `gh` write of each judge
is 1 comment POST on a PR of its story (`gh api` with the endpoint word `repos/<owner>/<repo>/issues/<n>/comments`):
the hook reads the PR numbers of the story (`SOFA_STORY`) with `sofa-state story show --json`, and the repository
with `git remote get-url origin`. The variable `SOFA_STORY_STATION_STORE_CMD` names another store command (for
tests). With `scratch_writes`, a file program of `scratch_programs` (`rm`, `cp`, `sed -i`, ...) and an output
redirection may write only below /tmp/, /private/tmp/ or the scratchpad folder.

2 more rules of a judge (PLAN-STORY-1237): a `>` in quotes is text when no shell can run the quoted text
(real_redirects()), and a judge can make a new bare repository in a scratch folder and fetch into it
(check_git_scratch()).

The hook splits a command at each space and operator, also in quotes. So each word of a git command of a judge before
the subcommand, and each word of its `git init`, must be a closed word (PLAN-STORY-1244, CLOSED_WORD): then the path
and the subcommand that the hook checks are the path and the subcommand of git.

Side effect (contract contracts-15): on each call of a subagent, when the last heartbeat of this hook for the session
is older than 300 seconds, the hook starts `scripts/sofa-state session heartbeat --name <SOFA_SESSION_NAME>`
detached. A heartbeat fault never changes the decision.
"""
import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.realpath(__file__))
RULES = os.path.join(HERE, "..", "references", "story-station-rules.json")
STATE = os.path.join(HERE, "..", "scripts", "sofa-state")
HEARTBEAT_SECONDS = 300
WRITE_TOOLS = {"Write": "file_path", "Edit": "file_path", "NotebookEdit": "notebook_path"}
AGENT_TOOLS = {"Agent", "Task"}
WRITE_MODES = {"any", "scratch", "none"}
BASH_MODES = {"allow_list", "deny_list"}
SCRATCH = ("/private/tmp", "/tmp")
# simple_only refuses these: ; && || | ` $( > and a newline.
COMPOUND = re.compile(r";|&&|\|\||\||`|\$\(|>|\n|\r")
# The parts of a command, for the match: the text between shell operators.
CUT = re.compile(r"\|\||&&|\$\(|[;|&\n\r()`]")
ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=\S*")
# A word that runs the words after it: a wrapper command, an interpreter or a shell keyword. The hook does not parse
# their options: each later word can start the command that runs (fail closed).
WRAPPERS = {"env", "command", "exec", "nohup", "time", "sudo", "doas", "xargs", "builtin", "nice", "ionice", "timeout",
            "gtimeout", "stdbuf", "caffeinate", "eval", "bash", "sh", "zsh", "dash", "ksh", "fish", "uv", "uvx", "if",
            "then", "else", "elif", "do", "while", "until", "!", "{", "}",
            # The gh write path of the team: `sofa-github gh ...` runs the gh command that follows it.
            "sofa-github",
            # `sofa-no-token '<command>'` runs the command with `sh -c`.
            "sofa-no-token"}
INTERPRETER = re.compile(r"python[0-9.]*")
# The git options before the subcommand that take the next word as their value.
GIT_VALUE_OPTIONS = {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix",
                     "--attr-source"}
# The git options before the subcommand that a judge may give: they select a folder or a pager. Each other option
# (`-c core.pager=...`, `--exec-path`, `--config-env`) is refused, because the allow rules match the subcommand only.
GIT_JUDGE_OPTIONS = {"-C", "--no-pager", "-P", "-p", "--paginate", "--no-optional-locks", "--git-dir", "--work-tree",
                     "--literal-pathspecs", "--no-replace-objects"}
STORE_CMD = os.path.join(HERE, "..", "scripts", "sofa-state")
# The limit of the store read and of the origin read, in seconds. On a machine under load the store read took more than
# 10 s (2026-12-11, with the full suite in progress), and a refusal then loses the verdict comment of a judge. The 3
# reads together (the store, origin, and the bare repository of a fetch) stay below the limit of the hook entry (60 s
# in story_station.py), so the hook always gives its own answer before Claude Code stops it.
STORE_READ_TIMEOUT = 18
STORY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
# The endpoint of the 1 comment POST of a judge: a PR of its story, in the repository of origin.
COMMENT_ENDPOINT = re.compile(r"/?repos/([A-Za-z0-9_.-]+|\{owner\})/([A-Za-z0-9_.-]+|\{repo\})/issues/([0-9]+)/comments")
ORIGIN = re.compile(r"(?:git@github\.com:|(?:https|ssh|git)://(?:[^@/]+@)?github\.com/)([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)"
                    r"(?:\.git)?/?")
# An output redirection: `>`, `>>`, `>|`, also after a file number or `&`; the target word follows.
REDIRECT = re.compile(r">{1,2}\|?[ \t]*(&?)[ \t]*([^\s;|()<>&]*)")
PATH_KINDS = {"all", "last", "after_first", "dd", "in_place"}
# A program that runs a string as shell code, also as an argument (`find -exec sh`): a `>` in a quoted argument can
# then be a redirection, so real_redirects() gives no result.
SHELL_WORDS = ("bash", "sh", "zsh", "dash", "ksh", "csh", "tcsh", "fish", "eval", "exec", "source", ".", "env", "trap",
               "sofa-no-token", "su", "ssh", "script", "watch", "xargs", "parallel")
# The mark of a `>` that is text (in quotes, or after a backslash) in the words of a command, so no check of a program
# reads it as a redirection: in `gh api --jq '>x' -XPUT ...` the word after `>x` is an option of gh.
TEXT_GT = "\x01"
# A path word that the shell does not change: no variable, no glob, no brace and no `~`.
PLAIN_PATH = re.compile(r"/[A-Za-z0-9._/@%+:,-]*")
# A raw word (between 2 spaces) that the shell reads as 1 word with the text of dequote(): each quote closes in the word
# and holds no space, no backslash and no other quote character (dequote() removes each one, also a `'` that is text in
# `"..."`), and there is no backslash, no `$'` and no `$"`. A `$` with no quote after it passes (ADR-0008).
CLOSED_WORD = re.compile(r"""(?:[^'"\\\s$]|\$(?!['"])|'[^'"\\\s]*'|"[^'"\\\s]*")+""")
# An assignment word and the spaces before the next word. Its value can hold quoted spaces and operators, so
# `A='b git status' git commit` is `git commit`. A `$(` in the value can hold no other `(`. The lookahead finds each
# start, also in the value of another match.
ASSIGNED = re.compile(r"""(?<![^\s;&|()`{!])(?=([A-Za-z_]\w*(?:\[[^]\s]*\])?\+?=(?:[^\s'"\\;&|()<>`$]|\\.|'[^']*'"""
                      r"""|"(?:[^"\\$]|\\.|\$(?!\()|\$\([^()]*\))*"|\$\{[^}]*\}|\$\([^()]*\)|\$'(?:[^'\\]|\\.)*'"""
                      r"""|\$(?![{'(]))*) +(?=\S))""", re.S)
# Each match gives 1 more part to check. With no limit, a long text takes more time than Claude Code gives the hook.
MAX_ASSIGNED = 100
# A comment, and a backslash at the end of its line: the line after it is a new command.
COMMENT_CONTINUED = re.compile(r"(?:^|[ \t;&|()`])#[^\n]*\\\n", re.M)
# The options of the `git init --bare` of a judge. The value of `-b` is the next word.
GIT_INIT_OPTION = re.compile(r"-q|--quiet|--initial-branch=[A-Za-z0-9._/-]+|--object-format=sha(?:1|256)")
BARE_FIXTURE = ("a fetch with a refspec writes only into a bare repository below /tmp/, /private/tmp/ or the scratchpad "
                "folder; make it with `git init --bare <path>` first")
OPEN_GIT_WORD = ("each word of a git command of a judge before the subcommand is closed: its quotes close in the word "
                 "and hold no space, newline or other quote, it is not empty, and it has no backslash, no `{`, `<` or "
                 "`>`, and no open `${` or `$[`")


class Refuse(Exception):
    pass


def load_rules():
    path = os.environ.get("SOFA_STORY_STATION_RULES") or RULES
    try:
        with open(path, encoding="utf-8") as f:
            rules = json.load(f)
    except (OSError, ValueError) as e:
        raise Refuse(f"the rules file {path} cannot be read ({e.__class__.__name__})")
    if not isinstance(rules, dict) or rules.get("version") != 1:
        raise Refuse("the rules file has no version 1")
    sets, lists, aliases = rules.get("sets"), rules.get("lists", {}), rules.get("aliases", {})
    if not isinstance(sets, dict) or not isinstance(lists, dict) or not isinstance(aliases, dict):
        raise Refuse("the rules file has a bad sets, lists or aliases object")
    return rules


def regexes(items, lists, depth=0):
    """The compiled regexes of a list. An item `@name` takes the list `name` of `lists`."""
    if not isinstance(items, list) or depth > 4:
        raise Refuse("the rules file has a bad regex list")
    out = []
    for item in items:
        if not isinstance(item, str):
            raise Refuse("the rules file has a regex that is not a string")
        if item.startswith("@"):
            if item[1:] not in lists:
                raise Refuse(f"the rules file names no list {item}")
            out.extend(regexes(lists[item[1:]], lists, depth + 1))
            continue
        try:
            out.append(re.compile(item, re.S))  # re.S: a deny rule also sees a text of more than 1 line
        except re.error:
            raise Refuse(f"the rules file has a bad regex {item!r}")
    return out


def rule_set(rules, caller):
    """The checked rule set of the caller. A caller with no rule set is refused."""
    sets, aliases = rules["sets"], rules.get("aliases", {})
    name = aliases.get(caller, caller)
    rs = sets.get(name) if isinstance(name, str) else None
    if not isinstance(rs, dict):
        raise Refuse("the caller has no rule set")
    tools, types, write = rs.get("tools"), rs.get("agent_types", []), rs.get("write_paths")
    bash = rs.get("bash", {})
    if (not isinstance(tools, list) or not all(isinstance(t, str) for t in tools)
            or not isinstance(types, list) or not all(isinstance(t, str) for t in types)
            or write not in WRITE_MODES or not isinstance(bash, dict)
            or bash.get("mode", "allow_list") not in BASH_MODES or not isinstance(rs.get("mcp", False), bool)
            or not isinstance(bash.get("simple_only", True), bool)):
        raise Refuse(f"the rule set {name} has a bad shape")
    lists = rules.get("lists", {})
    programs = bash.get("program_allow", {})
    if (not isinstance(programs, dict) or not all(isinstance(k, str) and k for k in programs)
            or not isinstance(bash.get("scratch_writes", False), bool)
            or not isinstance(bash.get("comment_post", False), bool)):
        raise Refuse(f"the rule set {name} has a bad shape")
    scratch = rules.get("scratch_programs", {}) if bash.get("scratch_writes", False) else {}
    if not isinstance(scratch, dict) or not all(
            isinstance(v, dict) and v.get("paths") in PATH_KINDS
            and all(isinstance(v.get(k, []), list) and all(isinstance(x, str) for x in v.get(k, []))
                    for k in ("refuse", "value_options", "script_options"))
            and isinstance(v.get("refuse_short", ""), str) for v in scratch.values()):
        raise Refuse("the rules file has a bad scratch_programs object")
    return {"tools": set(tools), "mcp": rs.get("mcp", False), "agent_types": set(types), "write_paths": write,
            "mode": bash.get("mode", "allow_list"), "simple_only": bash.get("simple_only", True),
            "allow": regexes(bash.get("allow", []), lists), "deny": regexes(bash.get("deny", []), lists),
            "programs": {k: regexes(v, lists) for k, v in programs.items()}, "scratch": scratch,
            "scratch_writes": bash.get("scratch_writes", False), "comment_post": bash.get("comment_post", False)}


def dequote(word):
    """The word with no shell quote and no backslash: `g''h`, `"merge"` and `g\\h` run as `gh`, `merge` and `gh`."""
    return re.sub(r"""['"\\]""", "", re.sub(r"""\$(?=['"])""", "", word))


def dequoted_words(text):
    """The words of a text between spaces, each with no shell quote, with no empty word."""
    return [w for w in (dequote(w) for w in text.split(" ")) if w]


def closed(word):
    """True when the raw word is a closed word (CLOSED_WORD) that dequote() does not make empty."""
    return bool(CLOSED_WORD.fullmatch(word) and dequote(word))


def makes_words(word):
    """True when the shell can give git other words than the text of a closed raw word: the word has a `{`, `<` or `>`
    (a brace expansion or a redirection, with `eval` also in quotes), or it opens a `${` or a `$[` that can hold the
    next words (`${D:-a status x}` is 1 expansion). `${D}` is a value that the hook cannot see, and passes."""
    return bool(re.search(rf"[{{<>{TEXT_GT}]|\$\[", re.sub(r"""\$\{[^{}'"]*\}""", "", word)))


def closed_raw(part, words):
    """(the raw words of `part` from the program on, the position in them of each item of `words`), or (None, None).
    `words` are the last words of dequoted_words(part), which drops each raw word that dequote() makes empty."""
    raw = [w for w in part.split(" ") if w]
    keep = [k for k, w in enumerate(raw) if dequote(w)]
    if not words or len(keep) < len(words):
        return None, None
    keep = keep[len(keep) - len(words):]
    return raw[keep[0]:], [k - keep[0] for k in keep]


def base(words):
    """The words with the first word as a base name: `.../scripts/sofa-state x` is `sofa-state x`."""
    if words and "/" in words[0]:
        words = [os.path.basename(words[0]), *words[1:]]
    return words


def first_word(words):
    # A `NAME=value` word is not a command: `S=/x/sofa-pr-body` must not become `sofa-pr-body` (live run of
    # 2026-12-11: that refused a judge command with its VERDICT post). starts() still finds the command after it.
    if words and ASSIGN.fullmatch(words[0]):
        return " ".join(words)
    if words:
        words = base([words[0].strip("'\""), *words[1:]])
    return " ".join(words)


def canonical(words):
    """The words of 1 git or gh command with the options that only select a folder, a repository or a pager left out:
    `git -p --git-dir x push` is `git push`, and `gh pr -R o/r merge` is `gh pr merge`."""
    if words and words[0] == "git":
        i = 1
        while i < len(words) and words[i].startswith("-"):
            i += 2 if words[i] in GIT_VALUE_OPTIONS else 1
        return ["git", *words[i:]]
    if words and words[0] == "gh":
        out, i = [], 0
        while i < len(words):
            w = words[i]
            if w in ("-R", "--repo"):
                i += 2
                continue
            if not (w.startswith("--repo=") or (w.startswith("-R") and len(w) > 2)):
                out.append(w)
            i += 1
        return out
    return words


def starts(words):
    """The commands in 1 part: after leading `VAR=value` words, and after each later word when a wrapper, an
    interpreter or a shell keyword comes first (`bash -c 'gh pr merge 1'`, `timeout 60 gh ...`)."""
    i = 0
    while i < len(words) and ASSIGN.fullmatch(words[i]):
        i += 1
    if i >= len(words):
        return []
    head = os.path.basename(words[i])
    if head in WRAPPERS or INTERPRETER.fullmatch(head):
        return [words[j:] for j in range(i, len(words))]
    return [words[i:]]


def joined(cmd):
    """The command text with each continued line as 1 space.

    The shell removes a backslash-newline, so with no space beside it 2 words become 1 word: a backslash stays, so the
    word is not a closed word. The line continues only after an odd number of backslashes: after `\\\\` or a
    backslash-CR the newline stays, because it ends the command. The strip takes only the white space that ends a word
    in the shell: a vertical tab or a no-break space is a part of a path."""
    def join(m):
        slashes, i, j = m.group(1), m.start(), m.end()
        if len(slashes) % 2 == 0:
            return m.group()
        spaced = len(slashes) == 1 and (cmd[i - 1:i] in (" ", "\t") or cmd[j:j + 1] in (" ", "\t"))
        return " " if spaced else slashes + " "
    return re.sub(r"(?<!\\)(\\+)\n", join, cmd).strip(" \t\r\n")


def real_redirects(text):
    """The positions of each `>` outside quotes, or None when the hook cannot tell (then each `>` counts, fail closed).

    A `>` in quotes is text (D-12544), but only when no shell runs the quoted text. So there is no result for: a `$` or
    a backtick outside single quotes, an open quote, a `#` or a `<<` outside quotes (a comment or a heredoc body can
    hold an apostrophe that is not a quote), an unquoted `{` (a brace expansion can make a command), and a word that
    names a program of SHELL_WORDS, also through a glob (`/bin/b?sh`)."""
    found, quote, i, seen = [], "", 0, []
    while i < len(text):
        c = text[i]
        if (c in "$`" and quote != "'") or (not quote and (c in "#{" or text.startswith("<<", i))):
            return None
        if c == "\\" and quote != "'":
            i += 1  # the next character is text
            seen.append("_" if text[i:i + 1] in ("*", "?", "[") else text[i:i + 1])
        elif c == quote:
            quote = ""
        elif not quote and c in "'\"":
            quote = c
        else:
            if c == ">" and not quote:
                found.append(i)
            seen.append("_" if quote and c in "*?[" else c)
        i += 1
    if quote:
        return None
    for word in re.split(r"[\s;|&()<>=]+", "".join(seen).lower()):
        word = os.path.basename(word)
        if word in SHELL_WORDS or (re.search(r"[*?[]", word) and fnmatch.filter(SHELL_WORDS, word)):
            return None
    return found


def bash_forms(cmd):
    """(the full text, the marked text, the parts as written, the normalized commands of each part, the dequoted
    commands as word lists). The marked text has TEXT_GT for each `>` that is text. A part is the text between shell
    operators. A normalized command has no quote, a base name as its first word, and the canonical git or gh form.
    Each dequoted command comes from the marked text, with the word before it, its part and the position of the part."""
    text = re.sub(r"[ \t]+", " ", joined(cmd))
    redirects = real_redirects(text) if ">" in text else []
    marked = text if redirects is None else "".join(
        TEXT_GT if c == ">" and i not in redirects else c for i, c in enumerate(text))
    parts, at, pos = [], [], 0
    for start, end in [*(m.span() for m in CUT.finditer(text)), (len(text), len(text))]:
        p = text[pos:start]
        if p.strip(" "):
            at.append(pos + len(p) - len(p.lstrip(" ")))
            parts.append(p.strip(" "))
        pos = end
    plain = [first_word(p.split(" ")) for p in parts]
    # starts() finds the command after a plain assignment. With a space or an operator in the value, it does not.
    after = [m.end(1) + 1 for m in ASSIGNED.finditer(text)
             if CUT.search(m.group(1)) or not ASSIGN.fullmatch(m.group(1))]
    if len(after) > MAX_ASSIGNED:
        raise Refuse(f"more than {MAX_ASSIGNED} assignments with a space or an operator in the value")
    for start in after:
        cut = CUT.search(text, start)
        parts.append(text[start:cut.start() if cut else len(text)].strip(" "))
        at.append(start)
    norm, cands = [], []
    for p, i in zip(parts, at):
        for words in (p.split(" "), dequoted_words(p)):
            for cmd_words in starts(words):
                cmd_words = base([cmd_words[0].strip("'\""), *cmd_words[1:]])
                norm.append(" ".join(cmd_words))
                norm.append(" ".join(canonical(cmd_words)))
        marked_part = marked[i:i + len(p)]
        words = dequoted_words(marked_part)
        for cmd_words in starts(words):
            before = words[:len(words) - len(cmd_words)]
            cands.append((before[-1] if before else None, base(cmd_words), marked_part, i))
    return text, marked, plain, norm, cands


def check_bash(rs, cmd, data):
    if not isinstance(cmd, str) or not cmd.strip():
        raise Refuse("Bash with no command text")
    if COMMENT_CONTINUED.search(cmd):
        return "a comment line ends with a backslash: the next line is a new command, so remove the backslash"
    text, marked, plain, norm, cands = bash_forms(cmd)
    if rs["simple_only"] and COMPOUND.search(joined(cmd)):
        return "only a simple command is allowed (no ; && || | ` $( > or newline)"
    full = first_word(text.split(" "))
    for rx in rs["deny"]:
        if any(rx.search(t) for t in [full, text, *plain, *norm]):
            return f"the command matches the deny rule {rx.pattern!r}"
    if rs["mode"] == "allow_list":
        if not plain or not all(any(rx.search(p) for rx in rs["allow"]) for p in plain):
            return "the command matches no allow rule"
    ctx = Context(data, text, marked)
    if rs["scratch_writes"]:
        why = check_redirects(marked, ctx)
        if why:
            return why
    for before, words, part, at in cands:
        prog = words[0]
        if prog == "install" and before in ("pip", "pip3"):
            continue  # `pip install` and `uv pip install`: the install of pip, not the file program install
        if prog in rs["programs"]:
            why = check_program(rs, prog, words, ctx, part, at)
        elif prog in rs["scratch"]:
            why = check_scratch_program(rs["scratch"][prog], prog, words, ctx)
        else:
            continue
        if why:
            return why
    return None


class Context:
    """The input of 1 Bash call, and the store and git reads of the hook, each at most 1 time."""

    def __init__(self, data, text, marked):
        self.data, self.text, self.marked = data, text, marked
        pad = data.get("scratchpad_dir")
        self.roots = list(SCRATCH) + ([pad] if isinstance(pad, str) and os.path.isabs(pad) else [])
        cwd = data.get("cwd")
        self.cwd = cwd if isinstance(cwd, str) and os.path.isabs(cwd) and os.path.isdir(cwd) else None
        self._prs, self._origin = None, None

    def story_prs(self):
        """The PR numbers of the story of SOFA_STORY in the team store. Refuse when they cannot be read."""
        if self._prs is None:
            story = os.environ.get("SOFA_STORY", "")
            if not STORY_ID.fullmatch(story):
                raise Refuse("no story id in SOFA_STORY, so the PR of the story is not known")
            store = os.environ.get("SOFA_STORY_STATION_STORE_CMD") or STORE_CMD
            try:
                run = subprocess.run([store, "story", "show", "--story", story, "--json"], cwd=self.cwd,
                                     stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                     timeout=STORE_READ_TIMEOUT)
                rows = json.loads(run.stdout)["rows"] if run.returncode == 0 else None
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                rows = None
            if not isinstance(rows, list):
                raise Refuse(f"the PRs of story {story} cannot be read from the store")
            self._prs = {r["pr"] for r in rows if isinstance(r, dict) and isinstance(r.get("pr"), int)
                         and not isinstance(r.get("pr"), bool)}
        return self._prs

    def origin(self):
        """(owner, repo) of `git remote get-url origin` in the cwd of the input, lower case. Refuse when unread."""
        if self._origin is None:
            try:
                run = subprocess.run(["git", "-C", self.cwd or "/nonexistent", "remote", "get-url", "origin"],
                                     stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                     timeout=STORE_READ_TIMEOUT)
                m = ORIGIN.fullmatch(run.stdout.strip()) if run.returncode == 0 else None
            except (OSError, subprocess.SubprocessError):
                m = None
            if not m:
                raise Refuse("the repository of origin cannot be read in the folder of the call")
            self._origin = (m.group(1).lower(), m.group(2).lower())
        return self._origin

    def bare_scratch(self, path):
        """True when git reads `path` as a bare repository whose git common folder is below a scratch root."""
        try:
            run = subprocess.run(["git", "-C", path, "rev-parse", "--path-format=absolute", "--is-bare-repository",
                                  "--git-common-dir"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                 timeout=STORE_READ_TIMEOUT, start_new_session=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            return False
        out = run.stdout.splitlines()
        return run.returncode == 0 and len(out) == 2 and out[0] == "true" and self.scratch(out[1])

    def scratch(self, path):
        """True for an absolute path below /tmp/, /private/tmp/ or the scratchpad folder, with no `..` part."""
        if not path.startswith("/") or ".." in path.split("/"):
            return False
        real = os.path.realpath(path)
        return under(path, self.roots) and real not in {os.path.realpath(r) for r in self.roots}


def check_redirects(marked, ctx):
    """Refuse an output redirection whose target is not /dev/null, a file number, or a scratch path."""
    for m in REDIRECT.finditer(marked):
        amp, target = m.group(1), m.group(2)
        if amp and re.fullmatch(r"[0-9]+|-", target):
            continue
        target = dequote(target)
        if target in ("/dev/null", "/dev/stdout", "/dev/stderr") or ctx.scratch(target):
            continue
        return (f"an output redirection to {target.replace(TEXT_GT, '>') or 'a process'} is not allowed: write only below /tmp/, "
                "/private/tmp/ or the scratchpad folder")
    return None


def git_init_path(words, ctx):
    """(the path, None) of a `git init --bare` that makes a new repository in a scratch folder, else (None, the rule).
    The path must not exist: an init of an existing path, or of a link to a `.git`, changes that repository."""
    bad = ("git init is allowed only as `git init --bare [-q] [-b <name>] <new absolute path>`, with the path below "
           "/tmp/, /private/tmp/ or the scratchpad folder")
    paths, bare, i, words = [], False, 2, no_redirects(words)
    while i < len(words):
        w = words[i]
        if w == "--bare":
            bare = True
        elif w == "-b" and re.fullmatch(r"[A-Za-z0-9._/]\S*", words[i + 1] if i + 1 < len(words) else ""):
            i += 1
        elif not w.startswith("-"):
            paths.append(w)
        elif not GIT_INIT_OPTION.fullmatch(w):
            return None, f"the git init option {w} is not allowed"
        i += 1
    if not bare or len(paths) != 1 or not PLAIN_PATH.fullmatch(paths[0]) or not ctx.scratch(paths[0]):
        return None, bad
    if os.path.lexists(os.path.normpath(paths[0])):
        return None, f"git init --bare needs a path where nothing is, and {paths[0]} exists"
    return paths[0], None


def check_git_scratch(words, ctx, part, at, refused):
    """The git writes of a judge (contracts-10, right 5): a new bare repository in a scratch folder, and a fetch with a
    refspec into a bare repository in a scratch folder. `refused` is the refusal of the allow rules.

    The check is valid only while nothing changes the path between the hook and git. So the init is the first part of
    the command; the fetch is the first part, or the part after the `&&` that follows such an init of the same path;
    no other part runs at the same time; the shell runs no substitution and expands no path word."""
    init = words[1:2] == ["init"]
    if not init and canonical(words)[1:2] != ["fetch"]:
        return refused
    what = "a git init of a judge" if init else "a fetch with a refspec of a judge"
    if "\r" in ctx.data["tool_input"]["command"]:
        return f"{what} has no carriage return: the shell keeps it in the path"
    # git itself is the command, with no wrapper and no assignment: `xargs` adds words, and HOME= selects a git config.
    if len(dequoted_words(part)) != len(words) or re.search(r"\\|\$['\"]", part):
        return f"{what} has no wrapper and no assignment before it, and no backslash"
    if re.search(r"[$<>=]\(|`", ctx.text):
        return f"{what} is in a command with no substitution: no $(, no backtick, no <( and no >("
    after = ctx.marked[at + len(part):]
    if part.endswith(">"):
        after = re.sub(r"^&[0-9]+(?=\s|$)", "", after)  # the rest of a `2>&1`, which CUT splits
    if re.match(r"\s*(?:&(?!&)|\|(?!\|))", after):
        return f"{what} has no pipe and no & after it, because the next part then runs at the same time"
    before = re.sub(r"[0-9]?>&[0-9]+(?=\s|$)", "", ctx.marked[:at]).strip()
    if init:
        raw, _ = closed_raw(part, words)
        if raw is None or not all(closed(w) for w in raw[1:]):
            return "each word of `git init` is closed: its quotes close in the word, and it has no space and no backslash"
        return f"{what} is the first part of the command" if before else git_init_path(words, ctx)[1]
    m = re.match(r"git (?:-C |--git-dir[ =])(\S+) fetch(?: |$)", " ".join(words))
    path = m.group(1) if m else ""
    if not PLAIN_PATH.fullmatch(path) or not ctx.scratch(path):
        return BARE_FIXTURE
    if not before:
        return None if ctx.bare_scratch(path) else BARE_FIXTURE
    # The init part itself was checked before this part, so here only its position and its path count.
    first = dequoted_words(before[:-2]) if before.endswith("&&") else []
    if CUT.search(before[:-2]) or base(first)[:2] != ["git", "init"] or git_init_path(first, ctx)[0] != path:
        return f"{what} is the first part of the command, or the part after `git init --bare <the same path> &&`"
    return None


def check_program(rs, prog, words, ctx, part, at):
    """None when the command of a program with an allow list matches 1 allow rule of that program."""
    refused = f"the command `{' '.join(words)[:80].replace(TEXT_GT, '>')}` matches no allow rule of {prog}"
    if len(words) == 1:
        return f"{prog} with no arguments is not allowed (xargs or a pipe can give them)"
    if prog == "git":
        raw, pos = closed_raw(part, words)
        i = 1
        while i < len(words) and words[i].startswith("-"):
            opt = words[i].split("=", 1)[0]
            if opt not in GIT_JUDGE_OPTIONS:
                return f"the git option {opt} before the subcommand is not allowed"
            i += 2 if words[i] in GIT_VALUE_OPTIONS else 1
        if raw is None:
            return OPEN_GIT_WORD
        sub = pos[i] if i < len(pos) else len(raw)  # the position of the subcommand
        if not all(closed(w) and not makes_words(w) for w in raw[1:sub]):
            return OPEN_GIT_WORD
        # A continued line makes `git diff` and `tool` the command `git difftool`. A backslash at the end of the part
        # joins no word (`grep 'git log\|x'`).
        if sub + 1 < len(raw) and raw[sub].endswith("\\"):
            return "the subcommand of git has no backslash: the shell joins it to the next word"
    canon = canonical(words)
    text = " ".join(canon)
    if any(rx.search(text) for rx in rs["programs"][prog]):
        if prog == "gh" and canon[1:3] == ["issue", "create"] and len(canon) != len(words):
            return "gh issue create with -R or --repo is not allowed: the issue goes to the repository of origin"
        if prog == "sofa-pr-body":
            return check_pr_body(words, ctx)
        return None
    if prog == "gh" and rs["comment_post"] and words[1:2] == ["api"]:
        return check_comment_post(no_redirects(jq_words(part, words) or words), ctx)
    if prog == "git" and rs["scratch_writes"]:
        return check_git_scratch(words, ctx, part, at, refused)
    return refused


def check_story_repo(owner, repo, ctx):
    if (owner, repo) == ("{owner}", "{repo}"):
        # gh fills the placeholders from the folder of the command: a `cd` can name another repository.
        if re.search(r"(?:^|[\s;&|(])(?:cd|pushd)(?=\s|$)", ctx.text):
            return "a {owner}/{repo} endpoint after a cd is not allowed: name the repository of origin"
        return None
    if "{" in owner + repo:
        return "give both {owner} and {repo}, or the repository of origin"
    if (owner.lower(), repo.lower()) != ctx.origin():
        return f"the repository {owner}/{repo} is not the repository of origin {'/'.join(ctx.origin())}"
    return None


def check_story_pr(number, ctx):
    prs = ctx.story_prs()
    if number not in prs:
        return f"PR {number} is not a PR of the story (the store has {sorted(prs) or 'none'})"
    return None


JQ_OPTIONS = ("--jq", "-q", "--template", "-t")
# An output redirection word: `2>`, `>`, `>>`, `&>`, `>|`, also with its target in the same word (`2>/dev/null`).
REDIRECT_WORD = re.compile(r"[0-9]*&?>{1,2}\|?(.*)")


def no_redirects(words):
    """The words of 1 command with no output redirection: the shell takes them, gh does not get them. The hook cuts
    `2>&1` at the `&`, so a POST with `2>&1` had the word `2>` (live run of 2026-12-11). check_redirects() checks the
    target of each redirection before this."""
    out, skip = [], False
    for w in words:
        if skip:
            skip = False
            continue
        m = REDIRECT_WORD.fullmatch(w)
        if m:
            skip = not m.group(1)
            continue
        out.append(w)
    return out


def jq_words(part, words):
    """The words of 1 `gh api` command with each quoted `--jq` or `--template` value as 1 word: `--jq '.id, .url'`.

    The hook splits a command at each space, so a quoted value with a space is 2 words, and the comment POST check
    refuses the second as an endpoint (live run of 2026-12-11). The result differs from `words` only in the grouping
    of these values: when `shlex` does not split the part, or its words with each such value split again at its
    spaces are not the words of the hook, the result is None and the check uses `words` (fail closed)."""
    try:
        toks = shlex.split(part)
    except ValueError:
        return None
    flat, starts_at = [], []
    for j, tok in enumerate(toks):
        starts_at.append(len(flat))
        if (j and toks[j - 1] in JQ_OPTIONS) or tok.startswith(("--jq=", "--template=")):
            flat.extend(x for x in tok.split(" ") if x)
        else:
            flat.append(tok)
    plain = dequoted_words(part)
    k = len(plain) - len(words)
    if flat != plain or k < 0 or k not in starts_at or plain[k + 1:] != words[1:]:
        return None
    return [words[0], *toks[starts_at.index(k) + 1:]]


def check_comment_post(words, ctx):
    """The 1 gh write of a judge: `gh api` POST of 1 comment on a PR of its story, in the repository of origin."""
    bad = "a gh api write other than 1 comment POST on a PR of the story is not allowed"
    # The hook cuts the text at each `&`: after `&>` or `>& <file>` the next words of the command are in another part.
    # Only `<n>>&<m>` at the end of a command keeps the words of the POST in 1 part.
    if re.search(r"&>|>&(?![0-9-]+[ \t]*(?:$|[;|)\n]|&&))", ctx.text):
        return "a comment POST with &> or >& <file> is not allowed: use 2>&1 at the end, or no redirection"
    endpoint, method, body, i = None, None, False, 2

    def value(j, word, k):
        # The value of a short option at letter k of word j: the rest of the word, or the next word.
        rest = word[k + 1:].lstrip("=")
        return (rest, j) if rest else ((words[j + 1], j + 1) if j + 1 < len(words) else (None, j))

    while i < len(words):
        w = words[i]
        field = None
        if w in ("-X", "--method") or w.startswith("--method="):
            v, i = (w.split("=", 1)[1], i) if "=" in w else ((words[i + 1], i + 1) if i + 1 < len(words) else (None, i))
            method = v
        elif w in ("--jq", "-q", "-t", "--template") or w.startswith(("--jq=", "--template=")):
            i += 0 if "=" in w else 1
        elif w in ("--silent", "-i", "--include", "--verbose"):
            pass
        elif w in ("-f", "-F", "--field", "--raw-field") or w.startswith(("--field=", "--raw-field=")):
            v, i = (w.split("=", 1)[1], i) if "=" in w else ((words[i + 1], i + 1) if i + 1 < len(words) else (None, i))
            field = (w == "-F" or w.startswith("--field"), v)
        elif w == "--input" or w.startswith("--input="):
            v, i = (w.split("=", 1)[1], i) if "=" in w else ((words[i + 1], i + 1) if i + 1 < len(words) else (None, i))
            if body or not v or not ctx.scratch(v):
                return "gh api --input is allowed only once, with a file below /tmp/, /private/tmp/ or the scratchpad"
            body = True
        elif w.startswith("-") and not w.startswith("--") and len(w) > 1:
            k = 1
            while k < len(w):
                c = w[k]
                if c == "i":
                    k += 1
                    continue
                if c not in "XfFq":
                    return bad
                v, i = value(i, w, k)
                if c == "X":
                    method = v
                elif c in "fF":
                    field = (c == "F", v)
                break
        elif not w.startswith("-") and endpoint is None:
            endpoint = w
        else:
            return bad
        i += 1
        if field is not None:
            typed, v = field
            if body or not v or not v.startswith("body="):
                return "the comment POST takes exactly 1 field, body"
            body = True
            if typed and v.startswith("body=@"):
                if not ctx.scratch(v[len("body=@"):]):
                    return "-F body=@<file> must name a file below /tmp/, /private/tmp/ or the scratchpad"
            else:
                # An inline body is the last option: the words after it are its text (the hook keeps no quotes).
                for rest in words[i:]:
                    if re.match(r"-{1,2}[A-Za-z]", rest) or re.match(r"/?(?:repos/|graphql$)", rest):
                        return "an inline body must be the last argument (use -F body=@<file>)"
                break
    if method is not None and method.upper() != "POST":
        return bad
    m = COMMENT_ENDPOINT.fullmatch(endpoint or "")
    if not m or not body:
        return bad
    return check_story_repo(m.group(1), m.group(2), ctx) or check_story_pr(int(m.group(3)), ctx)


def check_pr_body(words, ctx):
    """The product line of the verifier: only on a PR of the story, in the repository of origin."""
    prs, repos = [], []
    for j, w in enumerate(words):
        for opt, out in (("--pr", prs), ("--repo", repos)):
            if w == opt:
                out.append(words[j + 1] if j + 1 < len(words) else "")
            elif w.startswith(opt + "="):
                out.append(w.split("=", 1)[1])
    if len(prs) != 1 or not prs[0].isdigit() or len(repos) != 1 or repos[0].count("/") != 1:
        return "sofa-pr-body needs exactly 1 --repo <owner>/<repo> and 1 --pr <number>"
    owner, repo = repos[0].split("/")
    return check_story_repo(owner, repo, ctx) or check_story_pr(int(prs[0]), ctx)


def check_scratch_program(spec, prog, words, ctx):
    """A program that changes files: each path that it writes must be a scratch path."""
    kind = spec["paths"]
    args, skip, opts_done, scripts = [], False, False, False
    for j, w in enumerate(words[1:], 1):
        if skip:
            skip = False
            continue
        if opts_done or not w.startswith("-") or w == "-":
            args.append(w)
            continue
        if w == "--":
            opts_done = True
            continue
        name = w.split("=", 1)[0]
        if w.startswith("--") and len(name) >= 4 and any(r.startswith(name) for r in spec.get("refuse", [])):
            return f"{prog} {name} is not allowed"
        if not w.startswith("--") and (name in spec.get("refuse", []) or set(w[1:]) & set(spec.get("refuse_short", ""))):
            return f"{prog} {w} is not allowed"
        if w in spec.get("value_options", []):
            skip = True
        if w in spec.get("script_options", []) or (prog == "perl" and re.fullmatch(r"-[A-Za-z]*[eE]", w)):
            skip, scripts = True, True
        elif w.startswith(("--expression=", "--file=")) or (prog == "sed" and re.fullmatch(r"-[ef]\S+", w)):
            scripts = True
    where = "below /tmp/, /private/tmp/ or the scratchpad folder"
    if kind == "dd":
        targets = [w[3:] for w in args if w.startswith("of=")]
        bad = [t for t in targets if not ctx.scratch(t)]
        return f"{prog} may write only {where}" if bad else None
    if kind == "in_place":
        opts = [w for w in words[1:] if w.startswith("-") and w != "-"]
        if not any(w == "--in-place" or w.startswith("--in-place=") or (not w.startswith("--") and "i" in w[1:])
                   for w in opts):
            return None
        targets = args if scripts else args[1:]
    elif kind == "last":
        if len(args) < 2:
            return f"{prog} needs a source and a target {where}"
        targets = args[-1:]
    elif kind == "after_first":
        targets = args[1:]
    else:
        targets = args
    if not targets or not all(ctx.scratch(t) for t in targets):
        return f"{prog} may change only an absolute path {where}, with no .. part"
    return None


def under(path, roots):
    real = os.path.realpath(path)
    for root in roots:
        top = os.path.realpath(root)
        if real == top or real.startswith(top.rstrip("/") + "/"):
            return True
    return False


def decide(data):
    """None to allow, else the rule text of the refusal."""
    tool = data.get("tool_name")
    if not isinstance(tool, str) or not tool:
        raise Refuse("the input has no tool_name")
    tool_input = data.get("tool_input", {})
    if not isinstance(tool_input, dict):
        raise Refuse("tool_input is not an object")
    rs = rule_set(load_rules(), caller_of(data))
    if tool.startswith("mcp__"):
        return None if rs["mcp"] else "MCP tools are for builders only"
    if "*" not in rs["tools"] and tool not in rs["tools"]:
        return "the tool is not in the rule set"
    if tool in AGENT_TOOLS:
        kind = tool_input.get("subagent_type")
        if not isinstance(kind, str) or kind not in rs["agent_types"]:
            return f"the subagent type {kind!r} is not allowed"
        # A named subagent runs as a teammate: the agent_type of its calls is the name, not the subagent type, so
        # the hook would refuse each of its calls (live run of 2026-12-11, CLI 2.1.346). Start it with no name.
        if tool_input.get("name") not in (None, "") or tool_input.get("team_name") not in (None, ""):
            return "give no name and no team_name: a named subagent runs as a teammate, and the hook sees its name, not its type"
    if tool in WRITE_TOOLS:
        mode = rs["write_paths"]
        if mode == "none":
            return "no write is allowed"
        if mode == "scratch":
            path = tool_input.get(WRITE_TOOLS[tool])
            roots = list(SCRATCH)
            pad = data.get("scratchpad_dir")
            if isinstance(pad, str) and os.path.isabs(pad):
                roots.append(pad)
            if not isinstance(path, str) or not os.path.isabs(path) or not under(path, roots):
                return "a write is allowed only below /private/tmp/, /tmp/ or the scratchpad folder"
    if tool == "Bash":
        return check_bash(rs, tool_input.get("command"), data)
    return None


def caller_of(data):
    if "agent_type" not in data:
        return "station"
    caller = data["agent_type"]
    if not isinstance(caller, str) or not caller:
        raise Refuse("agent_type is not a name")
    return caller


def heartbeat(data):
    """Start 1 detached `sofa-state session heartbeat` for a subagent call, at most 1 time in 300 seconds."""
    try:
        name = os.environ.get("SOFA_SESSION_NAME")
        if not name or not isinstance(data, dict) or "agent_type" not in data:
            return
        sid = re.sub(r"[^A-Za-z0-9_.-]", "_", str(data.get("session_id") or "none"))[:128]
        stamp = os.path.join(tempfile.gettempdir(), f"sofa-story-station-heartbeat-{sid}")
        now = time.time()
        try:
            with open(stamp, encoding="utf-8") as f:
                last = float(f.read().strip())
        except (OSError, ValueError):
            last = 0.0
        if 0 <= now - last < HEARTBEAT_SECONDS:
            return
        part = f"{stamp}.{os.getpid()}"
        with open(part, "w", encoding="utf-8") as f:
            f.write(f"{now}\n")
        os.replace(part, stamp)  # no stamp, no heartbeat: a stamp fault must not start 1 heartbeat on each call
        cwd = data.get("cwd")
        subprocess.Popen([sys.executable, STATE, "session", "heartbeat", "--name", name],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         cwd=cwd if isinstance(cwd, str) and os.path.isdir(cwd) else None, start_new_session=True)
    except Exception:
        pass


def main():
    data, caller, tool, why = None, "unknown", "unknown", None
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise Refuse("the input is not a JSON object")
        tool = data.get("tool_name") if isinstance(data.get("tool_name"), str) else "unknown"
        caller = data.get("agent_type", "station")
        why = decide(data)
    except Refuse as e:
        why = str(e)
    except ValueError:
        why = "the input is not JSON"
    except Exception as e:
        why = f"the hook failed ({e.__class__.__name__})"
    heartbeat(data)
    if why is None:
        sys.exit(0)
    print(f"story-station-hook: refused {tool} for {caller}: {why}. Do not try another way; report the refusal.",
          file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
