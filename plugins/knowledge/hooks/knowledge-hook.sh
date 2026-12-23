#!/usr/bin/env bash
# knowledge-hook.sh: the PostToolUse hook of the knowledge plugin (standard section 9).
#
# For a Write or an Edit of a file in the knowledge graph, run three steps in
# this order:
#   1. knowledge_graph.py regen
#   2. knowledge_graph.py check                            (the brain check)
#   3. knowledge.py check --graph knowledge --cache-only   (the general check)
# Claude Code runs the hooks of one event in parallel, so one hook does the
# three steps. Any other tool call ends the hook at once, with no Python start.
# A Bash command starts no step: each write command of knowledge_graph.py
# regenerates the graph itself (ADR-0028), and CI and the learn skill check a
# page that a shell command changes.
#
# The changed page is the file of the Write or the Edit. The hook keeps each
# line of the changed page (ERROR, WARN, and a SKIP line whose message starts
# with a page path), and gives 1 count line for each rule and level of the
# other pages. A line that names no page shows 1 time in a session
# (<git dir>/knowledge-hook-shown, by the session_id of the hook input).
# Both checks run each time.
#
#   no line after the filter          exit 0, no output
#   no error on a changed page        exit 0, the lines as additionalContext
#   an error on a changed page        exit 2, the lines on stderr
#   a failed step                     exit 2, its full output on stderr
#   no uv and no good python3         exit 0, the setup line as additionalContext
#
# KNOWLEDGE_PYTHON names the Python to use. The tests set it. When it is not
# set, the hook uses uv on PATH, then uv in the folders of BRAIN_UV_PATHS
# (separated by ":"; an empty value means no folder; default: $XDG_BIN_HOME,
# $XDG_DATA_HOME/../bin, ~/.local/bin, $CARGO_HOME/bin or ~/.cargo/bin,
# /opt/homebrew/bin, /usr/local/bin), then a python3 that is 3.11 or newer and
# has pyyaml and jsonschema.
#
# The hook reads and writes JSON with jq, then python3, then the runner above.
# With none of them, it says nothing.
set -uo pipefail
# UTF-8 in each step: bash keeps the bytes of the input in the locale C, and a
# script of the hook writes UTF-8 also on Windows, where the code page is not
# UTF-8. Python with -I ignores PYTHONUTF8, so json_get uses bytes.
export LC_ALL=C PYTHONUTF8=1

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
# run its own program (PLAN-SECURITY-77).
hook_runner() {
  pick_runner "${KNOWLEDGE_PYTHON:-}" || return 1
  if [ "${runner[1]:-}" = run ]; then runner+=(--directory "$plugin_root"); fi
}

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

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
save="$plugin_root/scripts/knowledge_graph.py"
general="$plugin_root/scripts/knowledge.py"

case "$tool" in
  Write|Edit)
    path="$(printf '%s' "$input" | json_get '.tool_input.file_path' 'd.get("tool_input", {}).get("file_path")')"
    [ -n "$path" ] || exit 0
    # Claude Code on Windows gives C:\a\b, also in Git Bash.
    case "$path" in [A-Za-z]:[\\/]*) path="${path//\\//}" ;; /*) ;; *) path="$PWD/$path" ;; esac
    dir="$(cd "$(dirname "$path")" 2>/dev/null && pwd -P)" || exit 0
    root="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || exit 0
    # On Windows, git prints C:/a and pwd prints /c/a. The 2 paths need 1 form.
    root="$(cd "$root" 2>/dev/null && pwd -P)" || exit 0
    [ -f "$root/.claude/knowledge.json" ] || exit 0
    ;;
  *) exit 0 ;;
esac
bundle="$(json_get '.graphs.knowledge.path' 'd.get("graphs", {}).get("knowledge", {}).get("path")' < "$root/.claude/knowledge.json")"
[ -n "$bundle" ] || exit 0
bundle_dir="$(cd "$root/$bundle" 2>/dev/null && pwd -P)" || exit 0
case "$dir/" in "$bundle_dir/"*) ;; *) exit 0 ;; esac
changed="${dir#"$root"}/$(basename "$path")"
changed="${changed#/}"

if ! hook_runner; then
  printf '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "%s"}}\n' \
    "knowledge hook: the regen and the checks did not run, because no uv and no python3 3.11 or newer with pyyaml and jsonschema was found. Install uv, or put its folder on PATH (for example /opt/homebrew/bin or ~/.local/bin), then run knowledge_graph.py regen and knowledge_graph.py check."
  exit 0
fi
run() { "${runner[@]}" "$@"; }

if ! out="$(run "$save" --root "$root" regen 2>&1)"; then
  printf 'knowledge hook: knowledge_graph.py regen failed:\n%s\n' "$out" >&2
  exit 2
fi
# Both checks run, also after an error of the first one, because the filter
# below decides from the findings of both.
brain="$(run "$save" --root "$root" check 2>&1)"; brain_rc=$?
general_out="$(run "$general" --root "$root" check --graph knowledge --cache-only 2>&1)"; general_rc=$?
# A check failed as a step when its exit code is not 0 or 1, or when it exits 1
# with no ERROR finding line (a data or a file error). Then the hook shows the
# full output and exits 2, as before the filter.
FINDING_RE='^ERROR: .+:[0-9]+ \['
failed_step() { # $1 name, $2 exit code, $3 output
  if [ "$2" = 0 ]; then return 1; fi
  if [ "$2" = 1 ] && grep -Eq "$FINDING_RE" <<<"$3"; then return 1; fi
  printf 'knowledge hook: %s failed:\n%s\n' "$1" "$3" >&2
  return 0
}
failed_step "the brain check (knowledge_graph.py check)" "$brain_rc" "$brain" && exit 2
failed_step "the general check (knowledge.py check)" "$general_rc" "$general_out" && exit 2

# The filter (standard section 9). A finding line names a page: the hook keeps
# it when the page changed, and counts it in the line of its rule and level
# when the page did not change. A SKIP line names a page when its message
# starts with a path that has a /. A line that names no page shows one time in
# a session: the file <git dir>/knowledge-hook-shown keeps the lines that this
# session saw.
git_dir="$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)"
shown_file="$git_dir/knowledge-hook-shown"
session="$(printf '%s' "$input" | json_get '.session_id' 'd.get("session_id")')"
changed_file="$(mktemp)"; new_shown="$(mktemp)"
trap 'rm -f "$changed_file" "$new_shown"' EXIT
printf '%s\n' "$changed" > "$changed_file"
filtered="$(printf '%s\n%s\n' "$brain" "$general_out" | LC_ALL=C awk -F '\t' \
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
  printf 'knowledge hook: the checks found errors on the changed pages. Correct the page:\n%s\n' "$notes" >&2
  exit 2
fi
[ -n "$notes" ] || exit 0
context="The knowledge checks gave notes after the change:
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
