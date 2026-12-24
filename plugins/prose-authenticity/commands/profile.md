---
description: Build or update a voice profile from 3+ writing samples so humanize rewrites sound like a specific author
argument-hint: "<name> --samples <file> <file> <file> [<file> ...]"
allowed-tools: Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/lib/profile_store.py *), Skill(prose-authenticity:voice-profiler)
---

Build a voice profile from the arguments in `$ARGUMENTS`: `<name> --samples <file> [<file> ...]`.

No person answers during a run. Take each value from `$ARGUMENTS`.

Start each helper with the `Skill` tool, with its full name `prose-authenticity:<helper>`, and wait for its reply. A helper is a forked skill of this plugin (`context: fork`, `background: false`): it runs as a subagent, and this turn waits for it. Do not start a helper with an `Agent` call, because an `Agent` call goes to the background in an interactive session, and the next step of this command is then refused.

Quote each placeholder in a command line with single quotes, and write each `'` inside a value as
`'\''`. A name can hold a quote, a `$(...)` or a backtick, and the shell runs it if it is not quoted.

1. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/lib/profile_store.py samples '<file>' '<file>' ...` with the sample paths.
   If it exits with a code that is not 0, stop and show its line: a voice that is guessed from thin
   evidence is wrong. Else show the list. Do not ask the person to confirm: the paths in the
   arguments are the confirmation.
2. Start `prose-authenticity:voice-profiler` with the `Skill` tool, and wait for its reply.
   Give these fields in `args`, as lines `key: value`: `name` and `samples` (the sample paths).
3. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/lib/profile_store.py validate '.prose-authenticity/profiles/<name>.yaml'`.
   The helper has no Bash tool, so you run it.
4. Show the profile path and the voice summary.
