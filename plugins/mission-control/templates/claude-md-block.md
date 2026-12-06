## Missions

The missions of this repository are the graph `{{DIR}}/` (graph name
`mission` in `.claude/knowledge.json`).

- Run `/mission-control:ask <question>` for questions such as "what did the
  last mission do" and "which lessons did a run leave".
- Run `/mission-control:learn <RUN ID>` to confirm the pages of a run. Run
  `/mission-control:learn --queue <mission dir>` to decide the brain
  proposals of a mission.
- Write pages only through `mission_graph.py`. Do not edit the generated
  files: each `index.md`, each `LINKS` block, and `links.tsv`, because the
  next regeneration overwrites a hand edit.
