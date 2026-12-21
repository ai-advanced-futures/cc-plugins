Nobody reads a router in each proof folder, so the router rule leaves out the Proofs folder of section 1 and each folder below it. The old text sent each new folder of a PR to the designer, also a proof folder. This step changes only 1 line of section 4, and section 9. It starts no session.

1. Section 4, the line that starts with `- A new folder in a PR`: replace the old text with the new text. Skip this item when the line already has the words `except a folder in the Proofs folder`, or when the team has no such line.
   - Old: `- A new folder in a PR → designer (router).`
   - New: `- A new folder in a PR → designer (router), except a folder in the Proofs folder of section 1.`
2. Section 9: add the row `Migrated to sofa template version {to}; a folder in the Proofs folder needs no router`.
3. Set `<!-- sofa-template-version: {to} -->`.
