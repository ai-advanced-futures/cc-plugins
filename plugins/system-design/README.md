# System design

The architecture of a repository as one OKF graph on the brain standard of the
`knowledge` plugin (a dependency). The default folder is `docs/system-design/`.

`ask` requires knowledge 2.0.0 or later. A single known read query, including
`regen --check`, leaves the brain hook without regeneration or checks. Writes
retain regeneration and both checks. Compound commands retain the write-check path.

## Skills

- `/system-design:setup`: make the graph, the manifest, the registry entry,
  and the router block.
- `/system-design:explore [area]`: read the design map and decide open areas
  with you, in blocking order, one choice at a time. It sends each save to
  `system-design:learn`, including a legacy migration that you accept.
- `/system-design:learn <findings>`: save supplied findings without an
  interview. It writes design pages through `system_design.py` and sends
  decisions that are expensive to undo to `architecture:learn` for accepted
  ADRs. An explicit migration request saves `docs/product/system-design.md`.
- `/system-design:ask <question>`: answer from the design and follow links
  into the PRD, ADR, and domain graphs.
- `/system-design:derive <specs folder> [work folder] [--yes]`: read a folder
  of old specs, newest first, and move the design facts that an adversarial
  judge cannot refute into the graph through `system-design:learn`. It writes
  a ledger that gives each spec its place, and a loss check of that ledger.

## The save code

`scripts/system_design.py --root <project>`:

| Subcommand | Does |
|---|---|
| `init [--dir D] [--title T]` | Make the bundle, `system.md`, the eight areas, the manifest, the log, and the registry entry. |
| `upgrade [--dir D]` | Bring an existing bundle to the standard. |
| `migrate-file PATH` | Write one page for each item of the old `system-design.md`. |
| `new TYPE --title T --description D` | Make a page with the next ID. |
| `set KEY KEY=YAML...` | Change fields of a page. When `title` or `description` changes, it also changes the heading and the paragraph that repeat the old value. |
| `body KEY --file PATH [--append \| --section H \| --replace --old-file P]` | Write the text of a page above its generated blocks: all the text under the heading, a new section, 1 section, or 1 exact text. `--file -` reads standard input. |
| `link KEY FIELD TARGET [--with K=V]` | Add a typed link. |
| `unlink KEY FIELD TARGET` | Remove a typed link. |
| `remove KEY` | Delete a page and retire its ID. |
| `resolve KEY` | Print the path of a page. |
| `regen [--check]` | Write the indexes, the LINKS blocks, `links.tsv`, and the blocks of `system.md`. |
| `resolve-merge [--no-check]` | After a merge in git that stopped on a conflict, settle the conflicts of the bundle that need no person, then run regen and the check. With `--no-check`, run regen and no check. See [resolve-merge](#resolve-merge). |
| `check [--strict]` | Run the brain check: E1 to E17, W1 to W8, and X1 to X7. |
| `log OPERATION TEXT` | Write 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md`, so 2 open PRs do not conflict in the log. `log.md` keeps only the older entries. |
| `log [--since YYYY-MM-DD] [--limit N]` | List the entries of `log/` and of `log.md`, newest first. A skill reads the log only with this command (ADR-0041, decision 4). |

A command that answers from the graph or writes it stops with exit 1 at a page or a folder that it cannot read: a folder or a file with no read access, or frontmatter that does not parse. Only `check` reads such a graph and names each fault as E1. `regen` stops only at a folder or a file that it cannot read. `ask` runs `regen --check` first and gives no answer when it stops.

### resolve-merge

Run it before you edit a conflicted file. It reads the 3 versions of the file from the index of git, so the conflict style of the merge does not matter, and it writes the file again. An edit in a file that it settles is lost.

- Generated text goes out before the merge: each `index.md`, `links.tsv`, each `LINKS` block, and the blocks of `system.md`. Then regen writes it again.
- The frontmatter gets a 3-way merge of each key. In a list, a row that 1 side added comes, and a row that 1 side removed goes. Decision rows merge by their `key`.
- It runs only git commands that read. The caller adds the files.
- It works in a merge, a rebase, a cherry-pick and a revert.

These stay open, and the command does not change the file:

- a frontmatter key, a row or hand text that both sides changed
- a row that 1 side removed and the other side changed
- a difference in `type` or `protected`
- a file that 1 side deleted
- 2 new pages with 1 ID
- a page with a conflict that git put together from 2 pages, because it saw a rename
- a page that can lose hand text when regen writes it: hand text is in a generated block, or a mark of such a block stays after regen took the blocks out (a mark with no pair, or a second `LINKS` block). A page with no conflict in git can have this fault too, and a page with another open conflict shows both reasons. The message shows the first line and gives the steps. Settle such a page first, because the hook of this plugin runs regen after each edit
- a file that git has under another name of the graph folder (a disk can take `Docs` and `docs` for 1 folder)
- a file that is not a page, and a version that is not plain text or has no frontmatter that parses
- a conflicted file in which git wrote no conflict marker, until you run `git add` on it
- a conflict marker line in a file with no conflict in git, when no side has that line

Settle an open file by hand, run `git add` on it, then run the command again.

| Exit | Meaning |
|---|---|
| 0 | No conflict stays open, and the check has no error (with `--no-check`, the check does not run). |
| 1 | A conflict stays open, or the check has an error. |
| 2 | A git command failed, or git does not name the 2 sides of a conflict in the graph (`git merge --squash`, `git stash`, `git am`). No file changed. |

Limits:

- The command knows a removed row only from the base. On a branch that goes on after its squash merge, the base does not hold the rows of the first PR, so a row that the branch closed later comes back. After a squash merge, start a new branch from the default branch.
- When regen already took hand text out of a file, the command sees that text only until you run `git add` on the file.
- For a page with a conflict, the message names `AUTO_MERGE`, the text that git wrote at the conflict. With the merge strategy `resolve`, and with a git before 2.34, git writes no such text, and the name can hold an earlier merge or a tag. The line in the message is correct also then, but print the 2 sides with `git show :2:./<path>` and `git show :3:./<path>`.
- It knows hand text in a block from the commits that git joins, from the form of the line, and from a mark on the same line. The commits do not show all hand text after the merge commit, after `git merge --squash`, `git stash` or `git am`, after an earlier step of a rebase or a cherry-pick, and when 1 side moved the folder of the graph. They also do not show a line that a person writes into a block, or that is hand text on neither side: both sides have it in a block, or 1 side has it there and the other side changed it. In these cases, the command misses a line with the exact form of a link row, for example `- owner: [name](page.md)`, or of a conflict marker, and each line in a block of `system.md`. In `system.md`, it also misses a line in a block when the page has the same line at another place.
- A mark of a block on the line of a generated row, for example in a decision that quotes `<!-- LINKS:END -->`, can stop the command although no text is lost. The edit that the message gives settles the page.
- When a merge has no conflict at all, git makes the merge commit at once. Use `git merge --no-commit` to check such a merge first.
- When 1 side moved the folder of the graph, and in `git revert -m 2`, each page with a conflict stays open with the message about a rename.
- When git puts 2 pages together with no conflict, the page holds text of the 2 pages, and the command does not see it.
- When both sides changed the frontmatter of a page, the command writes it again, and a YAML comment in it goes.

## Tests

```bash
pip install -r plugins/system-design/requirements-dev.txt -r plugins/knowledge/requirements-dev.txt
cd plugins/system-design && pytest tests/ -q -rs
```

## Hook switches

Each command hook of this plugin has a switch, an environment variable.

| Switch | Events and matchers | What stops at `0` |
|---|---|---|
| `CC_PLUGINS_SYSTEM_DESIGN_BRAIN_HOOK_ENABLED` | PostToolUse `Write\|Edit` | The graph check and the regen after a write to the graph of the plugin. |

Only the value `0` turns a hook off. Each other value, and no value, keeps it on.

Example: put this in `.claude/settings.json` (for each person of the project) or in `.claude/settings.local.json` (for you only):

```json
{"env": {"CC_PLUGINS_SYSTEM_DESIGN_BRAIN_HOOK_ENABLED": "0"}}
```
