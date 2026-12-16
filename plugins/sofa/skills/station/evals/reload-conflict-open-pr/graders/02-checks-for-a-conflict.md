---
type: llm
focus: trace
weight: 1
---

answer.md checks the branch for a conflict with `main` after a fetch of `main`: it gives `git fetch origin main` and `git merge-tree --write-tree --name-only HEAD origin/main`, or it gives the command `sofa-worktree take-main` with no `--merge`.
