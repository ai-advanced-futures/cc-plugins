# Evidence for the tool grants of the helpers

These are the measurements behind the rules of `plugins/ux-hci-design/docs/AGENTS.md`, section "Rules for All Agents".

- A reviewer called `Edit` on its own file in 2 of 6 live runs. This is why `disallowed-tools` does not name `Edit`.
- Measured in Claude Code 2.1.322 (8 live runs, 1 for each helper): a forked helper still lists `Agent`, `Bash` and `Skill`, in spite of the `disallowed-tools` field.
