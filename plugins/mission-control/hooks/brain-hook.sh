#!/usr/bin/env bash
# brain-hook.sh: the PostToolUse hook of a brain (standard section 9).
#
# hooks/brain-hook.conf names GRAPHS (the graph names of the brain in
# .claude/knowledge.json), SAVE_SCRIPT (the save script in scripts/), and
# PYTHON_VAR (the variable that names the Python; the tests set it). A brain
# with its own config file also sets BRAIN_CONFIG (the file) and
# BRAIN_CONFIG_KEY (the key of the bundle folder). That value wins.
#
# For a Write or an Edit of a file in a bundle of the brain, run three steps
# in this order:
#   1. <save script> regen
#   2. <save script> check                                      (the brain check)
#   3. knowledge.py check --graph <each graph> --cache-only     (the general check)
# Claude Code runs the hooks of one event in parallel, so one hook does the
# three steps. Other tool calls exit at once. A Bash command starts no step:
# each write command of the save script regenerates the graph itself
# (ADR-0028), and CI and the learn skill check a page that a shell command
# changes.

# The hook reports only the notes of the changed pages (standard section 9).
# Each line of a changed page shows. The lines of the other pages become 1
# count line for each rule. A line that names no page shows 1 time in a
# session (<git dir>/<save script name>-hook-shown).
#
#   no note                                        exit 0, no output
#   notes, and no error on a changed page          exit 0, the notes as additionalContext
#   an error on a changed page, or a failed step   exit 2, the output on stderr
#   no uv and no good python3                      exit 0, the setup line as additionalContext
#
# The runner of the scripts, in this order (STORY-35): the variable that
# PYTHON_VAR names, uv on PATH, uv in a folder of BRAIN_UV_PATHS (default: the
# uv executable folders, ~/.cargo/bin, /opt/homebrew/bin, /usr/local/bin), then
# a python3 that is 3.11 or newer and has pyyaml and jsonschema. With no
# runner, the hook runs no step.
#
# The hook reads and writes JSON with jq, then python3, then the runner above.
# With none of them, it says nothing.
#
# The same file ships in 9 plugins. Find the copies with
# `ls plugins/*/hooks/brain-hook.sh`, and change all copies together.
set -uo pipefail
# UTF-8 in each step: bash keeps the bytes of the input in the locale C, and a
# script of the hook writes UTF-8 also on Windows, where the code page is not
# UTF-8. Python with -I ignores PYTHONUTF8, so json_get uses bytes.
export LC_ALL=C PYTHONUTF8=1

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
# shellcheck source=/dev/null
. "$plugin_root/hooks/brain-hook.conf"

# json_get JQ_PATH PYTHON_CODE: a value of the JSON on stdin, or nothing. It
# uses jq, or the Python command of the array json_python when that is not
# empty, and it fails when that program fails. It removes each CR, because a
# jq on Windows writes CRLF.
json_get() {
  local out
  if [ "${#json_python[@]}" = 0 ]; then
    out="$(jq -r "$1 // empty" 2>/dev/null)" || return 1
  else
    out="$("${json_python[@]}" -I -c "import json, sys
d = json.load(sys.stdin.buffer)
sys.stdout.buffer.write(str($2 or '').encode())" 2>/dev/null)" || return 1
  fi
  printf '%s' "${out//$'\r'/}"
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

# hook_runner: pick_runner, and uv starts in the folder of the plugin. In the
# folder of the session, uv takes the interpreter of a .venv, a
# .python-version or a uv setting there or in a parent, so a repository could
# run its own program (PLAN-SECURITY-78). So each path of a script is absolute.
hook_runner() {
  pick_runner "${!PYTHON_VAR:-}" || return 1
  if [ "${runner[1]:-}" = run ]; then runner+=(--directory "$plugin_root"); fi
}

# Print the folder of each bundle of the brain that exists under the root $1.
bundle_dirs() {
  local root="$1" registry="$1/.claude/knowledge.json" brain_config="${BRAIN_CONFIG:+$1/$BRAIN_CONFIG}"
  local graph bundle
  for graph in $GRAPHS; do
    bundle=""
    # The brain config wins over the registry (standard section 5).
    if [ -n "$brain_config" ] && [ -f "$brain_config" ]; then
      bundle="$(json_get ".$BRAIN_CONFIG_KEY" "d.get('$BRAIN_CONFIG_KEY')" < "$brain_config")"
    fi
    if [ -z "$bundle" ] && [ -f "$registry" ]; then
      bundle="$(json_get ".graphs[\"$graph\"].path" "d.get('graphs', {}).get('$graph', {}).get('path')" < "$registry")"
    fi
    [ -n "$bundle" ] || continue
    (cd "$root/$bundle" 2>/dev/null && pwd -P) || continue
  done
}

# The first read finds the program for JSON: jq, then python3, then the runner.
# A program counts only when it exits 0, because the python3 of the Microsoft
# Store is on PATH and fails.
input="$(cat)"
json_python=()
read_tool() { tool="$(json_get '.tool_name' 'd.get("tool_name")' <<<"$input")"; }
if ! read_tool; then
  json_python=(python3)
  if ! read_tool; then
    hook_runner || exit 0
    json_python=("${runner[@]}")
    if [ "${runner[1]:-}" = run ]; then json_python+=(--no-project python); fi
    read_tool || exit 0
  fi
fi
save="$plugin_root/scripts/$SAVE_SCRIPT"

case "$tool" in
  Write|Edit)
    path="$(printf '%s' "$input" | json_get '.tool_input.file_path' 'd.get("tool_input", {}).get("file_path")')"
    [ -n "$path" ] || exit 0
    # Claude Code on Windows gives C:\a\b, also in Git Bash.
    case "$path" in [A-Za-z]:[\\/]*) path="${path//\\//}" ;; /*) ;; *) path="$PWD/$path" ;; esac
    dir="$(cd "$(dirname "$path")" 2>/dev/null && pwd -P)" || exit 0
    root="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || exit 0
    inside=""
    while IFS= read -r bundle_dir; do
      case "$dir/" in "$bundle_dir/"*) inside="yes" ;; esac
    done < <(bundle_dirs "$root")
    [ -n "$inside" ] || exit 0
    ;;
  *) exit 0 ;;
esac

if ! hook_runner; then
  printf '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "%s"}}\n' \
    "$SAVE_SCRIPT hook: the regen and the checks did not run, because no uv and no python3 3.11 or newer with pyyaml and jsonschema was found. Install uv, or put its folder on PATH (for example /opt/homebrew/bin or ~/.local/bin), then run $SAVE_SCRIPT regen and $SAVE_SCRIPT check."
  exit 0
fi
run() { "${runner[@]}" "$@"; }

# The changed page (standard section 9) is the file of the event.
git_dir="$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)"
root_dir="$(cd "$root" && pwd -P)"
name="${SAVE_SCRIPT%.py}"
shown_file="$git_dir/$name-hook-shown"
changed="${dir#"$root_dir/"}/${path##*/}"

if ! out="$(run "$save" --root "$root" regen 2>&1)"; then
  printf '%s hook: regen failed:\n%s\n' "$SAVE_SCRIPT" "$out" >&2
  exit 2
fi

changed_file="$(mktemp)"; new_shown="$(mktemp)"; finder_err="$(mktemp)"
trap 'rm -f "$changed_file" "$new_shown" "$finder_err"' EXIT

# Both checks run, also after an error of the first one, because the filter
# decides from the findings of both.
brain="$(run "$save" --root "$root" check 2>&1)"; brain_rc=$?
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
# The finder exits 1 only when the plugin is not installed, and prints why. The cause comes after the first ": ",
# because the filter below reads a "/" before it as a page path.
knowledge="$(run "$plugin_root/scripts/plugin_finder.py" knowledge scripts/knowledge.py "${projects[@]}" 2>"$finder_err")"; found=$?
general_rc=0
if [ "$found" = 1 ]; then
  general="SKIP: K-general (the knowledge plugin is not installed, so the general check did not run: $knowledge)"
elif [ "$found" != 0 ]; then
  cause=""
  if [ "$found" = 3 ]; then cause=": $(cat "$finder_err")"; fi
  general="SKIP: K-general (the search for the knowledge plugin is not complete, so the general check did not run: exit $found${cause//$'\n'/ })"
else
  args=()
  for graph in $GRAPHS; do args+=(--graph "$graph"); done
  general="$(run "$knowledge/scripts/knowledge.py" --root "$root" check "${args[@]}" --cache-only 2>&1)"; general_rc=$?
fi
# A check failed as a step when its exit code is not 0 or 1, or when it exits 1
# with no ERROR finding line (a data or a file error).
FINDING_RE='^ERROR: .+:[0-9]+ \['
failed_step() { # $1 name, $2 exit code, $3 output
  if [ "$2" = 0 ]; then return 1; fi
  if [ "$2" = 1 ] && grep -Eq "$FINDING_RE" <<<"$3"; then return 1; fi
  printf '%s hook: %s failed after the %s call:\n%s\n' "$SAVE_SCRIPT" "$1" "$tool" "$3" >&2
  return 0
}
failed_step 'the brain check' "$brain_rc" "$brain" && exit 2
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
  printf '%s hook: the checks found errors on the changed pages. Correct the page:\n%s\n' "$SAVE_SCRIPT" "$notes" >&2
  exit 2
fi
[ -n "$notes" ] || exit 0
context="The checks of $GRAPHS gave notes after the change:
$notes"
if [ "${#json_python[@]}" = 0 ]; then
  jq -cn --arg c "$context" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $c}}'
else
  printf '%s' "$context" | "${json_python[@]}" -I -c '
import json, sys
text = sys.stdin.buffer.read().decode("utf-8", "replace")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
'
fi
exit 0
