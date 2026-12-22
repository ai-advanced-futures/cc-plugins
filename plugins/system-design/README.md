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
| `check [--strict]` | Run the brain check: E1 to E17, W1 to W8, and X1 to X7. |
| `log OPERATION TEXT` | Write 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md`, so 2 open PRs do not conflict in the log. `log.md` keeps only the older entries. |
| `log [--since YYYY-MM-DD] [--limit N]` | List the entries of `log/` and of `log.md`, newest first. A skill reads the log only with this command (ADR-0041, decision 4). |

A command that answers from the graph or writes it stops with exit 1 at a page or a folder that it cannot read: a folder or a file with no read access, or frontmatter that does not parse. Only `check` reads such a graph and names each fault as E1. `regen` stops only at a folder or a file that it cannot read. `ask` runs `regen --check` first and gives no answer when it stops.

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
