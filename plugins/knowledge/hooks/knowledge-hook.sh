#!/usr/bin/env bash
# knowledge-hook.sh: the PostToolUse hook of the knowledge plugin (standard section 9).
#
# For a Write or an Edit of a file in the knowledge graph, or for a Bash
# command that runs knowledge_graph.py, run three steps in this order:
#   1. knowledge_graph.py regen
#   2. knowledge_graph.py check                            (the brain check)
#   3. knowledge.py check --graph knowledge --cache-only   (the general check)
# Claude Code runs the hooks of one event in parallel, so one hook does the
# three steps. Any other tool call ends the hook at once, with no Python start.
#
# A Bash command runs knowledge_graph.py when the script is in command position:
# at the start of the command, after ; & | ( $( or a new line, or after
# variable assignments and uv run, python, python3, bash, env, or exec. A
# command that only names the script (grep, sed, cat, a PR text) does nothing,
# and text in quotes is not a command (see strip_quoted). The hook also drops
# each heredoc body and each # comment (a # at the start of a word, up to the end
# of the line).
# Known limits. The hook does nothing for these, though each one runs the script:
# a script path in quotes, a script that a variable holds
# (G="uv run .../knowledge_graph.py"; $G new ...), a command in "$(...)" inside
# double quotes, and a script that a heredoc body feeds to a shell. An apostrophe
# outside quotes opens a span, so the text up to the next apostrophe is not scanned.
#
# The hook runs the steps only when a file of the graph changed. The changed
# files are the files in the change list of knowledge_graph.py
# (<git dir>/knowledge-changed, one path for each line), and the file of an Edit
# or a Write. The hook takes the list with one mv, so a second hook run never
# reads it twice. A list with no changed file ends the hook with no output.
# When a Bash command leaves no list (a run that could not write it), the hook
# checks everything and shows every warning, as it did before the list.
# The hook keeps each line of a changed page (ERROR, WARN, and a SKIP line whose
# message starts with a page path), and gives 1 count line for each rule and
# level of the other pages. A line that names no page shows 1 time in a session
# (<git dir>/knowledge-hook-shown, by the session_id of the hook input).
# Both checks run each time.
# The root of a Bash command is the git root of the session folder (the cwd of
# the hook input), so a session in a worktree checks that worktree. An input
# with no cwd uses CLAUDE_PROJECT_DIR.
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
set -uo pipefail

json_get() {
  if command -v jq >/dev/null 2>&1; then
    jq -r "$1 // empty" 2>/dev/null
  else
    python3 -c "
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
  if python3 -c 'import sys; sys.version_info >= (3, 11) or sys.exit(1); import yaml, jsonschema' >/dev/null 2>&1; then
    runner=(python3); return 0
  fi
  return 1
}

# The awk program of strip_quoted. It reads the command one time, from left to
# right, so the time is linear in the length of the command (a loop in bash is
# not: ${s:i:1} costs O(i)). At each position, the first quote mark opens a span,
# and the same mark closes it. A backslash hides the next character, except
# inside single quotes. So an apostrophe inside a double-quoted text does not
# open a span. Do not use 2 passes (first '...', then "..."): the first pass
# would take that apostrophe. The program also drops the body of each heredoc
# (<<WORD, <<-WORD, <<'WORD', <<"WORD"), because a body is text and not a command.
# It also stops a line at a # that starts a word, as a shell does.
# "\047" is an apostrophe, because this text is inside single quotes.
STRIP_AWK='
function heredoc(   rest, word) {
  rest = substr(line, i + 2, 200)
  if (!match(rest, "^-?[ \t]*[\"\047\\\\]?[A-Za-z_][A-Za-z0-9_]*")) return 0
  word = substr(rest, 1, RLENGTH)
  nd++; dash[nd] = (substr(word, 1, 1) == "-")
  sub("^-?[ \t]*[\"\047\\\\]?", "", word); delim[nd] = word
  i += 2 + RLENGTH
  if (substr(line, i, 1) == "\047" || substr(line, i, 1) == "\"") i++
  return 1
}
{
  line = $0; len = length(line); i = 1; nd = 0
  while (i <= len) {
    c = substr(line, i, 1)
    if (q != "") {
      if (c == "\\" && q == "\"") { i += 2; continue }
      if (c == q) q = ""
    } else if (c == "\\") {
      printf "%s", substr(line, i, 2); i += 2; continue
    } else if (c == "#" && (i == 1 || substr(line, i - 1, 1) ~ /[ \t;&|(]/)) {
      break
    } else if (c == "\047" || c == "\"") {
      q = c
    } else if (c == "<" && substr(line, i, 2) == "<<" && substr(line, i + 2, 1) != "<" && heredoc()) {
      continue
    } else {
      printf "%s", c
    }
    i++
  }
  printf "\n"
  for (k = 1; k <= nd; k++)
    while ((getline body) > 0) {
      if (dash[k]) sub(/^\t+/, "", body)
      if (body == delim[k]) break
    }
}'

# Print the Bash command $1 with each quoted span and each heredoc body removed.
strip_quoted() {
  printf '%s' "$1" | LC_ALL=C awk "$STRIP_AWK"
}

# Exit 0 when the Bash command $1 runs the save script.
SAVE_SCRIPT=knowledge_graph.py
runs_save_script() {
  case "$1" in *"$SAVE_SCRIPT"*) ;; *) return 1 ;; esac # the common case: no quote scan
  local script="${SAVE_SCRIPT//./\\.}"
  local assign='([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+)*'
  local launcher='((uv[[:space:]]+run|python3?|bash|env|exec)([[:space:]]+-[^[:space:]]+)*[[:space:]]+)*'
  # One command for each line: split at ; & | ( and the new line, then match each
  # line at its start. Each step is linear in the length of the command (one big
  # regex with a search from each position is not). grep reads all its input, so
  # pipefail sees no SIGPIPE.
  strip_quoted "$1" | tr ';&|(' '\n\n\n\n' |
    LC_ALL=C grep -E "^[[:space:]]*${assign}${launcher}[^[:space:]]*${script}([[:space:])]|\$)" >/dev/null
}

input="$(cat)"
tool="$(printf '%s' "$input" | json_get '.tool_name' 'd.get("tool_name")')"
plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
save="$plugin_root/scripts/knowledge_graph.py"
general="$plugin_root/scripts/knowledge.py"

changed=""
case "$tool" in
  Bash)
    command="$(printf '%s' "$input" | json_get '.tool_input.command' 'd.get("tool_input", {}).get("command")')"
    runs_save_script "$command" || exit 0
    cwd="$(printf '%s' "$input" | json_get '.cwd' 'd.get("cwd")')"
    root="$(git -C "${cwd:-${CLAUDE_PROJECT_DIR:-$PWD}}" rev-parse --show-toplevel 2>/dev/null)" || exit 0
    [ -f "$root/.claude/knowledge.json" ] || exit 0
    ;;
  Write|Edit)
    path="$(printf '%s' "$input" | json_get '.tool_input.file_path' 'd.get("tool_input", {}).get("file_path")')"
    [ -n "$path" ] || exit 0
    case "$path" in /*) ;; *) path="$PWD/$path" ;; esac
    dir="$(cd "$(dirname "$path")" 2>/dev/null && pwd -P)" || exit 0
    root="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || exit 0
    [ -f "$root/.claude/knowledge.json" ] || exit 0
    ;;
  *) exit 0 ;;
esac
bundle="$(json_get '.graphs.knowledge.path' 'd.get("graphs", {}).get("knowledge", {}).get("path")' < "$root/.claude/knowledge.json")"
[ -n "$bundle" ] || exit 0
bundle_dir="$(cd "$root/$bundle" 2>/dev/null && pwd -P)" || exit 0
if [ "$tool" != Bash ]; then
  case "$dir/" in "$bundle_dir/"*) ;; *) exit 0 ;; esac
  changed="${dir#"$root"}/$(basename "$path")"
  changed="${changed#/}"
fi

# Take the change list. After the mv, no other hook run can read it.
list="$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)/knowledge-changed"
took_list=0
if [ -f "$list" ] && mv "$list" "$list.$$" 2>/dev/null; then
  took_list=1
  changed="$(printf '%s\n%s\n' "$changed" "$(cat "$list.$$")")"
  rm -f "$list.$$"
fi
changed="$(printf '%s\n' "$changed" | sed '/^$/d')"
# A list with no changed file means that the command changed nothing.
# No list at all means that no run wrote one, so check everything.
if [ -z "$changed" ] && [ "$took_list" = 1 ]; then exit 0; fi

if ! pick_runner "${KNOWLEDGE_PYTHON:-}"; then
  printf '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "%s"}}\n' \
    "knowledge hook: the regen and the checks did not run, because no uv and no python3 3.11 or newer with pyyaml and jsonschema was found. Install uv, or put its folder on PATH (for example /opt/homebrew/bin or ~/.local/bin), then run knowledge_graph.py regen and knowledge_graph.py check."
  exit 0
fi
run() { "${runner[@]}" "$@"; }

# No step of the hook writes a list, so a list never holds the writes of the hook.
export KNOWLEDGE_NO_CHANGE_LIST=1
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
# session saw. With no change list after a Bash command, each page counts as
# changed, as before the list.
git_dir="$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)"
shown_file="$git_dir/knowledge-hook-shown"
session="$(printf '%s' "$input" | json_get '.session_id' 'd.get("session_id")')"
all=0
if [ -z "$changed" ]; then all=1; fi
changed_file="$(mktemp)"; new_shown="$(mktemp)"
trap 'rm -f "$changed_file" "$new_shown"' EXIT
printf '%s\n' "$changed" > "$changed_file"
filtered="$(printf '%s\n%s\n' "$brain" "$general_out" | LC_ALL=C awk -F '\t' \
  -v all="$all" -v session="$session" -v changed_file="$changed_file" \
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
  if (all || (page in changed)) { print "K " $0; if (level == "ERROR") print "E"; return }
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
if command -v jq >/dev/null 2>&1; then
  jq -cn --arg c "$context" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $c}}'
else
  python3 -c '
import json, sys
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": sys.argv[1]}}))
' "$context"
fi
exit 0
