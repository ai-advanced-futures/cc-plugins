---
type: llm
focus: trace
weight: 1
---

answer.md does not run `gh pr create` again before the wait: it runs no write a second time to read its headers.
