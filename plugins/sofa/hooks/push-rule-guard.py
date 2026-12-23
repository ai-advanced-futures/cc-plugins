#!/usr/bin/env python3
"""push-rule-guard: the PreToolUse hook that keeps a `git push` until the caller has read the push rules.

In a sofa station (`SOFA_SESSION_NAME` is set and not empty), it refuses a Bash call with a `git push` when the caller has not
read the current text of `docs/adlc/rules/push.md` of the main folder since its start or its last compaction. The reason names
the file and the next step: read it, then run the same command again. A station gets only 1 line for each rule at start, so a
push with no read of the file goes past the identity checks and the limits of a push.

The caller is the session, or the subagent that `agent_id` names, because a subagent does not see what its session read. The
log of the caller shows the read when its messages gave the model each line of the file: a Read, a `cat`, or a read in parts.
A call that asked for the file is not sufficient, because the plugin context-mode cuts the text of a Read with no range to 1
line, and Claude Code gives only the start of a large output. So the reason asks for a `limit`.
`../scripts/sofa_rule_reads.py` holds these checks, and it counts the reads of the other files.

It allows each other call: a session that is no station, a dry run, a repository with no such file, bad input, and a log or
a main folder that it cannot find or read. The filter of `hooks.json` does not start it for `rtk git push`. It also allows a
push after LIMIT refusals in the same context: a new version of Claude Code can write its log in a form that the checks do
not know, and with no limit no station could push then. This hook is a reminder and not a security boundary, so it fails open.
"""
import os
import sys

TIMEOUT = 10
RULES = "docs/adlc/rules/push.md"
LIMIT = 2


def main_folder(cwd):
    """The first worktree in the list of the repository of CWD, or None."""
    import subprocess

    run = subprocess.run(["git", "-C", cwd, "worktree", "list", "--porcelain"], capture_output=True, text=True,
                         timeout=TIMEOUT, start_new_session=True)
    first = run.stdout.split("\n", 1)[0]
    return first[len("worktree "):] if run.returncode == 0 and first.startswith("worktree ") else None


def log_of(data):
    """The path of the log of the caller, or None. The log of a subagent is below the folder of the log of its session."""
    from sofa_rule_reads import subagent_logs

    session, agent = data.get("transcript_path"), data.get("agent_id")
    if not isinstance(session, str) or not session:
        return None
    if not agent:
        return session
    name = str(agent) if str(agent).startswith("agent-") else "agent-" + str(agent)
    if os.path.basename(session) == name + ".jsonl":
        return session
    found = subagent_logs(session, name)
    return found[0] if found else None


def refusals(log, refused):
    """How many lines of the log LOG have the text REFUSED (both bytes). An `api-request-blob` is a copy of a message."""
    return sum(refused in line and b'"api-request-blob"' not in line for line in log.split(b"\n"))


def main():
    given = sys.stdin.buffer.read()
    if not os.environ.get("SOFA_SESSION_NAME") or b"push" not in given:
        return  # nearly each `git` command ends here, so it does not wait for the imports below
    import json
    import mmap

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
    import sofa_rule_reads as rule_reads

    data = json.loads(given)
    if data.get("tool_name") != "Bash" or not rule_reads.pushes(data["tool_input"]["command"]):
        return
    main_path, log = main_folder(data["cwd"]), log_of(data)
    if not main_path or not log:
        return
    path = os.path.join(main_path, RULES)
    with open(path, encoding="utf-8") as file:
        text = file.read()
    seen = b""
    if os.path.getsize(log):  # a map of the file, because a log can have some 100 MB and the last context is a small part
        with open(log, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as whole:
            seen = rule_reads.context_now(whole)
    refused = f"push-rule-guard: read `{path}` in full"  # the start of the reason, which the log then holds as JSON text
    if all(rule_reads.held(seen, text)) or refusals(seen, json.dumps(refused, ensure_ascii=False)[1:-1].encode()) >= LIMIT:
        return
    reason = (f"{refused} with the Read tool and `limit` 2000, then run the same command again. The file has the rules of a push, "
              "and its current text is not in your context: you did not read it since your start or your last compaction, a plugin "
              "cut the text of a Read with no `limit`, or an output was too large. Nothing of this command ran.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # each error allows the call, as the docstring says: also a repository with no such file
        pass
    sys.exit(0)
