# Decision tables

decision-judge computes the caution band from these points and reads the cell (`references/roles/decision-judge.md`, step 5). The assessor reads them to know how its level and confidence choose the cell (`references/assessor.md`). The 3 rows `Risk appetite` read the row `Risk appetite` of section 1 of `docs/adlc.md` of the repository. Section 4 of the ADLC template holds the same text. A repository uses other tables only with the line `Use the decision tables of section 4 of docs/adlc.md. This replaces references/decision-tables.md (<ADR or D-id>).` in `docs/adlc/roles/decision-judge.md`.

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
