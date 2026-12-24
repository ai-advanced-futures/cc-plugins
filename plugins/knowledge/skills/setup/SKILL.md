---
description: Sets up the generic knowledge graph of this repository - a new bundle on the brain standard, or the migration of an old wiki (.claude/wiki.json) - and writes the knowledge router block in CLAUDE.md. Use for "/knowledge:setup", "set up a wiki", and "migrate the wiki to the knowledge plugin".
argument-hint: "[container path]"
disable-model-invocation: true
allowed-tools: Bash, Read, Grep, Glob, Edit, Skill, AskUserQuestion
---

# Set up the knowledge graph

Use `AskUserQuestion` for each question or confirmation directed to the user.

Run `git rev-parse --show-toplevel` on its own. Its output is `<git root>`.
When it fails, stop with: "This is not a git repository." Write that path
itself in each command, and not a command or a variable. Run one command for
each Bash call.

## Step 1: find the case

| Case | Test | Go to |
|---|---|---|
| old default folder | the path of `knowledge` in `.claude/knowledge.json` is `docs/wiki/bundle` | Step 2a |
| set up | `.claude/knowledge.json` has the graph `knowledge` | Step 3 |
| old wiki | `.claude/wiki.json` exists | Step 2 |
| new | neither | Step 4 |

## Step 2a: move the old default folder

1. Show the items that move (`docs/wiki/AGENTS.md`, `docs/wiki/bundle/`,
   `docs/wiki/raw/`) and the new place `docs/knowledge/`. Ask one question:
   "Move the graph to docs/knowledge/?"
2. After a yes, run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_graph.py" --root "<git root>" move --to docs/knowledge/`. When it exits 1 or 2, show
   the output and stop, because Step 3 and Step 5 need a finished move. Else, search the
   repository for `docs/wiki/` and show each file that still names it. Then do
   Step 3. Step 3 ends with Step 5, which writes the router block with the new
   path.
3. After a no, do Step 3. The graph stays in `docs/wiki/`, and each command
   finds it through the registry. A later setup run asks again.

## Step 2: migrate an old wiki

1. Read `container` in `.claude/wiki.json`. The bundle is `<container>bundle/`.
2. Run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_graph.py" --root "<git root>" upgrade`. It back-fills `generated`, adds `log.md`, runs `regen`,
   writes `manifest.md` and the registry entry `knowledge`, and writes one
   Upgrade entry in the log (`log/`). When it exits 1 or 2, stop and show the output.
3. Show this list and ask one question: "Delete these old files?"
   - `.claude/wiki.json`
   - `<container>scripts/check_okf.py`, `<container>scripts/check_links.py`,
     `<container>scripts/regen_indexes.py`
   - `<container>tests/` and `<container>requirements.txt`
   Delete them only after a yes. When the project CI runs the old scripts,
   tell the person to change the CI to
   `uv run --quiet --directory "<knowledge plugin>" "<knowledge plugin>/scripts/knowledge.py" check --strict --root "<git root>"`, or to
   answer no and keep the copies.
4. Write `AGENTS.md` again from `${CLAUDE_PLUGIN_ROOT}/templates/rendered/AGENTS.md`
   (the same yes), with the tokens of Step 4.
5. Move the router block: remove the old block between
   `<!-- wiki:router start -->` and `<!-- wiki:router end -->` from `CLAUDE.md`
   with Edit. When there are no markers, remove the old `## Knowledge wiki`
   block. Then do Step 5.

## Step 3: already set up

Run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_graph.py" --root "<git root>" upgrade`. It prints "the bundle is on the standard: nothing to
change" when no change is necessary. Then do Step 5.

## Step 4: a new graph

1. Find the values, each with its fallback: the container (`$ARGUMENTS`, else
   `docs/knowledge/`), the subject (the README title), the repository name, the
   human actor (`human:` plus the git user name), the agent actor (for example
   `claude-code/opus-5.5`), and today's date.
2. Show the values and the file list of
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scaffold.py" --dry-run ...`. Ask one
   question to confirm them.
3. Run:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scaffold.py" --target "<git root>" --container <container> \
     --subject "<subject>" --repo <repo> --human-actor <human> --agent-actor <agent> --today <date>
   ```

   The script writes the router block. Skip Step 5.
   When it exits 1, no graph is made. Show its error line. Say that the setup is not complete, and stop. Do not do Steps 5 to 7, because they need a graph.

## Step 5: the router block

Unless the person declined it, run:

```bash
sed -e "s|{{CONTAINER}}|<container>|g" "${CLAUDE_PLUGIN_ROOT}/templates/claude-md-block.md" \
| python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claude_md_router.py" --plugin knowledge --repo-root "<git root>"
```

## Step 6: both checks and the receipt

Run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py" --root "<git root>" eol`
for each case (new, migrated, upgraded). It rewrites each CRLF file of the local
bundles to LF and adds `eol=lf` lines to `.gitattributes`. Keep its lines for the
receipt.

Call the `knowledge:checking` skill with the graph `knowledge`. Setup is done
only when it returns `CHECKS: PASSED`. Then do Step 7.

## Step 7: where to keep the graph

Read the entry `knowledge` of `.claude/knowledge.json`:

| Entry | Do |
|---|---|
| has the key `branch` | Change nothing. `null` is the default branch; a name is the branch that keeps the graph. |
| has `"git": false` | Change nothing. Git does not keep the graph. |
| neither | Ask the question below. |

Ask one question: "Where do you keep the knowledge graph? 1. On the default
branch, as now: each learn is a change of the default branch, through a pull
request when the project needs one. 2. On its own branch
`context/knowledge`: each learn saves to that branch with no pull request, and
the graph stays off the default branch." Say that the move pushes a new branch
to the remote `origin`.

- For 1, run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" keep --root "<git root>"`.
- For 2, run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" migrate --root "<git root>" --dry-run`, and show its
  `files` count and its `ignore` lines. Then run
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/knowledge_branch.py" migrate --root "<git root>"`. It pushes the branch, stops tracking the
  graph files (they stay on disk), adds the `ignore` lines to `.gitignore`, and
  writes `"branch": "context/knowledge"` in the registry. Tell the person:
  - to commit these changes (`git status` lists them) and to merge them into
    the default branch soon, because a learn that another clone merges into
    the default branch before that is not on the new branch;
  - that a clone with an older version of this plugin loses its copy of the
    graph at its next pull, so each person updates the plugin;
  - that a CI job that checks the graph must fetch the branch first.

Each command prints 1 JSON line. When it exits 2 or 3, show its `reason`, and
stop: the registry stays with no `branch` key.

Then report:

When the router line is `FAILED`, write `setup is not complete` in place of `setup complete` in the first line, because the router block is not written.

    knowledge setup complete: <bundle>
    case: new | migrated | upgraded
    CLAUDE.md router: written <path> | unchanged <path> | skipped (declined) | FAILED exit <n>: <the error line of the script>
    line ends: <each line of eol, or "none">
    checks: <each ERROR, WARN, and SKIP line, or "none">
    storage: default branch | branch <name> (moved <files> files, commit <commit>) | out of git | unchanged
