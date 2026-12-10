#!/usr/bin/env bash
# regen-hook.sh: the PostToolUse hook of the business-domain plugin, for Write
# and Edit.
#
# After a Write or an Edit inside the bundle, run `ddd.py regen`, `ddd.py
# check`, then `knowledge.py check --graph ddd --cache-only`. A Bash command
# starts no step: each write command of ddd.py regenerates its own output
# (ADR-0028), and CI and the learn skill check a page that a shell command
# changes. This hook runs after the tool, not before it.
#
# The hook keeps each line of a changed page (ERROR, WARN, and a SKIP line whose
# message starts with a page path), and gives 1 count line for each rule and
# level of the other pages. The changed page is the file of the event. A line
# that names no page shows 1 time in a session (<git dir>/ddd-hook-shown, by
# the session_id of the hook input). Both checks run each time.
#
# Exit 0 at once when the edited file is not inside a bundle. This hook runs
# after each Write and Edit call in each repository where the plugin is
# installed, so that path starts no Python import.
#
#   no line after the filter          exit 0, no output
#   no error on a changed page        exit 0, the lines as additionalContext
#   an error on a changed page        exit 2, the lines on stderr
#   a failed step                     exit 2, its full output on stderr
#
# The runner of ddd.py and knowledge.py, in this order (STORY-35): DDD_PYTHON
# (the tests set it), uv on PATH, uv in a folder of BRAIN_UV_PATHS (default: the
# uv executable folders, ~/.cargo/bin, /opt/homebrew/bin, /usr/local/bin), then
# a python3 that is 3.11 or newer and has pyyaml and jsonschema. With no runner,
# the hook runs no step, gives 1 setup line as additionalContext, and exits 0.
set -uo pipefail

# json_get JQ_FILTER PYTHON_EXPR: one string of the JSON on stdin, or empty.
# PYTHON_EXPR reads the parsed JSON as `d`. python3 is used when jq is absent.
json_get() {
  if command -v jq >/dev/null 2>&1; then
    jq -r "$1 // empty" 2>/dev/null
  else
    python3 -I -c "
import json, sys
try:
    d = json.load(sys.stdin)
    print($2 or '')
except Exception:
    print('')
" 2>/dev/null
  fi
}

# pick_runner PYTHON: fill the array runner with the command that starts a
# script. PYTHON is the value of the Python variable of the hook (the tests set
# it). Then uv on PATH, then uv in the folders of BRAIN_UV_PATHS (default: the
# uv executable folders, the folder of uv installers before 0.5.0, and the
# Homebrew folders), then a python3 that is 3.11
# or newer and has pyyaml and jsonschema. Return 1 when no runner is found.
pick_runner() {
  local dir dirs cargo
  if [ -n "$1" ]; then runner=("$1"); return 0; fi
  if command -v uv >/dev/null 2>&1; then runner=(uv run --quiet); return 0; fi
  if [ -n "${BRAIN_UV_PATHS+set}" ]; then
    dirs="$BRAIN_UV_PATHS"
  else
    cargo="${CARGO_HOME:-${HOME:+$HOME/.cargo}}"
    dirs="${XDG_BIN_HOME:-}:${XDG_DATA_HOME:+$XDG_DATA_HOME/../bin}:${HOME:+$HOME/.local/bin}:${cargo:+$cargo/bin}:/opt/homebrew/bin:/usr/local/bin"
  fi
  while [ -n "$dirs" ]; do
    dir="${dirs%%:*}"
    case "$dirs" in *:*) dirs="${dirs#*:}" ;; *) dirs="" ;; esac
    if [ -n "$dir" ] && [ -f "$dir/uv" ] && [ -x "$dir/uv" ]; then
      runner=("$dir/uv" run --quiet); return 0
    fi
  done
  if python3 -P -c 'import sys; sys.version_info >= (3, 11) or sys.exit(1); import yaml, jsonschema' >/dev/null 2>&1; then
    runner=(python3); return 0
  fi
  return 1
}

SAVE_SCRIPT=ddd.py

input="$(cat)"
tool="$(printf '%s' "$input" | json_get '.tool_name' 'd.get("tool_name")')"
case "$tool" in
  Write|Edit)
    path="$(printf '%s' "$input" | json_get '.tool_input.file_path' 'd.get("tool_input", {}).get("file_path")')"
    [ -n "$path" ] || exit 0
    case "$path" in
      /*) ;;
      *) path="$PWD/$path" ;;
    esac

    # The physical directory of the file, so a symlink in the path cannot
    # hide that the file is inside the bundle.
    dir="$(cd "$(dirname "$path")" 2>/dev/null && pwd -P)" || exit 0
    root="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || exit 0
    config="$root/.claude/ddd.json"
    [ -f "$config" ] || exit 0

    bundle="$(json_get '.dir' 'd.get("dir")' < "$config")"
    [ -n "$bundle" ] || exit 0
    # The physical bundle directory too, so `./docs/domain`, `docs//domain`,
    # or a symlink in the configured path gives the same text as $dir.
    bundle_dir="$(cd "$root/$bundle" 2>/dev/null && pwd -P)" || exit 0
    case "$dir/" in
      "$bundle_dir/"*) ;;
      *) exit 0 ;;
    esac
    ;;
  *) exit 0 ;;
esac

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
script="$plugin_root/scripts/ddd.py"
if ! pick_runner "${DDD_PYTHON:-}"; then
  printf '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "%s"}}\n' \
    "business-domain hook: the regen and the checks did not run, because no uv and no python3 3.11 or newer with pyyaml and jsonschema was found. Install uv, or put its folder on PATH (for example /opt/homebrew/bin or ~/.local/bin), then run ddd.py regen and ddd.py check."
  exit 0
fi
runner+=("$script")

# The changed page (standard section 9) is the file of the event.
git_dir="$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)"
name="${SAVE_SCRIPT%.py}"
shown_file="$git_dir/$name-hook-shown"
changed="${dir#"$(cd "$root" && pwd -P)/"}/$(basename "$path")"

if ! out="$("${runner[@]}" --root "$root" regen 2>&1)"; then
  printf 'business-domain hook: `ddd.py regen` failed after the edit of %s:\n%s\n' "$path" "$out" >&2
  exit 2
fi

changed_file="$(mktemp)"; new_shown="$(mktemp)"
trap 'rm -f "$changed_file" "$new_shown"' EXIT

# Both checks run, also after an error of the first one, because the filter
# decides from the findings of both.
brain="$("${runner[@]}" --root "$root" check 2>&1)"; brain_rc=$?
# The project folders of the root, as projects_of of knowledge gives them (PLAN-STORY-832): the root, then the
# main folder of a linked worktree. The probe then takes the install of this project before the cache.
projects=(--project "$root")
common="$(git -C "$root" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || common=""
case "$common" in
  */.git) main_folder="$(cd "${common%/.git}" 2>/dev/null && pwd -P)" || main_folder=""
          if [ -n "$main_folder" ] && [ "$main_folder" != "$(cd "$root" && pwd -P)" ]; then
            projects+=(--project "$main_folder")
          fi ;;
esac
knowledge="$(bash "$plugin_root/scripts/probe-plugin.sh" knowledge scripts/knowledge.py "${projects[@]}")"
if [ -z "$knowledge" ]; then
  general="SKIP: K-general (the knowledge plugin is not installed, so the general check did not run)"; general_rc=0
else
  general="$("${runner[0]}" "${runner[@]:1:$((${#runner[@]}-2))}" "$knowledge/scripts/knowledge.py" --root "$root" check --graph ddd --cache-only 2>&1)"; general_rc=$?
fi
# A check failed as a step when its exit code is not 0 or 1, or when it exits 1
# with no ERROR finding line (a data or a file error).
FINDING_RE='^ERROR: .+:[0-9]+ \['
failed_step() { # $1 name, $2 exit code, $3 output
  if [ "$2" = 0 ]; then return 1; fi
  if [ "$2" = 1 ] && grep -Eq "$FINDING_RE" <<<"$3"; then return 1; fi
  printf 'business-domain hook: %s failed after the %s call for %s:\n%s\n' "$1" "$tool" "$path" "$3" >&2
  return 0
}
failed_step '`ddd.py check`' "$brain_rc" "$brain" && exit 2
failed_step 'the general check' "$general_rc" "$general" && exit 2

# The filter (standard section 9): the same text in each brain hook.
session="$(printf '%s' "$input" | json_get '.session_id' 'd.get("session_id")')"
printf '%s\n' "$changed" > "$changed_file"
filtered="$(printf '%s\n%s\n' "$brain" "$general" | LC_ALL=C awk -F '\t' \
  -v session="$session" -v changed_file="$changed_file" \
  -v shown_file="$shown_file" -v new_shown="$new_shown" '
BEGIN {
  while ((getline l < changed_file) > 0) if (l != "") changed[l] = 1
  if (session != "")
    while ((getline l < shown_file) > 0) {
      tab = index(l, "\t")
      if (tab && substr(l, 1, tab - 1) == session) { seen[substr(l, tab + 1)] = 1; print l > new_shown }
    }
  word["ERROR"] = "errors"; word["WARN"] = "warnings"; word["SKIP"] = "SKIP lines"
}
function page_line(level, page, rule) {
  if (page in changed) { print "K " $0; if (level == "ERROR") print "E"; return }
  count[level " " rule]++
}
function no_page_line() {
  if (session != "" && ($0 in seen)) return
  if (session != "") { seen[$0] = 1; print session "\t" $0 > new_shown }
  print "K " $0
}
/^(ERROR|WARN): .+:[0-9]+ \[[^]]+\]/ {
  level = substr($0, 1, index($0, ":") - 1)
  rest = substr($0, length(level) + 3)
  page = rest; sub(/:[0-9]+ \[.*/, "", page)
  rule = rest; sub(/^[^[]*\[/, "", rule); sub(/\].*/, "", rule)
  page_line(level, page, rule); next
}
/^(ERROR|WARN|SKIP): / {
  if ($0 ~ /^SKIP: [^ ]+ \([^:]*\/[^:]*: /) {
    rule = $0; sub(/^SKIP: /, "", rule); sub(/ .*/, "", rule)
    page = $0; sub(/^SKIP: [^ ]+ \(/, "", page); sub(/: .*/, "", page)
    page_line("SKIP", page, rule); next
  }
  no_page_line(); next
}
END {
  n = 0
  for (k in count) keys[++n] = k
  for (i = 2; i <= n; i++) for (j = i; j > 1 && order(keys[j]) < order(keys[j - 1]); j--) { t = keys[j]; keys[j] = keys[j - 1]; keys[j - 1] = t }
  for (i = 1; i <= n; i++) {
    split(keys[i], p, " ")
    print "K " p[2] " " word[p[1]] " on pages that did not change: " count[keys[i]] "."
  }
}
function order(k,   p) { split(k, p, " "); return (p[1] == "ERROR" ? 1 : p[1] == "WARN" ? 2 : 3) " " p[2] }
')"
if [ -n "$session" ] && [ -n "$git_dir" ]; then mv "$new_shown" "$shown_file" 2>/dev/null; fi
notes="$(printf '%s\n' "$filtered" | sed -n 's/^K //p')"
if grep -qx 'E' <<<"$filtered"; then
  printf 'business-domain hook: the checks found errors after the %s call for %s. Correct the page:\n%s\n' "$tool" "$path" "$notes" >&2
  exit 2
fi

if [ -n "$notes" ]; then
  context="ddd.py check gave notes after the $tool call for $path:
$notes"
  if command -v jq >/dev/null 2>&1; then
    jq -cn --arg c "$context" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $c}}'
  else
    python3 -I -c '
import json, sys
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                         "additionalContext": sys.argv[1]}}))
' "$context"
  fi
fi
exit 0
