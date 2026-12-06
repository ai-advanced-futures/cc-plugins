#!/usr/bin/env bash
# brain-hook.sh: the PostToolUse hook of a brain (standard section 9).
#
# hooks/brain-hook.conf names GRAPHS (the graph names of the brain in
# .claude/knowledge.json), SAVE_SCRIPT (the save script in scripts/), and
# PYTHON_VAR (the variable that names the Python; the tests set it). A brain
# with its own config file also sets BRAIN_CONFIG (the file) and
# BRAIN_CONFIG_KEY (the key of the bundle folder). That value wins.
#
# For a Write or an Edit of a file in a bundle of the brain, or for a Bash
# command that runs the save script, run three steps in this order:
#   1. <save script> regen
#   2. <save script> check                                      (the brain check)
#   3. knowledge.py check --graph <each graph> --cache-only     (the general check)
# Claude Code runs the hooks of one event in parallel, so one hook does the
# three steps. A single read query or regen --check exits without these steps.
# A Bash command that changed no file of a bundle of the brain does no step.
# READ_COMMANDS in brain-hook.conf lists the read queries. Other tool calls exit at once.
#
# A Bash command runs the save script when the script is in command position:
# at the start of the command, after ; & | ( $( or a new line, or after
# variable assignments and uv run, python, python3, bash, env, or exec. A
# command that only names the script (grep, sed, cat, a PR text) does nothing.
# Text in quotes is not a command: before the match, the hook removes each
# quoted span (see strip_quoted), so a page fact in a quoted argument, such as
# "(prd.py github pull ...)", is not a run. The hook also drops each heredoc body
# and each # comment (a # at the start of a word, up to the end of the line).
# Known limits. The hook does nothing for these, though each one runs the script:
# a script path in quotes, a script that a variable holds (G="uv run .../prd.py";
# $G regen), a command in "$(...)" inside double quotes, and a script that a
# heredoc body feeds to a shell. An apostrophe outside quotes opens a span, so the
# text up to the next apostrophe is not scanned.
# The root of a Bash command is the git root of the session folder (the cwd
# of the hook input), so a session in a worktree checks that worktree. A root
# with no bundle of the brain does nothing.
#
# The hook reports only the notes of the changed pages (standard section 9).
# Each line of a changed page shows. The lines of the other pages become 1
# count line for each rule. A line that names no page shows 1 time in a
# session (<git dir>/<save script name>-hook-shown).
#
#   no note                                        exit 0, no output
#   notes, and no error on a changed page          exit 0, the notes as additionalContext
#   an error on a changed page, or a failed step   exit 2, the output on stderr
#
# The same file ships in 8 plugins: architecture, business-case,
# competitive-intelligence, jtbd-market-discovery, product, system-design,
# ux-hci-design, and value-ip. Change all copies together.
set -uo pipefail

plugin_root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
# shellcheck source=/dev/null
. "$plugin_root/hooks/brain-hook.conf"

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
runs_save_script() {
  case "$1" in *"$SAVE_SCRIPT"*) ;; *) return 1 ;; esac # the common case: no quote scan
  local script="${SAVE_SCRIPT//./\\.}"
  local assign='([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+)*'
  local runner='((uv[[:space:]]+run|python3?|bash|env|exec)([[:space:]]+-[^[:space:]]+)*[[:space:]]+)*'
  # One command for each line: split at ; & | ( and the new line, then match each
  # line at its start. Each step is linear in the length of the command (one big
  # regex with a search from each position is not). grep reads all its input, so
  # pipefail sees no SIGPIPE.
  strip_quoted "$1" | tr ';&|(' '\n\n\n\n' |
    LC_ALL=C grep -E "^[[:space:]]*${assign}${runner}[^[:space:]]*${script}([[:space:])]|\$)" >/dev/null
}

# Exit 0 only for one known read command; compound commands retain the write checks.
read_only_command() {
  python3 - "$1" "$SAVE_SCRIPT" "${READ_COMMANDS:-}" <<'BRAIN_READ_ONLY'
import pathlib
import shlex
import sys

# shlex keeps a quoted substitution in one token. Check shell syntax first.
# Keep shell expansion on the existing check path; its word rules differ.
command = sys.argv[1]
quote = None
word_start = True
index = 0
while index < len(command):
    char = command[index]
    if quote == "'":
        if char == "'":
            quote = None
    elif char == "\\":
        if quote is None:
            word_start = False
        index += 2
        continue
    elif quote is None and char == "#" and word_start:
        command = command[:index]
        break
    elif char == "'" and quote is None:
        quote = "'"
    elif char == '"':
        quote = None if quote == '"' else '"'
    elif char in "`$" or (
            quote is None and command[index:index + 2] in ("<(", ">(", "=(")):
        sys.exit(1)
    if quote is None:
        word_start = char in " \t\n;&|()<>"
    index += 1

try:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    # The scan removes real comments; shlex must keep # inside a word.
    lexer.commenters = ""
    lexer.whitespace_split = True
    words = list(lexer)
except ValueError:
    sys.exit(1)
if "\n" in sys.argv[1] or any(w and all(c in ";&|()<>" for c in w) for w in words):
    sys.exit(1)
for prefix in (["uv", "run", "--quiet"], ["uv", "run"], ["python3"], ["python"]):
    if words[:len(prefix)] == prefix:
        words = words[len(prefix):]
        break
if not words or pathlib.PurePath(words.pop(0)).name != sys.argv[2]:
    sys.exit(1)
if words[:1] == ["--root"]:
    words = words[2:]
elif words and words[0].startswith("--root="):
    words = words[1:]
# argparse accepts each unambiguous long-option prefix, also with =PATH.
options = [word.split("=", 1)[0] for word in words if word.startswith("--")]
writes_output = any(option != "--" and "--out".startswith(option) for option in options)
readonly = (words == ["regen", "--check"] or
            bool(words and words[0] in sys.argv[3].split() and not writes_output))
sys.exit(0 if readonly else 1)
BRAIN_READ_ONLY
}

input="$(cat)"
tool="$(printf '%s' "$input" | json_get '.tool_name' 'd.get("tool_name")')"
save="$plugin_root/scripts/$SAVE_SCRIPT"

case "$tool" in
  Bash)
    command="$(printf '%s' "$input" | json_get '.tool_input.command' 'd.get("tool_input", {}).get("command")')"
    runs_save_script "$command" || exit 0
    read_only_command "$command" && exit 0
    cwd="$(printf '%s' "$input" | json_get '.cwd' 'd.get("cwd")')"
    root="$(git -C "${cwd:-${CLAUDE_PROJECT_DIR:-$PWD}}" rev-parse --show-toplevel 2>/dev/null)" || exit 0
    [ -n "$(bundle_dirs "$root")" ] || exit 0
    ;;
  Write|Edit)
    path="$(printf '%s' "$input" | json_get '.tool_input.file_path' 'd.get("tool_input", {}).get("file_path")')"
    [ -n "$path" ] || exit 0
    case "$path" in /*) ;; *) path="$PWD/$path" ;; esac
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

python_bin="${!PYTHON_VAR:-}"
run() {
  if [ -n "$python_bin" ]; then "$python_bin" "$@"
  elif command -v uv >/dev/null 2>&1; then uv run --quiet "$@"
  else python3 "$@"
  fi
}

# The changed pages (standard section 9). After a Write or an Edit, the changed
# page is the file of the event. After a Bash command, the changed pages are the
# files of the bundles that are newer than the stamp of the last hook run
# (<git dir>/<save script>-hook-stamp). A Bash command that changed no file of
# a bundle ends the hook with no step. With no stamp (the first run), each page
# counts as changed. The pages are found before regen, and the stamp of this
# run is made after regen and before the checks: a file that regen writes does
# not count in the next run, and a write during the checks does.
git_dir="$(git -C "$root" rev-parse --absolute-git-dir 2>/dev/null)"
root_dir="$(cd "$root" && pwd -P)"
name="${SAVE_SCRIPT%.py}"
stamp="$git_dir/$name-hook-stamp"
shown_file="$git_dir/$name-hook-shown"
all=0
changed=""
if [ "$tool" = Bash ]; then
  if [ -n "$git_dir" ] && [ -f "$stamp" ]; then
    while IFS= read -r bundle_dir; do
      changed="$changed$(cd "$bundle_dir" && find . -type f -newer "$stamp" 2>/dev/null | sed "s|^\./|${bundle_dir#"$root_dir/"}/|")
"
    done < <(bundle_dirs "$root" | sort -u)
    [ -n "$(printf '%s' "$changed" | tr -d '\n')" ] || exit 0
  else
    all=1
  fi
else
  changed="${dir#"$root_dir/"}/${path##*/}"
fi

if ! out="$(run "$save" --root "$root" regen 2>&1)"; then
  printf '%s hook: regen failed:\n%s\n' "$SAVE_SCRIPT" "$out" >&2
  exit 2
fi

changed_file="$(mktemp)"; new_shown="$(mktemp)"; new_stamp=""
if [ -n "$git_dir" ]; then new_stamp="$(mktemp "$git_dir/$name-hook-stamp.XXXXXX" 2>/dev/null)"; fi
# The stamp moves only when both checks ran as steps. After a failed step the
# old stamp stays, so the next Bash call checks the same pages again.
checked=0
finish() {
  if [ -n "$new_stamp" ]; then
    if [ "$checked" = 1 ]; then mv "$new_stamp" "$stamp" 2>/dev/null; else rm -f "$new_stamp"; fi
  fi
  rm -f "$changed_file" "$new_shown"
}
trap finish EXIT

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
knowledge="$(bash "$plugin_root/scripts/probe-plugin.sh" knowledge scripts/knowledge.py "${projects[@]}")"
if [ -z "$knowledge" ]; then
  general="SKIP: K-general (the knowledge plugin is not installed, so the general check did not run)"; general_rc=0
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
checked=1

# The filter (standard section 9): the same text in each brain hook.
session="$(printf '%s' "$input" | json_get '.session_id' 'd.get("session_id")')"
printf '%s\n' "$changed" > "$changed_file"
filtered="$(printf '%s\n%s\n' "$brain" "$general" | LC_ALL=C awk -F '\t' \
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
  printf '%s hook: the checks found errors on the changed pages. Correct the page:\n%s\n' "$SAVE_SCRIPT" "$notes" >&2
  exit 2
fi
[ -n "$notes" ] || exit 0
context="The checks of $GRAPHS gave notes after the change:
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
