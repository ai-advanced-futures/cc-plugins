With Plan, each bug and each security finding gets 1 Plan record (`Bug` or `SecurityFinding`, ADR-0059), and the role that finds it writes the record. The old text said that Plan has no bug type, so no role wrote a record, and the quality card had no escape rate and no count of security findings. This step changes only section 2, section 9, and the role files in `docs/adlc/roles/` when present. It starts no session.

1. Section 2: add the template rule that starts with `Bugs and security findings are Plan records.` after the last rule of the section, with the next free number. Skip this item when section 2 has the rule.
2. Find each sentence of `docs/adlc.md` and of the files in `docs/adlc/roles/` that says that Plan has no bug type, or that a bug gets no Plan record. Change it to the rule of item 1, because a repository role wins over the plugin role. Keep a row of section 9 as it is, because it is history. When the sentence names a decision of the team for another rule, keep it, and write in it which plugin text it replaces.
3. A team with the legacy Product backend keeps its text: the rule of item 1 applies only with Plan.
4. Section 9: add the row `Migrated to sofa template version {to}; a bug or a security finding is a Plan record`.
5. Set `<!-- sofa-template-version: {to} -->`.
