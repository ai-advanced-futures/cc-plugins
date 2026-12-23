This is your station brief: the parts of `docs/adlc.md` that a session needs at start. It is a part of your start prompt, and it replaces the read of the full file.

- A rule number of section 2 is not a Rule of the `sofa:station` skill, which has numbers of its own.
{if rule files}- The line of a rule gives its limit, and the rule file that the line names has the full rule. Read that file only just before you do its action yourself.
{if long rules}- A rule marked `[long rule]` shows only its title, and it binds you as the other rules do. Read its file with the Read tool and `limit` 2000 only just before you do its action yourself: `{folder}/rule-<number>.md`.
- A story station reads no rule file for a role and repeats no rule in the prompt of a role, because each role gets the rules in its own start and reads the files of its task itself.
- After a compaction, read `{folder}/brief.md` again with `limit` 2000. After a `RELOAD`, this brief is old: read `docs/adlc.md` in the main folder in its place, also with `limit` 2000.
