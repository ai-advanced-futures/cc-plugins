---
description: Build or update a voice profile from 3+ writing samples so humanize rewrites sound like a specific author
argument-hint: "<name> --samples <file> <file> <file> [<file> ...]"
allowed-tools: Bash(uv run ${CLAUDE_PLUGIN_ROOT}/lib/profile_store.py *), Skill(prose-authenticity:voice-profiler)
---

Build a voice profile from the arguments in `$ARGUMENTS`: `<name> --samples <file> [<file> ...]`.

Start each helper with the `Skill` tool, with its full name `prose-authenticity:<helper>`, and wait for its reply. A helper is a forked skill of this plugin (`context: fork`, `background: false`): it runs as a subagent, and this turn waits for it. Do not start a helper with an `Agent` call, because an `Agent` call goes to the background in an interactive session, and the next step of this command is then refused.

Quote each placeholder in a command line with single quotes, and write each `'` inside a value as
`'\''`. A name can hold a quote, a `$(...)` or a backtick, and the shell runs it if it is not quoted.

1. Count the sample files. If there are fewer than 3, stop and say how many more
   are needed. A voice that is guessed from thin evidence is wrong.
2. List the files and the word count of each one. Ask the person with
   `AskUserQuestion` to confirm the sample set.
3. Start `prose-authenticity:voice-profiler` with the `Skill` tool, and wait for its reply.
   Give these fields in `args`, as lines `key: value`: `name` and `samples` (the confirmed paths).
4. Run `uv run ${CLAUDE_PLUGIN_ROOT}/lib/profile_store.py validate '.prose-authenticity/profiles/<name>.yaml'`.
   The helper has no Bash tool, so you run it.
5. Show the profile path and the voice summary.
