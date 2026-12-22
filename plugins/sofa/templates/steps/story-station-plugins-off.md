A story station can start without the plugins that it does not use, so its context is smaller at each model call. A new row of section 1 names them. This step changes only section 1 and section 9. It starts no session.

1. Section 1: add the row `Story station plugins off` of the template right after the row `Story stations`, with the value `none`, so each plugin stays on as before. Skip this item when the row is there, or when the team has no row `Story stations`.
2. Item 1 is optional: a missing row is `none`. To turn a plugin off, write it as `<plugin>@<marketplace>`, the form of `claude plugin list`. A plugin that is off also loses its hooks, so read its hooks first, also each `PreToolUse` hook, because such a hook can answer `deny` or `ask`. The start of a story station refuses `sofa`, and a plugin that a role file, the role prompt or a shared skill of a story role uses.
3. Section 9: add the row `Migrated to sofa template version {to}; the row Story station plugins off`.
4. Set `<!-- sofa-template-version: {to} -->`.
