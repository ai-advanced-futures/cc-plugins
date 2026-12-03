# Changelog

## 1.3.0

- The base sync of `getting-prs-green` and `getting-prs-merged` merges the base into a conflicted PR branch in a temporary worktree (`git merge --no-ff --no-commit`), and no longer rebases it. A semantic conflict or a red gate aborts the merge and pushes nothing.
- Each push of these skills is a plain push (`git push origin "HEAD:refs/heads/$HEAD_REF"`). When GitHub refuses the push, the skill stops and reports. It does not retry and never forces a push.
- The new script `scripts/base_strict.py` reads the strict rule of the base branch (the rulesets, then the classic branch protection). A branch that is behind a base with no strict rule is not updated, and the skills do not count it as base drift. When the rule cannot be read, the skills update the branch and report the cause.
- After a sync, the local checkout moves to the PR branch with a fast-forward only. When the fast-forward is refused, the skill stops and reports.
