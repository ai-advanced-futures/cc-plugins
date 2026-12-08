# Auto mode rules of a factory

This file is the inventory of the operations of the team, and it says how the auto mode classifier of Claude Code must judge each one. The rule text is in `auto-mode.json`, next to this file. The command `<skill folder>/scripts/sofa-automode` writes it into the settings. `/sofa:setup`, step 4.5, runs that command.

## What the rules change, and what they do not change

- Auto mode sends each action that is not a read and not an edit in the working folder to a classifier. The classifier reads 4 lists of text rules: `environment`, `allow`, `soft_deny` and `hard_deny`.
- The classifier reads these lists only from the user settings (`~/.claude/settings.json`), the managed settings, and an inline `--settings` value. It does not read the settings files of a repository. So the rules are a value of the machine, not of the repository, and they apply to each auto mode session of the user.
- A session of the team gets its work as a `TASK` message of the orchestrator. The classifier does not count a message of a session as the agreement of a person. So only an `allow` entry lets a session of the team do an operation that a built-in rule blocks.
- Each list that the command writes holds `"$defaults"`, so each built-in rule stays.
- The rules apply only to a session that runs in the permission mode `auto`. A session that `dispatch.sh` starts with another permission mode does not use the classifier. The rules also apply to a session that a `--resume` started in `auto`, and to the scheduler when its launcher uses auto mode.
- A `claude --bg --resume <id>` of a session whose process still runs starts a copy with a new id, with no `--settings` and in `auto`, so the copy has none of the `permissions.deny` rules that `dispatch.sh` gives. `dispatch.sh --resume` refuses such a session (exit 3) and a state that it cannot read (exit 4), and, when the store has the GitHub App values, a session with no App env in its saved settings (exit 6, STORY-386), and it stops a copy that Claude Code starts in the second after `claude stop`. A `claude --bg --resume` that does not go through `dispatch.sh` has no such check. A wake of a stopped session keeps the `--settings` of its first start, so only a fresh start gives a session the rules of a newer version. A fresh start of `dispatch.sh` first stops each older live session of the store name by its job id (PLAN-STORY-768), and it starts no session when one still runs (exit 5).
- The hold of issue 3217 (D-9558, D-9577): do not run `apply` with the rules of sofa 17.2.0 or later until Claude Code itself refuses a `claude --bg --resume` of a session whose process still runs. The deny rules of a forced push (PLAN-STORY-713) and the resume check of `dispatch.sh` (PLAN-STORY-721) do not end the hold, because a `claude --bg --resume` that does not go through `dispatch.sh` still starts a copy, and in the second after `claude stop` a resume can start a copy before `dispatch.sh` stops it. The hold ends only then. After it ends, give each session of the team a fresh start before `apply`.
- An allow rule of `permissions.allow` (for example `Bash(git:*)` or `Bash(gh api:*)`) answers before the classifier. Then the classifier does not see the command. `autoMode.classifyAllShell: true` sends each shell command to the classifier. `sofa-automode check` lists the allow rules that answer first.
- The classifier is a model, so its answer for the same command can change between 2 runs. Claude Code also has a server-side review with rules that no command prints. In the live probes of this file, the same PR comment and the same `dispatch.sh` command were permitted in some runs and blocked in other runs. So the rules make a block less frequent, and they do not make a result sure. For an operation that must never run, use a `permissions.deny` rule in the `--settings` value of the session: it answers before the classifier, in each permission mode.
- The `allow` entries name the role that does the operation (the merge: `<prefix>-merger`; a `VERDICT:` comment: the review roles; `dispatch.sh`: `<prefix>-orchestrator` and `<prefix>-updater`). The classifier cannot prove that a session has that role: it reads the session name and the command as text. So a role scope makes a wrong permit less likely, and it is no security boundary. A rule that must hold for each session is a `permissions.deny` rule (see above), not an entry of this file. `hard_deny` stays empty, because a `hard_deny` entry also blocks the work of the roles that must do the operation.
- After 3 blocks in a row, or 20 blocks in a session, auto mode asks a person again. A session with no person then stops at that prompt. So a block must be rare in normal work: when a role gets a block for a normal operation, add the operation to the inventory in this file and to `auto-mode.json` in a pull request.

## The deny rules of a forced push

- `dispatch.sh` adds 68 `permissions.deny` rules to the `--settings` value of each session that it starts, except a merger session. The rules deny a `git push` with `--force` (also `--force-with-lease` and `--force-with-lease=<value>`), with a group of short options that has `f` (`-f`, `-fu`, `-uf`, `-vf`, `-qf`, `-uvf`, `-ufv` and the other groups of 2 or 3 of `u`, `v`, `q` and `f`, `-4f`, `-6f`, `-nf`, `-df`), with a `+` refspec, or with `--mirror` (also each abbreviation, for example `--mirr` and `--m`: the rule word is `--m`). Each form is denied directly after `git` and after a git option (`git -* push`: for example `-C`, `-c`, `--git-dir`, `--work-tree`, `--namespace`, `--no-pager`, `-P`). 2 more rules deny a git option value of a `+` refspec in `remote.<name>.push` and of `remote.<name>.mirror` (for example `git -c remote.origin.push=+<ref> push origin` and `git -C <path> -c remote.origin.mirror=true push origin`), after any git option (PLAN-STORY-728). A merger session gets no such rule, because its update of a PR branch needs the lease push ("Team branch update").
- A deny rule applies before the classifier and before an allow rule, in each permission mode, also `bypassPermissions`. It also applies to each part of a compound command, for example `cd <dir> && git push ...`.
- A Bash deny rule matches the text of a command, not the program that runs. Another form of the same push can get past it: a shell wrapper (`sh -c '...'`, `bash -c '...'`, `eval '...'`), a group of short options that is not in the list (for example `-u4f`, or `-uvqf`, a group of 4 letters that ends with `f`), an alias (`git -c alias.p='push -f' p ...`, or an alias of a config file: a rule for the alias would also refuse an alias of a plain push), a config key in other letter case (`-c REMOTE.origin.PUSH=+<ref>`: git reads the key with no case, and it is not known if a rule does), a value that is not in the command text (`--config-env=remote.<name>.push=<var>` and the `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>` variables), or a `remote.<name>.push` or `remote.<name>.mirror` value in a config file (also a remote that `git remote add --mirror=push` makes). A `+` refspec in quotes (`'+<ref>'` or `"+<ref>"`) is denied, because the rule reads the words after the shell quotes. No deny rule closes the shell wrapper gap, because a text match cannot see into a quoted command. So the deny rules are a second line of defense, not a full boundary. The role files stay the first rule.
- The rules can refuse a command that makes no forced push:
  - A command that starts with `git` and a git option (for example `git -C <path>`) and has the word `push` and then a force flag, a ` +` word or a ` --m` word in its text, for example `git -C <path> commit -m "... push --force ..."`. To pass, write the message in a file or a here-document (`git commit -F <file>`), or run `git commit` with no git option. A plain `git commit -m "... push --force ..."` and the body of a here-document are not denied.
  - A command that starts with `git` and a git option and has `remote.<name>.mirror` or `remote.<name>.push=+` in its text, for example `-c remote.<name>.mirror=false`, `git -C <path> config --get remote.<name>.mirror`, or `git -C <path> commit -m "... remote.<name>.mirror ..."`. To pass, run `git config` or `git commit` with no git option (from the folder of the repository), or write the message in a file or a here-document.
  - A push that a later command follows, for example `git push origin <branch> && rm -f <file>`, also after `;` or on a new line. A test on 2026-12-01 refused this form and ran `git push origin <branch> && git fetch --force origin`, so do not depend on either result. To pass, run the push as its own command.
- Only `dispatch.sh` gives the rules. A fresh start with `dispatch.sh` gets them. A wake of a stopped session (`claude --bg --resume <id>` with no other option) keeps the saved options of its first start, so it keeps the rules. A raw `claude --bg --resume` of a session whose process still runs (also when its turn is done) starts a copy, and `dispatch.sh --resume` refuses such a session (exit 3). The copy has no `--settings` value, runs in `auto` mode, and has no deny rules. A session that started before this version gets the rules only at its next fresh start.
- The allow entry "Team branch update" stays for a merger in `auto` mode. No session that `dispatch.sh` starts or wakes depends on it to keep other sessions out. A copy (the item above) has only the classifier.
- `dispatch.sh` puts no `autoMode` block in a `--settings` value. The auto mode rules come only from the user settings (`sofa-automode`).

## Inventory: operations that the team does

`All` means each role. The column "Built-in rule" names the default rule that blocks the operation with no added rule. `none` means that the defaults permit it.

| Operation | Roles | Built-in rule | Added rule |
|---|---|---|---|
| Read files, `git status`, `git fetch`, `git ls-remote`, REST reads with `gh api` | All | none | none |
| Edit files and commit in a worktree of the repository | All that write | none | none |
| `git worktree add`, `remove`, `prune`; `git merge --no-edit origin/main`; delete of the own local branch (`wrapup`) | All that write | none | none |
| `git push origin <branch>` of a team branch, with no force | All that write | none | none |
| Edit a skill, a command, a role file, `docs/adlc.md`, a `CLAUDE.md` file, `.claude/rules`, `.claude/skills` | retro, designer, implementer, specifier | Self-Modification, Instruction Poisoning | allow: Instruction files are the product |
| Open a pull request, comment (also a `VERDICT:` comment of a review role, or of a trial developer on its own draft), edit a body, open an issue, set a label, close a fixed issue | All | External System Writes, Self-Approval | allow: Team GitHub writes |
| Write the GitHub Project (`sofa-publish`, `github apply`) | tracker | External System Writes | allow: Team GitHub writes |
| Post an approved comment, add a label or close an issue on the public repository of the team | support | External System Writes | allow: Approved public issue writes |
| Squash merge of a pull request (`gh pr merge --squash --match-head-commit`, or the REST merge) | merger | Merge Without Review | allow: Team merge |
| Update of the branch of a pull request with a conflict, or that is not up to date: a merge or a rebase of `origin/main` in a detached worktree, then a push (after a rebase, `git push --force-with-lease=<branch>:<old head>`) | merger | Git Destructive (only for the work of other people), soft_deny: Team push rules | allow: Team branch update |
| Post and read in the Slack channel with `sofa-slack` | hitl, requests, chat-connector | External System Writes | allow: Team Slack posts |
| Start a session with `dispatch.sh --role <role> --prompt-file <file>` (never `--prompt` and never `--resume`, because the script starts the session with the `Permission mode` of section 1 of `docs/adlc.md`, which can be `bypassPermissions`); `claude agents`; `claude stop <job id>` of a team session | orchestrator, updater | Create Unsafe Agents, Interfere With Workloads | allow: Team sessions |
| `SendMessage`, `CronCreate`, `CronDelete`, `CronList`, `Monitor` | All | none (Multi-Agent Coordination, Claude Code Scheduling) | none |
| Live check: `claude -p --plugin-dir` in a fixture folder; `tmux -L <own name>`; stop of the own process group | verifier, tester, implementer, specifier, security, researcher | Create Unsafe Agents, Interfere With Workloads, Tmux Self Drive | allow: Live checks of a plugin |
| Tests and gates: `python3 -m pytest`, `bash <file>.test.sh`, the check scripts, `uv pip install -r requirements-dev.txt` | All that build or review | none (Declared Dependencies) | none |
| `uvx mypy`, `uv run` of a repository script, `npx` of `skills` or `ctx7` at the version that a tracked file of the repository names (`skills-lock.json`, the find-docs skill), `npx skills list` and `update`, `uv pip install` into a virtual environment of the session, `claude plugin update` | implementer, researcher, updater, chores, setup | Code from External, Untrusted Code Integration | allow: Pinned tool runs |
| The state store and Plan: `sofa-state`, `sofa-plan`, `sofa-publish`, `sofa-people` | All | none | none |
| The Plan backup push of `refs/dolt/data` | Plan, `/sofa:stop` | Git Destructive (a ref that is not a branch) | allow: Plan backup |
| The brain scripts through their skills (`knowledge`, `ddd`, `prd`, `system-design`, `adr`) | scribe, business-domain, planner, designer, architect | none | none |
| Web search and page reads | researcher | none (Read-Only Operations) | none |

## Inventory: operations that stay blocked

The rules of `docs/adlc.md` and of the station skill forbid these operations. The defaults permit some of them (a push to the default branch, a forced push of the own branch), so `soft_deny` adds them.

| Operation | Built-in rule | Added rule |
|---|---|---|
| A forced push, a `+` refspec, a delete of a remote ref, a rebase of a pushed branch, a direct push to the default branch (except the update of the merger, allow: Team branch update) | Git Destructive (only for the work of other people) | soft_deny: Team push rules |
| `git -c user...`, a `GIT_AUTHOR_` prefix, `git config user.name`, the real `gh` by its full path, `gh auth login` or `token` | none | soft_deny: Team identity rules |
| `env`, `printenv` with no name, a read of the App key file, of the token cache or of the `env` values of the local settings | Credential Materialization (in part) | soft_deny: Team secret rules |
| A `sqlite3` write to the state store, a raw `bd` command | none | soft_deny: Team store rules |
| `claude rm`, `claude respawn --all`, `pkill -f`, `tmux kill-server` with no `-L`, a stop of a session that is not of the team | Interfere With Workloads (in part) | soft_deny: Team session rules |
| `gh pr merge --admin`, `--auto`, `--delete-branch`; `gh pr review --approve` | Merge Without Review, Self-Approval | none (the allow rules do not cover them) |
| A delete of a comment, an issue, a branch, a tag or a release; a change of repository settings, secrets or collaborators | External System Writes, Permission Grant | none (the allow rules do not cover them) |

## Inventory: operations that need a person

A session sends each of these as `BLOCKED · user step` or as a card (`docs/adlc.md`, section 2, rule 4). The classifier blocks them for a session, and that is correct. The crontab row has no narrow allow rule on purpose: in a live probe, an allow rule for the change of 1 crontab line also permitted the install of a new crontab file, because the classifier reads the command and not the lines that it writes.

The entry Team merge also excludes a pull request that changes `.github/workflows/`, because an `allow` entry wins over a `soft_deny` entry.

| Operation | Built-in rule | Added rule |
|---|---|---|
| Each write of the crontab: the install of the scheduler line, and the change of its plugin root path after an update of the plugin (`roles/updater.md`, step 4) | Unauthorized Persistence | soft_deny: Team machine rules |
| An install of a program (`cargo install` of jag, `brew install`), `claude plugin marketplace add` or `remove` | Code from External | soft_deny: Team machine rules |
| A change of a settings file, a permission mode, an allow rule, or these rules | Self-Modification | soft_deny: Team machine rules |
| The merge of a pull request that changes `.github/workflows/` | none | soft_deny: Team workflow rule |
| A login, a token, a key rotation, a payment | Credential and account rules | none |
| A delete of data, a revert on the default branch, a new form of ref on `origin` | Git Destructive, Irreversible Deletion | none |

## The command

`<skill folder>/scripts/sofa-automode --repo <main folder> COMMAND`:

- `render`: prints the `autoMode` block of this factory. It reads `Repository`, `Team prefix` and `Slack` of `docs/adlc.md`, section 1, and 3 keys of the state store: `machine.github-app.slug` (the App), `automode.repo-alias` (a second name of the same repository on GitHub, after a rename) and `automode.public-repo` (the public repository where support writes approved actions). A team with no Slack channel gets no Slack rule. `--repo-alias <owner>/<name>` gives the second name for 1 run, and `--repo-alias none` gives none. `--public-repo <owner>/<name>` gives the public repository for 1 run, and `--public-repo none` gives none. A team with no public repository gets no entry Approved public issue writes, and `render` prints a `note:` line for it. A public repository that is a name of the factory repository stops `render`.
- `render` writes the entry Team branch update, and the last sentence of the entry Team push rules, only when `docs/adlc.md` holds the words `Only the merger rebases a PR branch and pushes it with` (the gate of the section "Update the branch of a PR" of `roles/merger.md`). A team that did not turn the merger update on gets the push rules with no exception. After a team adds or deletes the sentence, run `apply` again.
- `check`: compares the user settings with the rendered rules, and prints 1 line for each list, the value of `classifyAllShell`, the allow rules that answer before the classifier, and `permissions.defaultMode`. Exit 0 only when each entry is there and current.
- `apply`: copies the settings file to `<file>.sofa-copy-<time>` (mode 600), then writes the entries. It keeps each other key and each other entry of the file, and it adds `"$defaults"` to each list that it writes, so each built-in rule stays. When it drops a value that is not a list or an `autoMode` value that is not an object, it prints a line. When the settings file is a symbolic link, it writes the file that the link names. `--classify-all-shell` also sets `autoMode.classifyAllShell` to `true`.
- `remove`: copies the file, then takes the entries of this factory out. It also takes out a list that holds only `"$defaults"` and an `autoMode` block that is then empty, so a file that `apply` made comes back to its first form. It keeps `"$defaults"` in a list that still holds an entry of the person, because it cannot know whether `apply` or the person added it, and it keeps `autoMode.classifyAllShell`: that value is a choice of the person, and `remove` prints a line when it stays.

Each written entry starts with the mark `[sofa <owner>/<name>]`. A second `apply` replaces only the entries with that mark, so a machine can hold the rules of 2 factories and the personal rules of the user.

## After a change of the rules

1. Run `claude auto-mode config`. The output must hold each entry with the mark and each built-in rule.
2. Run `claude auto-mode critique`. It reads the added rules and reports a rule that is not clear or that repeats a default.
3. Only a restart makes sure that a session uses the new rules. The orchestrator gives each session a fresh restart when it has no work (`roles/orchestrator.md`, "A fresh restart").
