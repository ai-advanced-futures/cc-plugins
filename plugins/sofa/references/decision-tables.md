# Decision tables

decision-judge computes the caution band from these points and reads the cell (`references/roles/decision-judge.md`, step 5). The assessor reads them to know how its level and confidence choose the cell (`references/assessor.md`). The 3 rows `Risk appetite` read the row `Risk appetite` of section 1 of `docs/adlc.md` of the repository. Section 4 of the ADLC template holds the same text. A repository uses other tables only with the line `Use the decision tables of section 4 of docs/adlc.md. This replaces references/decision-tables.md (<ADR, or a person and the date>).` in `docs/adlc/roles/decision-judge.md`.

The assessor of `decision-judge` gives each question a **level** (`detail`, `middle`, `direction`) and a **confidence** (`high`, `medium`, `low`). A caution band selects the table. Points:

| Dimension | Points |
|---|---|
| Reversibility: reversible | 0 |
| Reversibility: hard to reverse (data shape, public API, migration, money, security, deletion) | 2 |
| Reversibility: irreversible | always ask, no table |
| Visibility: visible (a user or a tester sees the result at once) | 0 |
| Visibility: hidden (the result shows later, in some cases, or only in the data) | 1 |
| Stage of the feature: new | 0 |
| Stage of the feature: released | 1 |
| Risk appetite (section 1): `mvp` | 0 |
| Risk appetite: `early customers` | 1 |
| Risk appetite: `established` | 2 |

Band: 0–1 `relaxed`, 2–3 `normal`, 4 or more `strict`.

Relaxed:

| Level | High | Medium | Low |
|---|---|---|---|
| Detail | Decide | Decide | Decide |
| Middle | Decide | Decide | Ask |
| Direction | Decide | Ask | Ask |

Normal:

| Level | High | Medium | Low |
|---|---|---|---|
| Detail | Decide | Decide | Ask |
| Middle | Decide | Ask | Ask |
| Direction | Ask | Ask | Ask |

Strict:

| Level | High | Medium | Low |
|---|---|---|---|
| Detail | Decide | Ask | Ask |
| Middle | Ask | Ask | Ask |
| Direction | Ask | Ask | Ask |

A question with `priority: blocks later` at level `direction` is always `Ask`.

## Agreement rule

Read the row `Agreement rule` of section 1 of `docs/adlc.md`. When the row is `off` or missing, skip this section.

When the row is `on, <n>`, a question at level `middle` with confidence `medium` is `Decide`, in each band, when all of these are true:
- Its reversibility is `reversible`.
- The answer changes no ADR.
- The question is not about a permission, a secret, a public name, money or a delete. These stay `Ask`.
- decision-judge did not object at step 4 (it objects, for example, when a page or the spec of the story disagrees with the pick), the card has no line `Human only:`, and no rule of a person that hitl confirmed covers the question (a `RETRO` of hitl, PLAN-STORY-627; an open `hitl.rule.<question ID>` key is not a rule). Each of these stays `Ask`, also when the roles agree.
- <n> roles recommend the same option. With `on, 3`: the asking role, the role that owns the brain of the question (section 3, "Who writes which file"), and decision-judge. With `on, 2`: the asking role and decision-judge. The pick of the assessor is the recommendation of decision-judge when decision-judge does not object at step 4: the assessor is not 1 more role.

Else use the tables above. decision-judge writes each recommendation in the `--note` of the decision.

| Row | Recommendations | Outcome |
|---|---|---|
| `off` | asking A, owner A, judge A | the table |
| `on, 3` | asking A, owner A, judge A | `Decide` |
| `on, 3` | asking A, owner B, judge A | the table (2 of 3) |
| `on, 2` | asking A, judge A | `Decide` |
| `on, 3` | asking A, owner A, judge A, the question deletes data | `Ask` |
| `on, 3` | asking A, owner A, assessor A, decision-judge objects at step 4 | `Ask` |
