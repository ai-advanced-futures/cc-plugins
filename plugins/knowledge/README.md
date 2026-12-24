# Knowledge

The base of every brain. A brain is a plugin that keeps one kind of project
knowledge as a graph: `product`, `business-domain`, `architecture`, `system-design`, and `knowledge`
(the generic graph). Each brain depends on this plugin.

## Skills

- `/knowledge:setup`: make the generic graph, or migrate an old wiki.
- `/knowledge:learn <path | URL>`: add a source or an accepted answer.
- `/knowledge:ask <question>`: search the local graphs in
  `.claude/knowledge.json` with one Sonnet reader (`knowledge:reader-s`).
  Return an answer, source paths, and relevant context.
- `/knowledge:ponder <question>`: search local graphs, then inspect nearby linked
  pages with one Sonnet reader. Return an answer, cited sources, and 8-10 short
  relevant context facts when available. Quote evidence for unknown or disputed facts.
- `/knowledge:forget <graph>:/<path>`: remove a page and each reference to
  it, after one yes.
- `/knowledge:judging-altitude <decision or fact>`: decide the level where 1
  decision or fact is recorded, with the reasons. It writes nothing. See
  "The altitude of a decision".
- `knowledge:checking` (hidden): run the brain check and the general check
  after a write.

## The altitude of a decision

The altitude is the level where a decision or a fact is recorded: the PRD, the
domain model, an ADR, the system design, a spec, the code, or general knowledge.
For a technical choice, 2 properties decide:

- **Reach:** parts outside the owner of the choice must obey it or depend on it.
- **Weight:** the choice is expensive to undo, or a stated goal fails without it.

| Reach | Weight | Level |
|---|---|---|
| yes | yes | an ADR |
| yes | no | the system design, as a convention or an interface |
| no | yes | the system design |
| no | no | the system design when a later author needs a reason that the code does not show, else only the code |

When the steps leave a doubt between 2 levels, the skill chooses the lower one. The skill gives the verdict
only: you or the calling skill writes the record. `eval/altitude-cases.json`
holds 40 cases with the expected level of each.

## Choose a reader

Both readers use `kq.py find` and `kq.py near`: one search before the reader
starts, up to two further searches, and one link search when results contain
pages. `ponder` uses the saved reference's search-then-walk approach with safe
search inputs and source citations. Its prompt asks for more relevant context
and stronger evidence for unknown or disputed facts, not a larger search budget.

`near` also follows the links between the local graphs, for example from a
decision to the requirement that it serves. `scripts/scripts-reference.md` gives
the forms of these links.

When a printed page stops before the fact, a reader can fetch more text of that
page. `kq.py page NODE --section HEADING` prints 1 section, cut at 4,000
characters of passage text. `kq.py page NODE --all` prints the whole page, cut at
12,000 characters of passage text. Headings are not in the count. `ask` runs at
most 2 fetches for 1 question, and `ponder` at most 3.

`ask` and `ponder` read local graphs only and report excluded remote graphs.
Neither applies caller-supplied start nodes or neighbor filters. `ponder` stops
when a request requires these unsupported features; `ask` ignores caller walk
hints. Neither uses the former page-by-page walker as a fallback. An excluded
remote graph is not evidence that the remote graph has no answer.

Both readers cite pages and leave graph files unchanged. Saving an answer is a
separate, user-approved `knowledge:learn` action. Existing brain callers stay
unchanged; their start nodes and neighbor filters do not apply to the local
search. A separate audit covers those callers.

## Evaluations

The committed [synthetic datasets](evals/README.md) contain 50, 120, and 340
content pages. Use the small set for command checks and the medium set for
tuning. The large set runs only with an explicit benchmark refresh.
See [Run knowledge benchmarks](evals/RUNNING.md) for model checks, measurements,
and commands. Ordinary tests start no model sessions.

### Benchmark results

Start with the [plain-language benchmark summary](BENCHMARKS.md) for the current
comparison and the separate historical page-by-page results.

Measured on 15-16 November 2026 (UTC): 340 synthetic content pages, 60 fixed
questions, and three fresh answer sessions per question for each reader. The full
run contains 540 valid results, including the frozen draft reference. Here,
`ponder` means the replacement `search-then-walk-3`, not the former page-by-page reader.

| Command | Mean seconds | Accuracy | Facts | Context | Tool calls | Model turns | Agents | Tokens | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ask` | 8.36 | 96.7% | 98.5% | 92.2% | 0.9 | 1.9 | 1.0 | 39,581 | $0.0576 |
| `ponder` | 10.49 | 96.1% | 98.1% | 93.5% | 1.4 | 2.4 | 1.0 | 55,135 | $0.0681 |

Ponder returned 1.3 percentage points more expected context, but 0.6 points lower
accuracy, at about 25.5% more time and 18.3% more answer cost. Ask remains the
faster, cheaper default; this run does not establish an accuracy gain from ponder.
The frozen reference took 10.05 seconds, with 95.6% accuracy and 95.1% context.
Its earlier accuracy advantage did not repeat.

Each value is a mean over 180 answers. Accuracy requires all required facts and no
conflicting answer. Facts and context are mean per-answer shares. Tool calls exclude
the scripted pre-model search; 28 ask answers used that search alone. Model turns
include child agents. The agents column counts child starts. Tokens include input,
output, cache reads, and cache writes.

All answers served `claude-sonnet-5-5`. Three separate `claude-opus-5-5` judges
graded each answer. Time comes from checked CLI 2.1.325 session records, excluding
setup and grading. Cost is the CLI list-price estimate, not verified billing.
Mean grading cost was $0.0621 for ask and $0.0642 for ponder, separate from the table.

All 540 measurements matched their retained records in the audit. The full run
had no recorded execution or grading errors, runner retries, replacement batches,
or child refusals. Preliminary smoke/checker corrections are disclosed in the
[full report](evals/BENCHMARK.md), along with audit limits and token counts.

The same 60 synthetic questions were reused, and earlier aggregate results informed
the choice of ponder. This is not a fresh held-out validation or a statistical
significance claim. Provider load and caching were not controlled. The
[14 November report](evals/BENCHMARK-2026-11-14.md) preserves the old measurements;
its different CLI and implementation prevent a clean historical speed comparison.

## The standard

`standard/brain-standard.md` holds the rules of every brain: the bundle, the
page, the schema, the links, the manifest, the skills, the save code, the
checks, the reports, `forget`, and writes to a remote graph.

`docs/brain-studio.md` names the plugins that people use to build brains (the Brain Studio), and shows how their work reaches the next plugin and `sofa`.

## Scripts

| Script | Use |
|---|---|
| `scripts/knowledge.py` | `registry`, `fetch`, `resolve`, `show`, `neighbors`, `pages`, `check`, `brain-root`, `brain-check`, `forget-plan`, `remote-checkout`, `remote-publish`. |
| `scripts/knowledge_graph.py` | The save code of the generic graph: `init`, `upgrade`, `move`, `new`, `set`, `body`, `link`, `unlink`, `remove`, `resolve`, `regen`, `check`, `log`. `body KEY --file PATH [--append | --section HEADING | --replace --old-file PATH]` writes the text of a page above its `LINKS` block (`--file -` reads standard input). `--section` replaces only the section of 1 heading line. With `--replace --old-file PATH`, it replaces the 1 place of the old text above the `LINKS` block with the new text. No place, or 2 or more places, exits 2 and changes no byte. `link` adds a `sources` entry with `id`, `resource`, `title`, and `last_modified`, read from the target. `new --slug SLUG` names the page file. A Source page with a `raw/` resource takes the base name of its raw file. |
| `scripts/kq.py` | The local search of `/knowledge:ask` and `/knowledge:ponder`: `find` (rank the passages, print the 8 best pages), `near` (rank linked pages near the answer pages), and `page` (print 1 section, cut at 4,000 characters of passage text, or 1 whole page, cut at 12,000). Standard library only: run it with `python3`. `scripts/kq.json` holds its settings. |
| `scripts/probe-plugin.sh` | Find another plugin. It never takes a plugin from the project folder. Each brain has a copy. With `--project`, it takes the install that Claude Code records for the project first. It needs `bash` and `python3`, and no plugin runs it. |
| `scripts/plugin_finder.py` | Find another plugin in the same order as `probe-plugin.sh`, in Python, with no `bash` and no `python3` on `PATH`. The knowledge plugin uses its search. It prints the root and exits 0. On exit 1, it prints each place that it read and why that place gave no plugin. `--project` also takes the Windows forms of a folder. K-fresh takes only a recorded install or the home install, never a cache folder. Standard library only, Python 3.9 or newer. |
| `scripts/scaffold.py` | Write a new container for `knowledge:setup`. |
| `scripts/knowledge_branch.py` | The graph on its own branch: `session`, `sync`, `begin`, `save`, `stop`, `status`, `migrate`, `keep`. Standard library only: the hooks run it with `python3`. See "The graph on its own branch". |

Run `knowledge.py` and `knowledge_graph.py` with `uv run`; they need `pyyaml`
and `jsonschema`. Run `kq.py` with `python3`; it needs only the standard library.

`--root` takes the path of the platform. On Windows it also takes the Git Bash form (`/c/x`), the Cygwin form (`/cygdrive/c/x`), and a drive path with `/` or `\` (`C:/x`, `C:\x`).

## The hook

After each change of the knowledge graph, the hook runs
`knowledge_graph.py regen`, then `knowledge_graph.py check`, then
`knowledge.py check --graph knowledge --cache-only`.

The hook runs only after a `Write` or an `Edit` of a file of the graph. A Bash
command starts no step, because each write command of `knowledge_graph.py`
regenerates the graph itself (ADR-0028).

The hook shows each line of a page that changed: each `ERROR`, `WARN`, and
`SKIP` line of that page. For the other pages, it shows 1 line for each rule
and level with the count, for example
`G4 warnings on pages that did not change: 43.` A line that names no page, for
example a `SKIP` line of a missing plugin, shows 1 time in a session. The hook
exits 2 only for an error on a changed page, or when a check fails as a step.
An error on a page that did not change is a count line.

## The graph on its own branch

`/knowledge:setup` asks where to keep the generic knowledge graph, and writes the
answer in the key `branch` of the entry `knowledge` in `.claude/knowledge.json`:

| Value | Where the graph is |
|---|---|
| no key | Not chosen yet. Each session start recommends `/knowledge:setup`. |
| `null` | The default branch, as before. Each learn is a change of the default branch. |
| `"context/knowledge"` | Its own branch. The default branch never gets the graph, and a learn needs no pull request. |

On its own branch:

- The default branch ignores each file below the container (the parent folder of
  the bundle) except `AGENTS.md`. Each worktree holds a copy of the files.
- The session-start hook brings the copy to the head of the branch. The hook
  after `EnterWorktree` makes the copy in the new worktree.
- Only `/knowledge:learn` and `/knowledge:forget` save a change, with 1
  exception below. Their last step puts the changes of the copy on the branch,
  with no force. When the copy already has changes at their start, they ask to
  keep the changes in the save or to drop them.
- The exception: a step that adds a batch of person pages that a person
  confirmed, for example step 6 of `/sofa:setup`, can also save. It runs
  `knowledge_branch.py begin`, asks the same question when the copy already has
  changes, adds the pages, and runs `knowledge_branch.py save`.
- The stop hook saves nothing. When the copy has changes that no learn saved,
  it tells the session 1 time.
- CI on the default branch has no graph. A job that checks the graph must fetch
  the branch and check out its files first.
- A remote graph (`repo` key) is read from the default branch of its
  repository, so a project whose graph is on its own branch is not a remote
  graph for other projects.

## Tests

```bash
$ pip install -r plugins/knowledge/requirements-dev.txt
$ cd plugins/knowledge && pytest tests/ -q -rs
```

For live registration, permission, and caller checks, run this command from
`plugins/knowledge`. It starts Claude sessions and requires an existing Claude
login. It removes model and provider overrides only from child processes; it
changes no saved settings.

```bash
$ make itest TIER=readers
```

## Hook switches

Each command hook of this plugin has a switch, an environment variable.

| Switch | Events and matchers | What stops at `0` |
|---|---|---|
| `CC_PLUGINS_KNOWLEDGE_KNOWLEDGE_HOOK_ENABLED` | PostToolUse `Write\|Edit` | The graph check and the regen after a write to a knowledge graph. |
| `CC_PLUGINS_KNOWLEDGE_KNOWLEDGE_BRANCH_ENABLED` | SessionStart, PostToolUse `EnterWorktree`, Stop | The recommendation of `/knowledge:setup`, the sync of the copy of a graph on its own branch, and the note on changes that no learn saved. |

Only the value `0` turns a hook off. Each other value, and no value, keeps it on.

Example: put this in `.claude/settings.json` (for each person of the project) or in `.claude/settings.local.json` (for you only):

```json
{"env": {"CC_PLUGINS_KNOWLEDGE_KNOWLEDGE_HOOK_ENABLED": "0"}}
```
