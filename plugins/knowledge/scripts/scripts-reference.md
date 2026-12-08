# knowledge/scripts: reference

This file holds the detail of each script in this folder. `CLAUDE.md` of this folder is the router.

## knowledge.py

The code that works across graphs: the registry, links, the remote cache, navigation, the general check, forget, and remote writes. Each module in `knowledgelib/` adds its commands with a `register(sub)` function.

- `brain-root --graph NAME` prints the plugin root of the brain of a graph, after the checks of `knowledgelib/probe.py`: a name and a path of the right form, a pair of `BRAINS`, an install place.
- `brain-check --graph NAME` runs the `check` of the save code of each named graph after the same checks.
  - For a graph with no brain check, it gives one `SKIP: brain-check` line and exit 1.
  - It does the same for a graph whose manifest has a `plugin` or a `save_code` that is not text. The line names the graph and the field.

## knowledge_graph.py

The save code of the generic graph. Each write of that graph goes through it, also `move`, which moves the container of the graph to a new folder.

- `body KEY --file PATH [--append | --section HEADING | --replace --old-file PATH]` writes the text of a page above its `LINKS` block. With `--section HEADING`, it replaces only the section of that heading line (for example `## Notes`): the lines from the heading line to the next heading line of the same or a higher level. A heading line in a code fence is text. The new text starts with the same heading line. A missing or a repeated heading exits 2 and changes no byte. With `--replace --old-file PATH`, it replaces the 1 place of the old text above the `LINKS` block with the new text. No place, or 2 or more places, exits 2 and changes no byte.
- `link` adds a `sources` entry with `id`, `resource`, `title`, and `last_modified`, read from the target.
- `new --slug SLUG` gives the page file name. A Source page with a `raw/` resource takes the base name of its raw file.

A short file lock:

- `okf.read_text` and `okf.write_text` try a read or a write 5 times when it fails with errno 13 or 22, or Windows error 32 or 33. The waits are 0.1, 0.2, 0.4 and 0.8 seconds.
- `okf.write_text` writes a temporary file `.<name>.<pid>.tmp` in the same folder and puts it in place with `os.replace`, so a failed write keeps the old file.
- After the last try, a page write says that the page was not saved. Regen says which page is saved or removed and gives the regen command. Exit 1.

The log:

- Each write makes 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` next to `log.md` (ADR-0041). The file holds 1 entry line. `log.md` keeps the older entries, and no code appends to it.
- `knowledge_graph.py log [--since YYYY-MM-DD] [--limit N]` lists the entries of `log/` and `log.md`, newest first. `log OPERATION TEXT` writes 1 entry file and prints its path.
- The rule `K-log-entry` checks the path and the line form of each entry file.

The change list:

- `knowledgelib/changes.py` notes each file that `new`, `set`, `body`, `link`, `unlink`, `remove`, `regen`, `log`, and `upgrade` write or delete.
- At the end of each run, `knowledge_graph.py` appends the paths (relative to the git root, one for each line) to `<git dir>/knowledge-changed`. The hook takes that file.
- A run that changed no file makes the list empty, so a missing list means that no run wrote one.
- `KNOWLEDGE_NO_CHANGE_LIST=1` turns the list off. Outside a git repository there is no list and no error.
- When the list cannot be written, `knowledge_graph.py` prints one `WARN` line on stderr, and the exit code does not change.
- `knowledge.py` writes no list.

## kq.py

The local search of the `ask` and `ponder` skills. Standard library only, so the skills run it with `python3`. It writes no graph file.

- Its two commands are `find` (rank pages and passages by their words) and `near` (rank linked pages from the answer nodes).
- It excludes registry entries with a `repo` field and reports that neither local reader supports remote graphs.
- Both readers use the same search budgets. Neither applies caller-supplied start nodes or neighbor filters, or falls back to a page-by-page walk.
- The parsed-page cache is private temporary data. `KQ_CACHE=off` stops it.
- `kq.json` beside the script holds search settings.

## Other scripts

- `scaffold.py` writes the files of a new knowledge graph and the router block in CLAUDE.md.
- `claude_md_router.py` is the router writer, `probe-plugin.sh` is the plugin finder, and `gen-schema.sh` is the schema generator.

## Callers

The `ponder` and `ask` skills (`kq.py` only), the `checking`, `forget`, `learn`, and `setup` skills, `hooks/knowledge-hook.sh`, `eval/fixture_project.py`, and the hooks of the other brain plugins (they run `knowledge.py check`).
