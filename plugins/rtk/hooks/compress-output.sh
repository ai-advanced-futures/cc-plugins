#!/bin/sh
# PostToolUse hook for Bash: gives the result to rtk, which can return a shorter output.
# It prints nothing when rtk is absent or fails, so Claude Code keeps the original output.
# rtk must be on the PATH: Claude gets a removed part back with `rtk recall`, so it must find rtk too.
# setup-check.sh tells the person about an absent rtk.
command -v rtk >/dev/null 2>&1 || exit 0
out=$(rtk hook claude 2>/dev/null) || exit 0
[ -z "$out" ] || printf '%s\n' "$out"
exit 0
