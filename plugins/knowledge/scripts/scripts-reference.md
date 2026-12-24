# knowledge/scripts: reference

This file holds the detail of each script in this folder. `CLAUDE.md` of this folder is the router.

## knowledge.py

The code that works across graphs: the registry, links, the remote cache, navigation, the general check, forget, and remote writes. Each module in `knowledgelib/` adds its commands with a `register(sub)` function.

- `brain-root --graph NAME` prints the plugin root of the brain of a graph, after the search of `plugin_finder.py` and the checks of `knowledgelib/probe.py`: a name and a path of the right form, a pair of `BRAINS`, an install place.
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
- `okf.write_text` writes a temporary file `.<name>.<random>.tmp` (`tempfile.mkstemp`) in the folder of the page, and puts it in place with `os.replace`, so a failed write keeps the old file. It refuses a page whose path resolves outside the graph root, and a write when the run set no root.
- After the last try, a page write says that the page was not saved. Regen says which page is saved or removed. After a short lock, it gives the regen command. After a refusal, it says which link to remove or change. Exit 1.

The log:

- Each write makes 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` next to `log.md` (ADR-0041). The file holds 1 entry line. `log.md` keeps the older entries, and no code appends to it.
- `knowledge_graph.py log [--since YYYY-MM-DD] [--limit N]` lists the entries of `log/` and `log.md`, newest first. `log OPERATION TEXT` writes 1 entry file and prints its path.
- The rule `K-log-entry` checks the path and the line form of each entry file.

## kq.py

The local search of the `ask` and `ponder` skills. Standard library only, so the skills run it with `python3`. It writes no graph file.

- Its three commands are `find` (rank pages and passages by their words), `near` (rank linked pages from the answer nodes), and `page` (print more text of 1 page that `find` or `near` printed).
- `near` follows the links in a graph and the links between the local graphs, in both directions. `.claude/knowledge.json` is the map from a graph name to its folder.
  - A link to a page of another graph has 1 of these forms: `<graph>:/<path>.md` in the frontmatter or the text, a relative Markdown link, or a frontmatter `resource` with a path from the project root. The general code (`knowledge.py`) follows only the first form.
  - A path with no folder, such as `<graph>:/<file name>`, counts when only 1 page of that graph has the file name.
  - A link to a remote graph, to a name that is not in the registry, or to a page that does not exist gives no page and no error. No link makes the script open a file.
- `page NODE --section HEADING` prints 1 section, cut at 4,000 characters of passage text. `page NODE --all` prints the whole page, cut at 12,000 characters of passage text. The count is the length of each passage, plus 1 for each passage. The title line, the description and the heading before each passage are not in the count, so the output is longer. The limit of 27,000 characters for each output of the script also applies, and it can cut a page with long headings first. The limits are constants of the script, and a cut output says so.
- `--section` takes the exact heading first, with case ignored. With no such heading, it compares only the letters and the digits. So the skills type a heading with no other characters, because a heading is text of a page, and a shell can run a part of it. `page` reads only the parsed pages of the local graphs, never a file by a path.
- It excludes registry entries with a `repo` field and reports that neither local reader supports remote graphs.
- Both readers use the same search budgets. Neither applies caller-supplied start nodes or neighbor filters, or falls back to a page-by-page walk.
- The parsed-page cache is private temporary data. `KQ_CACHE=off` stops it.
- `kq.json` beside the script holds search settings.

## Other scripts

- `plugin_finder.py <name> <probe path> [--project <folder>]... [--no-cache]` finds the root of another plugin, with no `bash` and no `python3` on `PATH`. Its header gives the order of the places.
  - Exit 0: stdout has the root. Exit 1: stdout has 1 line with each place and why it gave no plugin.
  - Exit 2: the use is not valid. Exit 3: no place gave the plugin, and the script could not read 1 or more of the places (for example, it has no permission), or it could not go to the folder of the caller. In these 2 cases, stderr has the cause and the plugin can be installed.
  - A place that it cannot read does not stop the search: a later place can give the plugin (exit 0).
- `scaffold.py` writes the files of a new knowledge graph and the router block in CLAUDE.md.
- `knowledge_branch.py` keeps the generic graph on its own branch (the registry key `branch`), standard library only. The hooks run `session`, `sync --hook-input` and `stop`. `learn` and `forget` run `begin` first and `save` last. `setup` runs `migrate` or `keep`. Its NOTES block gives each command and exit code.
- `claude_md_router.py` is the router writer, `probe-plugin.sh` is the plugin finder that needs `bash` and `python3`, and `gen-schema.sh` is the schema generator.

## Callers

The `ponder` and `ask` skills (`kq.py` only), the `checking`, `forget`, `learn`, and `setup` skills, `hooks/knowledge-hook.sh`, the hooks of `hooks/hooks.json` (`knowledge_branch.py`), `eval/fixture_project.py`, and the hooks of the other brain plugins (they run `knowledge.py check`).
