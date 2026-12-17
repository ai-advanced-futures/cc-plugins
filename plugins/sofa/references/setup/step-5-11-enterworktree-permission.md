# setup step 5.11 — the EnterWorktree permission

A run of the setup skill reads this file in a named run for the readiness item `enterworktree-allow`. A step number in this file (step 2) is a step of the setup skill, and an item number is an item of this file. `<skill folder>` and `<main folder>` are the values of the setup skill.

Do not read `.claude/settings.local.json` in this step, and do not print it, because its `env` block can hold secrets.

1. Run `python3 <skill folder>/scripts/sofa_worktree_allow.py check --repo <main folder>`. When `status` is `ok`, this step is done. When `settable` is false, show `detail` and `fix`, ask nothing and offer no write.
2. When `settable` is true, ask the person with `AskUserQuestion`. Tell the person: the entry permits the tool `EnterWorktree` in this repository on this machine. A test showed that the entry removes no question: Claude Code still asks when the path is not a worktree of the team or when the worktree of the session is gone. When `adds_exclude` is true, also say that the step first adds the file to `.git/info/exclude`, so that git ignores it. The options: "Add EnterWorktree to .claude/settings.local.json" and "Do not add it". Mark no option as recommended, because the test shows no effect. With the second option, readiness keeps the item, and this step is done.
3. After a yes, run `python3 <skill folder>/scripts/sofa_worktree_allow.py set --repo <main folder>`. On exit 0, show the new `status`.
4. When `set` exits 3, show its `detail` and `fix`. When `set` exits 1, or the command is refused: do not try another way. Show the step for the person: make sure that git ignores `.claude/settings.local.json`, then add `"EnterWorktree"` to the list `permissions.allow` of that file in the main folder, with an editor. Wait for the person, then run item 1 again.
