---
description: Installs rtk on this machine and configures it for Claude Code, 1 step at a time, with a question before each change. rtk then compresses the output of a Bash command after the run and never changes the command. Use for "/rtk:setup", "install rtk", "set up rtk", and "auto mode refuses calls because a hook changed the input".
disable-model-invocation: true
allowed-tools: AskUserQuestion, Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rtk_setup.py *)
---

# Set up rtk

Guide the person to a machine where rtk compresses the output of Bash commands and changes no command.

The usual setup of rtk (`rtk init -g`) rewrites a command before the run, for example `git log` to `rtk git log`.
Auto mode reviewed the first text, so Claude Code can refuse the changed call, and the model sends it again.
This plugin does the work after the run instead, with its own hook.

## The script

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rtk_setup.py <command>` does each step. Run it as 1 plain command, because Claude Code asks for permission when a command has a pipe or `&&`.
The person does not see its output, so tell them the result.

| Command | What it changes |
|---|---|
| `status` | Nothing. It prints the state of each item, and the line `next:` with the open steps in order. |
| `install` | Downloads the pinned release of rtk from GitHub, checks its checksum, and puts it in `~/.local/bin/rtk`. |
| `configure` | Adds 1 pipeline file to the rtk configuration of the person. It turns the rewrite off and the compression on. |
| `remove-old-hooks` | Removes the rtk hooks from the user settings of Claude Code, and keeps a backup next to the file. |
| `verify` | Nothing. It gives rtk 2 sample calls and checks both answers. |

## Steps

1. Run `status`. Say in 1 or 2 sentences what is ready and what is open.
2. For each step of the line `next:` except `verify`, ask with AskUserQuestion before you run it, because each one changes the machine. Say what changes and where, with the path from `status`. Options: "Do it" and "Skip".
   - `install`: name the version, the source `github.com/rtk-ai/rtk` and the target. Say that a part of this rtk build has the BUSL-1.1 license, and that the README of the plugin tells more.
   - `remove-old-hooks`: say that the hook of this plugin does the compression now. With a hook in both places, rtk works 2 times on each command.
3. Run `verify`.
4. End with the result of each step, how to undo it, and this advice: do not run `rtk init -g` again, because it puts the old hook back. rtk can print a hint to run it; the hint does not know this plugin. Tell the person to start a new session, because an open session can keep its old hooks.

## Special cases

- **`install` is `by-hand`.** Another tool installed this program, or it is a different program with the name rtk. Print the command for the person with `$ ` in front, for example `$ brew upgrade rtk`, and end the run.
- **`path` is `by-hand`, or `verify` stops for the PATH.** The hook does nothing until rtk is on the PATH. Give the person the line for the profile of their shell, for example `export PATH="$HOME/.local/bin:$PATH"` in `~/.zshrc`. Say that the setup is not complete until they start Claude Code from a new terminal and run `/rtk:setup` again.
- **`old-hooks` or `project-hooks` is `by-hand`.** Show the file and what to remove. Do not edit it, because the command does other work too, or the file belongs to a project.
- **A skipped step.** Go to the next one that can work without it. `configure` and `verify` need the program.
- **The script says `stopped:`.** Show the message and end the run. Try no other route, because the message says what the person must decide.
- **A call is refused.** Print the command for the person with `$ ` in front, and go on with the steps that work without it.
- **There is no AskUserQuestion tool.** Do only the steps that the person already permitted in this message: $ARGUMENTS. Print the other open steps as commands for the person.
