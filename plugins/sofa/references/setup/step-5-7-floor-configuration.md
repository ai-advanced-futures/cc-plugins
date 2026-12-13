# setup step 5.7 — the floor configuration

A run of the setup skill reads this file when it does step 5.7: in a named run for the floor configuration or for the readiness item `floor-config`, or when a command or the template migration sends the run to step 5.7. A step number in this file (step 2, step 4.5, step 7) is a step of the setup skill, and an item number is an item of this file. `<skill folder>` and `<main folder>` are the values of the setup skill.

The floor views and the operating loop read `.claude/sofa-floor.json` of the main folder. With no file they are off, and the readiness item `floor-config` is `missing`. The file holds the rules of the owner, so propose each value and let the user confirm it, one question at a time with `AskUserQuestion`.

When the file exists and `sofa:readiness` shows `floor-config` as `wrong` because git ignores the file, do only sub-steps 7 and 8.

1. Run `<skill folder>/scripts/sofa-state floor init`. It prints a proposal of revision 2 (`schema_version` 2, PLAN-STORY-667) with each milestone of the roadmap in the stream `product`, and the template rule set `baseline`. Ask the user for the stream of each milestone (product, quality or operations), and run `floor init` again with `--stream MILESTONE-<n>=<stream>` for each change, until the user agrees.
2. Run the same command with `--write`. It writes the file only when no file exists; for a file that exists, it says to edit the file.
3. Line name: propose the name of the repository in the label form: lower case, each character that is not a letter, a digit or `-` changed to `-`, a `-` at the start removed, at most 32 characters. Ask the user for the name of the line. The name must be in the form `[a-z0-9][a-z0-9-]{0,31}`: 1 to 32 lower case letters, digits and `-`, and the first is a letter or a digit. Run `<skill folder>/scripts/sofa-state kv set line.label <name>`. When it exits 2, show its line and the step asks again. The floor shows this name in place of `line-` and 6 hex digits of the store id. The name is a value of the state store of this machine, not of the file.
4. Prices: run `<skill folder>/scripts/sofa-prices fetch --write`, and show the date and the count of models.
5. People: show the `factory` line items of `baseline.people` (the people who answer hitl). Ask for the count and the FTE share of each, and write the changes in `baseline.people`. The hourly rate comes from the pay parameters of `baseline.parameters`. A revision 1 file keeps them in `prices.people`, where each line can also give the `basis` of its rate (`contract`, `salary` or `loaded`), `source`, `rate_low`, `rate_high`, `as_of` and `weekly_hours`. When the file is revision 1 (`schema_version` 1), first make sure that each station of the factory runs sofa 22.6.131 or later, then run `<skill folder>/scripts/sofa-state floor migrate --write` in a worktree, and put the file in a PR. A plugin before 22.6.131 stops on a revision 2 file. Then run `<skill folder>/scripts/sofa-state floor check`. The floor check refuses a bad line and names the item and the rule; fix the line and run it again. The snapshot does not stop on a bad line: it drops the line and counts it in `nulled`.
6. Leave `health` and `policies` out unless the user asks: each rule then has its default (`<skill folder>/scripts/reference.md`, "Floor rule defaults", gives each one).
7. Keep the file in git. In the main folder, run `git check-ignore -q .claude/sofa-floor.json`. When it exits 1, git keeps the file: go to sub-step 8. When it exits 0, run `git check-ignore -v .claude/sofa-floor.json`. The source of the rule is the text before the first `:`. It decides where the lines go:
   - `.gitignore` (the file of the main folder): the lines go in `.gitignore`.
   - `.git/info/exclude`, or an absolute path (the global ignore file of `core.excludesFile`): the lines go in `.git/info/exclude`, because the rule is of this machine.
   - Another source (for example `.claude/.gitignore`): change no file. Show the `-v` output, tell the user that this rule ignores the file, and stop before the PR. The user removes that rule and runs step 5.7 again.

   When `git check-ignore -q .claude/` exits 0 (a rule ignores the folder), add this keep block at the end of the source:

   ```gitignore
   !/.claude/
   /.claude/*
   !/.claude/sofa-floor.json
   ```

   Else add only the last line, `!/.claude/sofa-floor.json`. Do not change a line that exists. Each line starts with `/`, so a nested `.claude/` folder keeps its rule. Add the lines of `.git/info/exclude` in the main folder at once, because that file is of the machine. Add the lines of `.gitignore` in the checkout that makes the PR of sub-step 8 (the worktree that holds the file); on a repository with a running team, the `TASK` for the designer gives the file, the lines and the second check. Then run `git check-ignore -q .claude/sofa-floor.json` again in the same checkout. When it exits 1, go to sub-step 8. When it exits 0, run `git check-ignore -v .claude/sofa-floor.json` again: 2 sources can ignore the file at once (for example `.gitignore` and `.git/info/exclude`), and the lines in 1 source do not change the rule of the other. When the source that it shows is a source that you did not change yet, do this sub-step 7 again for that source. Else show the `-v` output and stop before the PR. Until the PR merges and the main folder pulls `main`, readiness still shows `floor-config` as `wrong`.
8. Run `<skill folder>/scripts/sofa-state floor check`, then open a PR with the file and with the change of `.gitignore` of sub-step 7, because the file is a file of the repository and holds the rules of the owner.
