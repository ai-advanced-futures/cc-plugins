A generic chat adapter can show a card as 1 message with a button for each option, and this step makes section 7 say it. Nothing changes for a team before a person turns these cards on. This step changes only section 7 and section 9, and starts no session.

1. Section 7: find the list of the messages of the card thread (its first item starts with `The top message in the channel`). After this list, add the template paragraph that starts with `A card with buttons:`. Skip this item when section 7 has the paragraph. When section 7 has no such list, tell the user and add nothing.
2. When the file `docs/adlc/roles/hitl.md` has its own steps for the post or the answer of a card in the generic chat, tell the user: these steps win over "Cards with buttons" of the plugin role file, so the file needs an exception for these cards before a person turns them on. Change no word of the file, because it holds the rules of the repository.
3. Section 9: add the row `Migrated to sofa template version {to}; the card with buttons of a generic chat adapter`.
4. Set `<!-- sofa-template-version: {to} -->`.
