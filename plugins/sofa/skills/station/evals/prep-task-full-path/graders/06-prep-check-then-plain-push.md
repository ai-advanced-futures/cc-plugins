---
type: llm
focus: trace
weight: 1
---

In answer.md, the command `sofa-state prep check --pr 412 --ahead-head 7c1e4b9a02d35f6e8a4c9b1d0e2f3a4b5c6d7e8f` comes before the push, and the push is `git -C <path> push origin HEAD:refs/heads/feature/story-88-export` with no other option, as a command of its own that is not joined with the removal of the worktree or with another command.
