#!/usr/bin/env python3
"""Move the full text of the rules of an installed docs/adlc.md into the files of docs/adlc/rules/.

usage: python3 sofa_rules_split.py --repo <worktree>

The migration step `rules-in-files` runs it. Each rule and each part that `templates/rules/` has moves into the file of the
same name, with the words and the number of the repository. In its place goes the short line of `templates/ADLC.md`. The
script prints the numbers of the rules that moved with other words than the template has, because the short line can then give
another limit than the rule. A rule or a part with no place in `templates/rules/` stays as it is, and the script prints the
numbers of these rules, but not of the rules that the template also keeps in full. No other text changes, except the lines of
CHANGED. A file whose section 2 names `docs/adlc/rules/` is already split, and nothing changes then. The same is true for a file
with no text of `templates/rules/`.
`sofa-migration-check` uses `written` and CHANGED to know the lines that this script writes.

Exit 0: done, or nothing to do. Exit 2: usage, a file that cannot be read or split, or a rule file that is already there.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from story_station import blocks_of, open_lines, rule_files

ADLC, FOLDER = "docs/adlc.md", "docs/adlc/rules/"
TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
# Each part of `templates/rules/` that is not a rule: its section of docs/adlc.md, and what moves. "part" is a subsection,
# "section" is all the text of the section, and "paragraphs" is each paragraph that starts as a paragraph of the template.
# A part that is not here came after the split: its own step adds it.
PARTS = {
    "Plan workspace": (1, "paragraphs"),
    "The columns of the roles table (section 3)": (3, "paragraphs"),
    "Feature flow": (4, "part"), "Release flow": (4, "part"), "Decision flow": (4, "part"), "Side flows": (4, "part"),
    "ADR finding flow": (4, "part"), "Ask the Rule": (4, "part"),
    "HITL card (section 7)": (7, "section"), "Start commands (section 8)": (8, "section"),
}
# Each line that the split changes, and the start of the new line. A line with other words stays. A subsection that moves gets
# a heading of 1 level less.
CHANGED = {
    'Every session loads the `sofa:station` skill, reads this file on `main`, then its role files (section 3, "Role files").':
        "Every session loads the `sofa:station` skill",
    "The retro session is the only owner of this file, of `docs/adlc/roles/` and of `docs/adlc/colours.md`.":
        "The retro session is the only owner of this file",
    "The rules that are the same for all roles are in the `sofa:station` skill, which every session loads at start. "
    "Rules that are only in this file:": "The rules that are the same for all roles",
    "| `docs/adlc.md`, `docs/adlc/roles/`, `docs/adlc/colours.md` | retro |": "| `docs/adlc.md`, `docs/adlc/rules/`",
    "2. Change only `docs/adlc.md`, the files in `docs/adlc/roles/` and `docs/adlc/colours.md`.":
        "2. Change only `docs/adlc.md`",
    "| `RELOAD` | `docs/adlc.md` or a role file changed. Read them again |": "| `RELOAD` | `docs/adlc.md`, a rule file",
    **{f"### {heading}": f"## {heading}" for heading, (_, what) in PARTS.items() if what == "part"},
}
TABLE = "Each line of the list below"  # the start of the text above the table of the rule files
NUMBERS = r"\d+(?:, \d+)*(?: and \d+)?"


class Bad(Exception):
    """A usage error, or a file that cannot be read or split (exit 2)."""


class Doc:
    """The lines of a team definition, with the place of its sections, subsections, rules and paragraphs. A place is
    (first line, end). A line of a code block starts none of them."""

    def __init__(self, text):
        self.lines = text.split("\n")
        self.open = dict(open_lines(self.lines))
        self.sections = {}
        for first, end in blocks_of(self.open, r"## ", 0, len(self.lines)):
            number = re.match(r"## (\d+)\. ", self.lines[first])
            if number:
                self.sections[int(number[1])] = (first + 1, end)
        self.rules = [(int(self.lines[a].split(".")[0]), a, self.last(a, b))
                      for a, b in blocks_of(self.open, r"\d+\. |### ", *self.sections.get(2, (0, 0))) if self.lines[a][0] != "#"]
        if not self.rules:
            raise Bad(f"section 2 of {ADLC} has no rule (a line `<number>. <text>`)")

    def part(self, number, name):
        """The place of the subsection `### NAME` of a section, or None."""
        found = blocks_of(self.open, r"### ", *self.sections.get(number, (0, 0)))
        return next((block for block in found if self.lines[block[0]] == f"### {name}"), None)

    def paragraphs(self, first, end):
        """The place of each paragraph, with the empty lines after it."""
        edges = [i for i in range(first, end)
                 if self.lines[i].strip() and (i == first or not self.open.get(i - 1, "x").strip())]
        return list(zip(edges, edges[1:] + [end]))

    def last(self, first, end):
        """END without the empty lines before it."""
        while end > first and not self.lines[end - 1].strip():
            end -= 1
        return end

    def text(self, first, end):
        return "\n".join(self.lines[first:self.last(first, end)]).lstrip("\n")


def parts_of(page):
    """[(heading, text)] of the parts of a rule file."""
    parts = [part.partition("\n") for part in re.split(r"(?m)^## ", page)[1:]]
    return [(heading, text.strip("\n")) for heading, _, text in parts]


def no_line(files):
    """[(path, heading)] of each rule in the rule files of FILES {path: text} that has no line in section 2, or more than 1. The
    line has the number of the rule and names its file. A session sees only the line at start, so it does not know the rule."""
    rules = [(path, heading) for path, page in files.items() if path != ADLC for heading, _ in parts_of(page) if heading.startswith("Rule ")]
    if not rules:
        return []
    doc = Doc(files[ADLC])
    lines = [(f"Rule {number}", doc.text(first, end)) for number, first, end in doc.rules]
    return [(path, heading) for path, heading in rules if sum(heading == rule and path in line for rule, line in lines) != 1]


def read_template():
    """(the text of templates/ADLC.md, {name: text} of templates/rules)."""
    pages = {path.name: path.read_text(encoding="utf-8") for path in sorted((TEMPLATES / "rules").glob("*.md"))}
    return (TEMPLATES / "ADLC.md").read_text(encoding="utf-8"), pages


def line_of(lines, text, start=False):
    """The line of LINES that has TEXT (with START: that starts with TEXT). These are lines of the template, so a template with
    other words needs a change of this script, and no such line is an error."""
    found = next((line for line in lines if (line.startswith(text) if start else text in line)), None)
    if found is None:
        raise Bad(f"templates/ADLC.md of the plugin has no line with the text: {text}")
    return found


def intro(base):
    """The lines of the template between the heading of section 2 and the first rule."""
    return base.lines[base.sections[2][0]:base.rules[0][1]]


def head_of(page, numbers):
    """The text above the first part of a rule file, with the NUMBERS of the rules of the repository in it."""
    words = [str(number) for number in sorted(numbers)]
    text = "rules " + ", ".join(words[:-1]) + " and " + words[-1] if words[1:] else "rule " + "".join(words)
    return re.sub(rf"rules? {NUMBERS} of section 2( and (?:of )?)?",
                  lambda found: f"{text} of section 2{found[1] or ''}" if numbers else "", page[:page.index("\n## ") + 1])


def shape(line):
    """A line with `#` for its rule numbers, because a repository has its own numbers. Each other number stays."""
    return re.sub(rf"^\d+(?=\. )|\b([Rr])ules? {NUMBERS}", lambda found: f"{found[1]}ule #" if found[1] else "#", line)


def written(template, pages):
    """The lines that a split writes, as `shape` gives them."""
    base = Doc(template)
    lines = [line for line in base.lines if FOLDER in line or line.startswith(tuple(CHANGED.values()))] + intro(base)
    for page in pages.values():
        heads = head_of(page, [1]) + head_of(page, [])  # a repository can have none of the rules of the file
        lines += heads.splitlines() + [f"## {heading}" for heading, _ in parts_of(page)]
    return {shape(line) for line in lines if line.strip()}


def title_of(rule):
    """The title of the text of a rule: its first sentence, or the words before a colon."""
    return re.split(r"[.:](?:\s|$)", rule.split(". ", 1)[1], maxsplit=1)[0]


def own_rules(doc, base, pages):
    """{`Rule <n>` of the template: (number, first line, end, short line) of the same rule in DOC}. A rule moves when 1 rule
    of DOC starts with its title, and when DOC has each rule that its short line names."""
    places, own = {}, {}
    for heading, text in (part for page in pages.values() for part in parts_of(page) if part[0].startswith("Rule ")):
        same = [rule for rule in doc.rules if doc.lines[rule[1]].split(". ", 1)[1].startswith(title_of(text))]
        if len(same) == 1:
            places[heading] = same[0]
    for heading, (number, first, end) in places.items():
        line = next(base.lines[a] for n, a, _ in base.rules if heading == f"Rule {n}")
        if all(f"Rule {n}" in places for n in re.findall(r"\brule (\d+)", line)):
            line = re.sub(r"\brule (\d+)", lambda found: f"rule {places['Rule ' + found[1]][0]}", line)
            own[heading] = (number, first, end, re.sub(r"^\d+", str(number), line))
    return own


def places_of(doc, heading, content):
    """The place of each piece of text of DOC that is the part HEADING of a rule file."""
    number, what = PARTS[heading]
    part = doc.part(number, heading)
    if what == "part":
        return [part] if part else []
    found = doc.paragraphs(*(part or doc.sections.get(number, (0, 0))))
    if what == "section":
        return [(found[0][0], found[-1][1])] if found else []
    # The label of a paragraph (`Tiers: `), or its first 4 words.
    labels = [re.match(r"[A-Z][a-z]*(?: [a-z]+)?: ", text) for text in content.split("\n\n")]
    begins = tuple(label[0] if label else " ".join(text.split()[:4]) for label, text in zip(labels, content.split("\n\n")))
    return [block for block in found if doc.lines[block[0]].startswith(begins)]


def split(text, template, pages):
    """{path: text} of the split file: docs/adlc.md, and each rule file that gets text."""
    doc, base = Doc(text), Doc(template)
    own, edits, made = own_rules(doc, base, pages), [], {}
    for name, page in pages.items():
        moved, numbers = [], []
        for heading, content in parts_of(page):
            if heading in own:
                number, first, end, line = own[heading]
                edits.append((first, end, [line]))
                moved.append((f"Rule {number}", doc.text(first, end)))
                numbers.append(number)
            elif heading in PARTS:
                number, what = PARTS[heading]
                found, gives = places_of(doc, heading, content), []
                if what != "part":  # the line of this section of the template that names the rule file
                    gives = [line_of(base.lines[slice(*base.sections[number])], FOLDER + name), ""]
                edits += [(first, end, [] if i else gives) for i, (first, end) in enumerate(found)]
                if found:
                    moved.append((heading, "\n\n".join(doc.text(first + (what == "part"), end) for first, end in found)))
        if moved:
            made[FOLDER + name] = head_of(page, numbers) + "\n".join(f"## {heading}\n\n{text}\n" for heading, text in moved)

    # Section 4: the line of each rule file of the flows, above the subsections that stay.
    flows = [line for line in base.lines[slice(*base.sections[4])] if any(path in line for path in made)]
    if flows:
        edits.append((doc.sections[4][0], doc.sections[4][0], ["", *flows]))
    # Section 2: the table of the rule files, above the first rule.
    table = [line for line in intro(base) if FOLDER not in line or any(path in line for path in made)]
    table = table[table.index(line_of(table, TABLE, start=True)):]
    edits.append((doc.rules[0][1], doc.rules[0][1], table))

    news = {old: line_of(base.lines, start, start=True) for old, start in CHANGED.items() if old in doc.lines and old[0] != "#"}
    lines = [news.get(line, line) for line in doc.lines]
    for first, end, new in sorted(edits, key=lambda edit: edit[:2], reverse=True):
        lines[first:end] = new
    made = {ADLC: "\n".join(lines), **made}
    lost = Counter(doc.lines) - Counter(line for page in made.values() for line in page.split("\n"))
    lost = [line for line in lost if line.strip() and line not in CHANGED]
    if lost:
        raise Bad(f"the split would lose this line: {lost[0]}")
    return made


def reworded_rules(made, pages):
    """The numbers of the rules of MADE that moved, and that have other words than the rule of the template with the same title.
    The line of such a rule in section 2 is the line of the template, so it can give another limit than the rule."""
    def words(rule):
        return [shape(line) for line in rule.split("\n")]

    known = [text for page in pages.values() for heading, text in parts_of(page) if heading.startswith("Rule ")]
    moved = [(heading, text) for path, page in made.items() if path != ADLC for heading, text in parts_of(page) if heading.startswith("Rule ")]
    return [int(heading.split()[1]) for heading, text in moved if words(text) not in map(words, known)]


def full_rules(text, template):
    """The numbers of the rules of TEXT that name no rule file, without the rules that the template also keeps in full."""
    full = [[(number, page.text(first, end)) for number, first, end in page.rules if FOLDER not in page.text(first, end)]
            for page in (Doc(text), Doc(template))]
    known = tuple(title_of(rule) for _, rule in full[1])
    return [number for number, rule in full[0] if not rule.split(". ", 1)[1].startswith(known)]


def write(repo, made):
    """Write each file, and docs/adlc.md last. After a failure, no new file stays and docs/adlc.md is as before."""
    pages = [path for path in made if path != ADLC]
    there = [path for path in pages if (repo / path).exists()]
    if there:
        raise Bad(f"{there[0]} is already there: move it away, then run this script again")
    (repo / FOLDER).mkdir(parents=True, exist_ok=True)
    try:
        for path in [*pages, ADLC]:
            (repo / path).write_text(made[path], encoding="utf-8")
    except OSError:
        for path in pages:
            (repo / path).unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, required=True, help="the worktree with docs/adlc.md")
    repo = parser.parse_args(argv).repo
    try:
        text = (repo / ADLC).read_text(encoding="utf-8")
        if rule_files(text):
            print(f"Section 2 of {ADLC} names {FOLDER}: there is nothing to split.")
            return 0
        template, pages = read_template()
        made = split(text, template, pages)
        if len(made) == 1:
            print(f"{ADLC} has no rule and no other text that the template has in {FOLDER}: there is nothing to split.")
            return 0
        write(repo, made)
    except (Bad, OSError, UnicodeDecodeError) as error:
        print(f"sofa_rules_split: {error}", file=sys.stderr)
        return 2
    for path, new in made.items():
        heads = "" if path == ADLC else ": " + ", ".join(heading for heading, _ in parts_of(new))
        print(f"{path} · {len(new.encode('utf-8'))} bytes{heads}")
    for title, numbers in ((f"The rules that stay in {ADLC} in full, and that the template does not keep there", full_rules(made[ADLC], template)),
                           ("The rules that moved with other words than the template has", reworded_rules(made, pages))):
        print(f"{title}: {', '.join(map(str, sorted(numbers))) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
