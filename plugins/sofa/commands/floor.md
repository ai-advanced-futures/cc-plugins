---
description: Show the factory floor (publish the artifact, open the local live page, or print the terminal view)
argument-hint: "[artifact | live [server | artifact [refresh | stop]] | terminal]"
---

The floor has 3 views of 1 snapshot (STORY-452). The argument selects the view. With no argument, use `artifact`. Run each command from the main folder of the repository. Send no message to the team.

- `artifact`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-floor artifact --out <scratchpad folder>/factory-floor.html`. Then publish that file with the Artifact tool (the `icon` is `chart` on the first publish). In a later run of this session, publish the same path again, so the link stays the same. Give the user the link, and say that the page is a snapshot, not live: it shows the time of the snapshot, and each action on it gives text to paste.
- `live` or `live server`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-floor serve` in the background. Its first output line is `floor page: <address>`. Give the user that address. The page is only on this computer (127.0.0.1). It takes a new snapshot each 10 seconds and shows each new hand-off as it is logged. Stop the server when the user asks.
- `live artifact`: the live artifact, which each person that the user shares it with opens on claude.ai (spec `docs/superpowers/specs/2026-12-01-sofa-floor-live-is-a-local-server-or-a-live-artifact-design.md`). It needs the `Artifact` and `ArtifactData` tools: when this session has none, say so and stop.
  1. Run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-floor live-shell --out <scratchpad folder>/floor-live.html` and `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-floor live-shell --rules`. Publish the page with the Artifact tool, with the JSON that `--rules` prints as `capabilities` (the `icon` is `chart` on the first publish). When the kv value `floor.live.url` is set, publish to that URL, so the link stays the same.
  2. Run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state kv set floor.live.url <url>`.
  3. Write the first floor, as in `live artifact refresh`.
  4. Give the user the link. Say that the page is private until they share it, that hitl reads the requests of the page at each of its ticks (a few minutes apart) and writes a new floor when the work changes and at least each refresh time (30 minutes by default), and that `/sofa:floor live server` stays the fastest view on this computer. Each action of a viewer who is not on the map is refused, and the reply on the page shows the viewer id. Add each person of the human team who acts on the page, you too, with `sofa-state kv set floor.viewer.<viewer id> <slug of sofa-people list>`.
- `live artifact refresh`: 1 write of the floor, also when hitl does not run.
  1. Run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-floor live-data --out <scratchpad folder>/floor-live --since <the digest of floor.live.versions>`. Exit 3 means that no work on the floor changed, its figures are less than the refresh time (`health.snapshot_max_age_seconds`) old, and the sofa version is the same as at the last write: write nothing.
  2. Else write the documents with 1 `ArtifactData` `batch` on `floor.live.url`: a `set` of `floor_parts/<n>` for each `part-<n>.json`, then a `set` of `floor/state` from `state.json`, last. Each entry gives `file_path`, not the HTML inline, because a floor of 300 KB in the conversation costs tokens at each write. Each entry of a document that exists gives `if_version` from `floor.live.versions`. After a `version_mismatch`, read the document and write it again 1 time.
  3. Write the digest and the version of each document to `floor.live.versions` (`sofa-state kv set floor.live.versions '<json>'`).
  4. A part that is no longer named (the floor got smaller) stays: the page reads only the parts that the state names.
- `live artifact stop`: `update` `floor/state` with `stopped_at` (now, UTC), pinned with `if_version`, then `sofa-state kv set floor.live.url ""`. The page shows that it is not live since that time, and hitl stops its writes.
- `terminal`: run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-floor terminal` and show the output as it is. Then say that the pane `/sofa-dashboard` shows the same view and refreshes each 30 seconds.

The cost card prices each call with the price table of `.claude/sofa-floor.json`. When the user asks to refresh it, run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-prices fetch --write` and show the date and the count of models that it wrote.

When the command exits with a code that is not 0, show its 1 line of error. The usual cause is no floor configuration (`.claude/sofa-floor.json`), or no state store yet (start the team with `/sofa:start`). With no floor configuration, offer to make it now with step 5.7 of the `sofa:setup` skill, and show the view after it.
