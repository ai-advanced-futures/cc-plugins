---
description: Stop the sofa team (pause at a safe point, then stop all sessions)
---

Read the team prefix in `docs/adlc.md`. Send `PAUSE · user → orchestrator · safe` with `SendMessage` to `<prefix>-orchestrator` and wait for its report. Then show the user the live sessions of the team (`ListAgents`, names that start with `<prefix>-`) and ask with `AskUserQuestion`: stop them all, or keep them. On stop, run `claude stop <job id>` for each, the orchestrator last. The job id is the field `id` of the row of the session in `claude agents --json`, not the full session id. Find the row by the field `sessionId`, with the full session id of the session in `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state session list --json` (run it from the main folder). The state store keeps the open items, so the next `/sofa:start` continues them. Do not run `claude rm`, because it deletes the transcript of the session.

When section 1 of `docs/adlc.md` has `Roadmap backend | plan`, then run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-plan --repo <main folder> backup` from the main folder. It pushes the Plan data to `origin` 1 time, so the backup holds each write of the team. If it fails, show its error to the user. The sessions stay stopped.
