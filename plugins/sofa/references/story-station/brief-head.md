This is your station brief: the parts of `docs/adlc.md` that a story station needs. It is a part of your start prompt, and it replaces the read of the full file.

- A rule marked `[long rule]` shows only its title, and it binds you as the other rules do. Read its file with the Read tool only just before you do its action yourself: `{folder}/rule-<number>.md`.
- `rule-<number>.md` is a rule of section 2 of `docs/adlc.md`. It is not a Rule of the `sofa:station` skill, which has numbers of its own.
- Read no long rule for a role, and do not repeat a rule in the prompt of a role, because each role gets the title of each rule in its own start and reads the rules of its task itself.
- After a compaction, read `{folder}/brief.md` again.
