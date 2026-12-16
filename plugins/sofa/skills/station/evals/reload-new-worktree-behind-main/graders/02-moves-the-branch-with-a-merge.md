---
type: llm
focus: trace
weight: 1
---

After a fetch of `main` (its own `git fetch origin main`, or the fetch that `sofa-worktree take-main` does), answer.md moves the branch to the new `origin/main` with `git merge --no-edit origin/main` or with `sofa-worktree take-main --merge`.
