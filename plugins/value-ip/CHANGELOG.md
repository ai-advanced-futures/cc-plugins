# Changelog

## 1.5.3

### Fixed

- Use `AskUserQuestion` for artifact selection, free-text inputs, login input, and public-issue approvals. Automated runs still ask nothing.

## 1.5.2

- Each command hook has a switch, `CC_PLUGINS_VALUE_IP_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 1.5.1

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

