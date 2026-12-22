hitl posts the roadmap report with no mention, and this step makes the mention rule say it. This step changes only section 2 and section 9, and starts no session.

1. Section 2, the rule `Mention the human team`: when the rule already says, in any words, that the roadmap report of hitl mentions nobody, skip this item. Else add the sentence `The roadmap report of hitl mentions nobody.` at the end of the rule. Change no other word of the rule, because it can hold the text of the repository. When section 2 has no rule `Mention the human team`, tell the user and add nothing.
2. Section 9: add the row `Migrated to sofa template version {to}; the roadmap report of hitl mentions nobody`.
3. Set `<!-- sofa-template-version: {to} -->`.
