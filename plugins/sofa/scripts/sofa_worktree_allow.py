#!/usr/bin/env python3
# NOTES (a new note goes as a comment at its test case or function, not here)
# `sofa_worktree_allow.py` (PLAN-STORY-1258): `check --repo <path>` and `set --repo <path>` print 1 JSON object `{status, settable, adds_exclude, detail, fix}`.
# The entries are the exact strings `EnterWorktree`, `ExitWorktree` and `Bash(git worktree list:*)` (`ENTRIES`, PLAN-STORY-1282) in `permissions.allow` of `.claude/settings.local.json` of the main folder; no other settings file is read.
# `missing` is the list of the entries of `ENTRIES` that are not in the list, in the order of `ENTRIES`; the state is `present` only when it is empty, and `set` appends each missing entry in 1 write.
# In the tested forms an entry removes no question of Claude Code: a person asked for the setting itself (D-12635, PLAN-STORY-1282 probe).
# `check` exits 0 for each state, and writes nothing.
# `set` exits 0 when the 3 entries are there (a second run writes nothing), 3 when `settable` is false (no write), 1 when git does not ignore the file after the exclude line or a write fails, and both commands exit 2 for a usage error or a path that is not in a git repository.
# When git does not ignore the file, `set` first adds its line to `.git/info/exclude`, because the file can hold secrets in `env`.
# `set` makes no copy of the file, because git does not ignore the name of a copy (D-12638).
# No output holds another key, another entry, a value of the file or a path of the machine.
# It uses `read_settings` and `write_settings` of `sofa-automode` and `main_folder` of `sofa_inbound.py`, and it never runs `sofa-automode apply`.
# END NOTES
"""sofa_worktree_allow: the 3 worktree entries in the allow list of the main folder (PLAN-STORY-1258, PLAN-STORY-1282).

readiness.py loads this file with SourceFileLoader for the item enterworktree-allow, and calls item_for.
setup step 5.11 runs the CLI:

    python3 sofa_worktree_allow.py check --repo PATH
    python3 sofa_worktree_allow.py set --repo PATH     only after a yes of the person

Tests: ../tests/test_worktree_allow.py.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

ENTRIES = ("EnterWorktree", "ExitWorktree", "Bash(git worktree list:*)")
LOCAL = ".claude/settings.local.json"
PRESENT_DETAIL = f"permissions.allow of {LOCAL} has EnterWorktree, ExitWorktree and Bash(git worktree list:*)"


def absent_detail(missing):
    return (f"permissions.allow of {LOCAL} has no entry {', '.join(missing)} "
            "(in the tested forms an entry removes no question of Claude Code, D-12635)")


def git(main, *args, limit=20):
    """Run git in the main folder, in its own process group. Return (code, stdout).

    The stderr of git is dropped, because it can hold a path. At the limit, the full group stops."""
    try:
        p = subprocess.Popen(["git", "-C", str(main), *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             text=True, start_new_session=True)
    except OSError:
        return 127, ""
    try:
        out, _ = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # the pid is the group: start_new_session
        except (ProcessLookupError, PermissionError):
            pass
        try:
            p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        return 124, ""
    return p.returncode, out


def read_state(main):
    """Return (state, cause, missing). The cause is a fixed text, so it holds no text of the file.

    missing: the entries of ENTRIES that are not in permissions.allow, in the order of ENTRIES (empty when unusable)."""
    try:
        text = (Path(main) / LOCAL).read_text(encoding="utf-8")
    except FileNotFoundError:
        return "absent", "", list(ENTRIES)
    except UnicodeDecodeError:
        return "unusable", "it is not a JSON object", []
    except OSError:
        return "unusable", "it cannot be read", []
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        return "unusable", "it is not a JSON object", []
    permissions = data.get("permissions", {})
    if not isinstance(permissions, dict):
        return "unusable", "permissions is not an object", []
    allow = permissions.get("allow", [])
    if not isinstance(allow, list):
        return "unusable", "permissions.allow is not a list", []
    missing = [e for e in ENTRIES if e not in allow]  # only an exact string counts
    return ("absent" if missing else "present"), "", missing


def state_of(main):
    """present, absent or unusable."""
    return read_state(main)[0]


def item_for(main):
    """Return (status, detail, fix) for the readiness item."""
    state, cause, missing = read_state(main)
    if state == "present":
        return "ok", PRESENT_DETAIL, ""
    if state == "absent":
        return "missing", absent_detail(missing), "/sofa:setup enterworktree-allow (step 5.11)"
    return "wrong", f"{LOCAL} cannot be used: {cause}", f"repair {LOCAL} with an editor"


def ignored(main):
    """True when git ignores the local file. A file that git tracks is not ignored."""
    return git(main, "check-ignore", "-q", LOCAL)[0] == 0


def tracked(main):
    return git(main, "ls-files", "--error-unmatch", LOCAL)[0] == 0


def add_exclude(main):
    """Add the line of the local file to .git/info/exclude of the main folder. Keep each other line."""
    code, out = git(main, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude")
    if code != 0:
        raise OSError("git gives no exclude file")
    path = Path(out.rstrip("\n"))
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_bytes() if path.exists() else b""
    line = LOCAL.encode()
    # The line already decides in this file: a rule of another file wins over it, and a second line changes nothing.
    rules = [r for r in old.splitlines() if r == line or r.startswith(b"!")]
    if rules and rules[-1] == line:
        return
    with open(path, "ab") as f:
        f.write((b"\n" if old and not old.endswith(b"\n") else b"") + line + b"\n")


def report(main):
    state = state_of(main)
    status, detail, fix = item_for(main)
    in_git = state == "absent" and tracked(main)
    if in_git:
        detail, fix = f"git tracks {LOCAL}", "remove the file from git in a pull request first"
    settable = state == "absent" and not in_git
    return {"status": status, "settable": settable, "adds_exclude": settable and not ignored(main),
            "detail": detail, "fix": fix}


def add_entry(main, auto):
    """Append each missing entry, in the order of ENTRIES, and write 1 time."""
    path = Path(main) / LOCAL
    settings = auto.read_settings(path)
    allow = settings.setdefault("permissions", {}).setdefault("allow", [])
    allow.extend(e for e in ENTRIES if e not in allow)
    # A text that UTF-8 cannot hold stops here: in write_settings it would leave a temporary file with the secrets.
    json.dumps(settings, ensure_ascii=False).encode("utf-8")
    auto.write_settings(path, settings, "", copy=False)


def cmd_set(main, auto):
    before = report(main)
    if before["status"] == "ok":
        return 0, before
    if not before["settable"]:
        return 3, before
    try:
        if before["adds_exclude"]:
            add_exclude(main)
            if not ignored(main):
                return 1, {**before, "detail": f"git does not ignore {LOCAL}"}
        add_entry(main, auto)
    except Exception as e:  # the type name only: the text of an error can hold a path or a value
        return 1, {**report(main), "detail": f"cannot write the entries into {LOCAL} ({type(e).__name__})"}
    after = report(main)
    return (0 if after["status"] == "ok" else 1), after


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sofa_worktree_allow.py")
    ap.add_argument("command", choices=("check", "set"))
    ap.add_argument("--repo", required=True)
    args = ap.parse_args(argv)
    try:
        import sofa_inbound  # in the folder of this script, so only the CLI imports it
        auto = sofa_inbound.load_automode() if args.command == "set" else None
    except (OSError, SyntaxError, ImportError) as e:
        print(f"sofa_worktree_allow.py: a script of the sofa plugin is missing ({type(e).__name__}); no change",
              file=sys.stderr)
        return 1
    folder = sofa_inbound.main_folder(args.repo)
    if folder is None:
        print("sofa_worktree_allow.py: --repo is not in a git repository", file=sys.stderr)
        return 2
    code, out = cmd_set(folder, auto) if args.command == "set" else (0, report(folder))
    print(json.dumps(out))
    return code


if __name__ == "__main__":
    sys.exit(main())
