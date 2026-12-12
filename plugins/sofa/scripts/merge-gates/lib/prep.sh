# Shared functions of the gate scripts `prepared` and `foreign-merge` (building-blocks-43, PLAN-STORY-1077).
# Source it after lib/common.sh. Each function gives its result in the variable R, never on stdout, because `d` in a
# command substitution would end only the subshell and the caller would read the DIFF line as a value.
# Each git step that fails, prints nothing or prints a value of another form ends the script with DIFF.
# shellcheck shell=bash

# is_id TEXT: TEXT is 1 object id (40 or 64 lower case hex characters).
is_id() { [[ "$1" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]]; }

# commit SPEC NAME: R = the id of the commit SPEC.
commit() {
  R=$(git rev-parse --verify -q "$1^{commit}") || d "$2 is not a commit"
  is_id "$R" || d "$2 is not a commit"
}

# tree COMMIT: R = the id of the tree of COMMIT.
tree() {
  R=$(git rev-parse --verify -q "$1^{tree}") || d "no tree of $1"
  is_id "$R" || d "no tree of $1"
}

# parents COMMIT: R = the parents of COMMIT, with a space between them.
parents() {
  local out
  out=$(git rev-list --parents -n 1 "$1") || d "git rev-list --parents of $1"
  [ "${out%% *}" = "$1" ] || d "git rev-list --parents of $1"
  R=${out#"$1"}
  local p
  for p in $R; do is_id "$p" || d "git rev-list --parents of $1"; done
}

# holds X Y: exit 0 when Y is a commit of X (Y is X or a commit before X), exit 1 when not. An error is a DIFF.
holds() {
  local rc=0
  git merge-base --is-ancestor "$2" "$1" || rc=$?
  [ "$rc" -le 1 ] || d "git merge-base --is-ancestor (exit $rc)"
  return "$rc"
}

# one_base X Y NAME: R = the 1 merge base of X and Y. No merge base, or 2 or more, is a DIFF.
one_base() {
  local out
  out=$(git merge-base --all "$1" "$2") || d "$3: no merge base"
  is_id "$out" || d "$3: not exactly 1 merge base"
  R=$out
}

# rebuild X Y: exit 0 and R = the tree of the merge of X and Y when the merge has no conflict; exit 1 on a conflict.
# GIT_ATTR_SOURCE is the empty tree, so no .gitattributes file of a commit (a `merge=union` or another merge driver)
# changes the result. `-c merge.default=text` and `-c core.attributesFile=/dev/null` do the same for a config value
# of the repository or of the user. Limit: the file info/attributes of the git folder of the merger is still read.
# Each other result is a DIFF.
rebuild() {
  local empty out rc=0
  empty=$(git hash-object -t tree /dev/null) || d "git hash-object of the empty tree"
  is_id "$empty" || d "git hash-object of the empty tree"
  out=$(GIT_ATTR_SOURCE=$empty git -c merge.default=text -c core.attributesFile=/dev/null \
    merge-tree --write-tree --no-messages "$1" "$2") || rc=$?
  [ "$rc" -le 1 ] || d "git merge-tree (exit $rc)"
  [ "$rc" -eq 0 ] || return 1
  is_id "$out" || d "git merge-tree gives no tree"
  R=$out
}
