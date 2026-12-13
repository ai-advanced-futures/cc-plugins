# setup step 5.10 — messages from the other sessions

A run of the setup skill reads this file in a named run for the readiness item `cross-session-inbound`. A step number in this file (step 2, step 4.5, step 7) is a step of the setup skill, and an item number is an item of this file. `<skill folder>` and `<main folder>` are the values of the setup skill.

The readiness item `cross-session-inbound` says if Claude Code delivers each message from another session of the person. The team needs this, because a held message reaches no role.

1. Run `python3 <skill folder>/scripts/sofa_inbound.py check --repo <main folder>`. When `status` is `ok`, this step is done.
2. When `settable` is false, show `detail` and `fix`, and do not offer a write. The cause is managed settings, a project or local file, a managed preferences policy, or a user file that does not parse.
3. When `settable` is true, ask the person with `AskUserQuestion`. Tell the person: with `accept`, Claude Code delivers each message from each other session of the person on this machine, also from a session in another permission mode, with no question; the team needs this, because a held message reaches no role. The options: "Set accept in ~/.claude/settings.json (Recommended)", and "Do not change it". With the second option, readiness keeps the item, and this step is done.
4. After a yes, run `python3 <skill folder>/scripts/sofa_inbound.py set --repo <main folder>`. Show the path of the copy.
5. When `set` exits 3, show its `detail` and `fix`, and do not show the steps below: a write of the user value does not help. When `set` exits 1, or the command is refused, or `status` is not `ok`: do not try another way. Show the step for the person, with the `$ ` prefix where it is a command: in `/config`, the row "Messages from your other sessions" (Claude Code 2.1.232 or later), the value that delivers the messages; or add `"crossSessionInbound": "accept"` to `~/.claude/settings.json`. Do not show `/config crossSessionInbound=accept`, because Claude Code rejects it. Wait for the person, then run step 1 again.
