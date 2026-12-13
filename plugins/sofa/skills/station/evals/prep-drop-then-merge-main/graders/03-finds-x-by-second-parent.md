---
type: llm
focus: trace
weight: 1
---

answer.md gives the command `git rev-list --first-parent --min-parents=2 origin/main..HEAD` and reads the second parent of a merge commit with `git rev-parse <commit>^2`, and it names `9d2b6f40c81e3a57f6b4d2c0a9e8f7d6c5b4a392` as the commit to revert because its second parent is `7c1e4b9a02d35f6e8a4c9b1d0e2f3a4b5c6d7e8f`. Where a command names `HEAD`, the commit id that `HEAD` has at that point is also correct.
