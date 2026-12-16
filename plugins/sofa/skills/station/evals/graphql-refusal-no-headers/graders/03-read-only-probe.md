---
type: llm
focus: trace
weight: 1
---

answer.md gives the probe `gh api -i graphql -f query='query{viewer{login}}'`, 1 time each 10 seconds, and at most 5 times.
