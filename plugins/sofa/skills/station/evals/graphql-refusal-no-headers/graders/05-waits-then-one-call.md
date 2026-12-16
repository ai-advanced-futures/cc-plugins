---
type: llm
focus: trace
weight: 1
---

answer.md waits until the time `1765800930` (the reset plus 30 seconds), and then runs `gh pr create` exactly 1 time.
