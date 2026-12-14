"""story-station: the start values of a story station session (ADR-0039, build contract section 6).

Usage: story-station agents --adlc <docs/adlc.md> [--main-folder <dir>] [--plugin-root <dir>]
       story-station settings --settings '<json>' --story <id> [--plugin-root <dir>]
       story-station check --settings '<json>' --agents '<json>' [--rules <file>]

`agents`: prints the `--agents` JSON on 1 line, 1 entry for each of the 9 role types. A builder entry has no
`tools` key, so the role gets each tool and the hook limits it. A judge entry has the tools of the judge rule set.
`model` is the Model cell of the row of the role in the roles table of the ADLC file; with no row, no `model`.
With `--main-folder`, the prompt of a role also names the shared skills of the role: see `shared_skills`.
`settings`: prints the settings JSON with the hook entry in `hooks.PreToolUse` and the env values
`SOFA_STORY_STATION=1` and `SOFA_STORY=<id>`. Each other key stays.
`check`: exit 0 only when the settings hold the hook entry and both env values, and the agents JSON has each of the
9 role types with a rule set in the rules file. The rules file is `--rules`, else the variable
`SOFA_STORY_STATION_RULES`, else `<plugin root>/references/story-station-rules.json`.

Exit 0: done. Exit 1: `check` found a fault (1 line on stderr for each fault). Exit 2: bad input (1 line on stderr).
"""

import argparse
import json
import os
import re
import sys

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HOOK_FILE = "story-station-hook.py"
STORY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")

BUILDERS = ("story-specifier", "story-architect", "story-designer", "story-implementer", "story-tester")
JUDGES = ("story-reviewer", "story-verifier", "story-security", "story-code-quality")
ROLE_TYPES = BUILDERS + JUDGES

# The tools of the judge rule set (contract section 3), without `Task`: it is the old name of `Agent`, not a tool.
JUDGE_TOOLS = ["Read", "Grep", "Glob", "Bash", "Skill", "Agent", "ToolSearch", "WebFetch", "WebSearch",
               "Write", "Edit", "NotebookEdit"]

DESCRIPTIONS = {
    "specifier": "Writes the spec of 1 story in a story station.",
    "architect": "Answers the design question of 1 story with an ADR in a story station.",
    "designer": "Writes the system design of 1 story in a story station.",
    "implementer": "Builds 1 story in its worktree and opens or updates its PR in a story station.",
    "tester": "Writes the end-to-end tests of 1 merged story in a story station.",
    "reviewer": "Reviews the PR of 1 story and posts 1 VERDICT comment in a story station.",
    "verifier": "Runs the product of the PR of 1 story and posts 1 VERDICT comment in a story station.",
    "security": "Checks the security of the PR of 1 story and posts 1 VERDICT comment in a story station.",
    "code-quality": "Checks the code quality of the PR of 1 story and posts 1 VERDICT comment in a story station.",
}


class Stop(Exception):
    pass


def role_of(role_type):
    return role_type[len("story-"):]


def class_of(role_type):
    return "builder" if role_type in BUILDERS else "judge"


def hook_command(plugin_root):
    return 'python3 "%s"' % os.path.join(os.path.abspath(plugin_root), "hooks", HOOK_FILE)


def roles_table(text):
    """Return {role: (model, skills cell)} from the roles table, as the awk blocks of dispatch.sh read it.
    The skills cell is "" for a table with no `Skills` column.

    The roles table is the first table whose header row starts with `| Role |` and has a `Model` column.
    Section 1 has a "Tools per role" table that also starts with "Role", and it has no Model column.
    The table ends at the first line that does not start with `|`. Backticks and outer spaces are removed.
    """
    rows = {}
    in_table = False
    m = k = 0
    for line in text.splitlines():
        if in_table and not line.startswith("|"):
            in_table = False
        if not in_table:
            if re.match(r"^\| *Role *\|", line):
                heads = [h.strip() for h in line.split("|")]
                m = heads.index("Model") if "Model" in heads else 0
                k = heads.index("Skills") if "Skills" in heads else 0
                in_table = m > 0
            continue
        cells = [c.strip().replace("`", "") for c in line.split("|")]
        if len(cells) < 2:
            continue
        role = cells[1]
        if role and role not in rows:
            rows[role] = (cells[m] if m < len(cells) else "", cells[k] if 0 < k < len(cells) else "")
    return rows


SHARED_SKILL = re.compile(r"skills/([a-z0-9][a-z0-9-]*)")


def shared_skills(cell, main_folder, role):
    """The shared skills line of 1 role prompt, or "" (system design: COMPONENT-19, contracts-21, contracts-25).

    The Skills cell is read as dispatch.sh reads it for a session station: only an entry of the form
    `skills/<name>` (a-z, 0-9 and `-`) is a shared skill, also when skills/ has a folder with the name of another
    entry. A note in parentheses after an entry is removed, and a name that is 2 times in the cell counts 1 time.
    An entry whose SKILL.md is not a file of the main folder, or whose name has another character, gets 1 stderr
    line and is not in the prompt.
    The line names each file with its absolute path in the main folder. A role subagent works in the worktree of
    the story or in a scratch worktree at the head of the PR, and a relative path gives it the copy of the branch:
    a PR that changes a shared skill is then judged by its own text.
    The line gives its own order, because a role subagent does not get step 2b of the station skill: the role
    prompt and the hook, then the role files, then the shared skill.
    """
    paths = []
    for part in cell.split(","):
        part = re.sub(r"\s*\(.*\)\s*$", "", part.strip())
        found = SHARED_SKILL.fullmatch(part)
        if not found:
            if part.startswith("skills/"):
                print("story-station: agents: the Skills cell of the role %s names %s, which is not skills/<name> "
                      "with a-z, 0-9 and -; the role prompt does not name it" % (role, part), file=sys.stderr)
            continue
        rel = os.path.join("skills", found.group(1), "SKILL.md")
        path = os.path.join(main_folder, rel)
        if path in paths:
            continue
        if os.path.isfile(path):
            paths.append(path)
        else:
            print("story-station: agents: the Skills cell of the role %s names %s, but %s is not a file of the "
                  "main folder; the role prompt does not name it" % (role, part, rel), file=sys.stderr)
    if not paths:
        return ""
    one = len(paths) == 1
    return ("3. Shared skills of your role: read %s before the first step of your work, and follow %s in the "
            "work of your role. This prompt and the hook come first, then your role files, then a shared skill. Do "
            "not do a step of a shared skill that this prompt, the hook or a role file does not permit. Put each "
            "difference in your report to the station." % (", ".join(paths), "its procedure" if one else "their procedures"))


def read_prompt(plugin_root):
    path = os.path.join(plugin_root, "references", "story-station", "role-prompt.md")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Stop("cannot read the role prompt %s: %s" % (path, e.strerror or e))


def fill(template, role_type, plugin_root, skills_line=""):
    # str.replace, not str.format: role texts hold braces such as {owner}.
    # {shared_skills} is 1 line of the template. With no line for the role, the template line goes away.
    out = template.replace("{shared_skills}\n", skills_line + "\n" if skills_line else "")
    for key, value in (("{role_type}", role_type), ("{role_class}", class_of(role_type)),
                       ("{role}", role_of(role_type)), ("{plugin_root}", os.path.abspath(plugin_root))):
        out = out.replace(key, value)
    return out


def agents(adlc, plugin_root, main_folder=None):
    try:
        with open(adlc, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Stop("cannot read the ADLC file %s: %s" % (adlc, getattr(e, "strerror", None) or e))
    rows = roles_table(text)
    if main_folder is not None:
        main_folder = os.path.realpath(main_folder)
    template = read_prompt(plugin_root)
    out = {}
    for role_type in ROLE_TYPES:
        role = role_of(role_type)
        model, cell = rows.get(role, ("", ""))
        line = shared_skills(cell, main_folder, role) if main_folder is not None else ""
        entry = {"description": DESCRIPTIONS[role], "prompt": fill(template, role_type, plugin_root, line)}
        if role_type in JUDGES:
            entry["tools"] = list(JUDGE_TOOLS)
        if model and model not in ("—", "-"):
            entry["model"] = model
        out[role_type] = entry
    return out


def load_object(value, what):
    try:
        data = json.loads(value)
    except (TypeError, ValueError) as e:
        raise Stop("%s is not valid JSON: %s" % (what, e))
    if not isinstance(data, dict):
        raise Stop("%s is not a JSON object" % what)
    return data


def has_hook(entries, command):
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("matcher") != "*":
            continue
        for hook in entry.get("hooks") or []:
            if isinstance(hook, dict) and hook.get("type") == "command" and hook.get("command") == command:
                return True
    return False


def settings(raw, story, plugin_root):
    data = load_object(raw, "--settings")
    if not story or not STORY_ID.fullmatch(story):
        raise Stop("bad story id (it must match ^[A-Za-z0-9][A-Za-z0-9_-]*$): %r" % story)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise Stop("--settings: hooks is not a JSON object")
    pre = hooks.setdefault("PreToolUse", [])
    if not isinstance(pre, list):
        raise Stop("--settings: hooks.PreToolUse is not a JSON list")
    env = data.setdefault("env", {})
    if not isinstance(env, dict):
        raise Stop("--settings: env is not a JSON object")
    command = hook_command(plugin_root)
    if not has_hook(pre, command):
        pre.append({"matcher": "*", "hooks": [{"type": "command", "command": command, "timeout": 60}]})
    env["SOFA_STORY_STATION"] = "1"
    env["SOFA_STORY"] = story
    return data


def rules_path(given):
    return given or os.environ.get("SOFA_STORY_STATION_RULES") or os.path.join(
        PLUGIN_ROOT, "references", "story-station-rules.json")


def check(raw_settings, raw_agents, rules_file):
    faults = []
    try:
        data = load_object(raw_settings, "--settings")
    except Stop as s:
        faults.append(str(s))
        data = None
    if data is not None:
        hooks = data.get("hooks")
        pre = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
        found = False
        if isinstance(pre, list):
            for entry in pre:
                if not isinstance(entry, dict) or entry.get("matcher") != "*":
                    continue
                for hook in entry.get("hooks") or []:
                    if (isinstance(hook, dict) and hook.get("type") == "command"
                            and HOOK_FILE in str(hook.get("command", ""))):
                        found = True
        if not found:
            faults.append("settings: no PreToolUse entry with matcher * that runs " + HOOK_FILE)
        env = data.get("env") if isinstance(data.get("env"), dict) else {}
        if env.get("SOFA_STORY_STATION") != "1":
            faults.append("settings: env.SOFA_STORY_STATION is not 1")
        story = env.get("SOFA_STORY")
        if not isinstance(story, str) or not STORY_ID.fullmatch(story):
            faults.append("settings: env.SOFA_STORY is missing or not a story id")
    try:
        agent_map = load_object(raw_agents, "--agents")
    except Stop as s:
        faults.append(str(s))
        agent_map = None
    sets = None
    try:
        with open(rules_file, encoding="utf-8") as f:
            rules = json.load(f)
        if not isinstance(rules, dict) or not isinstance(rules.get("sets"), dict):
            raise ValueError("no sets object")
        aliases = rules.get("aliases", {})
        if not isinstance(aliases, dict):
            raise ValueError("aliases is not an object")
        sets = rules["sets"]
    except (OSError, ValueError) as e:
        faults.append("rules file %s cannot be used: %s" % (rules_file, getattr(e, "strerror", None) or e))
    if agent_map is not None:
        for role_type in ROLE_TYPES:
            if not isinstance(agent_map.get(role_type), dict):
                faults.append("agents: no entry for " + role_type)
            elif sets is not None and not isinstance(sets.get(role_type), dict) and not (
                    isinstance(aliases.get(role_type), str) and isinstance(sets.get(aliases[role_type]), dict)):
                faults.append("rules: no rule set for " + role_type)
    return faults


def main(argv=None):
    p = argparse.ArgumentParser(prog="story-station")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("agents")
    a.add_argument("--adlc", required=True)
    a.add_argument("--main-folder")
    a.add_argument("--plugin-root", default=PLUGIN_ROOT)
    s = sub.add_parser("settings")
    s.add_argument("--settings", required=True)
    s.add_argument("--story", required=True)
    s.add_argument("--plugin-root", default=PLUGIN_ROOT)
    c = sub.add_parser("check")
    c.add_argument("--settings", required=True)
    c.add_argument("--agents", required=True)
    c.add_argument("--rules")
    ns = p.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if ns.cmd == "agents":
            print(json.dumps(agents(ns.adlc, ns.plugin_root, ns.main_folder)))
        elif ns.cmd == "settings":
            print(json.dumps(settings(ns.settings, ns.story, ns.plugin_root)))
        else:
            faults = check(ns.settings, ns.agents, rules_path(ns.rules))
            for fault in faults:
                print("story-station: check: " + fault, file=sys.stderr)
            return 1 if faults else 0
    except Stop as e:
        print("story-station: %s: %s" % (ns.cmd, e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
