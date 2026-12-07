# Brain mapping: which brain a mission output goes to

At the end of a mission, `lib/brain_proposals.py` reads the outputs of each DPO and proposes one change to a brain for each output (ADR-068).
This page holds the one table that decides the brain.
The code reads the table from this file. A test reads the same table.

## The marker

The field `dpo_type` in the descriptor of a DPO picks the brain. The descriptor is `descriptor.yaml` in the DPO folder, which `lib/dpo_descriptor.py` writes. A mission made before that script can hold it under an old name; `lib/descriptor_file.py` reads those too.
The table names each type that makes a proposal. A type that the table does not name makes no proposal, and the DPO gets one note.

- `architecture` goes to the adr brain, because ADR-020 says its output is "ADR or architecture doc".
- `research`, `analysis`, `synthesis` and `cataloging` go to the knowledge brain, because they find out what is true. The planner says so of `analysis`, and the planner and `lib/lifecycle_router.py` put the four types in one group.
- `strategy` goes to the knowledge brain, because the planner says it decides what to do, and a rejected note is easier to undo than an accepted ADR.
- Each other type builds, ships, designs or checks something. Its outputs are the work, not a finding, so they make no proposal.

## The table

The column `brain` is the value of `brain:` in the `manifest.md` of a graph.
The code finds the graph by that value, not by its name in `.claude/knowledge.json`.
It asks the owner for the value: `knowledge.py --root <root> show --cache-only <graph>:/manifest.md`, found as `scripts/brain_read.py` finds `kq.py`.
When the knowledge plugin cannot be found or run, the code reads `brain:` from the front matter of each local manifest, and one note says so.
A remote graph with no local copy has no known brain, and a note names it.

<!-- brain-mapping:start -->
| dpo_type | brain | type | action |
|---|---|---|---|
| architecture | adr | ADR | new |
| research | knowledge | Synthesis | new |
| analysis | knowledge | Synthesis | new |
| synthesis | knowledge | Synthesis | new |
| cataloging | knowledge | Synthesis | new |
| strategy | knowledge | Synthesis | new |
<!-- brain-mapping:end -->

## The rules for each output

1. The outputs are the list `outputs` of the descriptor (I-17, ADR-048).
2. An output that is not a `.md` file makes no proposal. A note says so.
3. An output path that starts with `~` makes no proposal, because its meaning depends on who reads it. A note says so.
4. A relative output path is made absolute against the project root. The caller passes the git root of the project as `--root`. With no `--root`, the root is the folder that holds `.mission-NNN/`.
5. An output file that does not exist makes no proposal. A note says so.
6. An output in the folder of a registered graph makes no proposal, because the owner of that graph saved it already. A note says so.
7. When the project registers no graph with the brain of the row, the output makes no proposal. One note names the brain.

## What a proposal holds

- `title`: the first heading of the output. With no heading, the file name.
- `description`: the `outcome` of the DPO, on one line, at most 300 characters. The body of the output is never copied.
- `evidence`: the absolute path of the output.
- `source_dpo`: the number `N` of the folder `dpo-N`.
- `id`: `p-` and 12 hex digits of a hash of the graph, the type, `source_dpo` and the output path. The path is relative to the project root when the output is in the project, else absolute. The file body is not in the hash. So a new build gives the same id, and two clones with the same layout give the same ids when each lists its own outputs. A descriptor that still lists the old place of a moved project gives new ids.
- For the `mission` graph, `id` is `p-` and 12 hex digits of a hash of the graph, the type, the `mission_id` and the key of the page. The key of a Mission page is its `mission_id`. The key of a Run page is its `run_id`. The key of any other page is its `run_id` and its `dpo_index` or its title. A repeated title gets ` (2)`, ` (3)` and so on, in file order. `source_dpo` is null for a page that no single DPO gives, such as the Mission page and the Run page.

Before the code writes `title` and `description`, it replaces secrets with `[secret]`, home paths with `[path]` and email addresses with `[email]`. The scrub is best effort: a pattern list cannot know every secret. Read the pages before you commit them.
