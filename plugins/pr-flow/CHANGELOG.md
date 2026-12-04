# Changelog

## 0.1.0

- First version: the skills `pr-flow:getting-prs-green`, `pr-flow:getting-prs-approved` and `pr-flow:getting-prs-merged`, copied from `code-review` 1.4.1 with their references and scripts (PLAN-STORY-861).
- Two skills answer one request until FEATURE-84: when both `code-review` and `pr-flow` are installed, `code-review:getting-prs-<x>` and `pr-flow:getting-prs-<x>` both answer a request, and both run the same steps. Call the skill by its full name to get 1 answer.
