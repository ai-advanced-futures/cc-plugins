#!/usr/bin/env python3
"""enterworktree-guard: the PreToolUse hook of the tool EnterWorktree.

In auto mode, `EnterWorktree` with a `path` that is not a worktree stops on a dialog until a person answers.
No allow rule and no auto mode rule removes the dialog, and a yes then fails with `ENOENT` (D-9415).
This hook runs before the dialog. It refuses such a call with a reason that the session can act on, so no
person has to answer.

It refuses a call with a `path` when one of these is true:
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

It allows each other call: no `path` (a new worktree by `name`), bad input, and a git that cannot run or
does not answer in time. This hook is not a security boundary, so it fails open.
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


def refuse(path, why, how=HOW_ITEM):
    shown = "".join(c if c.isprintable() else "?" for c in path)[:300]
    reason = f"enterworktree-guard: {why}: {shown}. {how}"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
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
    if not isinstance(data, dict) or data.get("tool_name") != "EnterWorktree":
        sys.exit(0)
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
