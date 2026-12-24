# rtk

This plugin uses [rtk](https://github.com/rtk-ai/rtk) to compress the output of Bash commands before Claude reads it. It works after the command runs, so it never changes a command.

## Why not `rtk init -g`

The usual setup of rtk rewrites each command before the run, for example `git log` to `rtk git log`. In auto mode, Claude Code reviews the first text. It can then refuse the changed call with "a hook changed this call's input after auto mode reviewed it", and Claude sends the call again. Each repeat reads the full conversation again.

With this plugin, there is no changed command, so this refusal cannot occur because of rtk. The cost is a smaller saving: on 22 read-only sample commands, the output was 573,000 characters with no rtk, 201,000 with the rewrite, and 320,000 with this plugin.

## Install

```bash
claude plugin install rtk@cc-plugins
```

Then start a new session and run `/rtk:setup`. Do this on each machine. You need macOS or Linux, Python 3.9 or later, and `curl`.

`/rtk:setup` asks before each change:

| Step | What it changes | How to undo it |
|---|---|---|
| Install rtk 1.4.0, when it is missing | `~/.local/bin/rtk`, from the GitHub release, with a fixed checksum | Delete the file |
| Configure rtk | `pipelines/after-run.toml` in the rtk configuration folder | Delete the file |
| Remove the old rtk hooks | The rtk hooks in `~/.claude/settings.json` | Copy the backup `settings.json.before-rtk-<time>` back |

`~/.local/bin` must be on your `PATH`. If it is not, the setup gives you the line for your shell profile, and the hook compresses nothing until then.

The rtk configuration folder is `~/Library/Application Support/rtk` on macOS and `~/.config/rtk` on Linux. The pipeline file applies to each agent on the machine that uses rtk, not only to Claude Code. rtk then rewrites no command for the other agents either.

Do not run `rtk init -g` after the setup, because it puts the old hook back. While the pipeline file is there, that hook changes no command, but rtk works 2 times on each output. Run `/rtk:setup` again to remove it.

## Hooks

| Hook | What it does | Switch |
|---|---|---|
| `PostToolUse` for Bash | Gives the output to rtk. When rtk is missing or fails, Claude gets the original output. | `CC_PLUGINS_RTK_COMPRESS_OUTPUT_ENABLED` |
| `SessionStart` | Shows 1 line when rtk is not on the `PATH`, or when its pipeline file is missing or old. | `CC_PLUGINS_RTK_SETUP_CHECK_ENABLED` |

To turn a hook off, set its switch to `0` in the `env` of your settings.

When rtk removes a part of an output, it adds a line with `rtk recall <hash>`. That command prints the full output.

## License of rtk

The source code of rtk has the Apache-2.0 license. Its standard release, which this plugin installs, also contains an engine with the BUSL-1.1 license. Read the terms at the rtk project before you use it in a company. The release `rtk-oss` has no such engine, and this plugin is not tested with it.

## Develop

```bash
python3 -m pytest plugins/rtk/tests -q
```

The tests use a stand-in for rtk. `RTK_REAL=1` adds the tests that download the pinned release and run it in a temporary home folder.
