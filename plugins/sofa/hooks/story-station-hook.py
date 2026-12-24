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
(accepted risk, ADR-0008). The hook cuts the text at the shell operators, normalizes each part, and matches each part
and the full text. A normalized part has no shell quote; after a wrapper, an interpreter or a shell keyword
(`bash -c`, `timeout`, `then`, `rtk`) each later word can start the command, except a program of the closed text list below;
git has no option before its subcommand, and gh has no `-R`/`--repo`.

PLAN-STORY-1238: before the cut, 1 scan (Scan) reads the command as a shell reads it: quotes, a backslash, `${NAME}`, a
real comment, a redirection and a heredoc. Each operator character that is text (in quotes, after a backslash, or in a
heredoc body) becomes a private-use mark (MARKS), so the cut and the rules do not see it. A mark holds only when its own
program and each later program of the pipeline are on the closed list TEXT_PROGRAMS, because only these can read the
text; in a pipeline with a compound command or a process substitution, each program must be on it (PLAN-STORY-1341). A
program on the list has no option that runs a command and no word with a brace or a `$`; a brace or a `$` is no problem
for READ_PROGRAMS, which have no option that runs a command (PLAN-STORY-1289). A quoted `>` is text, except in a pipeline with a program
outside the list and a word that expands or a glob that can name a shell (PLAN-BUG-25). A heredoc body of such a
pipeline is text, and no program starts in it; after `cat <<'EOF' |`, the program after the body joins its pipeline.
The scan gives up, and the old check holds for the full command, on a substitution, an open quote or heredoc, `((`,
a function definition, a mark in the input, a word with a brace expansion, a zsh `=name` word, a glob qualifier
`word(`, or a program name that it cannot read. Also:
- a heredoc body that a lone `cat` writes to a file, or that a lone graph script reads (PAGE_SCRIPT), is text for the
  full command (PLAN-STORY-1290, PLAN-BUG-62);
- the hook keeps the refusals of each subagent, and a judge posts a verdict only when its file names each of them
  (check_refusals, PLAN-STORY-1336);
- a helper set with `"lists": true` can join allowed reads with `|`, `;`, `&&`, `||` or a newline, with no `$(`, no
  backtick and no output file;
- a judge can name a relative path only after a first `cd <scratch folder> &&`, when each later part starts with a
  text program or a scratch program (Context.start_folder);
- check_sed() reads each sed script: the command or the flag `e` is refused, a `w` of a judge writes only in a scratch
  place, and a script that the hook cannot read is refused;
- Context.target() checks each path that the braces of a path word give, and refuses an open quote and a dot glob.

A judge set (contract contracts-10) has a deny list for programs in general, so a judge runs its tests, linters and
scanners, and an allow list (`program_allow`) for each program of the team and of the system that can write: a
command that starts with such a program must match an allow rule of that program. A judge posts its VERDICT comment only
with `scripts/sofa-post-verdict`, alone in its call, with its own role, on a PR of its story, and with a file in a
scratch place (check_post_verdict(), PLAN-STORY-1257); it has no `gh` write to a comments endpoint. The hook reads the PR
numbers of the story (`SOFA_STORY`) with `sofa-state story show --json`; the script reads the repository from the remote
`origin`. The variable `SOFA_STORY_STATION_STORE_CMD` names another store command (for tests). With `scratch_writes`, a file program of `scratch_programs` (`rm`, `cp`, `sed -i`, ...) and an output
redirection may write only below /tmp/, /private/tmp/ or the scratchpad folder. `patch` has 1 form, on a folder with the
story and the role of the judge in its name, after the hook reads the names in the diff (check_patch(), PLAN-STORY-1338).

2 more rules of a judge (PLAN-STORY-1237): a `>` in quotes is text when no shell can run the quoted text
(real_redirects()), and a judge can make a new bare repository in a scratch folder and fetch into it
(check_git_scratch()).

The hook splits a command at each space and operator, also in quotes. So each word of a git command of a judge before
the subcommand, and each word of its `git init`, must be a closed word (PLAN-STORY-1244, CLOSED_WORD): then the path
and the subcommand that the hook checks are the path and the subcommand of git.

The start rule (PLAN-STORY-1240, `script_start` of the rules file) stops a builder or a judge that starts
`dispatch.sh`. Its regex also matches a command that only names the file. So after a match, data_only() reads the raw
command with a closed grammar: assignments of a path to 1 capital letter, readers, and at most 1 command that runs a
script file, `pytest` or Python code that only edits (edits_only()). A command of the grammar passes the start rule. A
character or a word outside the grammar keeps the refusal. A form that lets the shell run or expand a text must never
go into the grammar.

PLAN-STORY-1395: after a match of a deny rule or the start rule in a call of a builder, DataBodies cuts the text of each
heredoc body that no command of the call can run, and the rule reads the rest. The commands next to such a body are on a
closed list, and no command of the call changes a shell script that the call runs. Python code next to such a script
writes only to paths of literal texts (WrittenFiles, PLAN-BUG-108). When 2 calls are a correct route, the
refusal names it.

PLAN-STORY-1302: before the station starts a role (`Agent` with a `story-` type) or continues one (`SendMessage` to the
agent id of a `start` row of the story), the hook runs `sofa-state story start-check` and refuses the call on exit 3,
with the lines of the check, and on each other failure (start_check()). The prompt of a judge has exactly 1 line
`Judge head: <40-character sha>`. The key is not `Head:`, because a prompt can quote an old verdict with that line.

Side effect (contract contracts-15): on each call of a subagent, when the last heartbeat of this hook for the session
is older than 300 seconds, the hook starts `scripts/sofa-state session heartbeat --name <SOFA_SESSION_NAME>`
detached. A heartbeat fault never changes the decision.
"""
import ast
import collections
import fnmatch
import functools
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import warnings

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
            "sofa-no-token",
            # `rtk <command>` and `rtk bypass <command>` run the command that follows (PLAN-BUG-60).
            "rtk"}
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
JUDGE_TYPES = {"story-reviewer", "story-verifier", "story-security", "story-code-quality"}
JUDGE_HEAD = re.compile(r"^Judge head:.*$", re.M)
JUDGE_HEAD_LINE = re.compile(r"Judge head: ([0-9a-fA-F]{40})\s*")
POST_VERDICT = "sofa-post-verdict"
# 1 word of the POST_VERDICT command after dequote(): no character that a shell changes, and no operator.
PLAIN_WORD = re.compile(r"[A-Za-z0-9._/@%+:,=-]+")
# A gh write to a comments endpoint. The allow rules of a judge match each read before this.
COMMENT_WRITE = re.compile(r"gh (?:api .*/comments(?=[/?\s]|$)|(?:pr|issue) comment(?=\s|$))", re.S)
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
# The forms that a helper set with `lists` may not use: a substitution and an output redirection to a file.
LIST_REFUSED = re.compile(r"`|\$\(|>")
# The redirections that a helper set with `lists` may use: to /dev/null, and `2>&1`.
NULL_REDIRECT = re.compile(r"(?:[0-9]?|&)>{1,2} ?/dev/null(?=[\s;|&]|$)|[0-9]?>&[0-9](?=[\s;|&]|$)")
# A comment, and a backslash at the end of its line: the line after it is a new command.
COMMENT_CONTINUED = re.compile(r"(?:^|[ \t;&|()`])#[^\n]*\\\n", re.M)
# The options of the `git init --bare` of a judge. The value of `-b` is the next word.
GIT_INIT_OPTION = re.compile(r"-q|--quiet|--initial-branch=[A-Za-z0-9._/-]+|--object-format=sha(?:1|256)")
BARE_FIXTURE = ("a fetch with a refspec writes only into a bare repository below /tmp/, /private/tmp/ or the scratchpad "
                "folder; make it with `git init --bare <path>` first")
OPEN_GIT_WORD = ("each word of a git command of a judge before the subcommand is closed: its quotes close in the word "
                 "and hold no space, newline or other quote, it is not empty, and it has no backslash, no `{`, `<` or "
                 "`>`, and no open `${` or `$[`")


# --- The scan of quoted text (PLAN-STORY-1238) ---
# Scan reads the raw command 1 time, as a shell reads it. It changes each operator character that the shell reads as
# text (in quotes, after a backslash, or in a heredoc body) into a mark, so CUT, COMPOUND and the rules do not see it.
TEXT_OPS = "|;&()`<\n\r>"
MARKS = {c: chr(0xE000 + i) for i, c in enumerate(TEXT_OPS)}
UNMARK = {ord(m): c for c, m in MARKS.items()}
UNMARK[ord(MARKS["\n"])] = UNMARK[ord(MARKS["\r"])] = " "  # `.` of a rule matches no newline
KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}"}
# The first word of a compound command, and the word that ends it: 1 pipeline number covers the full compound command.
OPENS = {"{", "if", "for", "while", "until"}
CLOSES = {"}", "fi", "done"}
# Words that the scan does not read: the hook keeps the old check for the full command.
UNREAD = {"case", "esac", "select", "coproc", "function", "alias", "hash"}
LINTERS = {"shellcheck", "shellcheck-py", "ruff", "mypy", "semgrep"}
# The closed list of text programs (spec Part 2): programs that run no argument and no input as a command.
TEXT_PROGRAMS = LINTERS | {
    "grep", "egrep", "fgrep", "rg", "git", "gh", "jq", "sed", "find", "cat", "echo", "printf", "head", "tail", "wc",
    "ls", "sort", "uniq", "cut", "tr", "diff", "cmp", "comm", "nl", "tee", "stat", "file", "date", "pwd", "basename",
    "dirname", "realpath", "shasum", "cd", "mkdir", "rmdir", "rm", "cp", "mv", "touch", "chmod", "true", "false",
    "sleep", "for", "in", "done", "fi", "ps", "sofa-state", "sofa_state.py", "sofa-plan", "sofa-pr-flow", "sofa-pr-body",
    "sofa-worktree"}
# The scripts of the graph plugins that read their input as text and never run it (PLAN-BUG-62). The path is literal, so
# the hook and the shell read the same path. macOS ignores case, and it has other names for `/tmp`, such as
# `/System/Volumes/Data/tmp` and `/.nofollow/tmp` (PLAN-SECURITY-61).
PAGE_SCRIPT = re.compile(r"(?:/(?!\.|(?i:(?:private/)?(?:tmp|var|system|proc|volumes)/))(?:[\w.@+-]+/)*|plugins/[a-z-]+/)scripts/"
                         r"(?:system_design|knowledge_graph|ddd|kq)\.py")
# The text programs with no option that runs a command or writes a file: a word that the shell expands cannot change that.
READ_PROGRAMS = {"grep", "egrep", "fgrep", "cat", "echo", "head", "tail", "wc", "ls", "cut", "tr", "cmp", "comm", "nl",
                 "stat", "basename", "dirname", "realpath", "shasum", "true", "false", "sleep", "ps"}
TEXT_GIT = {"log", "diff", "show", "grep", "status", "commit", "rev-parse", "ls-files", "ls-tree", "blame", "add",
            "fetch", "merge-base", "merge-tree", "cat-file", "rev-list", "for-each-ref", "ls-remote", "branch",
            "worktree"}
TEXT_GH = {"api", "pr", "issue", "run", "search", "release"}
# An option of a text program that runs a command. A long option counts with each prefix that the program accepts.
RUNS_LONG = {"git": ("--config-env", "--exec-path", "--open-files-in-pager", "--exec", "--ext-diff", "--upload-pack"),
             "rg": ("--pre", "--hostname-bin"), "sort": ("--compress-program",)}
RUNS_WORD = {"git": re.compile(r"-[cx]|-(?!-)[A-Za-z0-9]*O.*|ext::.*", re.DOTALL),
             "find": re.compile(r"-exec\S*|-ok\S*"),
             "printf": re.compile(r"-v.*|.*(?:\$\(|`).*", re.DOTALL)}
FIND_RUNS = {"-exec", "-execdir", "-ok", "-okdir"}
RUNNERS = set(SHELL_WORDS) - {".", "source"}
# A program name that the scan can read: no `$`, no quote and no other character that is not a plain name.
HEAD = re.compile(r"[A-Za-z0-9_./+:@%~\[-]+")
HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n$`\\]+)\"|([A-Za-z0-9_.]+))(?=[\s;|&)<>]|$)")
NAME_EXPANSION = re.compile(r"\$\{[A-Za-z0-9_]+\}")
# The 2 slots of a `gh api` path. bash and zsh keep them as they are: a brace expansion needs a `,` or a `..`.
GH_SLOT = re.compile(r"\{(?:owner|repo)\}")
# `"$(cat <<'EOF' ... EOF)"` is the text of its body. bash 3.2 looks for the `)` with no knowledge of the heredoc, so a
# body with a `)`, a quote, a backslash or a backtick can end the word early there: such a body keeps the old check.
CAT_BODY = re.compile(r"""\$\(cat <<'([A-Za-z0-9_]+)'\n((?:(?!\1\n)[^)'"\\`\n]*\n)*)\1\n\)""")


def wraps(head):
    """True for a wrapper or an interpreter. The file system of macOS ignores case, so `RTK` is `rtk` (PLAN-SECURITY-65)."""
    return head.lower() in WRAPPERS or bool(INTERPRETER.fullmatch(head.lower()))


def lint_only(words):
    """`bash -n <file>...`: the shell reads the files and runs no command."""
    return (len(words) > 2 and os.path.basename(words[0]) in ("bash", "sh", "zsh", "dash", "ksh") and words[1] == "-n"
            and not any(w[:1] in ("-", "+") for w in words[2:]))


def skip_prefix(words, i):
    """The index after `timeout <n>`, `rtk [bypass|proxy]` or `sofa-github` before gh or git, from the index i on."""
    if i < len(words) and os.path.basename(words[i]) in ("timeout", "gtimeout") and re.fullmatch(
            r"[0-9]+[smh]?", words[i + 1] if i + 1 < len(words) else ""):
        i += 2
    if i < len(words) and os.path.basename(words[i]) == "rtk":
        i += 2 if words[i + 1:i + 2] in (["bypass"], ["proxy"]) else 1
    elif i + 1 < len(words) and os.path.basename(words[i]) == "sofa-github" and words[i + 1] in ("gh", "git"):
        i += 1
    return i


def program_at(words):
    """The index of the program that 1 simple command runs, after keywords, assignments, `timeout <n>` and the closed
    forms of uvx and `uv run` before a linter. None when the hook cannot tell."""
    i = 0
    while i < len(words) and (words[i] in KEYWORDS or ASSIGN.fullmatch(words[i])):
        i += 1
    i = skip_prefix(words, i)
    if i >= len(words):
        return None
    head = os.path.basename(words[i])
    if head in ("uvx", "uv"):
        j = i + 1
        if head == "uv":
            if words[j:j + 1] != ["run"]:
                return None
            j += 1
        while j < len(words) and words[j].startswith("-"):
            opt = words[j]
            if opt in ("--from", "--with", "--python", "-p"):
                j += 2
            elif opt in ("-q", "--quiet", "--isolated", "--no-project") or re.match(r"--(?:from|with|python)=", opt):
                j += 1
            else:
                return None
        return j if j < len(words) and re.split(r"[@=]", words[j])[0] in LINTERS else None
    return None if wraps(head) else i


def find_reads(words):
    """True when each `-exec` of the words of a find command runs a program of READ_PROGRAMS, up to its `;` or `+`."""
    for p, w in enumerate(words):
        if not RUNS_WORD["find"].fullmatch(w):
            continue
        program, rest = os.path.basename("".join(words[p + 1:p + 2])), words[p + 2:]
        if w not in FIND_RUNS or program not in READ_PROGRAMS or not {";", "+"} & set(rest):
            return False
    return True


def runs_command(head, words):
    """True when an argument of a text program can make it run a command."""
    if head == "find" and find_reads(words):
        return False
    for w in words:
        if head in RUNS_WORD and RUNS_WORD[head].fullmatch(w):
            return True
        name = w.split("=", 1)[0]
        if len(name) > 2 and name.startswith("--") and any(o.startswith(name) for o in RUNS_LONG.get(head, ())):
            return True
    return False


PAGE_UV_OPTIONS = r"(?: -q| --quiet| --with [\w.@=,-]+)*"
PAGE_START = re.compile(rf"python3|uv run{PAGE_UV_OPTIONS}(?: --directory (?P<folder>[\w./@+-]+){PAGE_UV_OPTIONS})?(?: python3?)?")


def folder_holds(folder, script):
    """True with no `--directory <folder>`, or when that folder holds the script and is no temporary folder: uv runs the
    Python of the folder, and a role can write one in a temporary folder (PLAN-STORY-1384)."""
    return folder is None or (os.path.isabs(folder) and script.startswith(folder.rstrip("/") + "/")
                              and not {".", ".."} & set(folder.split("/")) and not under(folder, (*SCRATCH, "/private/var")))


def page_script(words):
    """The path in `python3 <script>` or `uv run <script>` with a script of PAGE_SCRIPT, else None. A script below a
    temporary folder does not count, because a role can write one there. Each word up to the script is literal."""
    k = next((n for n, w in enumerate(words) if PAGE_SCRIPT.fullmatch(w)), 0)
    start = PAGE_START.fullmatch(" ".join(words[:k]))
    if not start or {".", ".."} & set(words[k].split("/")) or not folder_holds(start["folder"], words[k]):
        return None
    temporary = os.path.isabs(words[k]) and under(words[k], (*SCRATCH, "/private/var"))
    return None if temporary else words[k]


def text_command(words):
    """True when the words of 1 simple command start a program of the closed list, with no option that runs a
    command."""
    k = program_at(words)
    if k is None:
        return False
    head, rest = os.path.basename(words[k]), words[k + 1:]
    if (head not in TEXT_PROGRAMS and re.split(r"[@=]", head)[0] not in LINTERS) or runs_command(head, rest):
        return False
    sub = canonical([head, *rest])[1:2]
    if head == "git" and sub == ["ls-remote"] and any(re.fullmatch(r"-(?!-)[A-Za-z0-9]*u.*", w, re.DOTALL)
                                                      for w in rest):
        return False  # `git ls-remote -u <program>` is the short form of --upload-pack
    return head not in ("git", "gh") or not sub or sub[0] in (TEXT_GIT if head == "git" else TEXT_GH)


class Scan:
    """1 pass over the raw command: its simple commands, and each operator character that is text.

    `cmds` holds [pipeline number, words, True when a word has a brace or a `$` outside single quotes]. `text` holds
    (position, index of the command that owns the text operator). `grouped` holds the pipelines with a compound command
    or a process substitution. `ok` is False when the scan gives up: then the old
    check holds for the full command (spec Part 1)."""

    def __init__(self, cmd):
        self.cmd, self.ok, self.comment, self.brace = cmd, True, False, False
        self.cmds, self.text, self.heredocs, self.grouped = [[0, [], False]], [], [], set()
        self.docs, self.targets, self.inputs, self.whole = [], [], [], False
        try:
            self.ok = self.whole = self.read()
            self.pages = self.find_pages()
            self.ok = self.ok and self.known()
        except IndexError:
            self.ok = False

    def read(self):
        cmd, i, n = self.cmd, 0, len(self.cmd)
        word, opened, curly, quote, target, docs = [], False, False, "", False, []
        depth, after_pipe, brace, eq, dollar = 0, False, False, False, False
        if any(m in cmd for m in MARKS.values()):
            return False

        def end():
            """Close the current word. False when the scan cannot read the word."""
            nonlocal word, opened, curly, target, depth, brace, eq, dollar
            if word or opened:
                w = "".join(word)
                # PLAN-SECURITY-30: a brace expansion or a zsh `=name` word can give a shell as the program, so the
                # scan cannot tell which quoted text a shell runs.
                slots = GH_SLOT.sub("", w)
                if brace and w not in ("{", "}", "{}") and "{" in slots:
                    self.brace = self.brace or (not target and self.brace_hides(w))
                    return False
                if eq:
                    return False
                expands = dollar or (curly and w != "{}" and re.search(r"[{}]", slots))
                current = self.cmds[-1]
                if not target:
                    first = not opened and all(x in KEYWORDS for x in current[1])
                    if first and w in UNREAD:
                        return False
                    if first and w in OPENS:
                        depth += 1
                        self.grouped.add(current[0])
                    elif first and w in CLOSES:
                        depth -= 1
                        if depth < 0:
                            return False
                    current[1].append(w)
                    current[2] = current[2] or (expands and not (first and w in ("{", "}")))
                else:
                    (self.inputs if target == "<" else self.targets).append((len(self.cmds) - 1, w))
                target = False
            word, opened, curly, brace, eq, dollar = [], False, False, False, False, False
            return True

        def new_command(same):
            self.cmds.append([self.cmds[-1][0] + (not same), [], False])

        def text(at):
            if cmd[at] in MARKS:
                self.text.append((at, len(self.cmds) - 1))
        while i < n:
            c = cmd[i]
            if c == "`" and quote != "'":
                return False
            if c == "$" and quote != "'":
                body = CAT_BODY.match(cmd, i) if quote else None
                if body:
                    for at in range(i, body.end()):
                        text(at)
                    word.append(body.group(2))
                    i = body.end()
                    continue
                dollar = True
                if cmd[i + 1:i + 2] in ("(", "[", "{") or (not quote and cmd[i + 1:i + 2] in ("'", '"')):
                    m = NAME_EXPANSION.match(cmd, i)
                    if not m:
                        return False
                    word.append(m.group())
                    i = m.end()
                    continue
            if c == "\\" and quote != "'":
                if cmd[i + 1] != "\n":
                    text(i + 1)
                    word.append(cmd[i + 1])
                    after_pipe = False
                i += 2
                continue
            if quote:
                if c == quote:
                    quote = ""
                else:
                    text(i)
                    word.append(c)
                    # Spec Part 2: a brace or a `$` outside single quotes makes the program no text program.
                    curly = curly or (quote == '"' and c in "{}")
            elif c in "'\"":
                quote, opened, after_pipe = c, True, False
            elif c == "#" and not word and not opened:
                end_line = cmd.find("\n", i)
                end_line = n if end_line < 0 else end_line
                self.comment = self.comment or (end_line < n and cmd[end_line - 1] == "\\")
                i = end_line
                continue
            elif c in " \t":
                if not end():
                    return False
            elif c in "<>" or (c == "&" and cmd[i + 1:i + 2] == ">"):
                if "".join(word).isdigit() and not opened:
                    word = []
                if not end():
                    return False
                if cmd.startswith("<<", i) and not cmd.startswith("<<<", i):
                    m = HEREDOC.match(cmd, i)
                    if not m:
                        return False
                    docs.append((m.group(1), m.group(2) or m.group(3) or m.group(4), not m.group(4),
                                 len(self.cmds) - 1))
                    i = m.end()
                    continue
                j = i + 1
                while j < n and cmd[j] in "<>":
                    j += 1
                if cmd[j:j + 1] == "(":
                    i = j  # a process substitution: the `(` below keeps the pipeline number of its reader
                    continue
                if cmd[j:j + 1] in ("&", "|"):
                    j += 1
                i, target = j, ">" if ">" in cmd[i:j] else "<"
                continue
            elif c in ";|&()\n\r":
                if c == "(" and (word or opened):
                    return False  # `word(`: a zsh glob qualifier or a function definition
                if not end():
                    return False
                target = False
                if c == "(" and cmd[i + 1:i + 2] == "(":
                    return False  # `((`: bash runs a `$(...)` in the quoted text of an arithmetic command
                if c == "(" and re.match(r"\([ \t]*\)", cmd[i:]):
                    return False  # `name()` or `name ()`: a function definition can replace a text program
                if c == "(":
                    depth += 1
                    self.grouped.add(self.cmds[-1][0])
                elif c == ")":
                    depth -= 1
                    if depth < 0:
                        return False
                pipe = c == "|" and cmd[i + 1:i + 2] != "|" and cmd[i - 1:i] != "|"
                pipe_and = c == "&" and cmd[i - 1:i] == "|"  # `|&`
                line_after_pipe = c in "\n\r" and after_pipe
                if c == "\n" and docs:
                    if not self.bodies(docs, i):
                        return False
                    # PLAN-BUG-23: after `cat <<'EOF' |`, the program after the body reads the body, so it joins the
                    # pipeline that owns the body.
                    i, docs = self.after_bodies, []
                    if not after_pipe:
                        new_command(depth > 0)
                    continue
                same = depth > 0 or c in "()" or pipe or pipe_and or line_after_pipe
                if not (pipe_and or line_after_pipe):
                    new_command(same)
                after_pipe = pipe or pipe_and or line_after_pipe
            else:
                eq = eq or (c == "=" and not word and not opened)
                brace = brace or c == "{"
                word.append(c)
                after_pipe = False
                curly = curly or (c in "{}")
            i += 1
        if not end():
            return False
        return not quote and not docs and depth == 0

    def bodies(self, docs, i):
        """Read the heredoc bodies after the newline at `i`. The newline and each operator character of a body are text
        of the command of its operator (spec Part 3). False when a body does not end, or when the shell can run a text
        of a body with an unquoted delimiter."""
        cmd, n = self.cmd, len(self.cmd)
        for *_, owner in docs:
            self.text.append((i, owner))
        start, i = i, i + 1
        for k, (tabs, stop, quoted, owner) in enumerate(docs):
            body = i
            while True:
                if i >= n:
                    return False
                e = cmd.find("\n", i)
                e = n if e < 0 else e
                line = cmd[i:e]
                last = (line.lstrip("\t") if tabs else line) == stop
                if not last and not quoted and re.search(r"`|\$[({\[]|\\$", line):
                    return False
                # The newline after the last delimiter ends the command; each newline before it is text.
                stop_at = e if last and k == len(docs) - 1 else e + 1
                self.text += [(at, owner) for at in range(i, min(stop_at, n)) if cmd[at] in MARKS]
                if last:
                    self.docs.append((owner, body, i, quoted))
                i = e + 1
                if last:
                    break
        self.after_bodies = min(i, n)
        self.heredocs.append((start, e, {owner for *_, owner in docs}))
        return True

    def brace_hides(self, word):
        """True when the brace word is the program of the current command, or a word of a gh command: the hook cannot see
        the words that the shell makes from it (PLAN-SECURITY-63)."""
        words = [w for w in self.cmds[-1][1] if w not in KEYWORDS and not ASSIGN.fullmatch(w)]
        if not words:
            return "=" not in word.split("{")[0]
        names = [os.path.basename(w).lower() for w in words]
        return "gh" in (names if wraps(names[0]) else names[:1])

    def known(self):
        """False when a shell can run a text of the command, or when the hook cannot see a program name."""
        for at, (_, words, _) in enumerate(self.cmds):
            while words and (words[0] in KEYWORDS or re.match(r"[A-Za-z_]\w*=", words[0])):
                if words[0] not in KEYWORDS and any(c in words[0] for c in TEXT_OPS):
                    return False  # a program can run the value (PAGER, BASH_ENV, GIT_SSH_COMMAND): spec Part 2
                words = words[1:]
            if not words or lint_only(words):
                continue
            head = os.path.basename(words[0])
            if not HEAD.fullmatch(head) or head.lower() in SHELL_WORDS or head in UNREAD:
                return False
            if head in ("command", "builtin") and words[1:2] not in (["-v"], ["-V"]):
                return False
            if not self.text_program(words) and at not in self.pages and any(
                    os.path.basename(w).lower() in RUNNERS
                    or (re.search(r"[*?\[$]", os.path.basename(w)) and head.lower() in WRAPPERS) for w in words[1:]):
                return False
        return True

    @staticmethod
    def text_program(words, expands=False):
        """True when the simple command runs a program of the closed list of spec Part 2."""
        if expands:
            # The shell makes new words from a brace or a `$`: they can give an option that runs a command.
            k = program_at(words)
            if k is None or os.path.basename(words[k]) not in READ_PROGRAMS:
                return False
        while words and (words[0] in KEYWORDS or re.match(r"[A-Za-z_]\w*=", words[0])):
            if any(c in words[0] for c in TEXT_OPS):
                return False  # the value of a variable can be a command (PAGER, GIT_SSH_COMMAND)
            words = words[1:]
        if not words or lint_only(words) or (words[0] == "command" and words[1:2] in (["-v"], ["-V"])):
            return True
        return text_command(words)

    def marked(self):
        """The command with each text operator as its mark, or None when the old check must hold. A text operator stays
        visible when its own command is not a text program, or when a program that is not a text program comes after
        that command in the pipeline: only a later program can read the text (PLAN-STORY-1341). In a pipeline with a
        compound command or a process substitution, the text can go to each program (`{ python3; } <<< '...'`), so 1
        such program keeps each operator visible. A quoted `>` is text, except in a pipeline of such a program with a
        word that expands or a glob word that can name a shell (PLAN-BUG-25, D-12544: `arch /bin/b?sh -c '...'`,
        `strace $SH -c '...'`)."""
        if not self.ok:
            return None
        bad = {p for p, words, expands in self.cmds if not self.text_program(words, expands)}
        unclear = {p for p, words, expands in self.cmds if p in bad and (expands or any(
            re.search(r"[*?[]", w) and fnmatch.filter(SHELL_WORDS, os.path.basename(w).lower()) for w in words))}
        last = {p: len(self.cmds) if p in self.grouped else i for i, (p, words, expands) in enumerate(self.cmds)
                if not self.text_program(words, expands)}
        keep = {}
        for at, owner in self.text:
            pipeline = self.cmds[owner][0]
            keep[at] = keep.get(at, True) and ((self.cmd[at] == ">" and pipeline not in unclear)
                                               or owner > last.get(pipeline, -1))
        out = list(self.cmd)
        for at, ok in keep.items():
            if ok:
                out[at] = MARKS[out[at]]
        # A heredoc body that `cat` only writes to a file, or that a graph script reads as text, is no part of the
        # command after it on its first line.
        for start, stop, owners in self.heredocs:
            if all(self.writes_file(owner) for owner in owners):
                out[start:stop] = [""] * (stop - start)
        return "".join(out)

    def writes_file(self, owner):
        """True for a `cat` or a graph script (PAGE_SCRIPT) with no other command in its pipeline."""
        pipeline, words, _ = self.cmds[owner]
        alone = sum(p == pipeline for p, w, _ in self.cmds if w) == 1
        return alone and (words == ["cat"] or owner in self.pages)

    def find_pages(self):
        """The commands that are a graph script (PAGE_SCRIPT), up to the first command that can change the script or the
        python that runs: only text programs and graph scripts come before, nothing that sets a variable (PATH,
        PYTHONPATH), and no `cd` before a relative path."""
        pages, moved = set(), False
        for at, (_, words, _) in enumerate(self.cmds):
            path = page_script(words)
            if path and not (moved and path.startswith("plugins/")):
                pages.add(at)
            first = next((w for w in words if w not in KEYWORDS), "")
            if re.match(r"\w+=|(?:for|printf)$", first) or not (path or self.text_program(words)):
                break
            moved = moved or "cd" in words
        return pages


CODE_IMPORTS = {"__future__", "ast", "collections", "csv", "datetime", "difflib", "functools", "glob", "hashlib", "io",
                "itertools", "json", "math", "os", "os.path", "pathlib", "re", "shutil", "sys", "tempfile", "textwrap",
                "time", "tomllib"}
CODE_NAMES = {"exec", "eval", "compile", "getattr", "setattr", "globals", "locals", "vars", "breakpoint", "help"}
# Each attribute that the code can read. An attribute that is not here is a doubt, so the refusal stays.
CODE_ATTRS = {
    "annotations", "capitalize", "casefold", "center", "count", "decode", "encode", "endswith", "expandtabs",
    "find", "format", "format_map", "index", "isalnum", "isalpha", "isdigit", "islower", "isnumeric", "isspace",
    "isupper", "join", "ljust", "lower", "lstrip", "partition", "removeprefix", "removesuffix", "replace", "rfind",
    "rindex", "rjust", "rpartition", "rsplit", "rstrip", "split", "splitlines", "startswith", "strip", "swapcase",
    "title", "translate", "upper", "zfill", "add", "append", "clear", "copy", "difference", "discard", "extend",
    "fromkeys", "get", "insert", "intersection", "isdisjoint", "issubset", "issuperset", "items", "keys", "pop",
    "popitem", "remove", "reverse", "setdefault", "sort", "symmetric_difference", "union", "update", "values",
    "Counter", "OrderedDict", "defaultdict", "deque", "namedtuple", "elements", "most_common", "appendleft",
    "popleft", "IGNORECASE", "DOTALL", "MULTILINE", "VERBOSE", "I", "M", "S", "X", "compile", "end", "escape",
    "finditer", "findall", "flags", "fullmatch", "group", "groupdict", "groups", "match", "search", "span",
    "start", "sub", "subn", "JSONDecodeError", "dump", "dumps", "load", "loads", "literal_eval", "parse",
    "unparse", "walk", "DictReader", "DictWriter", "reader", "writer", "writeheader", "writerow", "writerows",
    "fieldnames", "context_diff", "ndiff", "unified_diff", "SequenceMatcher", "ratio", "cache", "cmp_to_key",
    "lru_cache", "partial", "reduce", "md5", "sha1", "sha256", "digest", "hexdigest", "accumulate", "chain",
    "combinations", "cycle", "from_iterable", "groupby", "islice", "permutations", "product", "repeat",
    "takewhile", "zip_longest", "ceil", "floor", "inf", "isclose", "log", "sqrt", "date", "datetime", "timedelta",
    "timezone", "fromisoformat", "fromtimestamp", "isoformat", "now", "strftime", "strptime", "today",
    "total_seconds", "utc", "perf_counter", "sleep", "time", "BytesIO", "StringIO", "close", "flush", "getvalue",
    "open", "read", "readline", "readlines", "seek", "tell", "truncate", "write", "writelines", "abspath",
    "basename", "commonpath", "dirname", "exists", "expanduser", "getmtime", "getsize", "isabs", "isdir", "isfile",
    "islink", "lexists", "normpath", "path", "realpath", "relpath", "splitext", "environ", "getcwd", "getenv",
    "linesep", "listdir", "makedirs", "mkdir", "rename", "rmdir", "scandir", "sep", "stat", "st_mode", "st_mtime",
    "st_size", "unlink", "Path", "PurePath", "absolute", "as_posix", "cwd", "glob", "is_dir", "is_file", "iterdir",
    "joinpath", "name", "parent", "parents", "parts", "read_bytes", "read_text", "relative_to", "resolve", "rglob",
    "stem", "suffix", "touch", "with_name", "with_suffix", "write_bytes", "write_text", "copy2", "copyfile",
    "copytree", "move", "rmtree", "NamedTemporaryFile", "TemporaryDirectory", "gettempdir", "mkdtemp", "mkstemp",
    "dedent", "fill", "indent", "wrap", "argv", "exit", "stderr", "stdin", "stdout", "version_info"}
# The nodes and the fields of the syntax tree up to Python 3.15. Another node, or a set field that is not here, can have a
# meaning that this check does not know. `MatchClass` reads an attribute, and `is_lazy` loads a module after a write.
CODE_NODES = {
    "Add", "And", "AnnAssign", "Assert", "Assign", "AsyncFor", "AsyncFunctionDef", "AsyncWith", "Attribute", "AugAssign",
    "Await", "BinOp", "BitAnd", "BitOr", "BitXor", "BoolOp", "Break", "Call", "ClassDef", "Compare", "Constant",
    "Continue", "Del", "Delete", "Dict", "DictComp", "Div", "Eq", "ExceptHandler", "Expr", "FloorDiv", "For",
    "FormattedValue", "FunctionDef", "GeneratorExp", "Global", "Gt", "GtE", "If", "IfExp", "Import", "ImportFrom", "In",
    "Interpolation", "Invert", "Is", "IsNot", "JoinedStr", "LShift", "Lambda", "List", "ListComp", "Load", "Lt", "LtE",
    "MatMult", "Match", "MatchAs", "MatchMapping", "MatchOr", "MatchSequence", "MatchSingleton", "MatchStar",
    "MatchValue", "Mod", "Module", "Mult", "Name", "NamedExpr", "Nonlocal", "Not", "NotEq", "NotIn", "Or", "ParamSpec",
    "Pass", "Pow", "RShift", "Raise", "Return", "Set", "SetComp", "Slice", "Starred", "Store", "Sub", "Subscript",
    "TemplateStr", "Try", "TryStar", "Tuple", "TypeAlias", "TypeVar", "TypeVarTuple", "UAdd", "USub", "UnaryOp", "While",
    "With", "Yield", "YieldFrom", "alias", "arg", "arguments", "comprehension", "keyword", "match_case", "withitem"}
CODE_FIELDS = {
    "annotation", "arg", "args", "asname", "attr", "bases", "body", "bound", "cases", "cause", "comparators",
    "context_expr", "conversion", "ctx", "decorator_list", "default_value", "defaults", "elt", "elts", "exc", "finalbody",
    "format_spec", "func", "generators", "guard", "handlers", "id", "ifs", "is_async", "items", "iter", "key", "keys",
    "keywords", "kind", "kw_defaults", "kwarg", "kwonlyargs", "left", "level", "lower", "module", "msg", "name", "names",
    "op", "operand", "ops", "optional_vars", "orelse", "pattern", "patterns", "posonlyargs", "rest", "returns", "right",
    "simple", "slice", "step", "str", "subject", "target", "targets", "test", "type", "type_params", "upper", "value",
    "values", "vararg"}
# Python and `ast.parse` can read these texts in 2 ways: a `# coding:` line in line 1 or 2, and a control character.
CODE_DOUBT = re.compile(r"\A(?:.*\n)?[ \t]*#.*coding[:=]|[\x00-\x08\x0b-\x1f\x7f\ufeff]")


def edits_only(code):
    """True when Python code can start no program that this check can see."""
    if CODE_DOUBT.search(code):
        return False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a warning on stderr would come before the refusal
            tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    # An import after another statement can load a file that the code wrote before it.
    imports = (ast.Import, ast.ImportFrom)
    rest = itertools.dropwhile(lambda n: isinstance(n, imports) or (
        isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)), tree.body)
    if any(isinstance(n, imports) for top in rest for n in ast.walk(top)):
        return False
    for n in ast.walk(tree):
        if type(n).__name__ not in CODE_NODES or any(getattr(n, f, None) for f in set(n._fields) - CODE_FIELDS):
            return False
        # `import x as __lazy_modules__` makes the later imports lazy.
        if isinstance(n, ast.alias) and (n.asname or "").startswith("__"):
            return False
        if isinstance(n, ast.Import) and not all(a.name in CODE_IMPORTS for a in n.names):
            return False
        if isinstance(n, ast.ImportFrom) and (
                n.level or n.module not in CODE_IMPORTS or not all(a.name in CODE_ATTRS for a in n.names)):
            return False
        if isinstance(n, ast.Name) and (n.id in CODE_NAMES or n.id.startswith("__") and n.id != "__name__"):
            return False
        if isinstance(n, ast.Attribute) and n.attr not in CODE_ATTRS:
            return False
    return True


# The functions that can write, rename or copy a file, or open 1 for a write. `replace` is also a method of a string.
CODE_WRITES = {"write_text", "write_bytes", "touch", "open", "rename", "replace", "move", "copy", "copy2", "copyfile",
               "copytree"}


class WrittenFiles:
    """The files that Python code of edits_only() writes, when each path is made only of literal texts.

    `names` holds each literal text of the paths, or is None: the code makes a path that this class cannot read, for
    example from an f-string, a `+`, `with_suffix()` or a list of the folder."""

    def __init__(self, code):
        self.tree = ast.parse(code)
        self.modules, self.paths, self.values = set(), set(), {}
        self.names = set()
        self.renamed = False  # a function that writes has a second name from its import
        self.known = {}  # the texts of each name: without it, a chain such as `a = b / b` doubles the work for each name
        self.calls, self.uses = {}, collections.Counter()
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Name):
                self.uses[n.id] += 1
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                self.calls.setdefault(n.func.id, []).append(n)
        for n in ast.walk(self.tree):
            self.bind(n)
        if self.renamed:
            self.names = None
            return
        functions = {id(n.func) for n in ast.walk(self.tree) if isinstance(n, ast.Call)}
        owners = {id(n.value) for n in ast.walk(self.tree) if isinstance(n, ast.Attribute)}
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Call):
                found = self.written(n)
            elif isinstance(n, (ast.Attribute, ast.Name)) and id(n) not in functions:
                # A function with a second name, such as `w = Path.write_text` or `m = os`, can write with no call here.
                name = n.attr if isinstance(n, ast.Attribute) else n.id
                found = None if name in CODE_WRITES - {"copy"} and isinstance(n.ctx, ast.Load) or (
                    isinstance(n, ast.Name) and name in self.modules | self.paths and id(n) not in owners) else set()
            else:
                continue
            if found is None:
                self.names = None
                return
            self.names |= found

    def bind(self, n):
        """Keep the values that each name can have. None is a value that this class cannot read."""
        if isinstance(n, ast.Import):
            self.modules |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                kind = self.paths if a.name in ("Path", "PurePath") else self.modules
                kind.add(a.asname or a.name)
                self.renamed = self.renamed or a.name in CODE_WRITES and a.asname not in (None, a.name)
        elif isinstance(n, ast.Assign):
            for target in n.targets:
                self.pair(target, [n.value])
        elif isinstance(n, ast.AnnAssign):
            self.pair(n.target, [n.value])
        elif isinstance(n, (ast.For, ast.comprehension)):
            listed = isinstance(n.iter, (ast.List, ast.Tuple, ast.Set))
            self.pair(n.target, n.iter.elts if listed else [None])
        elif isinstance(n, ast.FunctionDef):
            self.bind_parameters(n)
        elif isinstance(n, (ast.AugAssign, ast.NamedExpr, ast.AsyncFor)):
            self.pair(n.target, [None])
        elif isinstance(n, ast.withitem) and n.optional_vars:
            self.pair(n.optional_vars, [None])
        elif type(n).__name__ in ("MatchAs", "MatchStar", "MatchMapping", "ExceptHandler", "ClassDef"):
            # By name: Python 3.9 has no `match` classes (CONVENTION-28, PLAN-BUG-115).
            name = n.rest if type(n).__name__ == "MatchMapping" else n.name
            if name:
                self.values.setdefault(name, []).append(None)
        elif isinstance(n, (ast.Lambda, ast.AsyncFunctionDef)):
            for a in ast.walk(n.args):
                if isinstance(a, ast.arg):
                    self.values.setdefault(a.arg, []).append(None)

    def pair(self, target, values):
        if isinstance(target, ast.Name):
            self.values.setdefault(target.id, []).extend(values)
        elif isinstance(target, (ast.Tuple, ast.List)):
            same = all(isinstance(v, (ast.Tuple, ast.List)) and len(v.elts) == len(target.elts) for v in values)
            for at, part in enumerate(target.elts):
                self.pair(part, [v.elts[at] for v in values] if same else [None])

    def bind_parameters(self, function):
        """A parameter has the value of its argument in each call of the function, or its default."""
        a = function.args
        names = [x.arg for x in [*a.posonlyargs, *a.args, *a.kwonlyargs]]
        for x in (a.vararg, a.kwarg):
            if x:
                self.values.setdefault(x.arg, []).append(None)
        defaults = dict(zip(reversed([x.arg for x in [*a.posonlyargs, *a.args]]), reversed(a.defaults)))
        defaults.update({x.arg: d for x, d in zip(a.kwonlyargs, a.kw_defaults) if d})
        calls = self.calls.get(function.name, [])
        for at, name in enumerate(names):
            found = self.values.setdefault(name, [])
            if self.uses[function.name] != len(calls) or function.decorator_list:
                found.append(None)
            for call in calls:
                keys = {k.arg: k.value for k in call.keywords}
                plain = None not in keys and not any(isinstance(x, ast.Starred) for x in call.args)
                value = call.args[at] if at < len(call.args) else keys.get(name, defaults.get(name))
                found.append(value if plain else None)

    def texts(self, n):
        """The literal texts of a path, or None."""
        parts = None
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return {n.value.lower()}
        if isinstance(n, ast.Name):
            if n.id not in self.known:
                self.known[n.id] = None  # a name that has itself in its value is a doubt
                self.known[n.id] = self.joined(self.values.get(n.id))
            return self.known[n.id]
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            parts = [n.left, n.right]
        elif isinstance(n, ast.Attribute) and n.attr == "parent":
            parts = [n.value]
        elif isinstance(n, ast.Call) and not n.keywords:
            if isinstance(n.func, ast.Name) and n.func.id in self.paths:
                parts = n.args or [ast.Constant(".")]
            elif isinstance(n.func, ast.Attribute) and n.func.attr in ("resolve", "absolute", "expanduser", "joinpath"):
                parts = [n.func.value, *n.args]
            elif ast.unparse(n.func) == "os.path.join":
                parts = n.args
            elif ast.unparse(n) in ("Path.cwd()", "os.getcwd()"):
                return {"."}
        return self.joined(parts)

    def joined(self, parts):
        """The texts of all parts, or None when there is no part or 1 is a doubt."""
        found = [self.texts(x) for x in parts or ()]
        return set().union(*found) if found and None not in found else None

    def written(self, call):
        """The texts of the paths that a call writes: an empty set for a call that writes no file, None for a doubt."""
        name = call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", None)
        if name not in CODE_WRITES:
            return set()
        owner = call.func.value if isinstance(call.func, ast.Attribute) else None
        root = owner
        while isinstance(root, ast.Attribute):
            root = root.value
        function = owner is None or isinstance(root, ast.Name) and root.id in self.modules | self.paths
        if name == "copy" and not function and not call.args or name == "replace" and not function and len(call.args) > 1:
            return set()  # a copy of a value, and the `replace` of a string
        if call.keywords and name != "open" and any(k.arg not in ("encoding", "newline", "exist_ok", "errors")
                                                    for k in call.keywords):
            return None
        args = list(call.args)
        if name == "open":
            mode = next((k.value for k in call.keywords if k.arg == "mode"), None)
            rest = args[1:] if function else args
            mode = mode or (rest[0] if rest else ast.Constant("r"))
            if any(k.arg in (None, "file", "opener") for k in call.keywords) or (
                    isinstance(root, ast.Name) and root.id == "os"):
                return None
            if isinstance(mode, ast.Constant) and str(mode.value) in ("r", "rb", "rt"):
                return set()
            args = args[:1] if function else []
        elif name in ("write_text", "write_bytes", "touch"):
            args = args[:1] if function else []
        return self.joined(([] if function else [owner]) + args)


# The closed grammar of a command that takes a script name as data (PLAN-STORY-1240). A text outside it is a doubt.
DATA_BLANK = re.compile(r"[ \t]+(?:\\\n[ \t]*)*")
DATA_SEPARATOR = re.compile(r"[ \t]*(;|&&|\||\n)[ \t\n]*")
DATA_QUIET = re.compile(r"[12]?>[ ]?/dev/null|2>&1")
DATA_HEREDOC = re.compile(r"<<'([A-Za-z_]+)'\n((?:.*\n)*?)\1(?:\n[ \t\n]*|\Z)")
DATA_VARIABLE = re.compile(r'"\$(PWD|[A-Z])"|\$([A-Z])')
DATA_WORD = re.compile(r"""(?:[A-Za-z0-9_./@%+:,-][A-Za-z0-9_./@%+:,=-]*|'[^']*'|"(?:[^"$`\\!]|\\[^$`\\!\n])*")+""")
DATA_PIECE = re.compile(r"""'([^']*)'|"((?:[^"\\]|\\.)*)"|([^'"]+)""")
DATA_SET = re.compile(r"([A-Z])=([A-Za-z0-9_./-]+)")
DATA_READERS = {"cat", "cd", "cut", "echo", "grep", "head", "ls", "tail", "wc"}
DATA_UV_OPTIONS = r"(?:(?:-q|--quiet|--no-project|--with [A-Za-z0-9_-]+) )*"
DATA_RUN = re.compile(rf"(?:uv run {DATA_UV_OPTIONS}(?:--directory (?P<folder>[\w./-]+) {DATA_UV_OPTIONS})?)?(?:python3? (?:-[Bu] )*)?(?P<py>[\w./][\w./-]*\.py)"
                      r"|bash (?P<sh>[\w./][\w./-]*\.sh)"
                      rf"|(?:uvx {DATA_UV_OPTIONS}|python3 -m )pytest", re.ASCII)
DATA_CODE = re.compile(r"python3 (?:-[Bu] )*(-c|-)")
DATA_HEAD = 16  # the words that can hold the program part: each more word costs a join and 2 matches in a long command


def data_only(cmd, names):
    """True when the full command has a form of the closed grammar, so each script name in it is data.

    The forms: assignments `P=<path>` first, then readers, and at most 1 command that runs a file or Python code."""
    i, n, values, main, pipe = 0, len(cmd), {}, False, False
    while assigned := DATA_SET.match(cmd, i):
        values[assigned[1]] = assigned[2]
        separator = DATA_SEPARATOR.match(cmd, assigned.end())
        if not separator or separator[1] == "|":
            return False
        i = separator.end()
    if i == n:
        return False
    while i < n:
        words, body, after = [], None, "\n"
        while i < n:
            m = DATA_HEREDOC.match(cmd, i)
            if m:
                body, i = m[2], m.end()
                break
            m = DATA_QUIET.match(cmd, i)
            if not m:
                m = DATA_VARIABLE.match(cmd, i)
                name = m and (m[1] or m[2])
                if m and name != "PWD" and name not in values:
                    return False
                m = m or DATA_WORD.match(cmd, i)
                if not m:
                    return False
                words.append(values.get(name, "$PWD") if name else "".join(
                    a or b.replace('\\"', '"') or c for a, b, c in DATA_PIECE.findall(m[0])))
            i = m.end()
            m = DATA_SEPARATOR.match(cmd, i)
            if m:
                i, after = m.end(), m[1]
                break
            m = DATA_BLANK.match(cmd, i)
            if m:
                i = m.end()
            elif i < n:
                return False
        kind = data_form(words, body, names)
        if not kind or (kind == "main" and (main or pipe)):
            return False
        main, pipe = main or kind == "main", after == "|"
    return True


def script_name(path):
    return os.path.basename(path).lower()  # a file system that ignores case runs `X.SH` as x.sh


# --- Heredoc bodies that are data, next to the run of a test (PLAN-STORY-1395) ---
# A variable that selects the program, or a file that the program runs at its start.
RUN_VARIABLE = re.compile(r"PATH|FPATH|ENV|BASH_ENV|ZDOTDIR|SHELL|IFS|PS4|HOME|VISUAL|BROWSER|LESSOPEN|LESSCLOSE"
                          r"|(?:PYTHON|LD_|DYLD_|GIT_|GH_|PYTEST_|UV_|XDG_).*|.*(?:EDITOR|PAGER|COMMAND|CMD)")
# A folder of git: a hook or a setting in it makes a git command run a program.
GIT_FOLDER = re.compile(r"\.git(?!hub|ignore\b|keep\b)", re.IGNORECASE)
MODULE_FILE = re.compile(r"\b(\w+)(?:\.py\b|/__init__\.py\b)")
SPLIT_CALL = ("only the text of a heredoc names the command: write the files in 1 call, with 1 `python3 -` heredoc or only "
              "`cat` heredocs in it, and run the other commands in the next call")


@functools.cache
def library_modules():
    """The names of the modules of the library, or None. Python 3.9 has no list of them, so the folder gives the names."""
    names = getattr(sys, "stdlib_module_names", None)
    if names:
        return names
    folder = os.path.dirname(os.__file__)
    try:
        files = [*os.listdir(folder), *os.listdir(os.path.join(folder, "lib-dynload"))]
    except OSError:
        return None
    return {*sys.builtin_module_names, *(f.split(".")[0] for f in files)}


def shadows(text):
    """True when the text names a file that Python loads in place of a module of its library."""
    modules = library_modules()
    return any(modules is None or m in modules for m in MODULE_FILE.findall(text))


class DataBodies:
    """The heredoc bodies of a builder call that no command of the call can run (PLAN-STORY-1395).

    A body with a quoted delimiter is a candidate when a lone `cat` reads it, or when it is the code of `python3 -` that
    only edits (edits_only()). `cut` is the command with no text in the bodies that are data. `route` is the command with
    no text in each candidate, when 2 calls are a correct route: no shell script that the call writes also runs in it.
    Each is None when there is no such command."""

    def __init__(self, scan):
        self.scan, self.cut, self.route = scan, None, None
        # The names of the shell scripts, and the words of each command that runs a file (pytest does not count).
        self.scripts, self.ran = set(), set()
        self.pytest = self.python_file = self.linter = self.git = False
        self.codes, self.other_code = {}, []
        # `old` and `copied` are the same for all bodies, so a call with many bodies reads its commands 1 time.
        self.old, self.copied, self.files, self.written = False, [], {}, set()
        for at, word in scan.targets:
            self.files.setdefault(at, []).append(word)
        if not scan.whole or not scan.docs:
            return
        on_list = [self.read(at) for at in range(len(scan.cmds))]  # read() sees each command, also after a False
        files = [d for d in scan.docs if d[3] and scan.cmds[d[0]][1] == ["cat"] and scan.writes_file(d[0])]
        edits = [d for d in scan.docs if d[0] in self.codes]
        good = []
        if all(on_list):
            self.old = self.scripts_are_old()
            # `sed 'r <file>'` and `sort -o` can copy the text of a file.
            self.copied = self.words_of(lambda p: p in ("sed", "gsed", "sort", "uniq"))
            good = [d for d in files if self.file_is_data(d)] + (edits if self.edits_are_data() else [])
        self.cut = self.without(good) if good else None
        if (files or edits) and not any(n in self.ran and not n.endswith(".py") for d in files for n in self.names(d)):
            self.route = self.without([*files, *edits])

    def without(self, docs):
        out, last = [], 0
        for _, start, stop, _ in sorted(docs, key=lambda d: d[1]):
            out.append(self.scan.cmd[last:start])
            last = stop
        return "".join(out) + self.scan.cmd[last:]

    def body(self, owner):
        docs = [d for d in self.scan.docs if d[0] == owner]
        return self.scan.cmd[docs[0][1]:docs[0][2]] if len(docs) == 1 and docs[0][3] else None

    def read(self, at):
        """Read 1 simple command. False when it is not on the closed list: then no body is data."""
        _, words, expands = self.scan.cmds[at]
        while words and (words[0] in KEYWORDS or ASSIGN.match(words[0])):
            name, _, value = words[0].partition("=")
            if words[0] not in KEYWORDS and (RUN_VARIABLE.fullmatch(name) or any(c in value for c in TEXT_OPS)):
                return False
            self.ran.add(script_name(value))  # a program can run the file that a variable names
            words = words[1:]
        if not words or lint_only(words):
            return True
        head = words[0]
        if head == "for" and RUN_VARIABLE.fullmatch("".join(words[1:2])):
            return False
        k = program_at(words) or 0
        if Scan.text_program(words, expands) and "/" not in words[k]:
            if words[k] in ("cp", "mv", "tee"):
                self.ran.update(map(script_name, words))
                return False  # it can give a written file the name of the script
            if words[k] == "cd" and any(map(GIT_FOLDER.search, words)) or words[k] == "git" and any(
                    w == "-o" or w.startswith("--ou") for w in words):
                return False  # a file of a git folder with no `.git` in its path, and a git command that writes a file
            self.linter = self.linter or re.split(r"[@=]", words[k])[0] in LINTERS
            self.git = self.git or words[k] not in READ_PROGRAMS | {"cd", "for", "in", "done", "fi"}
            return True
        given = [w for owner, w in self.scan.inputs if owner == at]
        ran = {script_name(part) for w in [*words, *given] for part in (w, w.partition("=")[2])} - {""}
        if head == "python3" and "-" in words and DATA_CODE.fullmatch(" ".join(words[:words.index("-") + 1])):
            self.ran |= ran
            code = self.body(at)
            if code is None or any(owner == at for owner, _ in self.scan.inputs):
                return False
            if edits_only(code):
                self.codes[at] = code
            else:
                self.other_code.append(code)
            return not expands
        plain = list(itertools.takewhile(lambda w: not re.search(r"\s", w), words[:DATA_HEAD]))
        run = next(filter(None, (DATA_RUN.fullmatch(" ".join(plain[:k + 1])) for k in range(len(plain)))), None)
        if run and run["py"] and not folder_holds(run["folder"], run["py"]):
            return False
        if run and not (run["py"] or run["sh"]):
            self.pytest = True  # a test file that the call writes can run, as before this story
            return not expands
        self.ran |= ran
        if any(re.search(r"[*?\[{~]", w) for w in words):
            return False  # the script gets each file that the pattern matches
        if run and run["sh"]:
            self.scripts.add(script_name(run["sh"]))
        elif run:
            self.python_file = True
        return bool(run) and not expands

    def names(self, doc):
        return [script_name(w) for w in self.files.get(doc[0], ())]

    def words_of(self, chosen):
        """The words and the input files of each text program for which `chosen(<program>)` is true, in lower case."""
        out = []
        for at, (_, words, _) in enumerate(self.scan.cmds):
            k = program_at(words) if Scan.text_program(words) else None
            if k is not None and chosen(words[k]):
                out += [w.lower() for w in [*words, *(w for owner, w in self.scan.inputs if owner == at)]]
        return out

    def named(self, doc):
        """True when a command that runs a file, or Python code that can start a program, names the file of the body."""
        return any(n in self.ran or any(n in code.lower() for code in self.other_code) for n in self.names(doc))

    def scripts_are_old(self):
        """True when no command of the call can change a shell script that the call runs."""
        if not self.scripts:
            return True
        for _, target in self.scan.targets:
            if script_name(target) in self.scripts or re.search(r"[$*?\[{~]", script_name(target)):
                return False
        changed = self.words_of(lambda p: p not in READ_PROGRAMS and p != "git")
        if any(name in w for name in self.scripts for w in changed):
            return False
        if any(name in code.lower() for name in self.scripts for code in self.codes.values()):
            return False
        # A name that the code makes from parts can be the name of the script (PLAN-BUG-108).
        written = [WrittenFiles(code).names for code in self.codes.values()]
        self.written = {script_name(t) for w in written for t in w or ()} - {"", "."}
        return not self.other_code and not any(w is None or any(n in t for n in self.scripts for t in w) for w in written)

    def file_is_data(self, doc):
        targets = self.files.get(doc[0], ())
        if self.named(doc) or not self.old or any(GIT_FOLDER.search(w) for w in targets):
            return False
        if self.copied and any(n in w for n in self.names(doc) for w in self.copied):
            return False
        python = self.codes or self.other_code or self.python_file
        return not (python and any(shadows(t) for t in targets))

    def edits_are_data(self):
        """True when no command of the call can run a text that the Python code writes to a file."""
        codes = list(self.codes.values())
        if self.pytest or self.python_file or self.linter or self.other_code or not self.old:
            return False
        if self.git and any(GIT_FOLDER.search(c) for c in codes):
            return False
        # A script gets a written file as an argument, as its input or in a variable, or `sed` or `sort` copies the file.
        if self.written & (self.ran | {script_name(part) for w in self.copied for part in w.split()}):
            return False
        return len(codes) < 2 or not any(shadows(c) for c in codes)


def data_form(words, body, names):
    """`read` for a command that can write no file and run no file, `main` for 1 that can, else ""."""
    if not words:
        return ""
    if words[0] in DATA_READERS:
        return "read"
    for k in range(1, min(len(words), DATA_HEAD) + 1):
        head = " ".join(words[:k])
        if re.search(r"\s", words[k - 1]):
            return ""
        m = DATA_CODE.fullmatch(head)
        if m and m[1] == "-":
            return "main" if body is not None and edits_only(body) else ""
        if m:
            return "main" if body is None and len(words) > k and edits_only(words[k]) else ""
        m = DATA_RUN.fullmatch(head)
        if m:
            file = script_name(m["py"] or m["sh"] or "")
            held = not m["py"] or folder_holds(m["folder"], m["py"])
            return "main" if held and body is None and file not in map(script_name, names) else ""
    return ""


def unmark(text, gt=">"):
    return text.translate({**UNMARK, ord(MARKS[">"]): gt})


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
            or not isinstance(bash.get("simple_only", True), bool) or not isinstance(bash.get("lists", False), bool)):
        raise Refuse(f"the rule set {name} has a bad shape")
    lists = rules.get("lists", {})
    programs = bash.get("program_allow", {})
    if (not isinstance(programs, dict) or not all(isinstance(k, str) and k for k in programs)
            or not isinstance(bash.get("scratch_writes", False), bool)
            or not isinstance(bash.get("script_start", False), bool)):
        raise Refuse(f"the rule set {name} has a bad shape")
    if "comment_post" in bash:
        # PLAN-SECURITY-41: the hook reads no other unknown key, so an old rules file would load with no role check.
        raise Refuse(f"the rule set {name} has the old key comment_post: remove it, and give {POST_VERDICT} a rule in "
                     "program_allow")
    scratch = rules.get("scratch_programs", {}) if bash.get("scratch_writes", False) else {}
    if not isinstance(scratch, dict) or not all(
            isinstance(v, dict) and v.get("paths") in PATH_KINDS
            and all(isinstance(v.get(k, []), list) and all(isinstance(x, str) for x in v.get(k, []))
                    for k in ("refuse", "value_options", "script_options"))
            and isinstance(v.get("refuse_short", ""), str) for v in scratch.values()):
        raise Refuse("the rules file has a bad scratch_programs object")
    start = rules.get("script_start") if bash.get("script_start", False) else {"names": [], "deny": []}
    if (not isinstance(start, dict) or not isinstance(start.get("names"), list)
            or not all(isinstance(n, str) for n in start["names"])):
        raise Refuse("the rules file has a bad script_start object")
    return {"start_names": start["names"], "start_deny": regexes(start.get("deny"), lists),
            "class": rs.get("class"), "tools": set(tools), "mcp": rs.get("mcp", False),
            "agent_types": set(types), "write_paths": write,
            "mode": bash.get("mode", "allow_list"), "simple_only": bash.get("simple_only", True),
            "lists": bash.get("lists", False),
            "allow": regexes(bash.get("allow", []), lists), "deny": regexes(bash.get("deny", []), lists),
            "programs": {k: regexes(v, lists) for k, v in programs.items()}, "scratch": scratch,
            "scratch_writes": bash.get("scratch_writes", False)}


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


def folded(words, before):
    """base() with the program name in lower case, for a check that refuses: macOS runs `gh` for `GH` (PLAN-SECURITY-65).
    An argument of Python keeps its case, because it is text there: `kq.py find "Claude Code -p"`."""
    words = base(words)
    if any(w.endswith(".py") or INTERPRETER.fullmatch(os.path.basename(w).lower()) for w in before):
        return words
    return [words[0].lower(), *words[1:]] if words else words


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
    interpreter or a shell keyword comes first (`bash -c 'gh pr merge 1'`, `timeout 60 gh ...`). A program of the
    closed text list after keywords or `timeout <n>`, `bash -n <file>` and `command -v <name>` are 1 command. After
    `find ... -exec`, `-execdir`, `-ok` or `-okdir` the next word also starts a command."""
    i = 0
    while i < len(words) and ASSIGN.fullmatch(words[i]):
        i += 1
    if i >= len(words):
        return []
    j = i
    while j < len(words) and words[j] in KEYWORDS:
        j += 1
    if j < len(words) and (lint_only(words[j:]) or (words[j] == "command" and words[j + 1:j + 2] in (["-v"], ["-V"]))):
        return [words[j:]]
    k = program_at(words[i:])
    head = os.path.basename(words[i])
    if k is not None and text_command(words[i:]):
        return ([words[i:]] if head == "sofa-github" else []) + [words[i + k:]]
    if wraps(head):
        return [words[j:] for j in range(i, len(words))]
    out = [words[i:]]
    if head.lower() == "find":
        out += [words[p + 1:] for p in range(i, len(words) - 1) if words[p] in FIND_RUNS]
    return out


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


def bash_forms(cmd, quiet=False):
    """(the full text, the marked text, the parts as written, the normalized commands of each part, the dequoted
    commands as word lists). The marked text has TEXT_GT for each `>` that is text. A part is the text between shell
    operators. A normalized command has no quote, a base name as its first word, and the canonical git or gh form.
    Each dequoted command comes from the marked text, with the word before it, its part and the position of the part.
    With `quiet` (a helper set with `lists`) and a scan that did not give up, the redirections to /dev/null and `2>&1`
    are removed before the cut, so no part is only such a redirection (spec Part 10)."""
    scan = Scan(cmd).marked()
    if quiet and scan is not None:
        scan = NULL_REDIRECT.sub(" ", scan)
    seen = re.sub(r"[ \t]+", " ", joined(cmd if scan is None else scan))
    text = unmark(seen)
    redirects = real_redirects(text) if ">" in text else []
    if scan is not None:
        real = {i for i, c in enumerate(seen) if c == ">"}
        redirects = real if redirects is None else real & set(redirects)
    marked = text if redirects is None else "".join(
        TEXT_GT if c == ">" and i not in redirects else c for i, c in enumerate(text))
    parts, at, pos = [], [], 0
    for start, end in [*(m.span() for m in CUT.finditer(seen)), (len(text), len(text))]:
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
        cut = CUT.search(seen, start)
        parts.append(text[start:cut.start() if cut else len(text)].strip(" "))
        at.append(start)
    norm, cands = [], []
    for p, i in zip(parts, at):
        for words in (p.split(" "), dequoted_words(p)):
            for cmd_words in starts(words):
                cmd_words = folded([cmd_words[0].strip("'\""), *cmd_words[1:]], words[:len(words) - len(cmd_words)])
                norm.append(" ".join(cmd_words))
                norm.append(" ".join(canonical(cmd_words)))
        marked_part = marked[i:i + len(p)]
        words = dequoted_words(marked_part)
        for cmd_words in starts(words):
            before = words[:len(words) - len(cmd_words)]
            cands.append((before[-1] if before else None, folded(cmd_words, before), marked_part, i))
    return text, marked, plain, norm, cands, seen


# Quoted text of a part, also to its end when the cut left the quote open.
QUOTED = re.compile(r"""\\.|'[^']*(?:'|$)|"(?:[^"\\]|\\.)*(?:"|$)""", re.DOTALL)


BRACE = "a program name or a gh command with a brace that the shell expands is not allowed: write each word, or quote the brace"


def hides_words(part):
    """True when the shell can make more words from a brace word of the part (PLAN-SECURITY-63). The part has the marks of
    the scan, because unmark() removes the newline before a heredoc body."""
    plain = GH_SLOT.sub("", QUOTED.sub("_", part))
    if "<<" in plain:
        plain = re.sub(rf"(<<[^{MARKS[chr(10)]}]*).*", r"\1", plain, flags=re.DOTALL)  # the body of a heredoc is text
    return bool(re.search(r"(?<!\$)\{\S*?(?:,|\.\.)", plain))


def deny_texts(forms):
    """The texts that the deny rules read, from the forms of a command (bash_forms())."""
    text, _, plain, norm, _, _ = forms
    return [first_word(text.split(" ")), text, *plain, *norm]


def check_bash(rs, cmd, data):
    if not isinstance(cmd, str) or not cmd.strip():
        raise Refuse("Bash with no command text")
    scan = Scan(cmd)
    if scan.comment if scan.ok else COMMENT_CONTINUED.search(cmd):
        return "a comment line ends with a backslash: the next line is a new command, so remove the backslash"
    text, marked, plain, _norm, cands, seen = forms = bash_forms(cmd, rs["simple_only"] and rs["lists"])
    if rs["simple_only"] and not (rs["lists"] and scan.ok) and COMPOUND.search(seen if scan.ok else joined(cmd)):
        return "only a simple command is allowed (no ; && || | ` $( > or newline)"
    if rs["simple_only"] and rs["lists"] and scan.ok and LIST_REFUSED.search(seen):
        return "only commands joined by | ; && || or a newline are allowed, with no output file, no $( and no backtick"
    texts = deny_texts(forms)
    data_texts = None
    for rx in [*rs["deny"], *rs["start_deny"]]:
        if not any(rx.search(t) for t in texts) or (rx in rs["start_deny"] and data_only(cmd, rs["start_names"])):
            continue
        why = f"the command matches the deny rule {rx.pattern!r}"
        if rs["class"] != "builder":
            return why
        if data_texts is None:
            bodies = DataBodies(scan)
            data_texts = deny_texts(bash_forms(bodies.cut)) if bodies.cut is not None else texts
        if any(rx.search(t) for t in data_texts):
            route_texts = deny_texts(bash_forms(bodies.route)) if bodies.route is not None else texts
            return why if any(rx.search(t) for t in route_texts) else f"{why}, and {SPLIT_CALL}"
    if rs["mode"] == "allow_list":
        if not plain or not all(any(rx.search(p) for rx in rs["allow"]) for p in plain):
            return "the command matches no allow rule"
    if scan.brace:
        return BRACE
    ctx = Context(data, text, marked, seen, scan.ok, set(rs["scratch"]))
    if rs["scratch_writes"]:
        why = check_redirects(marked, ctx)
        if why:
            return why
    for before, words, part, at in cands:
        prog = words[0]
        if prog == "install" and before in ("pip", "pip3"):
            continue  # `pip install` and `uv pip install`: the install of pip, not the file program install
        if prog == "gh" and hides_words(seen[at:at + len(part)]):
            return BRACE
        if prog.lower() in ("sed", "gsed"):  # a file system that ignores case runs `SED` as sed
            why = check_sed(rs, ctx, seen, at, part, words, before)
        elif prog.lower() == POST_VERDICT:  # for each caller, also one whose set has no rule for it (PLAN-SECURITY-41)
            try:
                why = check_post_verdict(rs, words, ctx)
            except Refuse as e:
                why = str(e)
            why = why and PostRefusal(why)
        elif prog in PATCH and rs["scratch_writes"]:
            why = None if patch_word(before, part) else check_patch(words, ctx)
        elif prog in rs["programs"]:
            why = check_program(rs, prog, words, ctx, part, at)
        elif prog in rs["scratch"]:
            place = ctx.place if before is None else None
            why = check_scratch_program(rs["scratch"][prog], prog, words, ctx, part, place)
        else:
            continue
        if why:
            return why
    return None


def story_id(what):
    story = os.environ.get("SOFA_STORY", "")
    if not STORY_ID.fullmatch(story):
        raise Refuse(f"no story id in SOFA_STORY, so the {what} of the story is not known")
    return story


def store_run(args, cwd):
    """Run 1 command of the team store, with the time limit of each store read."""
    return subprocess.run([os.environ.get("SOFA_STORY_STATION_STORE_CMD") or STORE_CMD, *args], cwd=cwd,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=STORE_READ_TIMEOUT)


def story_rows(cwd, what):
    """The rows of the story of SOFA_STORY in the team store. Refuse when they cannot be read."""
    story = story_id(what)
    try:
        run = store_run(["story", "show", "--story", story, "--json"], cwd)
        rows = json.loads(run.stdout)["rows"] if run.returncode == 0 else None
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        rows = None
    if not isinstance(rows, list):
        raise Refuse(f"the {what}s of story {story} cannot be read from the store")
    return rows


def real_cwd(data):
    cwd = data.get("cwd")
    return cwd if isinstance(cwd, str) and os.path.isabs(cwd) and os.path.isdir(cwd) else None


def start_check(cwd, head=None):
    """None when a role of the story can start or continue, else the text of the refusal (PLAN-STORY-1302)."""
    station = os.environ.get("SOFA_SESSION_NAME", "")
    if not station:
        return "no session name in SOFA_SESSION_NAME, so the start check cannot run"
    args = ["story", "start-check", "--story", story_id("start check"), "--station", station]
    try:
        run = store_run(args + (["--head", head] if head else []), cwd)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return f"the start check of the story failed ({e.__class__.__name__})"
    if run.returncode == 0:
        return None
    if run.returncode != 3:
        return f"the start check of the story failed (exit {run.returncode})"
    return "the start check of the story refuses a role: " + "; ".join(run.stdout.splitlines())


def judge_head(prompt):
    """The head of the 1 line `Judge head: <sha>` of the prompt of a judge."""
    lines = JUDGE_HEAD.findall(prompt) if isinstance(prompt, str) else []
    m = JUDGE_HEAD_LINE.fullmatch(lines[0]) if len(lines) == 1 else None
    if not m:
        raise Refuse("the prompt of a judge needs exactly 1 line `Judge head: <40-character sha>`, with the head of the "
                     f"PR; it has {len(lines)}" + (", with another form" if len(lines) == 1 else ""))
    return m[1].lower()


def continues_role(to, cwd):
    """True when TO is the agent id of a `start` row of the story. A name of the team is never an agent id, so a message
    to the orchestrator passes also when the store cannot be read."""
    team = os.environ.get("SOFA_SESSION_NAME", "").partition("-story-station")[0]
    if not isinstance(to, str) or (team and to.startswith(team + "-")):
        return False
    return any(isinstance(r, dict) and r.get("kind") == "start" and r.get("agent_id") == to
               for r in story_rows(cwd, "role"))


class Context:
    """The input of 1 Bash call, and the store and git reads of the hook, each at most 1 time."""

    def __init__(self, data, text, marked, seen, clear, files=()):
        self.data, self.text, self.marked = data, text, marked
        pad = data.get("scratchpad_dir")
        self.roots = list(SCRATCH) + ([pad] if isinstance(pad, str) and os.path.isabs(pad) else [])
        self.cwd = real_cwd(data)
        self._prs, self._origin = None, None
        self.seen, self.clear, self.files = seen, clear, set(files)
        self.place = self.start_folder(seen) if clear else None

    def story_prs(self):
        """The PR numbers of the story of SOFA_STORY in the team store. Refuse when they cannot be read."""
        if self._prs is None:
            rows = story_rows(self.cwd, "PR")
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

    def start_folder(self, seen):
        """The scratch folder in which each command of the call runs, or None. Only a call that starts with
        `cd <folder>`, with a literal scratch path that exists, has one. No other cd, no `(` and no background `&`.
        Only `&&` and `|` join the parts, so no part runs when the cd fails."""
        first = re.match(r"cd (?P<q>['\"]?)(/[A-Za-z0-9._/@%+,-]*)(?P=q) ?&&", seen)
        # A heredoc body is text in `seen`, but its newline still ends the logical line: refuse each newline.
        raw = self.data["tool_input"]["command"]
        if not first or "\n" in raw or "\r" in raw or re.search(r"[()`;]|\|\||(?<![&>])&(?![&>])", seen.strip()):
            return None
        words = [os.path.basename(w) for w in re.split(r"[\s;|&()=]+", dequote(self.text))]
        heads = [p.split()[0] for p in CUT.split(dequote(self.text)) if p.split()]
        if {"env", "sudo", "eval", "source", "alias"} & set(words) or any(
                re.fullmatch(r"\.+", h) or "$" in h for h in heads):
            return None
        if sum(w in ("cd", "pushd", "popd", "chdir", "chroot") for w in words) != 1:
            return None
        # PLAN-SECURITY-29: each later part starts with a known program. zsh can make `-`, `1` or `j` a folder change.
        later = [dequote(p.split()[0]) for p in CUT.split(seen)[1:] if p.split()]
        if not all(h in TEXT_PROGRAMS or h in self.files for h in later):
            return None
        folder = first.group(2)
        return folder if os.path.isdir(folder) and self.deep(folder) else None

    def deep(self, path):
        return self.scratch(path) and under(os.path.realpath(path), [os.path.realpath(r) for r in self.roots])

    def target(self, raw, place=None):
        """True when each path that the shell can make from the raw word is a scratch path. A relative path has only
        plain characters, and it counts only in `place`, the scratch folder of the call."""
        path = dequote(raw)
        if not closed(re.sub(r"\\(?=[A-Za-z0-9])", "", raw)) or "\x02" in path.split("/")[:2]:
            return False
        if not path.startswith("/"):
            return bool(place and re.fullmatch(r"[A-Za-z0-9._@%+,][A-Za-z0-9._/@%+,-]*", path)
                        and ".." not in path.split("/") and self.deep(os.path.join(place, path)))
        paths = braces(re.sub(r"\$\{([A-Za-z0-9_]+)\}", r"$\1", path))
        return len(paths) <= MAX_PATHS and all(
            "{" not in p and not any(x.startswith(".") and fnmatch.fnmatchcase("..", x) for x in p.split("/"))
            and self.scratch(p) for p in paths)

    def own(self, path, name):
        """True for a path in the scratch folder or the scratch worktree of a judge, whose name starts with `name`."""
        if not self.scratch(path):
            return False
        parts = os.path.relpath(os.path.realpath(path), os.path.realpath("/tmp")).split("/")
        return "".join((parts[2:] if parts[0] == "sofa-worktrees" else parts)[:1]).startswith(name)

    def scratch(self, path):
        """True for an absolute path below /tmp/, /private/tmp/ or the scratchpad folder, with no `..` part."""
        if not path.startswith("/") or ".." in path.split("/"):
            return False
        real = os.path.realpath(path)
        return under(path, self.roots) and real not in {os.path.realpath(r) for r in self.roots}


def redirect_word(src, i):
    """The raw target word at `i`, with its quotes: it ends at a space or an operator outside quotes, and at the mark
    of a newline (the start of a heredoc body). A quoted space or `|` stays in the word (`> /tmp/d/'b c'`)."""
    out, quote = [], ""
    while i < len(src):
        c = src[i]
        if quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "\\":
            out.append(src[i:i + 2])
            i += 2
            continue
        elif c in " \t\n\r;|()<>&" or c in (MARKS["\n"], MARKS["\r"]):
            break
        out.append(c)
        i += 1
    return "".join(out)


LITERAL = "write the same target as a literal absolute path below /tmp/, such as /tmp/<folder>/out.txt"


def check_redirects(marked, ctx):
    """Refuse an output redirection whose target is not /dev/null, a file number, or a scratch path. When the scan
    did not give up, the hook reads the targets in the text with the marks, so a quoted `|` or `;` stays in the
    target word (`> /tmp/d/'b|c'`)."""
    src = ctx.seen if ctx.clear else marked
    for m in REDIRECT.finditer(src):
        amp, target = m.group(1), unmark(redirect_word(src, m.start(2)))
        if amp and re.fullmatch(r"[0-9]+|-", target):
            continue
        raw, target = target, dequote(target)
        if target in ("/dev/null", "/dev/stdout", "/dev/stderr") or ctx.target(raw, ctx.place):
            continue
        shown = target.replace(TEXT_GT, ">") or "a process"
        if "$" in target:
            return (f"an output redirection to {shown} is not allowed, because the hook cannot see the value of a "
                    f"variable: {LITERAL}")
        return (f"an output redirection to {shown} is not allowed: write only below /tmp/, /private/tmp/ or the "
                "scratchpad folder")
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
        if words[1:] == ["--version"]:
            return None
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
    if prog == "gh" and COMMENT_WRITE.match(text):
        return f"{refused}: post the verdict with {POST_VERDICT}"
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


# An output redirection word: `2>`, `>`, `>>`, `&>`, `>|`, also with its target in the same word (`2>/dev/null`).
REDIRECT_WORD = re.compile(r"[0-9]*&?>{1,2}\|?(.*)")


def no_redirects(words):
    """The words of 1 command with no output redirection: the shell takes them, the program does not get them. The hook cuts
    `2>&1` at the `&`, so a command with `2>&1` has the word `2>` (live run of 2026-12-11). check_redirects() checks the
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


class PostRefusal(str):
    """The text of a refusal of the post itself. It is no refusal of a check, so note_refusal() does not count it."""


def check_post_verdict(rs, words, ctx):
    """The VERDICT comment of a judge: only with the rule of its set, alone in the call, on a PR of the story, with a file
    in a scratch place.

    The check reads the raw command, because each other command, a `NAME=value` word, a wrapper, a `cd` or a
    redirection can change the `origin` or the program that the script reads. So the first word is the script, and each
    word is closed and plain: then the shell and the hook read the same words. joined() makes a continued line 1 line."""
    rules = rs["programs"].get(POST_VERDICT)
    if not rules:
        return f"{POST_VERDICT} is for a judge only, and the rule set of the caller has no rule for it"
    raw = [w for w in re.split(r"[ \t]+", joined(ctx.data["tool_input"]["command"])) if w]
    plain = [dequote(w) for w in raw]
    if not all(closed(w) for w in raw) or not all(PLAIN_WORD.fullmatch(w) for w in plain) or base(plain) != words:
        return (f"{POST_VERDICT} is alone in its call, with plain words only: no other command, no assignment, no wrapper, "
                "no cd, no pipe, no redirection and no variable")
    text = " ".join(words)
    if not any(rx.search(text) for rx in rules):
        return (f"{POST_VERDICT} needs the role of the caller, --pr <number>, --head <40 characters of 0-9a-f> and --file "
                "<absolute path>, each 1 time, and no other option but --plain-gh")
    given = dict(re.findall(r" --(pr|file)[= ](\S+)", text))
    if not ctx.scratch(given["file"]):
        return f"the --file of {POST_VERDICT} must be below /tmp/, /private/tmp/ or the scratchpad folder, with no .. part"
    return check_story_pr(int(given["pr"]), ctx) or check_refusals(given["file"], ctx.data)


REFUSALS = re.compile(r"^Refusals: (\d{1,4})$", re.MULTILINE)
OUTCOME = re.compile(r"^- (?:not )?done: \S", re.MULTILINE)
# A `not done` line in each form of a list item, also when the `Refusals:` line has another form.
NOT_DONE = re.compile(r"^[ \t]*[-*+][ \t]+[*_`]*not done\b", re.MULTILINE | re.IGNORECASE)


MAX_REFUSALS = 100_000  # the size of the file in bytes: more lines give no new answer


def refusal_file(data):
    """The file with 1 line for each refusal of 1 subagent, or None for a call that is not of a subagent."""
    agent = data.get("agent_id") if isinstance(data, dict) else None
    if not isinstance(agent, str) or not agent:
        return None
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", f"{data.get('session_id') or 'none'}-{agent}")[:180]
    return os.path.join(tempfile.gettempdir(), f"sofa-story-station-refusals-{name}")


def note_refusal(data, tool, why):
    """Keep the refusal for check_refusals(), but not a PostRefusal."""
    try:
        path = refusal_file(data)
        if path is None or isinstance(why, PostRefusal):
            return
        if os.path.exists(path) and os.path.getsize(path) >= MAX_REFUSALS:
            return
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        with open(os.open(path, flags, 0o600), "a", encoding="utf-8") as f:
            f.write(" ".join(f"{tool}: {why}".split())[:200] + "\n")
    except (OSError, ValueError):
        pass  # the refusal itself must reach the caller


def check_refusals(verdict, data):
    """The verdict file names each refusal of its judge, and an approval has no check that was not done.

    This finds a judge that forgets a refusal. It is not a boundary against a judge with bad intent."""
    path = refusal_file(data)
    seen = []
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            seen = f.read().splitlines()
    try:
        with open(verdict, encoding="utf-8") as f:
            text = f.read()
    except (OSError, ValueError):
        return None  # the script gives the exit code for a file that it cannot read
    if text.startswith("VERDICT: APPROVE") and NOT_DONE.search(text):
        return (f"{POST_VERDICT} posts no approval with a `not done` line: end with `BLOCKED \u00b7 team` and name the check "
                "that was not done")
    counts, named = list(REFUSALS.finditer(text)), 0
    if counts:
        part = text[counts[0].end():].lstrip("\n").split("\n\n")[0]
        named = len(OUTCOME.findall(part))
    if not seen and not counts:
        return None
    if len(counts) != 1 or int(counts[0].group(1)) != named or named < len(seen):
        return (f"the file of {POST_VERDICT} must have the line `Refusals: <n>` 1 time, and below it 1 line `- done: <text>` "
                f"or `- not done: <text>` for each refusal; the hook refused {len(seen)} calls: {' | '.join(seen[:5])}")
    return None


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


MAX_PATHS = 64
# A backup suffix of sed -i: a closed literal class, with no `/`, `$`, backquote, quote mark or glob, so the backup
# stays next to the file (PLAN-BUG-24, PLAN-BUG-26, PLAN-BUG-27, PLAN-SECURITY-31).
SED_SUFFIX = re.compile(r"[A-Za-z0-9._~+,@%-]*")
SED_LONG = {"expression": 1, "file": 1, "line-length": 1, "in-place": 0, "quiet": 0, "silent": 0, "regexp-extended": 0,
            "separate": 0, "null-data": 0, "zero-terminated": 0, "posix": 0, "debug": 0, "sandbox": 0, "unbuffered": 0,
            "follow-symlinks": 0, "binary": 0, "help": 0, "version": 0}


def braces(word):
    """Each word of the brace expansion of `word`, the inner group first."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    if not m:
        return [word]
    out = []
    for item in m.group(1).split(","):
        out += braces(word[:m.start()] + item + word[m.end():])
        if len(out) > MAX_PATHS:
            break
    return out


def shell_words(seen, i):
    """[(value, raw)] of the simple command at `i`, with a `\x02` for each value that the hook cannot see, or None."""
    out, value, start, quote, target, n = [], None, i, "", False, len(seen)

    def skip_value(i):
        """The end of the `$...` or backtick at `i`."""
        if seen[i] == "`":
            return seen.index("`", i + 1) + 1
        if seen[i + 1] in "({":
            depth, q = 0, ""
            for j in range(i + 1, n):
                c = seen[j]
                if q:
                    q = "" if c == q else q
                elif c in "'\"":
                    q = c
                elif c in "({":
                    depth += 1
                elif c in ")}":
                    depth -= 1
                    if not depth:
                        return j + 1
            raise ValueError
        return re.compile(r"\$(?:[A-Za-z_]\w*|.)", re.DOTALL).match(seen, i).end()
    while True:
        c = seen[i] if i < n else ""
        if quote != "'" and (c == "`" or c == "$" and re.match(r"[A-Za-z0-9_({?#@*!$-]", seen[i + 1:i + 2] or " ")):
            if c == "`" and quote and "`" not in seen[i + 1:]:
                return None
            try:
                j = skip_value(i)
            except (ValueError, IndexError):
                return None
            if value is None:
                start, value = i, ""
            value, i = value + "\x02", j
            continue
        if c == "$" and not quote and seen[i + 1:i + 2] in ("'", '"'):
            return None
        if quote:
            if not c:
                return None
            if c == quote:
                quote = ""
            elif c == "\\" and quote == '"' and seen[i + 1:i + 2] and unmark(seen[i + 1]) in '$`"\\':
                i += 1
                value += unmark(seen[i])
            else:
                value += "\n" if c == MARKS["\n"] else unmark(c)
            i += 1
            continue
        if not c or c in " \t;|&()\n\r<>":
            if value is not None and not (c and c in "<>" and value.isdigit()):
                if not target:
                    out.append((value, seen[start:i]))
                target = False
            value = None
            if c in "<>" and c or c == "&" and seen[i + 1:i + 2] == ">":
                while seen[i:i + 1] and seen[i] in "<>&|":
                    i += 1
                target = True
                continue
            if not c or c not in " \t":
                return out
            i += 1
            continue
        if value is None:
            start, value = i, ""
        if c in "'\"":
            quote = c
        elif c == "\\":
            i += 1
            value += unmark(seen[i:i + 1])
        else:
            value += unmark(c)
        i += 1


def sed_read(script, brackets, lines):
    """(True when the script is clear, its effects): `("e", "")` for a command that runs, `("w", <file>)` for a write.
    `brackets`: a delimiter in `[...]` is text (BSD). `lines`: a label ends at the newline (BSD), not at a `;`."""
    s, i, n, found = script, 0, len(script), []

    def to(i, d, regex):
        while i < n and s[i] != d:
            if s[i] == "\\":
                i += 1
            elif s[i] == "[" and regex and brackets:
                j = i + 1 + (s[i + 1:i + 2] == "^")
                j = s.find("]", j + 1)
                while 0 < j < n and re.search(r"\[([:.=])(?:(?!\1\]).)*\1$", s[i + 1:j]):
                    j = s.find("]", j + 1)
                if j < 0:
                    raise ValueError
                i = j
            i += 1
        if i >= n:
            raise ValueError
        return i + 1

    def skip(i, chars):
        while i < n and s[i] in chars:
            i += 1
        return i

    def line(i):
        j = s.find("\n", i)
        return n if j < 0 else j

    def address(i):
        if i < n and s[i] in "0123456789\x02":
            i = skip(i, "0123456789\x02")
            return skip(i + 1, "0123456789\x02") if s[i:i + 1] == "~" else i
        if s[i:i + 1] == "$":
            return i + 1
        if s[i:i + 1] == "/":
            return skip(to(i + 1, "/", True), "IM")
        if s[i:i + 1] == "\\" and i + 1 < n:
            return skip(to(i + 2, s[i + 1], True), "IM")
        return i
    try:
        while True:
            i = skip(i, " \t\n;")
            if i >= n:
                return True, found
            if s[i] == "#":
                i = line(i)
                continue
            first = i
            i = skip(address(i), " \t")
            if i > first and s[i:i + 1] == ",":
                i = skip(i + 1, " \t")
                i = skip(i + 1, "0123456789\x02") if s[i:i + 1] in ("+", "~") else address(i)
            i = skip(i, " \t!")
            if i >= n or s[i] in ";\n":
                if "\x02" in s[first:i]:
                    continue  # a value that the hook cannot see
                return False, found
            c, i = s[i], i + 1
            if c == "{":
                continue
            if c in "sy":
                d = s[i]
                if d in "\n\\":
                    return False, found
                i = to(to(i + 1, d, c == "s"), d, False)
                while c == "s" and i < n and s[i] in "gpiImMe0123456789\x02w":
                    if s[i] == "e":
                        found.append(("e", ""))
                    if s[i] == "w":
                        found.append(("w", s[i + 1:line(i)].strip(" \t")))
                        i = line(i)
                        break
                    i += 1
            elif c == "e":
                found.append(("e", ""))
                i = line(i)
            elif c in "wW":
                found.append(("w", s[i:line(i)].strip(" \t")))
                i = line(i)
            elif c in "rR":
                i = line(i)
            elif c == "v":
                # The optional version of GNU sed ends at a space, a `;` or a newline: the next command follows it.
                i = skip(i, " \t")
                while i < n and s[i] not in " \t;\n}":
                    i += 1
            elif c in "aic":
                while i < n and s[i] != "\n":
                    i += 2 if s[i] == "\\" else 1
            elif c in ":btT":
                if not lines:
                    # GNU sed: the label ends at a space or a `;`, and the next command can follow it (`:a e id`).
                    i = re.compile(r"[ \t]*[^;\s]*").match(s, i).end()
                    continue
                i = line(i)
            elif c in "lLqQ":
                i = skip(i, " 0123456789\x02")
            elif c not in "dDgGhHnNpPxzF=}":
                return False, found
            i = skip(i, " \t")
            if i < n and s[i] not in ";\n}#":
                return False, found
    except (ValueError, IndexError):
        return False, found


def sed_call(words):
    """(scripts, raw words of the files, True with `-i`) of the words of 1 sed call, or None when it is not clear. The
    third value is "suffix" when the backup suffix of `-i` is not a plain literal (SED_SUFFIX)."""
    scripts, args, in_place, k, done = [], [], False, 0, False
    while k < len(words):
        w, raw = words[k]
        k += 1
        if done or not w.startswith("-") or w == "-":
            args.append((w, raw))
        elif w == "--":
            done = True
        elif w.startswith("--"):
            name, eq, value = w[2:].partition("=")
            hits = [o for o in SED_LONG if o.startswith(name)]
            if name not in SED_LONG and len(hits) != 1:
                return None
            name = name if name in SED_LONG else hits[0]
            in_place = in_place or name == "in-place"
            if name == "in-place" and eq and not SED_SUFFIX.fullmatch(value):
                in_place = "suffix"  # `--in-place=<suffix>` with a suffix that can leave the folder of the file
            if SED_LONG[name] and not eq:
                if k >= len(words):
                    return None
                value, k = words[k][0], k + 1
            if name in ("expression", "file"):
                scripts.append(value if name == "expression" else "")
        else:
            for j, o in enumerate(w[1:], 2):
                if o in "ef":
                    if j == len(w) and k >= len(words):
                        return None
                    value, k = (w[j:], k) if j < len(w) else (words[k][0], k + 1)
                    scripts.append(value if o == "e" else "")
                    break
                if o in "iI":
                    in_place = in_place or True
                    if j < len(w) and not SED_SUFFIX.fullmatch(w[j:]):
                        in_place = "suffix"  # an attached suffix (`-i<suffix>`) that can leave the folder of the file
                    if j == len(w) and k < len(words) and (words[k][0] == "" or words[k][0][:1] == "."):
                        # The separate suffix of BSD sed. A suffix that the shell can change, or with a `/`, can
                        # leave the folder of the file (PLAN-BUG-24, PLAN-BUG-26, PLAN-BUG-27).
                        if not SED_SUFFIX.fullmatch(words[k][0]) or re.search(r"[$`]", words[k][1]):
                            in_place = "suffix"
                        k += 1
                    break
                if o == "l" and k < len(words) and words[k][0].isdigit():
                    k += 1
                elif o not in "nErsuzalb":
                    return None
    if not scripts:
        if not args:
            return None
        scripts = [args.pop(0)[0]]
    return scripts, [raw for _, raw in args], in_place


def sed_calls(seen, at, part, words):
    """[(the shell words after a sed program word, True for the program word words[0])] of the simple command at `at`,
    or None when the hook cannot read its words. The program word is found after quote removal (`s''ed`, `\\sed`), and
    a later word `sed` is then an argument of that call. When the 2 word counts do not agree (a quoted space or a
    redirection before the program word), each word `sed` or `gsed` of the command counts as a call."""
    all_words = shell_words(seen, at)
    if all_words is None:
        return None
    k = len(dequoted_words(part)) - len(words)  # the program word is the word after k words that are not empty
    seen_words = [p for p, (value, _) in enumerate(all_words) if value]
    if 0 <= k < len(seen_words) and os.path.basename(all_words[seen_words[k]][0]).lower() in ("sed", "gsed"):
        return [(all_words[seen_words[k] + 1:], True)]
    return [(all_words[p + 1:], False) for p, (value, _) in enumerate(all_words)
            if os.path.basename(value).lower() in ("sed", "gsed")]


def sed_after_wrapper(part_words, words):
    """True when the sed word words[0] follows a wrapper (`xargs`, `timeout`, `stdbuf`, `env`) or `find -exec`, with
    only options, option values, assignments, numbers and `{}` between them: `xargs -0 sed`, `stdbuf -oL sed`,
    `env A=1 sed`, `timeout -s KILL 5 sed` (PLAN-BUG-21). A word after an option counts as its value only when the
    wrapper takes a value for that option (WRAPPER_VALUES), so `xargs -0 grep sed` has no sed call (PLAN-BUG-22)."""
    at = len(part_words) - len(words)
    for k in range(at):
        name = os.path.basename(part_words[k]).lower()
        if name not in WRAPPERS and part_words[k] not in FIND_RUNS:
            continue
        values, j = WRAPPER_VALUES.get(name, set()), k + 1
        j += name == "rtk" and part_words[j] in ("bypass", "proxy")
        while j < at:
            w = part_words[j]
            if w in values:
                j += 2
            elif w.startswith("-") or ASSIGN.fullmatch(w) or re.fullmatch(r"[0-9]+[smh]?|\{\}", w):
                j += 1
            else:
                break
        if j == at:
            return True
    return False


# The options of a wrapper that take the next word as their value (PLAN-BUG-22). An option that is not here takes no
# separate value, so the next word is the program: `xargs -0 grep`, `env -i grep`, `stdbuf -oL grep`.
WRAPPER_VALUES = {
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "gtimeout": {"-s", "--signal", "-k", "--kill-after"},
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},
    "xargs": {"-I", "-J", "-R", "-S", "-n", "-P", "-d", "-L", "-s", "-E", "-a", "--arg-file", "--delimiter",
              "--max-args", "--max-procs", "--max-lines", "--max-chars", "--replace", "--eof", "--process-slot-var"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "-p", "-P", "-u", "--class", "--classdata", "--pid", "--pgid", "--uid"},
    "sudo": {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U", "--user", "--group", "--chdir", "--prompt"},
    "doas": {"-u", "-C"},
    "time": {"-o", "-f", "--output", "--format"},
    "caffeinate": {"-t", "-w"},
    "exec": {"-a"},
    "uvx": {"--from", "--with", "-w", "-p", "--python"},
}


def check_sed(rs, ctx, seen, at, part, words, before):
    """No sed script runs a command (spec Part 8). For a caller that writes only in a scratch place, each file of a `w`
    and each file of `-i` is a scratch path. A sed call at the start of a command, after a wrapper or after
    `find -exec` must have a script that the hook can read. A word `sed` in another place can be text: it is
    refused only when its script runs a command or writes outside a scratch place."""
    program = before is None or sed_after_wrapper(dequoted_words(part), words)
    unread = "the hook cannot read the sed script: write it as 1 quoted word with plain commands"
    calls = sed_calls(seen, at, part, words)
    if not calls:
        return unread if program else None
    for args, main in calls:
        why = check_sed_call(rs, ctx, args, program, ctx.place if before is None and main else None)
        if why:
            return why
    return None


def check_sed_call(rs, ctx, args, program, place):
    """The check of 1 sed call with the shell words `args` after its program word (check_sed)."""
    unread = "the hook cannot read the sed script: write it as 1 quoted word with plain commands"
    call = sed_call(args)
    if call is None:
        return unread if program else None
    reads = [sed_read("\n".join(call[0]), b, n) for b in (False, True) for n in (False, True)]
    if any(("e", "") in found for _, found in reads):
        return "a sed script may not run a command (the command or the flag e)"
    if rs["scratch_writes"]:
        for _, found in reads:
            if not all(f in ("/dev/stdout", "/dev/stderr", "/dev/null")
                       or (f[:1] == "/" and "$" not in f and "\x02" not in f and ctx.target(f)) for _, f in found):
                return "a w command or flag of sed may write only below /tmp/, /private/tmp/ or the scratchpad folder"
        if call[2] == "suffix":
            return "the backup suffix of sed -i may hold only letters, digits and . _ ~ + , @ % -: write a plain suffix"
        if call[2] and (not call[1] or not all(ctx.target(raw, place) for raw in call[1])):
            return "sed -i may change only a path below /tmp/, /private/tmp/ or the scratchpad folder, with no .. part"
    if program and not any(ok for ok, _ in reads):
        return unread
    return None


def check_scratch_program(spec, prog, words, ctx, part, place):
    """A program that changes files: each path that it writes must be a scratch path."""
    kind = spec["paths"]
    raw, pos = closed_raw(part, words)
    raws = [raw[p] for p in pos] if raw else words
    if place and any(w.startswith("-") and "/" in w for w in words[1:]):
        # After `cd <scratch folder> &&`, an option can name a target (`mv f -t/repo`): spec Part 7.
        return f"{prog} with an option that holds a / is not allowed after cd: name each path as a plain word"
    args, skip, opts_done, scripts = [], False, False, False
    for j, w in enumerate(words[1:], 1):
        if skip:
            skip = False
            continue
        if opts_done or not w.startswith("-") or w == "-":
            args.append(raws[j])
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
        targets = [w for w in args if dequote(w).startswith("of=")]
        bad = [t for t in targets if not closed(t) or not ctx.target(dequote(t)[3:], place)]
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
    if not targets or not all(ctx.target(t, place) for t in targets):
        return f"{prog} may change only an absolute path {where}, with no .. part"
    return None


PATCH = ("patch", "gpatch")
PATCH_OPTIONS = ("-R", "-N", "-f", "-s", "--dry-run")
MAX_PATCH = 1_000_000
HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@(?: .*)?")
INDEX = re.compile(r"index [0-9a-f]+\.\.[0-9a-f]+(?: 100(?:644|755))?")
DIFF_NAME = re.compile(r"(?:---|\+\+\+) [A-Za-z0-9._@%+,-]+/([A-Za-z0-9._/@%+,-]+)(?:\t.*)?")


def diff_files(text):
    """The files that `patch -p1` changes with this unified diff, or None when the text has a line that is not the
    2 first lines of `git diff`, a pair of `---` and `+++` lines with 1 name, or a full hunk. In another line, `patch`
    can find a rename or a second name, and then write a file that this function does not see (PLAN-STORY-1338)."""
    lines, names, i = text.split("\n"), [], 0
    if lines.pop() or not lines:
        return None
    while i < len(lines):
        head = lines[i].split() if lines[i].startswith("diff ") else []
        i += bool(head)
        i += bool(head and i < len(lines) and INDEX.fullmatch(lines[i]))
        pair = [DIFF_NAME.fullmatch(x) for x in lines[i:i + 2]]
        if len(pair) < 2 or not all(pair) or lines[i][0] != "-" or lines[i + 1][0] != "+" or pair[0][1] != pair[1][1]:
            return None
        if any(w.partition("/")[2] != pair[0][1] for w in head[-2:]):
            return None
        names.append(pair[0][1])
        i += 2
        hunks = 0
        while i < len(lines) and (m := HUNK.fullmatch(lines[i])):
            old, new = (int(x) if x else 1 for x in m.groups())
            i, hunks = i + 1, hunks + 1
            while i < len(lines) and (old > 0 or new > 0 or lines[i][:2] == "\\ "):
                kind = lines[i][:1]
                if not kind or kind not in " -+\\":
                    return None
                old -= kind in " -"
                new -= kind in " +"
                i += 1
            if old or new:
                return None
        if not hunks:
            return None
    return names


def patch_word(before, part):
    """True when the word `patch` is data for the word before it: an import of Python, a method of HTTP, or a `-k`
    expression of pytest."""
    before = before or ""
    return before in ("import", "-X", "--request") or before.endswith(",") or (
        before in ("-k", "and", "or", "not") and bool(re.search(r"\bpytest\b", part)))


def check_patch(words, ctx):
    """`patch` of a judge changes only files of its own scratch folder. The hook reads the names in the diff, because
    the text of the command does not hold them. The call is alone, so no other command changes the diff after this check."""
    role = caller_of(ctx.data)[len("story-"):]
    story = os.environ.get("SOFA_STORY", "")
    own = f"{story if STORY_ID.fullmatch(story) else '<story id>'}-{role}-"
    form = ("patch is permitted only in this form, alone in 1 Bash call, with literal absolute paths: patch -p1 -d <folder> "
            f"-i <diff file>, and before -p1 only {', '.join(PATCH_OPTIONS)}. <folder> is your folder /tmp/{own}... or your "
            f"scratch worktree /tmp/sofa-worktrees/<repository>/{own}..., or a folder below it")
    raw = [w for w in re.split(r"[ \t]+", joined(ctx.data["tool_input"]["command"])) if w]
    if not all(PLAIN_WORD.fullmatch(w) for w in raw) or base(raw) != words:
        return form
    rest = words[1:]
    while rest and rest[0] in PATCH_OPTIONS:
        rest = rest[1:]
    if len(rest) != 5 or rest[:2] != ["-p1", "-d"] or rest[3] != "-i" or not ctx.own(rest[2], own):
        return form
    folder, diff = rest[2], rest[4]
    if not diff.startswith("/") or not os.path.isfile(diff) or os.path.getsize(diff) > MAX_PATCH:
        return f"patch needs a diff file that exists, with a literal absolute path and {MAX_PATCH} bytes at most"
    with open(diff, encoding="utf-8", errors="surrogateescape", newline="") as f:
        names = diff_files(f.read())
    if names is None:
        return ("patch is permitted only with a unified diff that changes the text of files that exist (`git diff`, or "
                "`diff -u`), with 1 name in each pair of --- and +++ lines, and no rename, new file, removed file or other text")
    for name in names:
        path = os.path.join(folder, name)
        if "" in name.split("/") or not os.path.isfile(path) or not ctx.own(path, own):
            return f"patch can change only a file of your scratch folder that exists, and the diff names {name}"
        if any(os.path.islink(path + end) for end in (".rej", ".orig")):
            return f"the reject file or the backup file of {name} is a link, so patch can write to another folder"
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
    caller = caller_of(data)
    rs = rule_set(load_rules(), caller)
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
        if caller == "station" and kind.startswith("story-"):
            head = judge_head(tool_input.get("prompt")) if kind in JUDGE_TYPES else None
            return start_check(real_cwd(data), head)
    if tool == "SendMessage" and caller == "station" and continues_role(tool_input.get("to"), real_cwd(data)):
        return start_check(real_cwd(data))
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


AFTER = ("Do not do the refused action another way. When this text gives a permitted form, you can use that form 1 time. "
         "Report the refusal.")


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
    note_refusal(data, tool, why)
    print(f"story-station-hook: refused {tool} for {caller}: {why}. {AFTER}",
          file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
