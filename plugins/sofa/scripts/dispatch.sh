#!/usr/bin/env bash
# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `dispatch.sh`: starts one background Claude Code session for one role.
# It reads the model, effort, and other values of the role from the ADLC file, and the `--permission-mode` from the section 1 row `Permission mode` (`auto` or `bypassPermissions`; `auto` when the row is missing; any other value, and a row with no value in backticks, exits 2).
# `--adlc` must be `docs/adlc.md` of the main folder of the repository of `--cwd` (not a link, not a linked worktree), else exit 2.
# The mode comes from the row of `docs/adlc.md` on `HEAD`; when the row of the file differs, exit 2 (PLAN-STORY-702).
# On a fresh start, a model of a family (the exact alias `opus`, `sonnet`, `haiku` or `fable`, or a full ID `claude-<family>-<n>[-<n>...]`) takes the value of `ANTHROPIC_DEFAULT_<FAMILY>_MODEL` as 1 argument, with no `eval`, when that variable has a character that is not a space.
# An unset, empty or only-spaces variable keeps the row model, and each other model (a `[1m]` suffix, `opusplan`, another letter case, a word after the version, a provider ID) stays as it is.
# `ANTHROPIC_MODEL`, `ANTHROPIC_DEFAULT_MODEL` and `CLAUDE_CODE_SUBAGENT_MODEL` never take the place of the family.
# `--dry-run` prints the row model and 1 stderr line that names the variable, never its value.
# A resume passes no model, and the store record keeps the row model.
# A fresh start reads the store name line of the prompt: the first line that starts with `Your store name is `.
# When the name of that line is not `<prefix>-<role>` (no `--n`) or `<prefix>-<role>-<n>` (`--n <n>`), or the line has no name, the script exits 2 before it stops or starts a session, also on `--dry-run`, and stderr names the `--n` to give.
# A prompt with no such line starts as before, and a resume does not read the line.
# Why: with no `--n`, an extra session of a role got the session name of the first session of the role, so 2 sessions had the same name, and the stop of the older sessions of that name stopped a session with work.
# `dispatch.sh --adlc <file> --role <role> --free-name [--cwd <main folder>]` starts no session and takes no `--n`, no prompt, no `--resume` and no `--dry-run` (exit 2).
# It prints the lowest free session name of the role: `<prefix>-<role>`, then `<prefix>-<role>-2`, `-3`, and so on (`sofa_resume.py free-name`).
# A name is in use when a session with a `pid` has it as its name in `claude agents --json --all`, when the id of its store row is the `sessionId` of such a session (a store id of 8 characters matches the start), or when `sofa-state item list --open` has an item of the name.
# The store row of a stopped session with no open item does not keep its name, so the numbers of a role do not only grow.
# With `--count <k>` (1 to 99; another value, or `--count` with no `--free-name`, exits 2) it prints the k lowest free names, 1 on each line, from 1 read.
# The command keeps no name, so 2 runs before a start print the same name.
# It exits 5 with no name on stdout when `claude agents` or the store cannot be read.
#
# `dispatch.sh` also runs `sofa-github settings` (exit 3: the output style alone; any other non-zero exit stops the start with exit 2).
# On a resume it runs it too, only for its exit code (STORY-386).
# After a fresh start it runs `sofa-sort-sessions --job <job id>`, so the new session gets its place in the `claude agents` view. A failure gives 1 warning line, and the start stays good.
# A resume of `--role story-station` exits 2 and starts no session: a stopped station gets a fresh start with the same `--story` (issue 4506).
# `readiness.py` has the item `github-app`.
# END NOTES
# Start one background Claude Code session for one role of the team.
#
#   dispatch.sh --adlc <main folder>/docs/adlc.md --role <role> [--n <number>]
#               (--prompt-file <file> | --prompt <text>) [--resume <session id>]
#               [--cwd <main folder>] [--dry-run]
#   dispatch.sh --adlc <main folder>/docs/adlc.md --role story-station [--n <number>] --story <story id>
#               (--prompt-file <file> | --prompt <text>) [--cwd <main folder>] [--dry-run]
#   dispatch.sh --adlc <path to docs/adlc.md> --role <role> --free-name [--count <k>] [--cwd <main folder>]
#   dispatch.sh --adlc <main folder>/docs/adlc.md --role <role> [--n <number>] --check-restart [--cwd <main folder>]
#
# The script reads the team prefix and the row of the role from the ADLC file,
# then runs `claude --bg` with the model, effort, compact value and output style
# of that row, and the --permission-mode of the section 1 row `Permission mode`
# (`auto` or `bypassPermissions`; `auto` when the row is missing). The mode comes
# only from the committed row on HEAD of the main folder: --adlc must be
# docs/adlc.md of the main folder of --cwd, and the row of the working copy must
# be the same as the row on HEAD (PLAN-STORY-702), else exit 2. It prints one
# line: `<session id> <session name>`.
# On a fresh start, a model of a family (an alias, or `claude-<family>-<n>...`)
# takes the value of `ANTHROPIC_DEFAULT_<FAMILY>_MODEL` when that variable has a
# value; a resume passes no model.
# With --resume it runs only `claude --bg --resume <id> <prompt>`: the session
# keeps its saved options, and any other option starts a copy. A resume of a
# session whose process still runs also starts a copy (with no --settings, in
# auto mode), so the script first runs `sofa_resume.py check` (PLAN-STORY-721):
# the id must be the full session id, and `claude agents --json --all` must show
# the session with no pid in 2 reads, DISPATCH_RESUME_SETTLE seconds apart
# (default 2). On exit 0, check prints the job id of the session (the field id
# of its row). After the resume, the printed id is the woken session when its
# first 8 characters are that job id or the first 8 characters of the session
# id (PLAN-STORY-876). Each other printed id is a copy: the script stops it and
# exits 3.
#
# A fresh start (no --resume) first stops each other live session of the store
# name by its job id, also a session that Claude Code renamed (PLAN-STORY-768):
# `sofa_resume.py stop-older` reads the full ids of the name in the store and
# stops each row of `claude agents --json --all` with such an id and a pid. A dry
# run stops no session.
#
# The --settings value comes from `sofa-github settings`. When the state store has
# the GitHub App values of the team, the value also holds an env object, so each gh
# and each git of the session acts as the App (STORY-148). With no App values
# (exit 3 of sofa-github) the value is the output style alone, as before. Any other
# exit of sofa-github stops the script, so a team never starts as the person when
# the App setup is broken. DISPATCH_SOFA_GITHUB names another command in tests.
# Each session that is not the merger also gets permissions.deny rules for a
# forced push (PLAN-STORY-713) and for the merge and the approval of a pull
# request (PLAN-STORY-1076), so it gets a --settings value also with no App
# values and no output style. A resume gets no new value.
# The support session also gets the deny rule `Bash(*sofa-state* ask approve*)`
# (PLAN-STORY-1113), because only hitl writes the Approve record.
# On a resume, dispatch.sh runs `sofa-github settings` only for its exit code, and
# `sofa_resume.py check --need-app` refuses a session with no App env in its saved
# settings when the store has App values (STORY-386).
#
# The value always holds env.SOFA_SESSION_NAME=<session name> on a fresh start: the mod reads it
# at session.start (the classic.* hooks do not run under managed settings).
#
# The watchdog pilot (PLAN-STORY-1154): on a fresh start, `sofa-state pilot settings` adds the 5 watchdog values to
# the env object when `kv pilot.watchdog` names the session, and `sofa-state pilot mark` records the job after the
# start. A failure of one of the 2 gives a warning and stops no start. A resume and a dry run write no mark.
# DISPATCH_SOFA_STATE names another command in tests.
#
# The station brief (PLAN-STORY-1307, and for each role since 2026-12-22): on a fresh start, the script runs
# `story-station brief`, and puts the brief of docs/adlc.md between the lines <adlc_brief> and </adlc_brief> before the
# prompt of the caller. The session then does not read the full file at start. With --write, the same command writes the
# folder <main folder>/.sofa/briefs/<hash>; a dry run writes no file. A brief that cannot be made or written (exit 3, or
# each other exit for a role that is not story-station) gives 1 warning line and a start with no brief: the session
# reads the full file. A fault of the brief must not stop the restarts of a team. A resume gets no brief, because the
# conversation of the session has it. DISPATCH_STORY_STATION names another command in tests.
#
# A story station (ADR-0039): --story <story id> is valid only with --role
# story-station, and not with --resume or --free-name. --role story-station with
# --resume exits 2 and starts no session (issue 4506). A fresh start of
# --role story-station needs --story. On that start, after the settings steps
# above, the script runs `story-station settings --adlc <file>` (it adds the
# PreToolUse hook entry, env.SOFA_STORY_STATION and env.SOFA_STORY, the plugins
# of the row `Story station plugins off`, autoMemoryEnabled false and
# skillListingBudgetFraction 0.002 to the --settings value), then
# `story-station brief` with no --write (exit 3 gives 1 warning line and a start
# with no brief, each other exit that is not 0 starts no session, because the
# roles of the story need the folder), then `story-station agents` (the
# --agents JSON of the 9 role subagents; with --main-folder <main folder>, so a
# role prompt names the shared skills of its role in the main folder and the
# title of each team rule), then `story-station check --main-folder <main
# folder>`, and adds `--agents <json>` to the claude command. A failure of
# settings, agents or check starts no session (exit 2). The prompt is the line
# of the role file, then the brief between the lines <adlc_brief> and
# </adlc_brief>, then the prompt of the caller. A dry run writes no file. A real
# start also makes <main folder>/.sofa/claims (mode 0700) for the Plan claim
# token of the station, and exits 2 when that path is a link or a file. Then it
# runs `story-station brief --write`, which writes the folder
# <main folder>/.sofa/briefs/<hash>, before the stop of an older session: a
# failure, or a brief that is not the brief of the prompt (docs/adlc.md changed
# during the start), starts no session and stops no session (exit 2). Each other
# role gets no --agents value and no hook entry.
# A stopped story station gets a fresh start with the same --story: the new
# session continues from the store rows of the story.
#
# A fresh start reads the store name line of the prompt (`Your store name is
# <name>.`, section 8). When the name of that line is not <prefix>-<role>[-<n>],
# the script starts no session and stops no session (exit 2), also on --dry-run,
# and the line of the error names the --n to give. A prompt with no such line
# starts as before.
#
# With --free-name the script starts no session. It prints the lowest free session
# name of the role: <prefix>-<role>, then <prefix>-<role>-2, -3, and so on
# (`sofa_resume.py free-name`). A name is in use when a session with a pid has it
# in `claude agents --json --all`, when the id of its store row is the id of such a
# session, or when the store has an open item of the name. The store row of a
# stopped session with no open item does not keep its name, so the numbers of a
# role do not only grow. With --count <k> (1 to 99) it prints the k lowest free
# names, 1 on each line, from 1 read. The script keeps no name, so 2 runs before a
# start print the same name: a caller that starts k sessions asks for k names.
# Exit 5 when the sessions or the store cannot be read.
#
# With --check-restart the script starts and stops no session (PLAN-STORY-1149). It answers 1 question: does the
# Count of the role permit a start of this name after the stop of its live session? The lifecycle executor asks it
# before the stop. It counts the name as stopped (`sofa_resume.py start-check --after-stop`). Exit 0: permitted, or
# the role has no Count. Exit 9: at the Count. Exit 5: the count cannot be read. Exit 2: a bad argument or a bad
# Count cell. The store name line check, the guard, the App settings and the dispatch gate do not run.
#
# Exit 7: the lifecycle executor is on and the start has no executor operation (PLAN-STORY-1001).
# Exit 8: the dispatch gate paused the start, or the gate is on and cannot read the store (PLAN-STORY-1003).
# Exit 9: the role is at its Count (PLAN-STORY-1124, D-12014). The Count is the Count cell of the role row
# (`N`, or the upper bound of `M–N`; `—`, an empty cell or no Count column: no limit). The counted sessions of
# a role are its store rows that are live by the probe of `sofa-state session list`, and its store rows that
# hold an open item. `--free-name` prints no name and exits 9 when the counted sessions plus the names that it
# would print are more than the Count. A start (fresh, --resume, --story, --dry-run) of a name that is not a
# counted session exits 9 when the role has its Count of counted sessions; a counted name starts. Exit 5 when
# the count cannot be read. Both stop no session and start no session.
# Exit 0 when the session started (or on --dry-run), 1 when claude exited
# with a code that is not 0 or gave no session id (1 line on stderr with the
# exit code and the line count of the claude output, not the output,
# PLAN-STORY-905, PLAN-STORY-1150), 2 on a bad argument, a bad ADLC file or a broken App setup, 3 when
# the session of --resume still runs (no session started, or the copy stopped),
# 4 when the state of the session of --resume cannot be read, 5 when a live
# session of the name still runs after the stop, a stop failed, or the state
# cannot be read (no session started), 6 when the store has the GitHub App values
# and the saved settings of the session of --resume have no App env or cannot be
# read (no session started, STORY-386).
set -euo pipefail

usage='usage: dispatch.sh --adlc <main folder>/docs/adlc.md --role <role> [--n <number>] (--prompt-file <file> | --prompt <text>) [--resume <session id>] [--cwd <main folder>] [--dry-run]
       dispatch.sh --adlc <main folder>/docs/adlc.md --role story-station [--n <number>] --story <story id> (--prompt-file <file> | --prompt <text>) [--cwd <main folder>] [--dry-run]
       dispatch.sh --adlc <main folder>/docs/adlc.md --role <role> --free-name [--count <k>] [--cwd <main folder>]
       dispatch.sh --adlc <main folder>/docs/adlc.md --role <role> [--n <number>] --check-restart [--cwd <main folder>]'

fail() { echo "dispatch.sh: $*" >&2; exit 2; }

adlc='' role='' n='' prompt_file='' prompt='' resume='' cwd="$PWD" dry_run=0 free_name=0 check_restart=0 count='' story='' story_given=0
while [ $# -gt 0 ]; do
  case "$1" in
    --story) story="${2:-}"; story_given=1; shift 2 ;;
    --adlc) adlc="${2:-}"; shift 2 ;;
    --role) role="${2:-}"; shift 2 ;;
    --n) n="${2:-}"; shift 2 ;;
    --prompt-file) prompt_file="${2:-}"; shift 2 ;;
    --prompt) prompt="${2:-}"; shift 2 ;;
    --resume) resume="${2:-}"; shift 2 ;;
    --cwd) cwd="${2:-}"; shift 2 ;;
    --dry-run) dry_run=1; shift ;;
    --free-name) free_name=1; shift ;;
    --check-restart) check_restart=1; shift ;;
    --count) count="${2:-}"; shift 2 ;;
    -h|--help) echo "$usage"; exit 0 ;;
    *) fail "unknown argument: $1"$'\n'"$usage" ;;
  esac
done

[ -n "$adlc" ] || fail "--adlc is required"$'\n'"$usage"
[ -n "$role" ] || fail "--role is required"$'\n'"$usage"
[ -f "$adlc" ] || fail "ADLC file not found: $adlc"
if [ -n "$n" ] && ! [[ "$n" =~ ^[1-9][0-9]*$ ]]; then
  fail "--n must be a positive integer, got: $n"
fi
if [ -n "$prompt_file" ]; then
  [ -f "$prompt_file" ] || fail "prompt file not found: $prompt_file"
  # $(cat) drops the newlines at the end of the file. The read loop keeps the
  # text as it is in the file, with its newlines in the middle.
  prompt="$(cat "$prompt_file"; printf x)"; prompt="${prompt%x}"
fi
if [ "$check_restart" -eq 1 ]; then
  [ -z "$prompt_file$prompt$resume$count" ] && [ "$dry_run$free_name$story_given" = 000 ] || fail "--check-restart takes only --adlc, --role, --n and --cwd"
elif [ "$free_name" -eq 1 ]; then
  [ -z "$n$prompt$resume" ] && [ "$dry_run" -eq 0 ] || fail "--free-name takes only --adlc, --role, --count and --cwd"
  count="${count:-1}"
  [[ "$count" =~ ^[1-9][0-9]?$ ]] || fail "--count must be a number from 1 to 99, got: $count"
else
  [ -z "$count" ] || fail "--count is only for --free-name"
  [ -n "$prompt" ] || fail "no prompt: give --prompt-file or --prompt"
fi
# A story station (ADR-0039): --story only on a fresh start of --role story-station.
if [ "$story_given" -eq 1 ]; then
  [ "$role" = story-station ] || fail "--story is only for --role story-station, got --role $role"
  [ -z "$resume" ] || fail "--story is not for --resume: a resume passes no options"
  [ "$free_name" -eq 0 ] || fail "--story is not for --free-name"
  [ -n "$story" ] || fail "--story needs a story id"
elif [ "$role" = story-station ] && [ -n "$resume" ]; then
  fail "--role story-station takes no --resume: give the station a fresh start with --role story-station --story <story id>; the new session continues from the store rows"
elif [ "$role" = story-station ] && [ -z "$resume" ] && [ "$free_name" -eq 0 ]; then
  fail "--role story-station needs --story <story id> on a fresh start"
fi

# PLAN-STORY-702 (D-11302): the permission mode comes only from the committed
# row of docs/adlc.md on HEAD of the main folder. --adlc must name that file,
# and the row of the working copy must be the same as the row on HEAD, so a
# session that can write a file cannot start a session in another mode.
adlc_bad() { fail "--adlc must be docs/adlc.md of the main folder of the repository, got: $adlc"; }
[ ! -L "$adlc" ] || adlc_bad
adlc_dir="$(cd "$(dirname "$adlc")" 2>/dev/null && pwd -P)" || adlc_bad
top="$(git -C "$adlc_dir" rev-parse --show-toplevel 2>/dev/null)" || adlc_bad
top="$(cd "$top" && pwd -P)" || adlc_bad
[ "$adlc_dir/$(basename "$adlc")" = "$top/docs/adlc.md" ] || adlc_bad
git_dir="$(git -C "$top" rev-parse --path-format=absolute --git-dir 2>/dev/null)" || adlc_bad
common_dir="$(git -C "$top" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || adlc_bad
[ "$git_dir" = "$common_dir" ] || adlc_bad
cwd_common="$(git -C "$cwd" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || adlc_bad
cwd_main="$(cd "$(dirname "$cwd_common")" 2>/dev/null && pwd -P)" || adlc_bad
[ "$cwd_main" = "$top" ] || adlc_bad

# Section 1 row: | Permission mode | `<auto | bypassPermissions>` ... |
# /sofa:setup asks for it. With no row, the session starts in auto mode.
# mode_of <source name> reads the text on stdin and prints the mode.
mode_of() {
  local src="$1" text m
  text="$(cat)"
  m="$(printf '%s\n' "$text" | sed -n 's/^| *Permission mode *| *`\([^`]*\)`.*/\1/p' | head -1 || true)"
  # A row with no value in backticks (no backticks, empty backticks, or a key in
  # another letter case) is an error, not the default: it must not start a
  # session in a mode that the team did not choose.
  if [ -z "$m" ] && grep -qi '^| *Permission mode *|' <<<"$text"; then
    fail "Permission mode in $src must be a row | Permission mode | \`auto\` | or | Permission mode | \`bypassPermissions\` |, got: $(printf '%s\n' "$text" | grep -i -m1 '^| *Permission mode *|')"
  fi
  m="${m:-auto}"
  case "$m" in
    auto|bypassPermissions) ;;
    *) fail "Permission mode in $src must be auto or bypassPermissions, got: $m" ;;
  esac
  printf '%s\n' "$m"
}
head_text=''
if git -C "$top" rev-parse --verify -q HEAD:docs/adlc.md >/dev/null 2>&1; then
  head_text="$(git -C "$top" show HEAD:docs/adlc.md 2>&1)" || fail "git show HEAD:docs/adlc.md failed: $head_text"
fi
head_mode="$(printf '%s' "$head_text" | mode_of "HEAD:docs/adlc.md")" || exit 2
file_mode="$(mode_of "$adlc" <"$adlc")" || exit 2
if [ "$head_mode" != "$file_mode" ]; then
  fail "the Permission mode of $adlc ($file_mode) differs from the row on HEAD ($head_mode): land the row on main with a pull request, or restore the file"
fi
mode="$head_mode"

# Section 1 row: | Team prefix | `<prefix>` (session names are ...) |
prefix="$(sed -n 's/^| *Team prefix *| *`\([^`]*\)`.*/\1/p' "$adlc" | head -1 || true)"
[ -n "$prefix" ] || fail "no team prefix in $adlc"
# The form of PREFIX_RE of sofa-automode (PLAN-STORY-1179). LC_ALL=C: in another locale a range can match a capital letter.
printf '%s\n' "$prefix" | LC_ALL=C grep -Eqx '[a-z0-9][a-z0-9._-]{0,31}' ||
  fail "the Team prefix row of $adlc has no valid prefix: $prefix. Use 1 to 32 characters of a-z, 0-9, \`.\`, \`_\` and -, with a small letter or a digit first; no session started"

# Roles table: find the columns by header name, then the row of the role.
# Output: model, effort, compact, style, separated by the unit separator byte
# (\037). A tab would not work: `read` collapses two tabs around an empty cell
# into one, and the values shift. An absent column gives an empty field.
row="$(awk -F'|' -v role="$role" -v SEP=$'\037' '
  function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }
  function cell(i) { if (i == 0) return ""; s = trim($i); gsub(/`/, "", s); return s }
  in_table && !/^\|/ { in_table = 0 }
  !in_table && /^\| *Role *\|/ {
    in_table = 1; m = e = c = o = k = 0
    for (i = 2; i <= NF; i++) {
      h = trim($i)
      if (h == "Model") m = i
      else if (h == "Effort") e = i
      else if (h == "Compact at") c = i
      else if (h == "Output style") o = i
      else if (h == "Count") k = i
    }
    # Section 1 has a "Tools per role" table that also starts with "Role".
    # Only the table with a Model column is the roles table.
    if (m == 0) in_table = 0
    next
  }
  in_table && cell(2) == role { print cell(m) SEP cell(e) SEP cell(c) SEP cell(o) SEP cell(k); exit }
' "$adlc" || true)"
[ -n "$row" ] || fail "role not in the roles table of $adlc: $role"
IFS=$'\037' read -r model effort compact style count_cell <<<"$row"
[ -n "$model" ] || fail "no Model value for role $role in $adlc"
[ -n "$compact" ] || fail "no Compact at value for role $role in $adlc"

# The Count of the role (PLAN-STORY-1124, section 1): the Count cell of the role row. `N` (1 to 99) gives N.
# `M–N` or `M-N` (M <= N) gives N, the upper bound. `—`, `-`, an empty cell or a table with no Count column give
# no Count: the role has no limit, and the Count checks do not run. Each other text exits 2.
role_count=''
dash_range='^([1-9][0-9]?)(–|-)([1-9][0-9]?)$'
if [[ "$count_cell" =~ ^[1-9][0-9]?$ ]]; then
  role_count="$count_cell"
elif [[ "$count_cell" =~ $dash_range ]] && [ "${BASH_REMATCH[1]}" -le "${BASH_REMATCH[3]}" ]; then
  role_count="${BASH_REMATCH[3]}"
elif [ -n "$count_cell" ] && [ "$count_cell" != "—" ] && [ "$count_cell" != "-" ]; then
  fail "bad Count value for role $role in $adlc: $count_cell"
fi

# The shared skills of the role (system design: COMPONENT-19, contracts-21). A
# fresh start reads the Skills cell of the role row. An entry of the form
# `skills/<name>` (a-z, 0-9 and `-`) names a skill that the repository writes
# itself, in the folder skills/ of the main folder. For these entries the script
# adds 1 line to the start prompt:
#   Shared skills of your role: read skills/<a>/SKILL.md, skills/<b>/SKILL.md in the main folder and follow them (station skill, step 2b).
# With 1 file, the line says `follow it`.
# The line goes before the first line that starts with `First message:`, because
# the station skill (step 4) reads the text after that line as a TASK. A prompt
# with no such line gets the line at its end.
# Only the script writes the line. A line of the caller that starts with
# `Shared skills of your role:` and is above the `First message:` line (for
# example a copy of the form in docs/adlc.md, section 8) is removed, also for a
# role with no entry, so a prompt has at most 1 such line and it names only
# files that are there. The text after the `First message:` line stays.
# Only the `skills/` form is the mark. Each other entry (a plugin, a plugin
# skill, a factory skill such as wrapup) adds nothing, also when skills/ has a
# folder of that name. An entry whose skills/<name>/SKILL.md is not a file of the
# main folder, or whose name has another character, gets 1 stderr line and is
# not in the prompt, so the prompt never names a file that is not there.
# A resume and --free-name keep the prompt byte for byte. So does a role with
# no such entry and a table with no Skills column, when the prompt of the
# caller has no such line.
if [ -z "$resume" ] && [ -n "$prompt" ]; then
  skills_cell="$(awk -F'|' -v role="$role" '
    function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }
    in_table && !/^\|/ { in_table = 0 }
    !in_table && /^\| *Role *\|/ {
      in_table = 1; m = k = 0
      for (i = 2; i <= NF; i++) {
        h = trim($i)
        if (h == "Model") m = i
        else if (h == "Skills") k = i
      }
      if (m == 0) in_table = 0
      next
    }
    in_table { r = trim($2); gsub(/`/, "", r); if (r == role) { if (k) print $k; exit } }
  ' "$adlc" || true)"
  if [ -n "$skills_cell" ] || grep -q '^Shared skills of your role:' <<<"$prompt"; then
    prompt="$(python3 -I -c '
import os, re, sys
cell, top, prompt = sys.argv[1:4]
paths = []
for part in cell.replace("`", "").split(","):
    part = re.sub(r"\s*\(.*\)\s*$", "", part.strip())
    found = re.fullmatch(r"skills/([a-z0-9][a-z0-9-]*)", part)
    if not found:
        if part.startswith("skills/"):
            print("dispatch.sh: the Skills cell of the role names " + part
                  + ", which is not skills/<name> with a-z, 0-9 and -; the start prompt does not name it", file=sys.stderr)
        continue
    path = "skills/" + found.group(1) + "/SKILL.md"
    if path in paths:
        continue
    if os.path.isfile(os.path.join(top, path)):
        paths.append(path)
    else:
        print("dispatch.sh: the Skills cell of the role names " + part + ", but " + path
              + " is not a file of the main folder; the start prompt does not name it", file=sys.stderr)
MARK = "Shared skills of your role:"
lines = prompt.split("\n")
at = next((i for i, text in enumerate(lines) if text.startswith("First message:")), None)
head = lines if at is None else lines[:at]
kept = [text for text in head if not text.startswith(MARK)]
if len(kept) != len(head):
    print("dispatch.sh: the prompt had a line that starts with " + MARK + " Only the script writes that line; it was removed", file=sys.stderr)
    lines = kept + ([] if at is None else lines[at:])
    at = None if at is None else len(kept)
    prompt = "\n".join(lines)
if paths:
    line = (MARK + " read " + ", ".join(paths)
            + " in the main folder and follow " + ("it" if len(paths) == 1 else "them") + " (station skill, step 2b).")
    if at is not None:
        lines.insert(at, line)
        prompt = "\n".join(lines)
    elif prompt.endswith("\n"):
        prompt = prompt + line + "\n"
    else:
        prompt = prompt + "\n" + line
sys.stdout.write(prompt + "x")' "$skills_cell" "$top" "$prompt")" || fail "cannot add the shared skills line to the start prompt"
    prompt="${prompt%x}"
  fi
fi

name="$prefix-$role"
[ -z "$n" ] || name="$name-$n"

# --free-name: print the lowest session name of the role that no live session and
# no open item has, and start no session.
if [ "$free_name" -eq 1 ]; then
  free_rc=0
  # The folder of this script, read before the cd: $0 can be a relative path.
  free_helper="$(cd "$(dirname "$0")" && pwd)/sofa_resume.py"
  # With a Count, the helper prints no name and exits 9 when the role is at its Count (PLAN-STORY-1124).
  free_cap=()
  [ -z "$role_count" ] || free_cap=(--role "$role" --cap "$role_count")
  (cd "$cwd" && python3 "$free_helper" free-name --base "$name" --count "$count" ${free_cap[@]+"${free_cap[@]}"} --limit "${DISPATCH_RESUME_LIMIT:-30}") || free_rc=$?
  exit "$free_rc"
fi

# The Count check of this name, with the exit code of `sofa_resume.py start-check`: 0, 9 or 5. A caller runs it only
# with a Count. DISPATCH_SOFA_RESUME is a test variable.
start_check() {
  # The helper path is read before the cd: $0 can be a relative path.
  local helper="${DISPATCH_SOFA_RESUME:-$(cd "$(dirname "$0")" && pwd)/sofa_resume.py}"
  (cd "$cwd" && python3 "$helper" start-check --name "$name" --role "$role" --cap "$role_count" --limit "${DISPATCH_RESUME_LIMIT:-30}" "$@") >&2
}

# --check-restart (PLAN-STORY-1149): give the result of the Count check after a stop of the name, and do nothing more.
if [ "$check_restart" -eq 1 ]; then
  restart_rc=0
  [ -z "$role_count" ] || start_check --after-stop || restart_rc=$?
  exit "$restart_rc"
fi

# A fresh start whose prompt names another store name starts no session, also on
# --dry-run. Why: the session name comes from --role and --n, and the session
# writes its store row with the name of the prompt. With no --n, each extra
# session of a role got the name <prefix>-<role>, and the stop of the older
# sessions of that name stopped a session with work. The first line of the prompt
# that starts with `Your store name is ` is the store name line (section 8).
if [ -z "$resume" ]; then
  store_line="$(printf '%s\n' "$prompt" | grep -m1 '^Your store name is ' || true)"
  if [ -n "$store_line" ]; then
    store_name=''
    if [[ "$store_line" =~ ^Your\ store\ name\ is\ ([A-Za-z0-9._-]+)\.(\ |$) ]]; then
      store_name="${BASH_REMATCH[1]}"
    fi
    if [ "$store_name" != "$name" ]; then
      if [ -z "$store_name" ]; then
        hint="write the line as: Your store name is $name."
      elif [[ "$store_name" =~ ^"$prefix-$role"-([1-9][0-9]*)$ ]]; then
        hint="give --n ${BASH_REMATCH[1]}"
      elif [ "$store_name" = "$prefix-$role" ]; then
        hint="give no --n"
      else
        hint="it is not a name of the role $role of the team $prefix: correct --role or the line"
      fi
      fail "the prompt has the store name line \"$store_line\", but --role and --n give the session name $name; no session started. To start the session of that store name, $hint."
    fi
  fi
fi

# PLAN-STORY-1001, ADR-0047: when `kv lifecycle.executor` is `on`, a fresh start of a
# name with a store row needs SOFA_LIFECYCLE_OP of an executor row in state
# `launching` of that name; else exit 7, before any stop. Off: no change. No guard
# on --dry-run and on --resume (the resume of a person).
if [ -z "$resume" ] && [ "$dry_run" -eq 0 ]; then
  lifecycle_cmd="${DISPATCH_SOFA_LIFECYCLE:-$(cd "$(dirname "$0")" && pwd)/sofa-lifecycle}"   # test variable
  lifecycle_rc=0
  (cd "$cwd" && "$lifecycle_cmd" guard --name "$name") >&2 || lifecycle_rc=$?
  # D-11981: only the refusal of the guard (exit 7) stops the start. Another code (a crash, a
  # locked store) gives 1 warning line, and the start goes on as before the executor.
  if [ "$lifecycle_rc" -eq 7 ]; then exit 7; fi
  if [ "$lifecycle_rc" -ne 0 ]; then
    echo "dispatch.sh: warning: sofa-lifecycle guard exited $lifecycle_rc; the start goes on" >&2
  fi
fi

# PLAN-STORY-1124, section 3: each run that starts a session (a fresh start, a --resume, a --story start, and
# --dry-run, which starts nothing) first checks the Count of the role. A name that is not a counted session of
# the role starts only when the role has fewer counted sessions than its Count; else exit 9. A read that fails
# exits 5. The check runs before each stop and each start, so exit 9 and exit 5 stop no session. With no Count,
# the check does not run.
if [ -n "$role_count" ]; then
  count_rc=0
  start_check || count_rc=$?
  if [ "$count_rc" -ne 0 ]; then
    echo "dispatch.sh: no session started" >&2
    exit "$count_rc"
  fi
fi

# The App values of the store: on a fresh start the --settings value; on a resume
# only the exit code (STORY-386), because a resume passes no --settings.
settings=""
[ -n "$resume" ] || [ -z "$style" ] || settings="{\"outputStyle\":\"$style\"}"
state_cmd="${DISPATCH_SOFA_STATE:-$(cd "$(dirname "$0")" && pwd)/sofa-state}"   # test variable
pilot=0
github_cmd="${DISPATCH_SOFA_GITHUB:-$(cd "$(dirname "$0")" && pwd)/sofa-github}"
github_err="$(mktemp)"
github_rc=0
github_json="$( (cd "$cwd" 2>/dev/null || true; "$github_cmd" settings --output-style "$style") 2>"$github_err")" || github_rc=$?
case "$github_rc" in
  0) [ -n "$resume" ] || settings="$github_json" ;;
  3) ;;
  *) github_msg="$(cat "$github_err")"; rm -f "$github_err"
     # A resume never printed the text of sofa-github: it can hold a private value.
     [ -z "$resume" ] || fail "the GitHub App setup of the team is broken (sofa-github exit $github_rc); run sofa-github settings to see the cause"
     fail "the GitHub App setup of the team is broken (sofa-github exit $github_rc): ${github_msg:-no message}" ;;
esac
rm -f "$github_err"

# PLAN-STORY-721: resume only a stopped session, also on --dry-run.
# STORY-386: with App values, also only a session whose saved settings have the App env.
resume_helper="$(cd "$(dirname "$0")" && pwd)/sofa_resume.py"
if [ -n "$resume" ]; then
  need_app=()
  [ "$github_rc" -ne 0 ] || need_app=(--need-app)
  resume_rc=0
  job="$(python3 "$resume_helper" check --session "$resume" --name "$name" --settle "${DISPATCH_RESUME_SETTLE:-2}" --limit "${DISPATCH_RESUME_LIMIT:-30}" ${need_app[@]+"${need_app[@]}"})" || resume_rc=$?
  [ "$resume_rc" -eq 0 ] || exit "$resume_rc"
fi

# App settings apply to Plan validation, not to the inherited identity of a resume.
plan_helper="$(cd "$(dirname "$0")" && pwd)/sofa_plan.py"
plan_options=(--repo "$cwd" --adlc "$adlc" --settings "$settings")
if [ -n "$resume" ]; then
  plan_options+=(--validation-helper "$github_cmd" --output-style "$style")
fi
plan_settings="$(python3 "$plan_helper" "${plan_options[@]}")" || fail "the roadmap selection is not ready"
unset PLAN_WORKSPACE
plan_workspace="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1]).get("env", {}).get("PLAN_WORKSPACE", ""))' "$plan_settings")"
[ -z "$plan_workspace" ] || export PLAN_WORKSPACE="$plan_workspace"

# PLAN-STORY-902: the variable that gives the --model value of a fresh start.
# `claude --model` maps an alias (`opus`, `sonnet`, `haiku`, `fable`) through
# ANTHROPIC_DEFAULT_<FAMILY>_MODEL itself, but not a full ID such as
# `claude-sonnet-5-5`. So a role model of a family (an alias, or
# `claude-<family>-<n>[-<n>...]`) takes the value of that variable when the
# variable has a character that is not a space. Each other model stays. The
# function prints only the variable name, never its value, and nothing else.
model_variable() {
  local family="" var
  if [[ "$1" =~ ^(opus|sonnet|haiku|fable)$ ]]; then
    family="${BASH_REMATCH[1]}"
  elif [[ "$1" =~ ^claude-(opus|sonnet|haiku|fable)-[0-9]+(-[0-9]+)*$ ]]; then
    family="${BASH_REMATCH[1]}"
  fi
  [ -n "$family" ] || return 0
  var="ANTHROPIC_DEFAULT_$(printf '%s' "$family" | tr '[:lower:]' '[:upper:]')_MODEL"
  if [[ "${!var-}" =~ [^[:space:]] ]]; then printf '%s\n' "$var"; fi
  return 0
}

if [ -n "$resume" ]; then
  # A background session keeps its own saved options. Any other option with
  # --resume makes Claude Code start a copy under a new id ("Without flags,
  # the same command continues <id> itself"), so a resume passes none.
  cmd=(claude --bg --resume "$resume" "$prompt")
else
  launch_model="$model"
  model_var="$(model_variable "$model")"
  if [ -n "$model_var" ]; then
    if [ "$dry_run" -eq 1 ]; then
      echo "dispatch.sh: a start with no --dry-run gives --model the value of $model_var, not $model" >&2
    else
      launch_model="${!model_var}"
    fi
  fi
  cmd=(claude --bg -n "$name" --model "$launch_model")
  if [ -n "$effort" ] && [ "$effort" != "—" ]; then cmd+=(--effort "$effort"); fi
  cmd+=(--autocompact "$compact")
  if [ -n "$plan_workspace" ]; then
    settings="$plan_settings"
  fi
  # Each session that is not the merger gets deny rules for a forced push
  # (PLAN-STORY-713). They add to the deny rules of sofa-github. A Bash rule
  # matches the text of a command, so they are a second guard, not a full
  # boundary (references/auto-mode.md, "The deny rules of a forced push").
  if [ "$role" != "merger" ]; then
    # A rule has only the wildcard `*` (any text). `git -* push` is `push` after
    # each git option (`-C`, `-c`, `--git-dir`, `--no-pager`, `-P` ...). Each
    # group of short options with `f` is a word of the list: `-f` first (also
    # `-fu`), each group of 2 or 3 of `u`, `v`, `q` and `f` that ends with `f`,
    # and `-4f`, `-6f`, `-nf`, `-df`. The word `--m` is `--mirror` and each of its
    # abbreviations (PLAN-STORY-728). The 2 rules after the loop deny a `-c` value
    # (after any git option) of a `+` refspec in remote.<name>.push and of
    # remote.<name>.mirror. The 4 rules after them deny each use of the push
    # plumbing commands `git send-pack` and `git http-push`, directly after `git`
    # and after a git option (PLAN-STORY-976).
    push_deny=()
    for push in 'git push' 'git -* push'; do
      push_deny+=("Bash($push *--force*)")
      for flag in -f -uf -vf -qf -uvf -vuf -uqf -quf -vqf -qvf -4f -6f -nf -df; do
        push_deny+=("Bash($push $flag*)" "Bash($push * $flag*)")
      done
      push_deny+=("Bash($push +*)" "Bash($push * +*)")
      push_deny+=("Bash($push --m*)" "Bash($push * --m*)")
    done
    push_deny+=("Bash(git -* remote.*.push=+*)" "Bash(git -* remote.*.mirror*)")
    push_deny+=("Bash(git send-pack *)" "Bash(git -* send-pack *)" "Bash(git http-push *)" "Bash(git -* http-push *)")
    # Each session that is not the merger also gets deny rules for the merge and the
    # approval of a pull request (ADR-0033, ADR-0036, PLAN-STORY-1076): only the merger
    # merges, and no session approves with `gh pr review`. `gh pr merge` and
    # `gh pr review` are denied as the first words, after other words (a wrapper such
    # as `sofa-github gh`, `command gh`, an env value) and as a full path (`*/gh`). No
    # rule has a `*` between `gh` and `pr`: such a rule also matches the words
    # `pr merge` in the text of a comment or an issue. The
    # REST merge is the path `pulls/<n>/merge` at the end of the command, or before a
    # space or a quote mark. The limits are in references/auto-mode.md, "The deny
    # rules of a merge and of an approval".
    for verb in merge review; do
      push_deny+=("Bash(gh pr $verb*)" "Bash(* gh pr $verb*)" "Bash(*/gh pr $verb*)")
    done
    push_deny+=("Bash(*pulls/*/merge)" "Bash(*pulls/*/merge *)" "Bash(*pulls/*/merge\"*)" "Bash(*pulls/*/merge'*)")
    settings="$(python3 -I -c '
import json, sys
data = json.loads(sys.argv[1] or "{}")
deny = data.setdefault("permissions", {}).setdefault("deny", [])
deny.extend(rule for rule in sys.argv[2:] if rule not in deny)
print(json.dumps(data, separators=(",", ":")))' "$settings" "${push_deny[@]}")" || fail "cannot add the deny rules of a forced push and of a merge to the settings"
  fi
  # Each session, also the merger, gets deny rules for the actions that reach other
  # sessions or the store (ADR-0033, PLAN-STORY-821): `claude respawn --all`, a stop by a
  # pattern (`pkill`, `killall`) and `sqlite3` on the store. Each session that is not the
  # orchestrator also gets the `claude rm` rules. `command claude` and `*/claude` are the
  # other text forms of `claude` (an alias, a full path). Claude Code 2.1.346 gives no short
  # form of `--all` (its usage line is `claude respawn <id>|--all`). The limits are in
  # references/auto-mode.md, "The deny rules of other sessions and the store".
  session_deny=()
  for claude in 'claude' 'command claude' '*/claude'; do
    session_deny+=("Bash($claude respawn *--all*)")
  done
  session_deny+=("Bash(pkill *)" "Bash(killall *)" "Bash(sqlite3 *state.db*)")
  if [ "$role" != "orchestrator" ]; then
    for claude in 'claude' 'command claude' '*/claude'; do
      session_deny+=("Bash($claude rm *)")
    done
    # Only the orchestrator requests a lifecycle operation (PLAN-STORY-1002 F7, ADR-0033, ADR-0047). The rules match
    # the run form only: a `*` with no `/` before the name also refuses a grep or a commit message with the words.
    # `sofa-lifecycle` refuses an argument before `request`, so the 2 rules need no form for it (D-12085).
    session_deny+=("Bash(sofa-lifecycle request*)" "Bash(*/sofa-lifecycle request*)")
  fi
  # The support session also gets a rule that denies the Approve record write of
  # hitl, `sofa-state ask approve` (PLAN-STORY-1113, D-11900, ADR-0033), as the last
  # rule. A resume copy loses this rule, so it is a guard against a write by mistake only.
  if [ "$role" = "support" ]; then
    session_deny+=("Bash(*sofa-state* ask approve*)")
  fi
  settings="$(python3 -I -c '
import json, sys
data = json.loads(sys.argv[1] or "{}")
deny = data.setdefault("permissions", {}).setdefault("deny", [])
deny.extend(rule for rule in sys.argv[2:] if rule not in deny)
print(json.dumps(data, separators=(",", ":")))' "$settings" "${session_deny[@]}")" || fail "cannot add the deny rules of other sessions to the settings"
  # The env object of --settings gets SOFA_SESSION_NAME. The mod of sofa (hooks/register.tsx) reads it
  # with $.env.get at session.start, to give the session its colour and its row. Other keys stay.
  settings="$(python3 -c '
import json, sys
s = json.loads(sys.argv[1]) if sys.argv[1] else {}
s.setdefault("env", {})["SOFA_SESSION_NAME"] = sys.argv[2]
print(json.dumps(s, separators=(",", ":")))' "$settings" "$name")" || fail "could not add SOFA_SESSION_NAME to the settings"
  # PLAN-STORY-1154: the watchdog values of the pilot, before the check of a story station, so that the check and a
  # dry run see the final value. `pilot settings` is read-only and prints the value as it came for each other session.
  pilot_rc=0
  pilot_settings="$(cd "$cwd" && python3 "$state_cmd" pilot settings --station "$name" --settings "$settings")" || pilot_rc=$?
  if [ "$pilot_rc" -ne 0 ] || [ -z "$pilot_settings" ]; then
    echo "dispatch.sh: warning: sofa-state pilot settings failed (exit $pilot_rc); $name starts with no watchdog pilot value" >&2
  elif [ "$pilot_settings" != "$settings" ]; then
    settings="$pilot_settings"
    pilot=1
  fi
  # A story station (ADR-0039): the hook entry and the env values in --settings, the
  # --agents JSON of the 9 role subagents, and a check of both before the start.
  agents_json=''
  story_cmd="${DISPATCH_STORY_STATION:-$(cd "$(dirname "$0")" && pwd)/story-station}"
  if [ -n "$story" ]; then
    settings="$("$story_cmd" settings --settings "$settings" --story="$story" --adlc "$adlc")" || fail "story-station settings failed for story $story; no session started"
  fi
  # The station brief of each role. A story station writes the folder after the dry-run exit, below: `agents` names the
  # same folder, so the write there proves that docs/adlc.md did not change between the 2 commands.
  brief_write=()
  [ -n "$story" ] || [ "$dry_run" -eq 1 ] || brief_write=(--write)
  if brief="$("$story_cmd" brief --adlc "$adlc" --main-folder "$top" ${brief_write[@]+"${brief_write[@]}"})"; then
    prompt="<adlc_brief>"$'\n'"$brief"$'\n'"</adlc_brief>"$'\n'"$prompt"
  else
    brief_rc=$?
    [ -z "$story" ] || [ "$brief_rc" -eq 3 ] || fail "story-station brief failed for $adlc (exit $brief_rc); no session started"
    echo "dispatch.sh: warning: story-station brief exit $brief_rc (the line above gives the cause); the session starts with no brief and reads the full file" >&2
  fi
  if [ -n "$story" ]; then
    agents_json="$("$story_cmd" agents --adlc "$adlc" --main-folder "$top")" || fail "story-station agents failed for $adlc; no session started"
    "$story_cmd" check --settings "$settings" --agents "$agents_json" --main-folder "$top" >&2 || fail "story-station check found a fault in the settings or the agents of story $story; no session started"
    # The first line of the prompt of a story station: the path of its role file. In the live run of 2026-12-14 the
    # prompt named no role file: the station ran 3 Bash commands that the hook refused, listed the plugin folder to
    # find the file, and read the hook to find its commands. The role file of the repository comes second, when it
    # is a file of the main folder.
    story_role="$(cd "$(dirname "$0")/.." && pwd)/references/roles/story-station.md"
    [ ! -f "$top/docs/adlc/roles/story-station.md" ] || story_role="$story_role, then $top/docs/adlc/roles/story-station.md"
    prompt="A hook checks each tool call of this session. Before your first Bash call, read your role file with the Read tool: $story_role. It lists your commands."$'\n'"$prompt"
  fi
  cmd+=(--settings "$settings")
  [ -z "$agents_json" ] || cmd+=(--agents "$agents_json")
  cmd+=(--permission-mode "$mode")
  cmd+=("$prompt")
fi

# PLAN-STORY-1003, D-11995: with `kv dispatch.gate` on, a launch (fresh or --resume) first
# asks the dispatch gate. Its dispatch profile is recorded directly before the call of claude, so a
# start that the gate or stop-older refuses leaves no profile row (PLAN-STORY-1164). Exit 8 of the
# gate (paused) stops the start with exit 8. Exit 5 (the store cannot be read) stops the start with
# exit 8 only when the gate read `dispatch.gate = on`; else 1 warning, and the start goes on. No
# store: the gate exits 0 and makes no store. A launch of the lifecycle executor (SOFA_LIFECYCLE_OP) is not checked (L1).
# On --dry-run the 2 calls write nothing.
gate_cmd="${DISPATCH_SOFA_DISPATCH_GATE:-$(cd "$(dirname "$0")" && pwd)/sofa-dispatch-gate}"   # test variable
gate_dry=()
[ "$dry_run" -eq 0 ] || gate_dry=(--dry-run)
gate_resume=()
[ -z "$resume" ] || gate_resume=(--resume)
gate_profile() {
  (cd "$cwd" && python3 "$gate_cmd" profile --station "$name" --settings "$settings" ${gate_resume[@]+"${gate_resume[@]}"} ${gate_dry[@]+"${gate_dry[@]}"})
}
gate_rc=0
gate_out="$(cd "$cwd" && python3 "$gate_cmd" check --station "$name" --kind launch --settings "$settings" ${gate_dry[@]+"${gate_dry[@]}"} 2>&1)" || gate_rc=$?
# C1: a dry run prints the profile line of the gate (route, host and account, never a credential).
[ "$dry_run" -eq 0 ] || gate_profile 2>&1 | grep '^profile ' >&2 || true
case "$gate_rc" in
  0) ;;
  8) echo "dispatch.sh: paused by the dispatch gate: ${gate_out##*paused }; no session started" >&2; exit 8 ;;
  5) case "$gate_out" in
       *"gate-unread on"*) echo "dispatch.sh: the dispatch gate is on and cannot read the store; no session started" >&2; exit 8 ;;
       *) echo "dispatch.sh: warning: the dispatch gate cannot read the store; the start goes on" >&2 ;;
     esac ;;
  *) echo "dispatch.sh: warning: sofa-dispatch-gate exited $gate_rc; the start goes on" >&2 ;;
esac

if [ "$dry_run" -eq 1 ]; then
  printf '%q\n' "${cmd[@]}"
  exit 0
fi

# The folder of the Plan claim token of a story station (PLAN-STORY-1237): `sofa-plan claim --claim-token-file` needs
# it, and the station cannot make it. This step is before stop-older, so a refusal stops no session.
if [ -n "$story" ]; then
  claims="$top/.sofa/claims"
  if [ -L "$claims" ] || { [ -e "$claims" ] && [ ! -d "$claims" ]; }; then
    fail "$claims is a link or a file, not a folder: remove it, then start again; no session started"
  fi
  [ -d "$claims" ] || { mkdir -p "$top/.sofa" && mkdir -m 700 "$claims"; } || fail "cannot make the folder $claims; no session started"
  # PLAN-STORY-1307: the folder of the station brief, before stop-older, so a failure stops no session. The
  # written brief must be the brief of the prompt: a change of docs/adlc.md during the start gives another
  # folder, and the prompt would name rule files of another version.
  if [ -n "$brief" ]; then
    written="$("$story_cmd" brief --adlc "$adlc" --main-folder "$top" --write)" || fail "story-station brief --write failed for $adlc; no session started"
    [ "$written" = "$brief" ] || fail "docs/adlc.md changed during the start: the written station brief is not the brief of the prompt; start again; no session started"
  fi
fi

# PLAN-STORY-768: a fresh start first stops each other live session of the name.
if [ -z "$resume" ]; then
  older_rc=0
  older="$(cd "$cwd" && python3 "$resume_helper" stop-older --name "$name" --settle "${DISPATCH_RESUME_SETTLE:-2}" --limit "${DISPATCH_RESUME_LIMIT:-30}" 2>&1)" || older_rc=$?
  if [ "$older_rc" -ne 0 ]; then
    echo "dispatch.sh: a live session of $name still runs (${older:-no output}); no session started. If the output says that a copy is busy, wait until it is idle, then start again. Else stop it with claude stop <job id> (claude agents --all shows it), then start again." >&2
    exit 5
  fi
  [ -z "$older" ] || printf '%s\n' "$older" >&2
fi

# The older session is stopped by now, so a profile that fails 2 times does not stop the start (D-12154).
gate_rc=0
gate_profile > /dev/null || gate_profile > /dev/null || gate_rc=$?
[ "$gate_rc" -eq 0 ] || echo "dispatch.sh: warning: sofa-dispatch-gate profile exited $gate_rc; no launch record; the dispatch gate can use an old profile for $name; the start goes on" >&2

claude_rc=0
out="$(cd "$cwd" && "${cmd[@]}" 2>&1)" || claude_rc=$?

# `claude --bg` prints `backgrounded · <id> · <name>` for the session that runs
# now. Some builds print only `  claude attach <id>    open in this terminal`.
# The note of a copy names the original in a `claude attach <id>` text before
# that line, so each form counts only at the start of a line. A claude that
# exits with a code that is not 0 gives no id, also when its error text has
# 1 of the forms (PLAN-STORY-1150).
id=''
if [ "$claude_rc" -eq 0 ]; then
  id="$(printf '%s\n' "$out" | sed -n 's/^[[:space:]]*backgrounded[^[:alnum:]]*\([[:alnum:]_-]*\).*/\1/p' | head -1 || true)"
  if [ -z "$id" ]; then
    id="$(printf '%s\n' "$out" | sed -n 's/^[[:space:]]*claude attach \([^[:space:]]*\).*/\1/p' | head -1 || true)"
  fi
fi
if [ -z "$id" ]; then
  # PLAN-STORY-905 (D-11404): no text of $out goes to stderr, because it can name a model of the
  # environment, also in another form than the --model argument, so a mask of the argument is not enough.
  lines=0
  [ -z "$out" ] || lines="$(printf '%s\n' "$out" | wc -l | tr -d ' ')"
  echo "dispatch.sh: claude gave no session id for $name (claude exit $claude_rc, $lines output lines); no session started. The output of claude is not shown, because it can name a model of the environment: run the start in your own terminal to see it." >&2
  exit 1
fi
if [ -n "$resume" ] && [ "${id:0:8}" != "$job" ] && [ "${id:0:8}" != "${resume:0:8}" ]; then
  stop_rc=0
  stopped="$(cd "$cwd" && python3 "$resume_helper" stop --id "${id:0:8}" 2>&1)" || stop_rc=$?
  if [ "$stop_rc" -eq 0 ]; then
    echo "dispatch.sh: Claude Code started a copy $id in place of session $job, because the session still ran; dispatch.sh stopped the copy (${stopped:-no output}). No resume: send the work with SendMessage, or stop the session and run the resume again." >&2
  else
    echo "dispatch.sh: Claude Code started a copy $id in place of session $job, because the session still ran, and the stop of the copy failed (${stopped:-no output}). The copy still runs with no --settings: stop it now with \`claude stop ${id:0:8}\`." >&2
  fi
  exit 3
fi
# PLAN-STORY-1154: the mark that this job started with the watchdog values. A failure does not change the start.
if [ "$pilot" -eq 1 ]; then
  (cd "$cwd" && python3 "$state_cmd" pilot mark --station "$name" --job "${id:0:8}" --settings "$settings") > /dev/null \
    || echo "dispatch.sh: warning: no start mark for $name; a cancel of this session stays held" >&2
fi
if [ -z "$resume" ]; then
  sort_rc=0
  sorted="$("$(cd "$(dirname "$0")" && pwd)/sofa-sort-sessions" --job "${id:0:8}" 2>&1)" || sort_rc=$?
  [ "$sort_rc" -eq 0 ] || echo "dispatch.sh: warning: sofa-sort-sessions exited $sort_rc (${sorted##*$'\n'}); $name started, but the order of the claude agents view can be old" >&2
fi
echo "$id $name"
