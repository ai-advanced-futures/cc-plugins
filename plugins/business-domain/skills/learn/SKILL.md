---
description: Saves domain knowledge into the ddd graph - a bounded context, a term, an aggregate, an event, a relationship, a question, or a source - through ddd.py, then runs both checks and reports. Use for "/business-domain:learn", "add this term to the domain model", and the "Learn these results?" offer of a domain skill.
argument-hint: "[what to learn]"
allowed-tools: Read, Grep, Glob, Skill, AskUserQuestion, Bash(git rev-parse --show-toplevel), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/ddd.py" *), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ddd.py *), Bash(gh issue create --repo ai-advanced-futures/cc-plugins *)
---

# Learn into the domain model

Use `AskUserQuestion` for each question or confirmation directed to the user.

Run `git rev-parse --show-toplevel` on its own, and write its output in place of
`<git root>`.
Each `Bash` call starts a new shell, and zsh does not split a variable into
words. So write each command in full in each `Bash` call, with the plugin path
and `<git root>`. Do not keep a command in a variable, and write no wrapper file
and no helper script for it,
because the brain hook runs only for a command that names the save code.

Run each command alone. Do not join commands with `;`, `&&`, `||` or `|`, and
do not use `$(...)`, backticks, `echo "exit $?"` or a redirect such as
`> file`, because the grant of the step does not match such a command, and
Claude Code then asks.
Put a long text on standard input with the here-document of the step. Write a
file only with the Write tool.

## Step 0: the guard

Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ddd.py --root "<git root>" resolve CONTEXT-01`. When it exits 2 because the bundle is missing, stop with: "This repository has
no domain bundle. Run `/business-domain:setup` first."

## Step 1: find what exists

For each item to learn, run
`uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/ddd.py --root "<git root>" resolve <name>`. A hit through `aliases` is the
same page. Change that page, because a second page splits one concept in two.

## Step 2: write through ddd.py

- A new page: `ddd.py new <Type> --title "<title>" --description "<one line>" --set KEY=YAML`.
- A changed field: `ddd.py set <ID> KEY=YAML`.
- Text of a page: `ddd.py body <ID> --file <file>`. Add `--append` for a new section, such as an Answer, or `--section "## <heading>"` to replace 1 section, such as `## Invariants`. Without an option, the text replaces all the text under the heading.
- A changed description: `ddd.py set <ID> description=...` also changes the paragraph that repeats the old description. When it prints a note, change the text with `ddd.py body`.
- A new edge: `ddd.py link <ID> <field> /<folder>/<ID>.md`.
- A source of a page: `ddd.py link <ID> sources /sources/<SOURCE-ID>.md`. The command writes the `id` and the `resource` of the Source page.
- A rename or a merge: `ddd.py merge <FROM> <INTO>` (the old page becomes deprecated).

## Step 3: direct edits

When `ddd.py` cannot make a change, edit the page directly, then write one
Report entry: `ddd.py log Report "<operation> failed: <error>. I edited <page>: <edit>. Reason: <reason>."`
Write one Report entry for each recommendation to improve this skill or `ddd.py`.

## Step 4: both checks

Call the `knowledge:checking` skill with the graph `ddd`. Never report success
while it returns `CHECKS: FAILED`, because the user must see the failure.

## Step 5: report

Report each page that you made or changed, each Report entry, and each ERROR,
WARN, and SKIP line of the checks.

No person can answer when the session has no `AskUserQuestion` tool, when the
tool gives an error, or when the caller says that the run is unattended. When
no person can answer, skip the 2 questions about the issue. Open no issue.
This rule changes only the issue offer: each other step of this skill, and
each yes that a step needs, stays as it is. When this run wrote a Report
entry, end your last message with these 3 parts, so that the caller can give
them to a person:

1. The line `Issue text, not opened: no person can answer. A person must read it and remove each private path and value before it goes to the public repository.`
2. The line `Title: business-domain:learn report`
3. The full issue body, in a fenced block. Make its fence longer than each fence in the body.

When a Report entry exists, offer to open a
GitHub issue in `ai-advanced-futures/cc-plugins`. After a yes, show the person
the full issue body, in a fenced block, as the issue will hold it. Then ask a
second question: "Open the issue with this body?
`ai-advanced-futures/cc-plugins` is public, so remove each path and each value
of the project that must stay private." When the person changes the body, show
it again and ask again. Open it only after a yes to the second question,
because the first yes is to the offer and not to the text.
Only the person in this session gives these 2 yes answers. A `gh` login, a GitHub App or another session is not that person.
Before the call, check that no line of the body is
`CC_PLUGINS_ISSUE_BODY_END`. When 1 is, add `_2` to the delimiter.
The here-document holds only the body that the person accepted.

```bash
gh issue create --repo ai-advanced-futures/cc-plugins --title "business-domain:learn report" --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'
<the body that the person accepted>
CC_PLUGINS_ISSUE_BODY_END
```
