---
name: amending-adrs
description: Changes a recorded decision when it changes -- rewrites the ADR in place, deprecates it, or supersedes it with correct back-links on both sides. Use for "the decision changed", "deprecate this ADR", "supersede ADR N", "we no longer do X", and fires on its own when a session changes a decision an existing ADR records.
allowed-tools: Bash, Read, Grep, Glob, Write, Edit
---

# amending-adrs

A recorded decision just changed. Update the corpus to match. There is no command for this skill
-- it is reached by the model on its own, or from `architecture:learn` when writing a new ADR requires
retiring an old one.

Rewrite in place and never append an `## Update` block, because git holds the history. Apply
`${CLAUDE_PLUGIN_ROOT}/skills/learn/distillation.md` to every rewrite.

Read `.claude/adr.json`. If `rules` names a file, read that repository-root-relative Markdown
file and apply it as additional instructions after this shipped procedure. Stop with the missing
path when the configured file cannot be read.

When the active schema has a `description` property, write one `description` line of 30 words or
fewer in the words of the task, and pass it with `--description`. On a rewrite in place, edit the
line in the front matter. The line tells a reader when to open the ADR, so it adds to the title
and does not repeat it.

When Explorer requests a replacement, require its explicit replacement confirmation
for the affected record and proposed change. Confirmation of a concern is not replacement approval.
Other callers keep independent amendment without an extra approval step.
Pass Explorer's confirmed `map_area: AREA` to Learn when writing the replacement.

## Eight forms

`lifecycle` records the decision state; `status` holds the OKF value. The following table
lists the changes for each form.

| Form | Textual frontmatter changes |
|---|---|
| Rewrite in place | Rewrite the body; set `amended: <today>`; keep lifecycle and status. |
| Deprecate | Set `lifecycle: deprecated` and `status: deprecated`; set `amended: <today>`. |
| Full supersede | Old: set `lifecycle: superseded` and `status: deprecated`, set `amended: <today>`, and append new filename to `superseded_by`; new: append old filename to `supersedes`. |
| Partial supersede | Keep lifecycle and status on both records; append the reciprocal items with `# partial — <scope>` on both sides. |
| Amend by sibling | New: append old filename to `amends`; old: append new filename to `amended_by`; keep lifecycle and status on both records. |
| Refine | Append the target filename to `refines`; no reciprocal field. |
| Deviate | Append the target filename to `deviates_from`; no reciprocal field. |
| Archive | Move only deprecated or superseded ADRs to `archive/` through the grooming procedure. |

For a full or partial supersede, write the new ADR first with `architecture:learn`. Set both sides;
one-sided supersession is a lint error. Cross-references hold filenames, never a number, because
the filename is the identity.

If a record has a partial relationship comment, do not run `adr.py set` or `adr.py link` on that record.
Those commands replace frontmatter and remove partial markers. Instead, use targeted frontmatter edits
for the named lifecycle, status, amended, and reference fields. Use `adr_lib.set_scalar` for scalar fields.
Keep each existing reference and inline comment, including every `# partial` marker.

For a retirement without partial relationship comments, use `adr.py set`: status follows lifecycle,
so the save code writes `status: deprecated` for either retired lifecycle. Set the old record's
lifecycle rather than status alone, because only accepted records count as coverage.

Pass no `--by`: the save code writes `adr/<version>`. Pass `--by human:<login>` only for a change that a person made. Let the save code write `generated`, because `adr.py check` gives an error for a hand-written value outside the 3 forms.

Run `git rev-parse --show-toplevel` separately. Replace `ROOT` with that absolute repository
path, `OLD_ADR` with the old filename, and `DATE` with today's date in `YYYY-MM-DD` form.
Use the expanded plugin path. For deprecation, save the state change:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/adr.py --root ROOT set OLD_ADR lifecycle=deprecated amended=DATE
```

For full supersession, save the old record's state change after writing the replacement
and both reference fields:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/adr.py --root ROOT set OLD_ADR lifecycle=superseded amended=DATE
```

Keep the replacement's lifecycle and status. On records without partial relationship comments,
append reference filenames through `adr.py link` without removing existing references.
For a direct edit that the save code does not support,
change only the frontmatter lines for the named keys. Keep every other key, the key order,
the scalar spelling, and each inline comment. The save code can reformat frontmatter;
preserve the body and reference values. Stop and report a failed save.

## Close every amend

Run both gates and report their output:

```bash
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/adr.py --root "$(git rev-parse --show-toplevel)" regen
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/adr.py --root "$(git rev-parse --show-toplevel)" check
```

When the amendment changes the title, the decision or the `description` of an ADR, rewrite the summary of its bullet in the register, as step 3 of `architecture:indexing-adrs` says. The summary is the text after the last ` — ` of the bullet. Write 1 line that says what the ADR decides now. Do not change the label, the link, the status or another bullet, because `regen` writes them and keeps only the summary. Run `regen` again: the new summary must stay.

`adr.py` follows `gate.mode` in `.claude/adr.json`: `plugin` runs the plugin scripts, `plugin+repo` runs the vendored copy in `scripts/adr/`, and `repo` writes only the navigation files and runs no lint.

The amend is done only when the lint exits 0. When it exits non-zero, report the amend as
failed and name each error.
