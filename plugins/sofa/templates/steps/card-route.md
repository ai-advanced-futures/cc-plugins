Only decision-judge writes a card, and the orchestrator forwards it unchanged to hitl in the same turn. The old text said that only decision-judge sends a card to hitl, so a card could stop at the orchestrator and reach no person. This step changes only section 2, section 3, the flow blocks, section 9, and the role files in `docs/adlc/roles/` when present. It starts no session.

1. Section 2: find the rule that starts with `Cards go through decision-judge.` by that text, not by its number, because a repository can have it at another number. Replace each old sentence with its new text. Keep the number of the rule and each other sentence of it.
   - Old: `` Only decision-judge sends a card to hitl, with its `Judge:` line. ``
   - New: `` Only decision-judge writes a card, with its `Judge:` line, and it sends the card to the orchestrator as an `ASK` for hitl. The orchestrator forwards it unchanged to hitl in the same turn. ``
   - Old: `` The orchestrator never writes or sends a card to hitl itself, except the recommendation card `REC-<n>` of the queue fill. ``
   - New: `` The orchestrator never writes a card itself, except the recommendation card `REC-<n>` of the queue fill. ``
2. Skip item 1 when the rule already says that decision-judge writes the card and the orchestrator forwards it to hitl. Such a rule can name an old sentence in a statement that it replaces that sentence: keep the statement.
3. When a rule of the repository gives the old route in its own words, show that rule and the template rule in the migration PR, and change its route to the route of the template. When the rule names a decision of the team for another route, keep the rule, and write in it that it replaces the template rule "Cards go through decision-judge". When no rule gives the route of a card, add the template rule after the last rule of the section, with the next free number.
4. Section 3, the row that starts with `| decision-judge |`, and the flow blocks: replace each old text with its new text. Keep a repository line that has its own text and gives the same route as item 1. Change the route of each other line as item 3 says.
   - Old: `` `ANSWER`, or `ASK` to hitl ``
   - New: `` `ANSWER`, or `ASK` for hitl (the orchestrator forwards it) ``
   - Old: `` after 3 rounds  → decision-judge → hitl ASK ``
   - New: `` after 3 rounds  → decision-judge → card → orchestrator forwards it unchanged → hitl ``
   - Old: `` no metric to watch → 1 ASK to hitl ``
   - New: `` no metric to watch → 1 ASK → decision-judge → card → orchestrator forwards it unchanged → hitl ``
   - Old: `` cell = ask    → hitl: card → human ``
   - New: `` cell = ask    → card → orchestrator forwards it unchanged → hitl → human ``
5. Check each file in `docs/adlc/roles/`, because a repository role wins over the plugin role. When a line says that decision-judge sends its card to hitl itself, or that the orchestrator sends no card to hitl, change it to the route of item 1. When the line names a decision of the team for another route, keep it, and write in it which plugin text it replaces.
6. Section 9: add the row `Migrated to sofa template version {to}; decision-judge writes each card and the orchestrator forwards it`.
7. Set `<!-- sofa-template-version: {to} -->`.
