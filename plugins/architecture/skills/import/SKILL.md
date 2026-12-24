---
description: Brings an existing ADR corpus that another tool wrote into the checks of this plugin. Prints a report first and writes nothing, then applies the fixes as 1 change after the person says yes. Use for "/architecture:import", a request to import or bring in ADRs that another tool wrote, and the start by architecture:setup. Do not start it for other ADR work, such as a question, a new decision, or a change of a decision.
argument-hint: "[<corpus folder>]"
allowed-tools: Bash, Read, Grep, Glob, AskUserQuestion
---

# import

Show the person what the plugin changes in an ADR corpus of another tool, then write it as 1 change
after a yes. The corpus folder is: $ARGUMENTS

Only an answer that the person gives after the report starts the apply. The choice of Import in
setup, the arguments of this skill, and a yes from before the report do not count, because the yes
is only for the files that the person saw in the report.

1. Run the report, and show it in full. It writes nothing in the repository:

   ```bash
   uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/adr.py" --root "$(git rev-parse --show-toplevel)" import
   ```

   Add `--dir <folder>` when a corpus folder was given. Exit 0 means that the apply can run. Exit 1
   means that a finding blocks it. On exit 2, show the error and stop.
2. Read each tool that the report calls `unknown`, and say in 1 line what it does. When it is a
   hook that checks the ADR files at each edit, propose the value 0 of the hook switch.
3. When a finding blocks the apply, give the actions of the report and stop. Change no page,
   because a person decides each value. For the finding `gate-command`, ask which command owns the
   generated text, and run the report again with `--gate-command "<command>"`.
4. Else ask 1 question with `AskUserQuestion`: "Apply this report with gate mode `<mode>`?" The
   options are the proposed mode, the other 2 modes, and stop. When `.claude/adr.json` existed
   before, the options are only apply and stop. For another mode, run the report again with
   `--gate-mode <mode>`, show it, and ask again. For mode `repo` with no command in the report, ask
   the command and give it as `--gate-command`. When the session has no `AskUserQuestion`, write
   the question as text and end the turn.
   Say in the question what each mode does:
   - `plugin`: the plugin writes and checks the generated text. No script goes into the repository.
   - `plugin+repo`: the same, and the scripts, the schema, the tests and a CI workflow are copied
     into the repository, so CI runs the same check.
   - `repo`: the tool of the repository owns the register block, the LINKS blocks and their check.
5. After the yes, run the command of the last report again with the same options and
   `--apply --digest <digest>`. The digest is the last line of the report. On an exit code that is
   not 0, show the error and stop: nothing is written.
6. Offer the CLAUDE.md router: a short marked block that names the corpus and the commands. After a
   yes, run this command, and show its output:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scaffold.py" --target "$(git rev-parse --show-toplevel)" \
     --router-only
   ```

   On an exit code that is not 0, show its stderr and say that the router block is not written.
   Then show `git diff --stat` and `git status --short`. Make no commit, because the person reviews
   the change.
