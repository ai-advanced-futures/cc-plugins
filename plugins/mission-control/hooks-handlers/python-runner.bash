# python-runner.bash: the one Python runner of the mission-control hook handlers.
#
# A handler sources this file and runs Python as `mc_python <args>`. It is not
# a handler: hooks.json names no hook for it, and its name does not end in .sh.
#
# The Python, in this order:
#   1. $MISSION_CONTROL_PYTHON, when set (the tests set it);
#   2. uv run --quiet --no-project, when uv is on PATH: uv reads the PEP 723
#      header of the script, or of a heredoc on standard input, and installs
#      its dependencies. --no-project keeps uv away from a uv project of the
#      session folder: a script with no header would otherwise sync it.
#      `mc_python -c CODE` runs `uv run --quiet --no-project python -c CODE`;
#      inline code that needs a package is a heredoc with a header instead;
#   3. python3.
# With no Python at all, mc_python names the fix on stderr and returns 127.
#
# When Python cannot import a module, or uv cannot run the script (no network
# and an empty cache), mc_python prints the cause and the fix on the stderr of
# the handler, also when the call discards its own stderr (2>/dev/null). The exit code and the output of Python pass through unchanged,
# so each handler keeps its own rule for a failure.

exec 9>&2

_mc_python_exec() {
  if [ -n "${MISSION_CONTROL_PYTHON:-}" ]; then
    "$MISSION_CONTROL_PYTHON" "$@"
  elif command -v uv >/dev/null 2>&1; then
    if [ "${1:-}" = "-c" ]; then
      uv run --quiet --no-project python "$@"
    else
      uv run --quiet --no-project "$@"
    fi
  elif command -v python3 >/dev/null 2>&1; then
    python3 "$@"
  else
    echo "mission-control: no Python found. Fix: install uv (https://docs.astral.sh/uv/)." >&9
    return 127
  fi
}

mc_python() {
  local err rc module line cause="" via=""
  if [ -z "${MISSION_CONTROL_PYTHON:-}" ] && command -v uv >/dev/null 2>&1; then via=uv; fi
  # stdout goes straight through fd 3; stderr is caught to look for an import error.
  { if err="$(_mc_python_exec "$@" 2>&1 1>&3 3>&-)"; then rc=0; else rc=$?; fi; } 3>&1
  [ -n "$err" ] && printf '%s\n' "$err" >&2
  case "$err" in
    *"No module named"*)
      module="$(printf '%s\n' "$err" | sed -n "s/.*No module named '\{0,1\}\([^' ]*\).*/\1/p" | head -n 1)"
      echo "mission-control: Python cannot import ${module:-a module}. Fix: install uv (https://docs.astral.sh/uv/), or set MISSION_CONTROL_PYTHON to a Python that has it." >&9
      return "$rc"
      ;;
  esac
  # A MISSION_CONTROL_PYTHON that does not start gives 126 or 127.
  if [ -n "${MISSION_CONTROL_PYTHON:-}" ] && { [ "$rc" -eq 126 ] || [ "$rc" -eq 127 ]; } \
      && ! command -v "$MISSION_CONTROL_PYTHON" >/dev/null 2>&1; then
    echo "mission-control: MISSION_CONTROL_PYTHON=$MISSION_CONTROL_PYTHON does not run (exit $rc). Fix: set it to a Python, or unset it to use uv." >&9
    return "$rc"
  fi
  # uv starts each error line with "error:", for example when it cannot fetch a
  # package with no network and an empty cache.
  if [ "$via" = uv ] && [ "$rc" -ne 0 ]; then
    while IFS= read -r line; do
      case "$line" in error:*) cause="$line"; break ;; esac
    done <<< "$err"
    [ -n "$cause" ] && echo "mission-control: uv could not run the script: $cause Fix: run it once with a network connection so uv can fetch the packages, or set MISSION_CONTROL_PYTHON." >&9
  fi
  return "$rc"
}
