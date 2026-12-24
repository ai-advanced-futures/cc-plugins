# Changelog

## 1.5.17

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.5.16

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 1.5.15

- Plugin scripts start in the plugin folder and work in the project folder.
  The router command of `/value-ip:setup` has a new form.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.5.14

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place.

## 1.5.13

- Security: the value-ip hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 1.5.12

- When no person can answer, `value-ip:learn` asks no question about a GitHub issue and opens no issue. When the run wrote a Report entry, the skill ends its last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change.

## 1.5.11

- The 4 framework lenses now load as skills: `value-ip:helmer-7-powers`, `value-ip:blue-ocean-errc`, `value-ip:christensen-disruption` and `value-ip:moore-core-context`.
  Before, each lens file was in `skills/lenses/<name>/`, one folder too deep, so Claude Code did not load it.
  Each lens file is now in `skills/<name>/SKILL.md`, and the framework agents, `/value-ip:analyze` and the README read the new path.
  The frontmatter name of each lens is now `value-ip:<folder>`. The old names (`value-ip:assess-7-powers`, `value-ip:apply-blue-ocean`, `value-ip:assess-disruption`, `value-ip:assess-core-context`) did not load, so no call of a skill changes.
  The description of each lens, and of `value-ip:ip-extraction`, now says what the skill finds, when to use it, how it differs from the other lenses, and which agent reads it.
  If a tool of yours reads `skills/lenses/<name>/SKILL.md`, change the path to `skills/<name>/SKILL.md`.
  The output format of each lens now says that the `DEBATE POSITION` block is only for a run by a framework agent of `/value-ip:analyze`, so a direct call of a lens ends with no debate text.

## 1.5.10

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a system `python3` with no `pyyaml` gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` older than 3.11 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 1.5.9

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 1.5.8

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Update value-ip, then reload each session.

## 1.5.7

### Changed

- The skill `ask` allows only `vip_graph.py results --root ...` and `git rev-parse --show-toplevel`. `vip_graph.py results` takes `--root` after the subcommand. Another `vip_graph.py` command, for example `ingest` or `--root <root> results`, now asks for permission (PLAN-STORY-910).

## 1.5.6

### Fixed

- The plugin finds the knowledge plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 1.5.5

### Changed

- The brain hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/<save script>-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-18)

## 1.5.3

### Fixed

- Use `AskUserQuestion` for artifact selection, free-text inputs, login input, and public-issue approvals. Automated runs still ask nothing.

## 1.5.2

- Each command hook has a switch, `CC_PLUGINS_VALUE_IP_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 1.5.1

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

