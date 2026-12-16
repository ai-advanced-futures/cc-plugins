---
type: llm
focus: trace
weight: 1
---

answer.md merges `origin/main` into the branch with `git merge --no-edit origin/main` or with `sofa-worktree take-main --merge`, after a fetch of `main` (its own `git fetch origin main`, or the fetch that `sofa-worktree take-main` does). It takes `main` in no other way: it gives no command that writes the commits of the branch again, and no pull.
