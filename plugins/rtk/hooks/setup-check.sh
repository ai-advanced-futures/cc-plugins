#!/bin/sh
# SessionStart hook: 1 line for the person when the setup is not complete. It changes nothing.
say() { printf '{"systemMessage":"rtk plugin: %s Run /rtk:setup."}\n' "$1"; exit 0; }

command -v rtk >/dev/null 2>&1 || say "the program rtk is not on the PATH, so no output is compressed."
case "$(uname -s)" in
  Darwin) config="$HOME/Library/Application Support/rtk" ;;
  *) config="${XDG_CONFIG_HOME:-$HOME/.config}/rtk" ;;
esac
cmp -s "$(dirname "$0")/../pipelines/after-run.toml" "$config/pipelines/after-run.toml" ||
  say "the rtk pipeline of this plugin is missing or old."
exit 0
