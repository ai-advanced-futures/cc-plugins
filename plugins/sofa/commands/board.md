---
description: Show the Board, the product dashboard (open the local live page, or publish the live artifact)
argument-hint: "[live [server | artifact [refresh | stop]]]"
---

The Board is the product dashboard of this repository: the stories, the features, the milestones, the forecast and the merge gate, from the Plan roadmap, GitHub and git (spec `docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`). It has 2 live views of 1 page. Run each command from the main folder of the repository. The file `.claude/sofa-board.json` holds its rules; `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-board check` reads it. With no argument, use `live server`.

- `live` or `live server`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-board serve` in the background. Its first output line is `board page: <address>`. Give the user that address. The page is only on this computer (127.0.0.1). A change of Plan, GitHub or `main` reaches an open page in about 30 seconds, and the page marks data older than 2 minutes. Stop the server when the user asks.
- `live artifact`: the live artifact, which each person that the user shares it with opens on claude.ai. It needs the `Artifact` tool in this session: when it has none, say so and stop. The artifact is written by the session `board-writer`, which needs `ArtifactData`.
  1. With no value in `sofa-state kv get board.live.url`, say that there is no live Board yet, and ask the user with `AskUserQuestion` before you publish, because publishing is visible. The artifact is private until the owner shares it.
  2. Run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-board live-shell --out <scratchpad folder>/board-live.html` and `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-board live-shell --rules`. Publish the page with the Artifact tool, with the JSON that `--rules` prints as `capabilities` (the `icon` is `chart` on the first publish). When `board.live.url` is set, publish to that URL, so the link stays the same.
  3. Run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state kv set board.live.url <url>`.
  4. Write the first Board, as in `live artifact refresh`.
  5. Send `SendMessage` to `<prefix>-orchestrator` (the team prefix is in `docs/adlc.md` section 1): `TASK · user → orchestrator · board-writer start`. The orchestrator starts `board-writer`, which writes a new Board each `refresh.artifact_min` minutes. With no live team, tell the user that `/sofa:start` starts it.
  6. Give the user the link. Say that the page is private until they share it, that a change shows in about 1 to 2 minutes, and that `/sofa:board live server` is the fastest view on this computer.
- `live artifact refresh`: 1 write of the Board, also when `board-writer` does not run. Follow the steps of "Each tick" in `${CLAUDE_PLUGIN_ROOT}/references/roles/board-writer.md`, with `--out <scratchpad folder>/board-live`. It needs `ArtifactData`.
- `live artifact stop`: `update` `board/state` with `stopped_at` (now, UTC), pinned with `if_version`, then `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state kv set board.live.url ""`, then send `TASK · user → orchestrator · board-writer stop` to `<prefix>-orchestrator`. The parts and the state stay. The page keeps its last data and says that it is not live since that time.

When the command exits with a code that is not 0, show its 1 line of error. The usual cause is no `.claude/sofa-board.json` (run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-board init --write`, then `check`), or a Plan backend that is not selected. A live artifact needs `board.live.url` in the state store, so the first `live artifact` also needs the team started with `/sofa:start` for `sofa-state`.
