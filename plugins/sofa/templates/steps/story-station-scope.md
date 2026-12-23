A story station stops when the spec of its story must change after the PR opened, and when the story reaches a limit of judged heads or of cost. It then sends `BLOCKED` with the new tag `scope`. The old row of section 5 names only 3 tags. This step changes only section 5, the role files in `docs/adlc/roles/` when present, and section 9. It starts no session.

1. Section 5: in the row that starts with ``| `BLOCKED` |``, add the tag `scope` to the list of the tags, and add the template sentences that start with `` `scope`: the scope of the story grows``. Keep each other word of the row. Skip this item when the row already names `scope`.
2. Find each text of the files in `docs/adlc/roles/` that stops a specifier, or an orchestrator, at a spec file of the story on `main` or at an open PR of the story. Add the exception for a `TASK` with the subject `<ID>-amendment` (specifier role file, "IDs"), because a repository role wins over the plugin role. Skip this item when no file has such a text.
3. Section 9: add the row `Migrated to sofa template version {to}; BLOCKED has the tag scope`.
4. Set `<!-- sofa-template-version: {to} -->`.
