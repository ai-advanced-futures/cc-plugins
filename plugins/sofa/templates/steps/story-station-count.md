`dispatch.sh` refuses the Count `0–n`, so no story station starts. This step changes only the roles table and section 9. It starts no session.

1. The roles table: in the row that starts with `| story-station |`, when the `Count` cell is `0–n` or `0-n`, replace it with `—` (no limit). Keep each other value, because it is the limit of the repository. Skip this item when the table has no such row.
2. Section 9: add the row `Migrated to sofa template version {to}; the Count of story-station is —`.
3. Set `<!-- sofa-template-version: {to} -->`.
