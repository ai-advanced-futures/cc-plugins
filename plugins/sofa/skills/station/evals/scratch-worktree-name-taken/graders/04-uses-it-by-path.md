---
type: llm
focus: trace
weight: 1
---

answer.md runs `make check` by the path of the scratch worktree (`cd <path> && make check` in 1 command, or `make -C <path> check`), and it does not call `EnterWorktree` (a tool for the item worktree of station Rule 3).
