# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Extract candidate write-target paths from a Claude Code tool invocation.

Narrowly scoped per spec §2.1. Only shell redirects and direct file_path
arguments are considered. Argument-vector writers (--output, cp, mv, etc.)
are an accepted coverage gap documented in the spec.
"""
import shlex


def extract_targets(tool_name: str, tool_input: dict | None) -> list[str]:
    """Return candidate write-target paths for the given tool invocation.

    Empty list means "no writes detected" or "out of scope"; caller interprets
    empty as fail-open (allow the tool).
    """
    if not isinstance(tool_input, dict):
        return []

    if tool_name in ("Write", "Edit", "MultiEdit"):
        fp = tool_input.get("file_path")
        return [fp] if fp else []

    if tool_name != "Bash":
        return []

    cmd = tool_input.get("command", "")
    if not cmd:
        return []

    try:
        tokens = shlex.split(cmd, posix=True)
    except ValueError:
        return []

    targets: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in (">", ">>") and i + 1 < len(tokens):
            targets.append(tokens[i + 1])
            i += 2
            continue
        if tok.startswith(">") and len(tok) > 1 and not tok.startswith(">>"):
            targets.append(tok[1:])
            i += 1
            continue
        if tok.startswith(">>") and len(tok) > 2:
            targets.append(tok[2:])
            i += 1
            continue
        if tok == "tee":
            j = i + 1
            while j < len(tokens) and tokens[j] not in ("|", ";", "&&", "||", "&"):
                t = tokens[j]
                if t == "--":
                    # POSIX end-of-options — remaining tokens are positionals
                    j += 1
                    while j < len(tokens) and tokens[j] not in ("|", ";", "&&", "||", "&"):
                        targets.append(tokens[j])
                        j += 1
                    break
                if t.startswith("-"):
                    j += 1  # skip flag, keep going
                    continue
                targets.append(t)
                j += 1
            i = j
            continue
        i += 1

    return targets


if __name__ == "__main__":
    import json
    import sys
    payload = json.loads(sys.stdin.read())
    tool_input = payload.get("tool_input", {})
    if not isinstance(tool_input, dict):
        tool_input = {}
    print(json.dumps(extract_targets(payload.get("tool_name", ""), tool_input)))
