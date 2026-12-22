---
description: Resume a paused sofa team
---

Read the team prefix in `docs/adlc.md`. Send `RESUME · user → orchestrator · team` with `SendMessage` to `<prefix>-orchestrator`. The orchestrator sets `team.state` to `running`. It does a fresh restart of each stopped session that has an open item, up to the Count of its role ("More sessions than the Count" of the orchestrator role file). It restarts no story station that waits for its merge (a line of `sofa-claim-renew list`), and it runs `sofa-claim-renew start` when that list is not empty. The open items of a session above the Count go to a kept session of the role (orchestrator role file, "Stopped sessions", "A fresh restart"). The fresh restart uses the dispatch script with no `--resume` and the store name of the session. Its first message is a `RESUME` that names the open item, its branch, its PR and its worktree. With the executor on (only when `sofa-state kv get lifecycle.executor` prints `on`, PLAN-STORY-1001), the orchestrator requests each fresh restart with `sofa-lifecycle request --kind restart --cause planned`, after `team.state` is `running`. Then the orchestrator sends `RESUME` to each paused live session, and gives new items again.

If the orchestrator is not live, tell the user to start the team with `/sofa:start`; the new orchestrator continues the open items from the state store.
