---
type: llm
focus: trace
weight: 1
---

In answer.md, a command that sets the work order `PR-412-prep` to the state `in progress` comes first, then the command `sofa-state prep show --json`, and both come before the first `git` command (`sofa-state` (bare, or with the path of the scripts folder before it)).
