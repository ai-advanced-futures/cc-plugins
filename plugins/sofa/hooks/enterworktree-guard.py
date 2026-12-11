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
- `git worktree list --porcelain` of the repository of the folder has no line `worktree <path>`.

It reads the list of the repository that holds the path, so a worktree of a repository nested in the launch
folder passes. It has no rule about `.claude/worktrees/`: a registered worktree in another folder passes.

It allows each other call: no `path` (a new worktree by `name`), bad input, and a git that cannot run or
does not answer in time. This hook is not a security boundary, so it fails open.
"""
import json
import os
import subprocess
import sys

TIMEOUT = 10


def refuse(path, why):
    shown = "".join(c if c.isprintable() else "?" for c in path)[:300]
    reason = (
        f"enterworktree-guard: {why}: {shown}. EnterWorktree with path takes only the real absolute path of a "
        "worktree that is in `git worktree list --porcelain`. Make the worktree first, then call EnterWorktree "
        "again with that path. A sofa station: run `<skill folder>/scripts/sofa-worktree add --repo <main folder> "
        "--branch <branch>` and enter the path of its last output line; if that command fails, send "
        "`BLOCKED · team` with its output."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def worktrees(folder):
    """(paths, None) from the worktree list of the repository of the folder, (None, True) when the folder is in
    no repository, (None, False) when git cannot run."""
    try:
        run = subprocess.run(["git", "-C", folder, "worktree", "list", "--porcelain"], capture_output=True,
                             text=True, timeout=TIMEOUT, start_new_session=True)
    except (OSError, subprocess.TimeoutExpired):
        return None, False
    if run.returncode != 0:
        return None, "not a git repository" in run.stderr
    found, cur = set(), None
    for line in run.stdout.splitlines() + [""]:
        if line.startswith("worktree "):
            cur, prunable = line[len("worktree "):], False
        elif line == "prunable" or line.startswith("prunable "):
            prunable = True
        elif line == "" and cur is not None:
            if not prunable:
                found.add(cur)
            cur = None
    return found, None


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
    found, no_repo = worktrees(plain)
    if found is None:
        if no_repo:
            refuse(path, "the folder is not in a git repository")
        sys.exit(0)
    if plain not in found:
        refuse(path, "the folder is not a worktree in `git worktree list --porcelain`")
    sys.exit(0)


if __name__ == "__main__":
    main()
