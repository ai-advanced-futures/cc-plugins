A team can give each story to 1 story station: 1 session that runs the implementer and the 4 judges of the story as subagents behind a hook (ADR-0039). The feature is off by default. This step changes only section 1, section 3 and section 9, and starts no session.

1. Section 1: add the row `Story stations` of the template right after the row `Re-ping time`, with the value `off`, so the repository keeps its current behavior. Skip this item when the row is there.
2. Section 3, the table of roles: add the template row that starts with `| story-station |` right before the row that starts with `| operator |`. Skip this item when the row is there.
3. Items 1 and 2 are optional for a team that keeps the feature off: a missing `Story stations` row is `off`, and the orchestrator then starts no story station. To turn the feature on, a team needs both rows and the value `on`.
4. Section 9: add the row `Migrated to sofa template version {to}; the Story stations row and the story-station role`.
5. Set `<!-- sofa-template-version: {to} -->`.
