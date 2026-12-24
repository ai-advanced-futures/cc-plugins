No page of a brain has a score. The scribe corrects the text of a page in place of a score, with the task `correct`. This step changes the roles table, the table "Who writes which file", the decision flow, the repository role files and section 9. It starts no session.

1. The roles table, in the row that starts with `| scribe |`: make these 3 cell changes, and keep each other cell and each other word of the 3 cells.
   - `Starts when`: replace ``A `learn:`, `validate` or `lower` task`` with ``A `learn:` or `correct` task``.
   - `Skills`: remove `knowledge:validate` and its comma.
   - `Output`: replace ``Pages in the `knowledge` brain, veracity updates`` with ``Pages in the `knowledge` brain``.
2. "Who writes which file": replace the row ``| `knowledge` brain, veracity of every brain | scribe |`` with the template row ``| `knowledge` brain | scribe |``.
3. The decision flow (`docs/adlc/rules/flows.md`, or section 4 when the flow is still there): replace these 2 texts, and keep the rest of each line.
   - Replace `decision-judge validates the pages it used (scribe)` with ``decision-judge sends scribe `learn`, and `correct` when the answer is against the pick``.
   - Replace `A veto by number → ASK, and the pages lose veracity` with ``A veto by number → ASK, and scribe gets `correct` for the pages of the decision``.
4. In each file of `docs/adlc/roles/`, find the words `veracity`, `last_validated` and `knowledge:validate`, and the section name `Validate and lower`. Show the user each part that you find. Remove the part when the new role file of the skill folder makes it unnecessary.
5. Skip a part of the items 1 to 3 that is there already. Keep an item that has another text, and show the user the difference.
6. Section 9: add the row `Migrated to sofa template version {to}; no page of a brain has a score`.
7. Set `<!-- sofa-template-version: {to} -->`.
