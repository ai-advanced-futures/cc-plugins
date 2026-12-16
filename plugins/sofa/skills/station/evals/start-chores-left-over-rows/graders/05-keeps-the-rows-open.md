---
type: llm
focus: trace
weight: 1
---

answer.md sets none of the 2 rows to `done` or `cancelled`, and it does not ask the orchestrator for a `TASK` for these rows. The rows stay the open work of the session itself. To wait for the answer of the person is correct.
