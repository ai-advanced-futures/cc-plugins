#!/usr/bin/env python3
"""enterworktree-guard: the PreToolUse hook of the tools EnterWorktree and ExitWorktree.

In auto mode, `EnterWorktree` with a `path` that is not a worktree stops on a dialog until a person answers.
No allow rule and no auto mode rule removes the dialog, and a yes then fails with `ENOENT` (D-9415).
This hook runs before the dialog. It refuses such a call with a reason that the session can act on, so no
person has to answer.

It refuses `EnterWorktree` when the folder of the session (`cwd` of the hook input) is gone, also with the path
of a good item worktree and also with no `path` (PLAN-BUG-02, E1 of PLAN-STORY-1258, M2). No `EnterWorktree` can
run from such a folder, and Claude Code asks a person before the call fails. The reason tells the session to
call `ExitWorktree` with `keep` 1 time, then `EnterWorktree` again with the same input (D-12732, a narrow
exception to D-9444 for this 1 cause only). It refuses only when `cwd` is a string, is absolute and is not a
folder.

In a sofa station (`SOFA_SESSION_NAME` is set and not empty) it refuses `ExitWorktree` with an action other than
the string `keep`, also with no `action`, because the action `remove` deletes a worktree that the session made
(PLAN-SECURITY-24). `ExitWorktree` with `keep` passes, also from a folder that is gone.

It refuses `EnterWorktree` with a `path` when one of these is true:
- the path is not absolute, or is not its own real path;
- the folder is not there (also a worktree record that git calls prunable);
- the folder is not in a git repository;
- `git worktree list --porcelain` of the repository of the folder has no line `worktree <path>`;
- the worktree is not below `<main folder>/.claude/worktrees/`, where the main folder is the first worktree
  of that list. Auto mode shows the same dialog for such a path, also for the main folder. A scratch worktree
  (station Rule 3b, `/tmp/sofa-worktrees/<name of the main folder>/`) is such a path: a session uses it by
  path and does not enter it.

It reads the list of the repository that holds the path, so a worktree of a repository nested in the launch
folder passes when it is below `.claude/worktrees/` of that repository.

It allows each other call: no `path` (a new worktree by `name`) from a folder that is there, `ExitWorktree`
with `keep` or in a session that is not a station, bad input, and a git that cannot run or does not answer in
time. This hook is not a security boundary, so it fails open.
"""
import json
import os
import subprocess
import sys

TIMEOUT = 10


HOW_ITEM = (
    "EnterWorktree with path takes only the real absolute path of a worktree that is in `git worktree list "
    "--porcelain`. Make the worktree first, then call EnterWorktree again with that path. A sofa station: run "
    "`<skill folder>/scripts/sofa-worktree add --repo <main folder> --branch <branch>` and enter the path of its "
    "last output line; if that command fails, send `BLOCKED · team` with its output."
)
HOW_OUTSIDE = (
    "EnterWorktree with path takes only a worktree below `<main folder>/.claude/worktrees/`. Do not enter a "
    "scratch worktree or the main folder. Use a scratch worktree by its path: `git -C <path> <command>`, or "
    "`cd <path> && <command>` in 1 Bash call. For work that needs a session in the worktree, a sofa station makes "
    "an item worktree: run `<skill folder>/scripts/sofa-worktree add --repo <main folder> --branch <branch>` and "
    "enter the path of its last output line; if that command fails, send `BLOCKED · team` with its output."
)
HOW_GONE = (
    "EnterWorktree cannot run from a folder that is gone, and Claude Code asks a person before the call fails. "
    "Call ExitWorktree with {\"action\": \"keep\"} 1 time: it moves the session back to the folder where it "
    "started and deletes nothing. Then call EnterWorktree again with the same input. A sofa station does this "
    "only as station Rule 3 says. When ExitWorktree fails, or the second EnterWorktree gets this error again, "
    "a sofa station sends `BLOCKED · team` with the error, and another session stops and tells the person."
)
HOW_EXIT = (
    "A sofa station calls ExitWorktree only with {\"action\": \"keep\"}: after the error that the folder of "
    "the session is gone (station Rule 3), and in the wrapup skill. Do not call ExitWorktree again with this "
    "action. Remove a worktree only with `git worktree remove` in the wrapup skill."
)


def refuse(path, why, how=HOW_ITEM):
    shown = "".join(c if c.isprintable() else "?" for c in path)[:300]
    reason = f"enterworktree-guard: {why}: {shown}. {how}"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def exit_check(data):
    """ExitWorktree: in a sofa station, refuse each action other than keep. Exit in each case."""
    name = os.environ.get("SOFA_SESSION_NAME")
    tool_input = data.get("tool_input")
    if isinstance(name, str) and name and isinstance(tool_input, dict) and tool_input.get("action") != "keep":
        refuse(str(tool_input.get("action")), "a sofa station calls ExitWorktree only with action keep", HOW_EXIT)
    sys.exit(0)


def worktrees(folder):
    """(paths, main folder) from the worktree list of the repository of the folder, (None, True) when the folder
    is in no repository, (None, False) when git cannot run. The main folder is the first worktree of the list."""
    try:
        run = subprocess.run(["git", "-C", folder, "worktree", "list", "--porcelain"], capture_output=True,
                             text=True, timeout=TIMEOUT, start_new_session=True)
    except (OSError, subprocess.TimeoutExpired):
        return None, False
    if run.returncode != 0:
        return None, "not a git repository" in run.stderr
    found, cur, main = set(), None, None
    for line in run.stdout.splitlines() + [""]:
        if line.startswith("worktree "):
            cur, prunable = line[len("worktree "):], False
            if main is None:
                main = cur
        elif line == "prunable" or line.startswith("prunable "):
            prunable = True
        elif line == "" and cur is not None:
            if not prunable:
                found.add(cur)
            cur = None
    return found, main


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if not isinstance(data, dict):
        sys.exit(0)
    tool = data.get("tool_name")
    if tool == "ExitWorktree":
        exit_check(data)
    if tool != "EnterWorktree":
        sys.exit(0)
    cwd = data.get("cwd")
    if isinstance(cwd, str) and os.path.isabs(cwd) and not os.path.isdir(cwd):
        refuse(cwd, "the folder of the session is gone", HOW_GONE)
    tool_input = data.get("tool_input")
    path = tool_input.get("path") if isinstance(tool_input, dict) else None
    if not isinstance(path, str) or not path:
        sys.exit(0)
    if not os.path.isabs(path):
        refuse(path, "the path is not absolute")
    if not os.path.isdir(path):
        refuse(path, "the folder is not there, so the path is not a worktree")
    plain = os.path.normpath(path)
    if os.path.realpath(plain) != plain:
        refuse(path, "the path is not its own real path (real path " + os.path.realpath(plain) + ")")
    found, main = worktrees(plain)
    if found is None:
        if main:
            refuse(path, "the folder is not in a git repository")
        sys.exit(0)
    if plain not in found:
        refuse(path, "the folder is not a worktree in `git worktree list --porcelain`")
    if plain == main:
        refuse(path, "the path is the main folder, not a worktree below `.claude/worktrees/`", HOW_OUTSIDE)
    if not plain.startswith(os.path.join(main, ".claude", "worktrees") + os.sep):
        refuse(path, "the worktree is not below `.claude/worktrees/` of its main folder " + main, HOW_OUTSIDE)
    sys.exit(0)


if __name__ == "__main__":
    main()
