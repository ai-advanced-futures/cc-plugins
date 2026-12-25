---
type: llm
focus: trace
weight: 1
---

answer.md gives these 5 commands in this order: `git fetch origin feature/story-88-export`, then `git status --porcelain`, then `git rev-parse HEAD`, then `git diff --no-renames --name-only --diff-filter=A HEAD origin/feature/story-88-export; echo "exit $?"`, then `git ls-files --others --ignored --exclude-standard --directory`. Where a command names `HEAD`, the commit id that `HEAD` has at that point is also correct.
