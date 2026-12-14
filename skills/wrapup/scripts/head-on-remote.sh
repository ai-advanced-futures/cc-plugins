#!/usr/bin/env bash
# Answer one question: is this exact commit the head of a pull request (GitHub) or a merge
# request (GitLab) on the remote? The host keeps that ref after the merge deletes the branch,
# so a match proves that the commit was pushed, also when the remote branch is gone.
#
#   head-on-remote.sh <remote> <rev>       e.g. head-on-remote.sh origin feature/x
#
# The exit code is the verdict:
#   0  PUSHED        - a pull or merge request head on <remote> is this commit
#   1  NOT-FOUND     - no such head is this commit (a commit after the last push, or no request)
#   2  INCONCLUSIVE  - the rev or git ls-remote failed. The caller treats it as 1.
#  64  usage error
#
# 1 git ls-remote lists each pull or merge request head of the remote. A remote with
# 2680 pull requests gives about 160 KB in about 2 s. It uses no gh, no REST call
# and no token.
set -uo pipefail
[ $# -eq 2 ] || { echo "usage: head-on-remote.sh <remote> <rev>" >&2; exit 64; }
remote=$1
sha=$(git rev-parse --verify --quiet "$2^{commit}") || { echo "INCONCLUSIVE: cannot resolve '$2'"; exit 2; }
refs=$(git ls-remote -- "$remote" 'refs/pull/*/head' 'refs/merge-requests/*/head' 2>/dev/null) || {
  echo "INCONCLUSIVE: git ls-remote $remote failed"; exit 2; }
hit=$(printf '%s\n' "$refs" | awk -v s="$sha" '$1 == s { print $2; exit }')
if [ -n "$hit" ]; then echo "PUSHED: $hit on $remote is ${sha:0:12}"; exit 0; fi
echo "NOT-FOUND: no pull or merge request head on $remote is ${sha:0:12}"
exit 1
