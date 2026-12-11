#!/usr/bin/env python3
# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `sofa_inbound.py` (PLAN-STORY-628): `check --repo <path>` and `set --repo <path>` print 1 JSON object `{status, word, scope, settable, detail, fix}`, and `set` also `copy` (the copy path, or `null` for a new file).
# It reads the managed settings files, `~/.claude/settings.json`, and `.claude/settings.json` and `.claude/settings.local.json` of the main folder, in that order; a managed preferences file gives `unknown`.
# `check` exits 0.
# `set` writes `"crossSessionInbound": "accept"` to the user file with the `read_settings` and `write_settings` of `sofa-automode` (a copy first): exit 0 when the result is `ok`, 3 when `settable` is false (no write), 1 when the write fails or the result is not `ok`, 2 for a usage error.
# The output holds no other key, no unknown value and no path of the machine.
# Tests set `SOFA_INBOUND_MANAGED_DIR` and `SOFA_INBOUND_PREFS_DIR` to read made-up folders.
# END NOTES
"""sofa_inbound: the effective crossSessionInbound value of Claude Code (PLAN-STORY-628).

Claude Code delivers a message from another session of the same person only when the
crossSessionInbound value of the receiver accepts it. This module reads the value from the
managed settings files, the user settings, and the project and local settings of the main
folder, with the precedence rule of the Claude Code documentation:

- The trusted value is the managed value when there is one, else the user value.
- A project or local value applies only when it is stricter than the trusted value
  (refuse > hold > accept). With no trusted value, a project or local hold or refuse applies,
  and a project or local accept does not.
- The managed value: managed-settings.json, then each *.json of managed-settings.d in name
  order, with no hidden file. A later file replaces the value of an earlier one.

It cannot read the --settings flag of a session, server-managed settings, or a managed
preferences policy (it only sees that the policy file is there).

readiness.py loads this file with SourceFileLoader for the item cross-session-inbound.
setup step 5.10 runs the CLI:

    python3 sofa_inbound.py check --repo PATH   exit 0 for each status
    python3 sofa_inbound.py set --repo PATH     exit 0: written, ok; 3: a write does not help
                                                (no write); 1: the write failed or the
                                                result is not ok; 2: usage

Both print 1 JSON object. The output holds only the value word and the scope: no other
setting, no value that Claude Code does not know, and no path of the machine.

Tests: ../tests/test_inbound.py. SOFA_INBOUND_MANAGED_DIR and SOFA_INBOUND_PREFS_DIR replace
the managed folder and the managed preferences folder.
"""
import argparse
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

KEY = "crossSessionInbound"
WORDS = ("accept", "hold", "refuse")
STRICT = {"accept": 0, "hold": 1, "refuse": 2}
ABSENT = object()
UNREADABLE = object()
ORDER = ("managed", "user", "project", "local")
LABEL = {
    "managed": "managed settings",
    "user": "~/.claude/settings.json",
    "project": ".claude/settings.json",
    "local": ".claude/settings.local.json",
}
SETUP = "/sofa:setup (step 5.10)"
FIX = {
    "managed": "ask the administrator of the managed settings",
    "user": SETUP,
    "project": "remove the key from .claude/settings.json of the main folder (a PR)",
    "local": "remove the key from .claude/settings.local.json of the main folder",
}
NOT_READ = "(server-managed settings are not read)"
PREFS = "managed preferences"
PLIST = "com.anthropic.claudecode.plist"


def managed_dir():
    env = os.environ.get("SOFA_INBOUND_MANAGED_DIR")
    if env:
        return Path(env)
    if sys.platform == "darwin":
        return Path("/Library/Application Support/ClaudeCode")
    if sys.platform.startswith("linux"):
        return Path("/etc/claude-code")
    return None


def prefs_files():
    env = os.environ.get("SOFA_INBOUND_PREFS_DIR")
    if env:
        folder = Path(env)
    elif sys.platform == "darwin":
        folder = Path("/Library/Managed Preferences")
    else:
        return []
    user = os.environ.get("USER") or Path.home().name
    return [folder / PLIST, folder / user / PLIST]


def value_of(path):
    """The value of the key in 1 file: ABSENT, UNREADABLE, or the JSON value."""
    path = Path(path)
    try:
        if not path.exists():
            return ABSENT
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return UNREADABLE
    if not isinstance(data, dict):
        return UNREADABLE
    return data.get(KEY, ABSENT)


def managed_value(folder):
    if folder is None:
        return ABSENT
    folder = Path(folder)
    files = [folder / "managed-settings.json"]
    drop = folder / "managed-settings.d"
    try:
        if drop.is_dir():
            files += sorted(p for p in drop.iterdir() if p.suffix == ".json" and not p.name.startswith("."))
    except OSError:
        return UNREADABLE
    found = ABSENT
    for f in files:
        v = value_of(f)
        if v is UNREADABLE:
            return UNREADABLE
        if v is not ABSENT:
            found = v
    return found


def read_scopes(main, home=None):
    home = Path(home) if home is not None else Path.home()
    main = Path(main)
    scopes = {
        "managed": managed_value(managed_dir()),
        "user": value_of(home / ".claude" / "settings.json"),
        "project": value_of(main / ".claude" / "settings.json"),
        "local": value_of(main / ".claude" / "settings.local.json"),
    }
    scopes["prefs"] = any(p.exists() for p in prefs_files())
    return scopes


def known(v):
    return isinstance(v, str) and v in WORDS


def effective(scopes):
    """Return (status, word, scope). status is ok, missing, wrong or unknown."""
    for scope in ORDER:
        if scopes[scope] is UNREADABLE:
            return "unknown", None, scope
    if scopes.get("prefs"):
        return "unknown", None, PREFS
    for scope in ORDER:
        v = scopes[scope]
        if v is not ABSENT and not known(v):
            return "wrong", "unrecognized", scope
    trusted = "managed" if scopes["managed"] is not ABSENT else "user"
    best = (scopes[trusted], trusted) if scopes[trusted] is not ABSENT else None
    for scope in ("project", "local"):
        v = scopes[scope]
        if v is ABSENT:
            continue
        if best is None:
            if v != "accept":
                best = (v, scope)
        elif STRICT[v] > STRICT[best[0]]:
            best = (v, scope)
    if best is None:
        return "missing", None, None
    return ("ok" if best[0] == "accept" else "wrong"), best[0], best[1]


def settable(scopes):
    """True when the result is not ok, and the user value accept makes it ok."""
    if effective(scopes)[0] == "ok" or scopes["user"] is UNREADABLE or scopes.get("prefs"):
        return False
    return effective({**scopes, "user": "accept"})[0] == "ok"


def item_for(scopes):
    """Return (status, detail, fix) for the readiness item."""
    status, word, scope = effective(scopes)
    if status == "unknown" and scope == PREFS:
        return (status, "a managed preferences policy of Claude Code is present; readiness does not read it",
                "check crossSessionInbound in the configuration profile")
    if status == "unknown":
        return status, f"cannot read {LABEL[scope]} as a JSON object", f"fix the JSON of {LABEL[scope]}"
    if status == "missing":
        return (status, f"{KEY} is not set: Claude Code decides each message from the permission modes of the "
                f"2 sessions, and can hold it {NOT_READ}", SETUP)
    label = LABEL[scope]
    if status == "ok":
        return status, f"{KEY} is accept in {label} {NOT_READ}", ""
    if word == "unrecognized":
        fix = "set accept or remove the key: " + SETUP if scope == "user" else FIX[scope]
        return status, f"{KEY} in {label} has a value that Claude Code does not know", fix
    what = "holds" if word == "hold" else "drops"
    return status, f"{KEY} is {word} in {label}: Claude Code {what} each message from another session", FIX[scope]


def report(scopes):
    status, word, scope = effective(scopes)
    _, detail, fix = item_for(scopes)
    return {"status": status, "word": word, "scope": LABEL.get(scope, scope), "settable": settable(scopes),
            "detail": detail, "fix": fix}


def main_folder(path):
    """The main folder of the repository: the parent of the common .git folder (as readiness.py)."""
    try:
        out = subprocess.run(["git", "-C", str(path), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    common = Path(out.stdout.strip())
    if common.name == ".git":
        return str(common.parent)
    try:
        top = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return top.stdout.strip() if top.returncode == 0 else None


def load_automode():
    script = Path(__file__).resolve().parent / "sofa-automode"
    loader = importlib.machinery.SourceFileLoader("sofa_automode_inbound", str(script))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def tilde(text):
    """The text with the home folder written as ~, so that the output holds no path of the machine."""
    home = str(Path.home())
    return text.replace(home, "~") if home not in ("", "/") else text


def cmd_set(main):
    scopes = read_scopes(main)
    if not settable(scopes):
        print(json.dumps({**report(scopes), "copy": None}))
        return 3
    try:
        auto = load_automode()
    except (OSError, SyntaxError, ImportError) as e:
        print(json.dumps({**report(scopes), "copy": None,
                          "error": f"sofa-automode is not beside sofa_inbound.py ({type(e).__name__}); no change"}))
        return 1
    path = Path.home() / ".claude" / "settings.json"
    try:
        settings = auto.read_settings(path)
        settings[KEY] = "accept"
        copy = auto.write_settings(path, settings, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
    except auto.Fail as e:
        print(json.dumps({**report(scopes), "copy": None, "error": tilde(str(e))}))
        return 1
    after = report(read_scopes(main))
    print(json.dumps({**after, "copy": tilde(str(copy)) if copy else None}))
    return 0 if after["status"] == "ok" else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sofa_inbound.py")
    ap.add_argument("command", choices=("check", "set"))
    ap.add_argument("--repo", required=True)
    args = ap.parse_args(argv)
    main_dir = Path(main_folder(args.repo) or args.repo)
    if args.command == "check":
        print(json.dumps(report(read_scopes(main_dir))))
        return 0
    return cmd_set(main_dir)


if __name__ == "__main__":
    sys.exit(main())
