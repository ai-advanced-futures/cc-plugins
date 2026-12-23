"""story-station: the start values of a story station session (ADR-0039, build contract section 6).

Usage: story-station agents --adlc <docs/adlc.md> [--main-folder <dir>] [--plugin-root <dir>]
       story-station settings --settings '<json>' --story <id> [--adlc <docs/adlc.md>] [--plugin-root <dir>]
       story-station check --settings '<json>' --agents '<json>' [--rules <file>] [--main-folder <dir>] [--plugin-root <dir>]
       story-station brief --adlc <docs/adlc.md> --main-folder <dir> [--write] [--plugin-root <dir>]

`agents`: prints the `--agents` JSON on 1 line, 1 entry for each of the 9 role types. A builder entry has no
`tools` key, so the role gets each tool and the hook limits it. A judge entry has the tools of the judge rule set.
`model` is the Model cell of the row of the role in the roles table of the ADLC file; with no row, no `model`.
With `--main-folder`, the prompt of a role also names the shared skills of the role (see `shared_skills`) and holds
the title of each rule of section 2 of the ADLC file, with the table of the rule files (see `rule_list`).
`settings`: prints the settings JSON with the hook entry in `hooks.PreToolUse` and the env values
`SOFA_STORY_STATION=1` and `SOFA_STORY=<id>`. Each other key stays. With `--adlc`, it also turns off the plugins of
the row `Story station plugins off` and the memory, and makes the skill listing small: see `lean`.
`check`: exit 0 only when the settings hold the hook entry and both env values, and the agents JSON has each of the
9 role types with a rule set in the rules file. The rules file is `--rules`, else the variable
`SOFA_STORY_STATION_RULES`, else `<plugin root>/references/story-station-rules.json`. It also refuses an agents JSON
that is too long for 1 argument. With `--main-folder`, it refuses a row `Story station plugins off` that turns off a
plugin that a story role needs: see `plugin_faults`.
`brief`: prints the station brief, the parts of the ADLC file that each session of the team gets in its start prompt in
place of the full file: see `Brief`. With `--write` it also writes the folder `<main folder>/.sofa/briefs/<hash>`.

Exit 0: done. Exit 1: `check` found a fault (1 line on stderr for each fault), or `brief --write` cannot use the folder.
Exit 2: bad input (1 line on stderr). Exit 3: `brief` cannot make a station brief from this ADLC file (1 line on stderr).
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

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


# The limits of the station brief, in characters.
RULE_FULL = 1000   # a rule of at most this length is in the brief in full
ROW_FULL = 600     # a row of section 1 of at most this length is in the brief in full
SECTION_FULL = 400  # a section of at most this length is in the brief in full
TITLE_SHORT = 60   # a title that is shorter gets the next sentence of the rule too
TITLE_LONG = 160   # the longest title, with its ` ...`
# The `--agents` value, in bytes. Linux permits 131,072 bytes for 1 argument.
AGENTS_LIST = 120000  # above it, the role prompts name `rules.md` in place of the titles
AGENTS_LIMIT = 125000  # above it, `check` gives a fault

# The rule files of a split ADLC file: 1 file for each action, with the full text of the rules of that action. Section 2
# then has 1 line for each rule, and a table that gives the file of each action.
RULES_FOLDER = "docs/adlc/rules"
RULE_FILE = re.compile(r"`%s/([A-Za-z0-9._-]+\.md)`" % re.escape(RULES_FOLDER))
ROLE_ROW = re.compile(r"\| [^|]*\(([a-z-]+(?:, [a-z-]+)*)\) *\|")  # a row of that table that is only for these roles
LAST_CELL = re.compile(r"(`[^`]+\.md`) *\|$")  # the file of a row of that table
CHOICE = re.compile(r"^\{if ([a-z ]+)\}(.*\n?)", re.M)

PLUGINS_ROW = "Story station plugins off"
PLUGIN_NAME = re.compile(r"[A-Za-z0-9._-]+@[A-Za-z0-9._-]+")


class Stop(Exception):
    """Bad input: exit 2."""


class NoBrief(Exception):
    """The ADLC file has not the form that a station brief needs: exit 3."""


class BadFolder(Exception):
    """The folder of the station brief cannot be used: exit 1."""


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


def shared_entries(cell):
    """Yield (entry, name) of each entry of a Skills cell, with no note in parentheses. The name is None for an entry
    that is not `skills/<name>`."""
    for part in cell.split(","):
        part = re.sub(r"\s*\(.*\)\s*$", "", part.strip())
        found = SHARED_SKILL.fullmatch(part)
        yield part, found.group(1) if found else None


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
    for part, name in shared_entries(cell):
        if not name:
            if part.startswith("skills/"):
                print("story-station: agents: the Skills cell of the role %s names %s, which is not skills/<name> "
                      "with a-z, 0-9 and -; the role prompt does not name it" % (role, part), file=sys.stderr)
            continue
        rel = os.path.join("skills", name, "SKILL.md")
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


def read_text(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Stop("cannot read %s %s: %s" % (what, path, getattr(e, "strerror", None) or e))


def story_text(plugin_root, name):
    return read_text(os.path.join(plugin_root, "references", "story-station", name),
                     "the role prompt" if name == "role-prompt.md" else "the text")


def open_lines(lines):
    """Yield (index, line) of each line that is not in a code block (``` or ~~~)."""
    fence = ""
    for i, line in enumerate(lines):
        mark = re.match(r" *(`{3,}(?=[^`]*$)|~{3,})(.*)", line)
        if fence:
            if mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
                fence = ""
        elif mark:
            fence = mark.group(1)
        else:
            yield i, line


def section_lines(text, number):
    """Yield each line of the section NUMBER of an ADLC file that is not in a code block."""
    inside = False
    for _, line in open_lines(text.split("\n")):
        if line.startswith("## "):
            inside = line.startswith("## %d. " % number)
        if inside:
            yield line


def blocks_of(plain, start, first, end):
    """[(first line, end)] of each block of PLAIN ({index: line}) that starts with a line that matches START."""
    starts = [i for i in range(first, end) if re.match(start, plain.get(i, ""))]
    return list(zip(starts, starts[1:] + [end]))


def rule_files(text):
    """The path of each rule file that section 2 of an ADLC file names. A file that is not split names none."""
    names = [name for line in section_lines(text, 2) for name in RULE_FILE.findall(line)]
    return ["%s/%s" % (RULES_FOLDER, name) for name in dict.fromkeys(names)]


def rule_title(text):
    """The title of a rule: its first sentence, and the next ones while it is shorter than TITLE_SHORT. A colon or a
    semicolon also ends a sentence. A longer title is cut at a word, so it has at most TITLE_LONG characters."""
    parts = re.split(r"(?<=[.:;])\s", " ".join(text.split()))[1:]
    title = parts.pop(0) if parts else ""
    while parts and len(title) < TITLE_SHORT:
        title += " " + parts.pop(0)
    return title if len(title) <= TITLE_LONG else title[:TITLE_LONG - 3].rsplit(" ", 1)[0][:TITLE_LONG - 4] + " ..."


def is_folder(path):
    """False when nothing is at PATH. A link or a file there raises BadFolder, as the claims folder of dispatch.sh does."""
    if not os.path.lexists(path):
        return False
    if os.path.islink(path) or not os.path.isdir(path):
        raise BadFolder("%s is a link or a file, not a folder: remove it, then start again" % path)
    return True


def chosen(text, names):
    """TEXT, with each line that starts with a mark `{if <name>}` only when the name is in NAMES, and with no mark."""
    return CHOICE.sub(lambda mark: mark.group(2) if mark.group(1) in names else "", text)


def bare(text):
    """TEXT with the name of a rule file with no folder, because the table of the rule files gives the folder 1 time."""
    return RULE_FILE.sub(r"`\1`", text)


class Brief:
    """The station brief of 1 ADLC file (PLAN-FEATURE-111).

    A session of the team gets the brief in its start prompt in place of the read of the full file. Each rule of section 2
    is in the brief: a rule of at most RULE_FULL characters in full, a longer rule as its title. No code and no person
    picks the rules, so a new rule is in the brief with no change here.
    A split ADLC file has 1 line for each rule, the full text in the files of RULES_FOLDER, and a table that gives the file
    of each action. The brief then gives the folder of these files 1 time, at the table, and names each file with no folder.
    The start copies no rule file: a session reads the file of the main folder just before the action, so it gets the text
    of today. A rule file that section 2 names and that is not there raises NoBrief, because a rule would have no text.
    `files` holds the folder of the brief: the brief, the title list, 1 file for each rule, and 1 file for each other
    section. A row of section 1 that is longer than ROW_FULL is only a pointer to its file, and a section of at most
    SECTION_FULL characters is in the brief in full. The name of the folder is a hash of each input, so a folder never
    changes after it is written, and a live session keeps its own version.
    A file with no sections 1 to 5, with no rule, or with 1 number 2 times raises NoBrief. A heading or a numbered line
    inside a code block does not count.
    """

    def __init__(self, text, main_folder, plugin_root):
        head, role_list = (story_text(plugin_root, n) for n in ("brief-head.md", "role-rules.md"))
        code = read_text(os.path.realpath(__file__), "the script")
        inputs = "".join(hashlib.sha256(x.encode("utf-8")).hexdigest() for x in (text, code, head, role_list))
        name = hashlib.sha256(inputs.encode("ascii")).hexdigest()[:12]
        self.main_folder = os.path.realpath(main_folder)
        self.folder = os.path.join(self.main_folder, ".sofa", "briefs", name)
        self.lines = text.split("\n")
        self.plain = dict(open_lines(self.lines))  # {index: line} of each line that is not in a code block
        self.sections, others = self.find_sections()
        self.roles = set(roles_table(text))
        places = blocks_of(self.plain, r"\d+\. ", *self.sections[2])
        if not places:
            raise NoBrief("section 2 has no rule (a line `<number>. <text>`)")
        split = self.is_split(text)
        self.table, intro = self.find_table(places[0][0], split)
        name_of = bare if self.table else str
        self.titles, self.rules, rules, self.files = [], [], [], {}  # the titles and the rules, both as the brief names files
        on, on_roles = {"rule files"} if split else set(), {"rule files"} if self.table else set()
        for first, end in places:
            rule = "\n".join(self.lines[first:end]).rstrip()
            number = int(rule.split(".", 1)[0])
            if "rule-%d.md" % number in self.files:
                raise NoBrief("section 2 has the rule number %d 2 times" % number)
            self.files["rule-%d.md" % number] = rule + "\n"
            title = rule_title(name_of(rule))
            self.titles.append("%d. %s" % (number, title))
            self.rules.append(name_of(rule))
            if not RULE_FILE.search(rule) and self.titles[-1] != " ".join(rule.split()):
                on_roles.add("cut titles")
            if len(rule) > RULE_FULL:
                on.add("long rules")
                rule = "%d. [long rule] %s" % (number, title)
            rules.append(rule)
        self.files.update(("section-%d.md" % number, self.section(number) + "\n") for number in self.sections if number != 2)
        short = [number for number, _ in others if number and len(self.section(number)) <= SECTION_FULL]
        parts = [chosen(head, on).replace("{folder}", self.folder), self.values(), intro, "\n".join(rules)]
        parts += [self.section(number) for number in [5] + short]
        rest = ["- " + title + ("" if number else " (only in `docs/adlc.md`)") for number, title in others if number not in short]
        if rest:
            parts.append("These parts of `docs/adlc.md` are not in this brief. When a text names one of them, read `%s`:\n%s"
                         % (os.path.join(self.folder, "section-<number>.md"), "\n".join(rest)))
        self.text = "\n\n".join(name_of(part).rstrip() for part in parts) + "\n"
        self.files.update({"brief.md": self.text, "rules.md": "\n".join(self.titles) + "\n"})
        self.list_text = chosen(role_list, on_roles)

    def find_sections(self):
        """({number: (first line, end)} of the sections, [(number or None, heading)] of each part but 1, 2 and 5)."""
        sections, others = {}, []
        for i, end in blocks_of(self.plain, "## ", 0, len(self.lines)):
            found = re.match(r"## (\d+)\. ", self.lines[i])
            number = int(found.group(1)) if found else None
            if number in sections:
                raise NoBrief("section %d occurs 2 times" % number)
            if found:
                sections[number] = (i, end)
            if number not in (1, 2, 5):
                others.append((number, self.lines[i][3:]))
        for number in range(1, 6):
            if number not in sections:
                raise NoBrief("it has no section %d (a line `## %d. <name>`)" % (number, number))
        return sections, others

    def section(self, number):
        first, end = self.sections[number]
        return "\n".join(self.lines[first:end]).rstrip()

    def is_split(self, text):
        """True when section 2 names rule files. Each one must be a file of the main folder."""
        names = rule_files(text)
        for name in names:
            if not os.path.isfile(os.path.join(self.main_folder, name)):
                raise NoBrief("section 2 names `%s`, and that is not a file of the main folder" % name)
        return bool(names)

    def find_table(self, first_rule, split):
        """(the lines of the table of the rule files, the text of section 2 before its first rule). The table starts with
        the line of its folder, also in the text. A file that is not SPLIT has no such table: ([], the text)."""
        first = self.sections[2][0]
        rows = [i for i in range(first, first_rule) if self.plain.get(i, "").startswith("|")]
        intro = self.lines[first:first_rule]
        if not split or not rows:
            return [], "\n".join(intro)
        folder = ["The files of this table are in `%s/`." % os.path.join(self.main_folder, RULES_FOLDER), ""]
        intro[rows[0] - first:rows[0] - first] = folder
        return folder + [bare(self.lines[i]) for i in rows], "\n".join(intro)

    def values(self):
        """Section 1, with a pointer in the place of each long row. Each other text is there in full, because a team can write
        a limit in any paragraph, and no session of the team reads the file itself at start."""
        out = self.lines[slice(*self.sections[1])]
        for i, line in enumerate(out, self.sections[1][0]):
            if len(line) > ROW_FULL and self.plain.get(i, "").startswith("|"):
                pointer = "|%s| [long row] Read `%s`. |" % (line.split("|")[1], os.path.join(self.folder, "section-1.md"))
                out[i - self.sections[1][0]] = pointer
        return "\n".join(out)

    def rule_list(self, role, short=False):
        """The section of the prompt of ROLE with the title of each rule, and with the table of the rule files. A row of the
        table that ends with role names in parentheses is only in the prompt of these roles. A row also gets the numbers of
        the rules of its file, and the parentheses at the end of these titles then do not name the file again: 9 prompts
        repeat each title, and their size has a limit. SHORT names the file `rules.md` in place of the titles, for a list
        that makes the `--agents` value too long."""
        titles, rows, ends = self.titles, [], ["", "", " Its rules |", "---|"]  # the ends of the lines before the first row
        for i, row in enumerate(self.table):
            only, file, numbers = ROLE_ROW.match(row), LAST_CELL.search(row), []
            names = set(only.group(1).split(", ")) if only else set()
            if names and names <= self.roles and role not in names:
                continue
            if file:
                numbers = [title.split(".", 1)[0] for title, rule in zip(self.titles, self.rules) if file.group(1) in rule]
                again = re.compile(r" \(%s\)|, (?:and )?%s(?=\))" % ((re.escape(file.group(1)),) * 2))
                titles = [again.sub("", title) for title in titles]
            rows.append(row + (ends[i] if i < len(ends) else " %s |" % (", ".join(numbers) or "none")))
        if short:
            titles = ["Read `%s` first: it has the title of each rule." % os.path.join(self.folder, "rules.md")]
        text = self.list_text.replace("{folder}", self.folder).replace("{table}", "\n".join(rows))
        return text.replace("{rules}", "\n".join(titles)).rstrip() + "\n"

    def same(self):
        """True when the folder is there with each file. A folder that is there with another file raises BadFolder."""
        if not is_folder(self.folder):
            return False
        for name, text in self.files.items():
            path = os.path.join(self.folder, name)
            try:
                with open(path, "rb") as f:
                    good = not os.path.islink(path) and f.read() == text.encode("utf-8")
            except OSError:
                good = False
            if not good:
                raise BadFolder("%s is not the file that the start code wrote: remove the folder %s, then start again"
                                % (path, self.folder))
        return True

    def write(self):
        """Write the folder 1 time, with a temporary folder next to it and a rename, so no half folder is there."""
        briefs = os.path.dirname(self.folder)
        temporary = None
        try:
            for path in (os.path.dirname(briefs), briefs):
                if not is_folder(path):
                    os.mkdir(path, 0o700)
            if self.same():
                return
            temporary = tempfile.mkdtemp(prefix=".%s." % os.path.basename(self.folder), dir=briefs)  # mode 0700
            for name, text in self.files.items():
                with open(os.path.join(temporary, name), "wb") as f:
                    f.write(text.encode("utf-8"))
            try:
                os.rename(temporary, self.folder)
                temporary = None
            except OSError:
                if not self.same():  # another start wrote the same folder first
                    raise
        except OSError as e:
            raise BadFolder("cannot write %s: %s" % (self.folder, e.strerror or e))
        finally:
            if temporary:
                shutil.rmtree(temporary, ignore_errors=True)


def fill(template, role_type, plugin_root, skills_line="", rules=""):
    # str.replace, not str.format: role texts hold braces such as {owner}.
    # {shared_skills} and {adlc_rules} are 1 line of the template each. With no text for one, its line goes away.
    # {adlc_rules} is the last replacement, because the title of a rule can hold a text such as {role}.
    out = template.replace("{shared_skills}\n", skills_line + "\n" if skills_line else "")
    for key, value in (("{role_type}", role_type), ("{role_class}", class_of(role_type)),
                       ("{role}", role_of(role_type)), ("{plugin_root}", os.path.abspath(plugin_root))):
        out = out.replace(key, value)
    return out.replace("{adlc_rules}\n", rules + "\n" if rules else "")


def read_adlc(path):
    return read_text(path, "the ADLC file")


def agents(adlc, plugin_root, main_folder=None):
    """The `--agents` object. With a main folder, each prompt also holds the titles of the team rules. When they make
    the value longer than AGENTS_LIST, each prompt names the file of the titles. With no station brief, no prompt has them."""
    text = read_adlc(adlc)
    brief = None
    if main_folder is not None:
        main_folder = os.path.realpath(main_folder)
        try:
            brief = Brief(text, main_folder, plugin_root)
        except NoBrief:
            pass  # `brief` gives the cause, and the start prints it
    rules = {role_type: brief.rule_list(role_of(role_type)) if brief else "" for role_type in ROLE_TYPES}
    out = agent_map(text, plugin_root, main_folder, rules)
    if brief and len(json.dumps(out)) > AGENTS_LIST:
        for role_type, entry in out.items():
            entry["prompt"] = entry["prompt"].replace(rules[role_type], brief.rule_list(role_of(role_type), short=True))
    return out


CLASS_SECTIONS = {"builder": "## A builder", "judge": "## A judge"}


def class_templates(template):
    """{class: the role prompt with only the section of that class} (D-13081). Each other `## ` section is common.
    A class section that is missing, given 2 times or empty stops the command, so that no prompt loses its rules."""
    parts = re.split(r"(?m)^(?=## )", template)
    heads = [part.split("\n", 1)[0].rstrip() for part in parts]
    for heading in CLASS_SECTIONS.values():
        found = [part for part, head in zip(parts, heads) if head == heading]
        if len(found) != 1 or not found[0].split("\n", 1)[-1].strip():
            raise Stop("the role prompt must have 1 section `%s` with text, and it has %d: correct "
                       "references/story-station/role-prompt.md" % (heading, len(found)))
    return {cls: "".join(part for part, head in zip(parts, heads)
                         if head not in CLASS_SECTIONS.values() or head == heading)
            for cls, heading in CLASS_SECTIONS.items()}


def agent_map(text, plugin_root, main_folder, rules):
    rows = roles_table(text)
    templates = class_templates(story_text(plugin_root, "role-prompt.md"))
    out = {}
    for role_type in ROLE_TYPES:
        role = role_of(role_type)
        model, cell = rows.get(role, ("", ""))
        line = shared_skills(cell, main_folder, role) if main_folder is not None else ""
        prompt = fill(templates[class_of(role_type)], role_type, plugin_root, line, rules[role_type])
        entry = {"description": DESCRIPTIONS[role], "prompt": prompt}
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


def plugins_off(text):
    """The plugins of the row `Story station plugins off` of section 1. `none`, an empty value and no row give no plugin.
    The value ends at the first ` (`, as in the other rows."""
    for line in section_lines(text, 1):
        cells = [c.strip() for c in line.split("|")]
        if len(cells) > 3 and not cells[0] and cells[1] == PLUGINS_ROW:
            value = re.split(r"(?:^|\s)\(", cells[2].replace("`", ""), maxsplit=1)[0].strip()
            names = [] if value == "none" else [n.strip() for n in value.split(",") if n.strip()]
            for name in names:
                if not PLUGIN_NAME.fullmatch(name):
                    raise Stop("the row `%s` of the ADLC file has %r: write each plugin as <plugin>@<marketplace>, or write "
                               "none" % (PLUGINS_ROW, name))
            return names
    return []


def lean(data, text):
    """Add the values of a lean start to the settings: the plugins of the row off, no memory, a small skill listing.

    The listing then shows most skills only by name, and a skill still loads by its name. A plugin that is not in the
    row stays on, so a new plugin that a role needs is never off with no message.
    """
    names = plugins_off(text)
    if names:
        plugins = data.setdefault("enabledPlugins", {})
        if not isinstance(plugins, dict):
            raise Stop("--settings: enabledPlugins is not a JSON object")
        plugins.update((name, False) for name in names)
    data["autoMemoryEnabled"] = False
    data["skillListingBudgetFraction"] = 0.002


def role_files(text, plugin_root, main_folder):
    """The files that tell a story station and its roles what to do: the role files of the plugin and of the
    repository, the role prompt, and the shared skills of the row of each role."""
    rows = roles_table(text)
    paths = [os.path.join(plugin_root, "references", "story-station", "role-prompt.md")]
    for role in ["story-station"] + [role_of(t) for t in ROLE_TYPES]:
        paths += [os.path.join(plugin_root, "references", "roles", role + ".md"),
                  os.path.join(main_folder, "docs", "adlc", "roles", role + ".md")]
        paths += [os.path.join(main_folder, "skills", name, "SKILL.md")
                  for _, name in shared_entries(rows.get(role, ("", ""))[1]) if name]
    return [p for p in dict.fromkeys(paths) if os.path.isfile(p)]


def plugin_faults(main_folder, plugin_root):
    """1 fault for each plugin of the row that a story needs: `sofa`, or a plugin that a file of `role_files` uses. A use
    is `<plugin>:<skill>`, also with a `/` before it."""
    try:
        text = read_adlc(os.path.join(main_folder, "docs", "adlc.md"))
        names = plugins_off(text)
        texts = {p: read_text(p, "the role text") for p in role_files(text, plugin_root, main_folder)} if names else {}
    except Stop as s:
        return [str(s)]
    faults = []
    for name in names:
        plugin = name.split("@")[0]
        start = "the row `%s` of docs/adlc.md turns off %s, but " % (PLUGINS_ROW, name)
        end = ": take the plugin out of the row"
        if plugin == "sofa":
            faults.append(start + "a story station is a part of sofa" + end)
            continue
        use = re.compile(r"(?<![A-Za-z0-9_.:@/-])/?%s:[a-z0-9][a-z0-9_-]*" % re.escape(plugin))
        for path, content in texts.items():
            found = use.search(content)
            if found:
                faults.append(start + "%s uses %s" % (path, found.group(0)) + end)
                break  # 1 use is enough for the person who changes the row
    return faults


def settings(raw, story, plugin_root, adlc=None):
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
    if adlc is not None:
        lean(data, read_adlc(adlc))
    return data


def rules_path(given):
    return given or os.environ.get("SOFA_STORY_STATION_RULES") or os.path.join(
        PLUGIN_ROOT, "references", "story-station-rules.json")


def check(raw_settings, raw_agents, rules_file, main_folder=None, plugin_root=PLUGIN_ROOT):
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
    size = len(os.fsencode(raw_agents))
    if size > AGENTS_LIMIT:
        faults.append("agents: the value has %d bytes, and the limit is %d: make the Skills cells of the roles table "
                      "shorter" % (size, AGENTS_LIMIT))
    if main_folder is not None:
        faults += plugin_faults(os.path.realpath(main_folder), plugin_root)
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
    s.add_argument("--adlc")
    s.add_argument("--plugin-root", default=PLUGIN_ROOT)
    c = sub.add_parser("check")
    c.add_argument("--settings", required=True)
    c.add_argument("--agents", required=True)
    c.add_argument("--rules")
    c.add_argument("--main-folder")
    c.add_argument("--plugin-root", default=PLUGIN_ROOT)
    b = sub.add_parser("brief")
    b.add_argument("--adlc", required=True)
    b.add_argument("--main-folder", required=True)
    b.add_argument("--write", action="store_true")
    b.add_argument("--plugin-root", default=PLUGIN_ROOT)
    ns = p.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if ns.cmd == "agents":
            print(json.dumps(agents(ns.adlc, ns.plugin_root, ns.main_folder)))
        elif ns.cmd == "settings":
            print(json.dumps(settings(ns.settings, ns.story, ns.plugin_root, ns.adlc)))
        elif ns.cmd == "brief":
            brief = Brief(read_adlc(ns.adlc), ns.main_folder, ns.plugin_root)
            if ns.write:
                brief.write()
            sys.stdout.buffer.write(brief.text.encode("utf-8"))
        else:
            faults = check(ns.settings, ns.agents, rules_path(ns.rules), ns.main_folder, ns.plugin_root)
            for fault in faults:
                print("story-station: check: " + fault, file=sys.stderr)
            return 1 if faults else 0
    except Stop as e:
        print("story-station: %s: %s" % (ns.cmd, e), file=sys.stderr)
        return 2
    except BadFolder as e:
        print("story-station: brief: %s" % e, file=sys.stderr)
        return 1
    except NoBrief as e:
        print("story-station: brief: no station brief from %s: %s" % (ns.adlc, e), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
