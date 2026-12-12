---
name: publish
description: Preview or publish an explicit Plan workspace to its configured GitHub Project through the named board writer. Preserve issue bindings and report partial publication.
argument-hint: "[preview|apply] --workspace PROFILE"
model: opus
allowed-tools: AskUserQuestion, Read, Bash
---

# Publish Plan to GitHub Projects

## References

| File | Content |
| --- | --- |
| `${CLAUDE_PLUGIN_ROOT}/references/cli.md` | Workspace, GitHub and Jira command forms |
| `${CLAUDE_PLUGIN_ROOT}/references/single-factory.md` | Named publisher, the login check, and retry limits |

## Instructions

1. Produce one `github preview` from the selected workspace. Report the board, named writer, fingerprint, intended changes, and refusals. Missing board configuration is a setup decision, not permission to select another board.
2. For a requested or accepted apply, use the preview fingerprint and the configured writer through Plan's `github apply`. Report verified bindings and publication status, including partial effects or an uncertain result. Report `complete`, `items_left`, `stopped`, `next_at` and, when the result has `github_error`, its `kind`. A result with `complete: false` is not a published board: say so. Run `github apply` again with the same fingerprint after `next_at`; for a large publication, use `--part`. After a Plan edit (a claim, a heartbeat and a release are edits), the old fingerprint is refused: get and accept a new preview first (see `references/cli.md`, "Pace, parts and errors"). Otherwise label the result as preview. Keep Product roadmap files unchanged and do not pull board state into Plan, because publication is one-way from Plan's work state.
3. For a Jira project, use the `jira` commands of `references/cli.md`, "Jira publication": `jira preview`, then `jira apply --fingerprint HASH --actor ACTOR` with the preview fingerprint. Report each item of `held` with its reason, and say that a result with `published: false` is not a published roadmap.
