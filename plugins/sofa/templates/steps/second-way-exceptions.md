The station skill now has the rule for a call that a safety check refuses (Rule 5b), so each team gets it from the plugin. `docs/adlc.md` keeps only the exceptions of the repository. This step changes only section 2 and section 9, and starts no session.

1. Section 2: add the template rule that starts with `Exceptions after a refusal of a safety check.` after the last rule of the section, with the next free number. Skip this item when section 2 has the rule.
2. Find each text of `docs/adlc.md` that permits a route after a refusal of a hook, of the auto mode check or of a permission rule. Keep the text, its number and its place. In the new rule, replace `none` in `Exceptions of this repository: none.` with a reference to each such text, for example `rule 14`. With no such text, keep `none`. Add no exception, and make no exception wider.
3. When section 2 has a rule of the repository that forbids a second way after a refusal, keep it, and tell the user that Rule 5b of the station skill now has this rule, so the repository can shorten its own rule.
4. Section 9: add the row `Migrated to sofa template version {to}; the exceptions after a refusal of a safety check have 1 place`.
5. Set `<!-- sofa-template-version: {to} -->`.
