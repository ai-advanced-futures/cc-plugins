# sofa/scripts: the spec of each script

This file holds the behaviour spec of each script in this folder.
`CLAUDE.md` of this folder is the router.
Read the part of a script here before you change the script.
A bullet is the spec of one script or of one area of `sofa-state`.

- `sofa-automode`: `sofa-automode --repo <main folder> render|check|apply|remove`: the auto mode rules of the factory. (notes: the NOTES block at the top of the file)
- The `skill-bg-watch` readiness item also checks the source and ref of `skills-lock.json` on the same origin branch as the skill.
  A missing, unreadable, or different pin is `wrong` and directs setup to refresh the skill.
  An unmerged working-tree lockfile does not count.
- `bg-watch`: the scheduler launcher. (notes: the NOTES block at the top of the file)
- `caller_folder.py`: `enter()` brings a script from the plugin folder back to the folder of the caller (PLAN-STORY-1384).
- `sofa-verdicts`: the VERDICT comments of the team bot on 1 PR, read with 1 REST GET. (notes: the NOTES block at the top of the file)
- `sofa-claim-renew`: the renewal of the Plan claims of the waiting story stations, by a detached process with no model. (notes: the NOTES block at the top of the file)
- `sofa-merge-rate`: the merge rate of the orchestrator report, counted by the scheduler. (notes: the NOTES block at the top of the file)
- `sofa-merge-recover`: the state on GitHub of each merge that the merger started and did not end. (notes: the NOTES block at the top of the file)
- `dispatch.sh`: starts one background Claude Code session for one role. (notes: the NOTES block at the top of the file)
- `sofa-leftovers`: the read-only report of the leftover branches, worktrees and stopped sessions. (notes: the NOTES block at the top of the file)
- `sofa-sort-sessions`: the order of the sessions in the `claude agents` view. (notes: the NOTES block at the top of the file)
- `sofa_resume.py`: (notes: the NOTES block at the top of the file)
- `sofa-resume-probe`: (notes: the NOTES block at the top of the file)
- `sofa-lifecycle` and `sofa_lifecycle.py`: (notes: the NOTES block at the top of the file)
- `sofa-dispatch-gate` and `sofa_dispatch_gate.py`: (notes: the NOTES block at the top of the file)
- `sofa-stall-detect` and `sofa_stall_detect.py`: (notes: the NOTES block at the top of the file)
- `readiness.py`: checks if a repository is ready for a sofa team. (notes: the NOTES block at the top of the file)
- `sofa_plan.py`: selects `Roadmap backend` and `Plan workspace` from the main checkout, resolves installed Plan, and checks `describe`, `check`, and `list`. (notes: the NOTES block at the top of the file)
- `sofa_publication.py`: optional Plan-to-GitHub publication controls. (notes: the NOTES block at the top of the file)
- `sofa-plan`: `sofa-plan --repo <main folder> <Plan command args>`: forwards arguments to installed Plan with the selected absolute profile and main-folder working directory; in a story station, the JSON answers of 5 commands are shorter. (notes: the NOTES block at the top of the file)
- `sofa-publish`: (notes: the NOTES block at the top of the file)
- For selected Plan, snapshot roadmap data comes from Plan through `sofa_plan.py`, with `source: plan`, `read_at`, and null `commit`/`committed_at`.
  Product-specific roadmap file reads in the snapshot details below apply only to the legacy backend.
- `sofa_store.py`: `open_read` opens the state store for each read of the scripts, also with the `python3` of macOS. (notes: the comment at the function)
- `sofa-state` and `sofa_state.py`: `sofa-state` is the program that each caller starts, by its path or through a symbolic link. (notes: the NOTES block at the top of the file)
- The liveness of a session (PLAN-STORY-1041): `snapshot take` and `report` read `claude agents --json --all` 1 time, with a limit of 10 s.
  Each session row gets `liveness`: `live` (a list row with a pid), `stopped` (no such row in a good read) or `unknown` (no read, or no id to read).
  The snapshot gets `factory.session_list` (`read` or `not read`), and the verdicts read the effective state (`effective_state`).
- The differences (PLAN-STORY-858): `report` gives `differences` last, in the text and in `--json`, with 7 kinds: `live_not_running`, `stopped_running`, `running_no_row`, `running_twice`, `id_twice`, `no_role` and `bad_form`.
- The upsert checks (PLAN-STORY-858): `session upsert` refuses a name that is not of the team form of its role (exit 2), and a second live row of the same role and number (exit 1).
- The basis of a decision: `decision log --basis <source>` (repeat it) keeps the decision sources of a decision in the column `decisions.basis`, as words with 1 space between them.
  A word is `<graph>:/<path>` (graph `adr`, `prd`, `system-design` or `ddd`), `plan:<ID>`, `spec`, `code`, `reference`, or `own-detail` (only with the level `detail` and `reversible`).
  Each other word, also a page of another graph and a D-id, exits 2 and writes no row.
  The `kv` key `decision.graph-source.since` holds the time of the first `decision log` or `decision check` that has this rule: a row from before it keeps a D-id as a valid basis.
  A row with no basis is written as before, with no warning: `decision check` names the fix.
  `--corrects <D-id>` writes a new row with the right basis, and the old row stays.
  The `kv` key `decision.basis.since` holds the time of the first `decision log` or `decision check` of this version on the store.
- The line of a decision: `decision line --id <D-id>` prints it from the store: the quoted sentence, its origin, and the ID in an HTML comment (PLAN-STORY-1363).
  `--form quote` leaves out the list mark, for a comment and the hold text.
  `--form text` also leaves out the comment and escapes only `&`, `<` and `>`, for a chat and a public issue.
  `--judge <D-id>` and `--cite-only '<reason>'` put a mark into the comment.
  `decision log` refuses a `--summary` that names a D-id (exit 2).
  `--note` keeps the pages, the role names and the IDs of the decision in the column `decisions.note`; only `decision list` shows it.
  `decision check` reads the ID from the comment and compares the full line with this output.
  The `kv` key `decision.line.since` holds the time of the first `decision log` or `decision check` that has this rule: a row from before it also passes in the old form `- <D-id> (...): <one line>`.
- `snapshot take`, the key `verdicts` (STORY-448, spec `docs/superpowers/specs/2026-11-25-STORY-448-the-snapshot-gives-one-verdict-for-the-floor-each-line-and-each-station-design.md`): `verdict_section` reads only the scrubbed sections of the snapshot and the kv value `team.state`, and gives `floor` (`level`, `state`), `lines` (1 line: `label`, `level`, `state`) and `stations` (in the order of the name: `station`, `level`, `sessions`, `reasons`).
  PLAN-STORY-1044 (spec `docs/superpowers/specs/2026-12-11-PLAN-STORY-1044-the-floor-counts-an-order-as-working-only-when-a-live-session-works-on-it-design.md`): the effective state of a session with open orders comes from `sessions[].liveness` (a row with no `liveness` reads as `unknown`): `stopped` gives L2 (`serious`, `stopped_with_work`), and `unknown` gives the rule L2b (`caution`, `unknown_with_work`, for the station and each order); a session with no open order keeps the rule of PLAN-STORY-1041.
  For a `live` session, an order in `in progress` or `fix round` is working (L4), and an order in `in review` is working only when `check_order(id)` is true (`PR-<n>-<kind>` with a review kind word, `recheck` or `domain-review`); else the session is its Author, and the rule L4b gives `caution`, `waiting`.
  L7 applies only to a `live` session.
  `reasons.working` of a station counts its live sessions that hold 1 or more working orders; each other key of `reasons` counts orders.
  The floor page reads each working number from the verdicts.
  A station is a role (`no role` for a session with none).
  The levels are the 6 words of `VERDICT_LEVELS` (`off`, `standing by`, `working`, `caution`, `serious`, `critical`), and a verdict is the highest level under it.
  A session: not `live` gives `off`, or `serious` with open work (stage `open` or `on hold`); `live` gives `standing by`, `working` for an item in `in progress`, `in review` or `fix round`, `caution` for `waiting`, `serious` for `blocked` (`critical` after `need_critical_seconds`), and `caution` for open work with a heartbeat older than `heartbeat_stale_seconds`.
  An open ask counts for the role that holds its story (the item or a `<story>-` work order), else for `hitl`: `blocks code now` is `serious`, any other priority `caution`, and `critical` after `need_critical_seconds`.
  The state of a line (`LINE_STATES`): `on hold` when `team.state` is `paused`, `stopped` with no `live` session, `working` with a working session, `on hold` with an item in the stage `on hold` or an open ask, else `standing by`.
  The 2 limits are fields of `health` (`RULE_FIELDS`, defaults in `VERDICT_DEFAULTS`: 900 and 7200 seconds); a bad value is null, counts in `nulled`, and the default applies.
  The keys of `reasons` are words of the script (`VERDICT_REASONS`) at places of `SNAPSHOT_LAYOUT`, so the guard skips them.
- The stream of each call (STORY-520, spec `docs/superpowers/specs/2026-11-25-STORY-520-each-priced-api-call-is-charged-to-the-stream-of-the-job-that-the-session-held-design.md`): `usage scan` also writes `usage_calls.job`, the subject of the last `TASK` that the station received at the time of the call (null before the first `TASK`).
  At `snapshot take`, `charge_calls` gives each call 1 stream by the rules C1 to C7, in this order: the fix rule (a job that names a fix or a bug, or a landed change of the type `fix`, `bug` or `hotfix`, is quality), a STORY or FEATURE id of the job, a PR of the job in any form (`PR 2237`, `PR-2237`, `PR2237`, `#2237`) and its story (a store row with that `pr`, or an id in the subject of its landed change), a store row whose id is the job and the story of its PR, the area of a landed PR with no story, and the role of the station.
  `read_landed` reads the subjects `type(scope): text (#N)` of the last `LANDED_LIMIT` (5000) commits of `origin/main` (`origin_main`, the same ref and git rules as the roadmap; a failed call gives `cannot read the landed changes` and no snapshot).
  The maps `rules.streams.areas` and `rules.streams.roles` of the floor configuration win over `STREAM_DEFAULTS`; an area with no entry is product and a role with no entry is operations.
  The key `usage` gets `streams`, `roles` (the calls of the role rule), `charges` (the calls of each rule and stream), `not_tied` and `state` (`measured` or `not measured`).
  No job subject goes into the snapshot.
  An item rename changes `usage_calls.job` too.
  The usage scan records no advisor call (PLAN-STORY-1371).
  An advisor row that an earlier version of sofa wrote (its key is `<message id>#advisor-<n>`) stays a call, and goes to the stream of its work order as each call.
  The advisor calls of a session that still uses the advisor are in no row and no figure, and nothing shows it (D-13457).
  This holds before Claude Code turns the advisor off, and after it with `CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR=1`.
- `sofa-floor`: (notes: the NOTES block at the top of the file)
- The history of each work order (STORY-446, spec `docs/superpowers/specs/2026-11-26-STORY-446-the-team-store-keeps-the-history-of-each-work-order-and-a-bug-work-type-design.md`): `item set` adds 1 row of `item_history` (item, old state, new state, time, role) when it makes a row or changes its state, in its write transaction; the role is the role of the caller, else of the holder.
  `item set --type` sets `items.work_type` (`feature`, `bug`, `issue`, `operations`; another word exits 2, an empty value gives the work type of the id, STORY-461).
  The snapshot key `bugs` gives, for `day`, `week` and `month`, the bug work orders found (the first history row) and addressed (the last change to `done`, `merged` or `released`, while in such a state), each with `id`, `found_at` and `addressed_at`.
  A rename changes `item_history.item`.
- The stall of each stream (STORY-603, spec `docs/superpowers/specs/2026-11-26-STORY-603-the-snapshot-marks-a-stream-stalled-when-no-line-landed-a-change-in-it-for-stream-stall-h-hours-design.md`): `read_landed` also reads the commit time of each landed change, and `landed_stream` gives its stream (a fix type is quality, else the stream of a STORY or FEATURE id of its subject, else its area).
  The snapshot key `stalls` gives `limit_hours` (`health.stream_stall_h`, default 6) and, for each stream, `last_landed_at`, `age_minutes`, `state` (`moving`, `stalled` at the limit or with no landed change, `not measured` with no landed changes at all) and `words`.
  `read_floor_config` checks the fields of `STRICT_FIELDS`: a `stream_stall_h` that is not a whole number from 1 to 720 stops the read with exit 1.
- The next PR in merge order (PLAN-STORY-1075, building-blocks-43): `sofa-state prep name|clear|show|check|life` and the kv keys `merge.next` and `merge.last`, with the notes as comments at `PREP_KEY` and at the `cmd_prep_*` functions of `sofa_state.py`.
- The PRs that wait for a review role (PLAN-STORY-1078, PLAN-STORY-1079, conventions-26): `sofa-state review open|close|status` (`review close --session <name>` deletes only a row of that session), the table `review_waits` and the floor key `health.review_wait_limit`, with the notes as comments at `cmd_review_open`, `cmd_review_close`, `cmd_review_status` and `close_review_waits` of `sofa_state.py`.
- The needs-you list (STORY-449, spec `docs/superpowers/specs/2026-11-28-STORY-449-the-view-shows-a-needs-you-list-ordered-by-urgency-with-each-new-need-marked-design.md`): `ask_needs` gives the station, the level and the work order of each open ask (decision 8 and the rules A1 to A3 of STORY-448), and both `verdict_section` and `needs_section` use it.
  The snapshot key `needs` lists the open hitl cards, the most urgent first, then the oldest: `id`, `level`, `line`, `station`, `work_order`, `waited_seconds` and `new` (no acknowledgement).
  `sofa-floor` shows them under the verdict with the words of each card from `open_asks`, the recommended option first with its reason.
- The drill-down (STORY-451, spec `docs/superpowers/specs/2026-11-28-STORY-451-the-operator-drills-down-from-the-overview-to-a-line-a-station-and-a-work-order-design.md`): the verdicts get `orders`, the level of each open work order and its reason as the key of `reasons` (the rules L1, L2, L2b, L4, L4b, L5 and L6 for 1 item; not started is standing by).
  The HTML views hold 4 levels as sections (`#overview`, `#floor`, `#station=<name>`, `#order=<id>`) with links and Back links; the router shows 1, Escape goes back.
  The floor shows the 7 stages of the line (`LINE_STAGES`, the stage of a station in `ROLE_STAGES`), the hold row with the action of each held work order (its hitl card, or the factory team) and the bays.
  `sofa-floor terminal floor|station NAME|order ID` gives the same levels; an unknown name exits 1.
- The quality card (STORY-455, spec `docs/superpowers/specs/2026-11-28-STORY-455-the-view-shows-the-quality-rates-of-a-period-design.md`): the snapshot key `quality` gives, for `day`, `week` and `month`, the bug work orders found and closed, the median hours to close, the fix rate with its level and word (`healthy`, `backlog growing`, `backlog growing fast` at `health.fix_rate_red` or under, `no problems found`), the counts of the period before (`previous`), the open problems of the last 7 days, and the escape rate and the security findings.
  PLAN-STORY-719 (spec `docs/superpowers/specs/2026-12-14-PLAN-STORY-719-quality-card-escape-rate-and-security-findings-design.md`, ADR-0059): each period and its `previous` also give `escape` (the Bug records of Plan found in the period, those with `found_in: main`, and their rate, METRIC-04) and `security` (the SecurityFinding records found, those closed by the end of the period, and the open ones of severity high, METRIC-05), each with `measured`.
  `escape_rate` and `security_findings` are `measured` when Plan has a record of the type, else `not measured`, and the snapshot keeps only numbers of the records, never an id or a text.
  `fix_rate_red` (0 to 1, default 0.70) uses the form `Between` and is a strict field.
  `sofa-floor` shows the card with a period control (`terminal --period`), the change against the period before, and a labelled sparkline.
- The cost card (STORY-454, spec `docs/superpowers/specs/2026-11-29-STORY-454-the-view-shows-the-value-of-each-stream-and-the-cost-at-api-list-prices-design.md`): the rule set `prices` holds `checked_at`, `models` (USD per million tokens of `input`, `output`, `cache_read`, and the optional long-context threshold and factor), `people` (FTE line items of the factory, DECISION-13; each line can give the basis, the range, the date and the source of its rate, and its own `weekly_hours`) and `weekly_hours`.
  In revision 2 (PLAN-STORY-667) the people and the weekly hours come from `baseline` through `floor_people`, and the key `cost` keeps its form.
  Each line of the snapshot key `cost.people` adds `week_usd` (count x share x hours x rate) and `year_rate_usd` (rate x hours x 52).
  `floor check` refuses a bad price or person line (`check_prices`), and `snapshot take` drops it and counts it in `nulled`.
  `call_usd` prices a call (a 5-minute cache write at 1.25 times the input price, a 1-hour write at 2 times; `usage_calls.cache_write_1h` from the scan); a call of a model with no price is unpriced, never 0, because a 0 would hide a missing price in the total.
  PLAN-STORY-670 (spec `docs/superpowers/specs/2026-12-05-PLAN-STORY-670-the-cost-of-each-call-uses-a-dated-price-table-design.md`): `usage scan` keeps `usage_calls.speed` and `usage_calls.inference_geo` of each call (a string of `[a-z_]`, at most 20 characters, else NULL; a repeat line with no value keeps the stored value).
  `call_usd` multiplies the cost of a `fast` call by `fast_factor` of its model and of a `us` call by `prices.us_inference_factor`, after the long context factor; `standard`, `global`, the empty string and NULL change nothing.
  A fast call of a model with no `fast_factor`, and any other value, is unpriced.
  Rows of before PLAN-STORY-670 have NULL and are priced as standard and global.
  The key `cost` also gives `scope` (the fixed text of what the token cost leaves out), `prices_max_age_d`, `prices_age_d` (days from `checked_at` to the snapshot, or null), `prices_state` (`current`, `stale` when the age is more than `prices_max_age_d`, or `not checked`) and, for each period, `missing_logs` (the subagent starts with no log; the total is then a lower bound).
  `snapshot take` prints 1 stderr line `sofa-state: warning: ...` for a stale table, for a table with no check date when the cost is measured, and for each model with unpriced calls (`<n> calls of <model> have no price`), and still exits 0.
  `sofa-floor` gives the age or `prices not checked`, the missing logs and the scope in the card and the brief.
  The snapshot key `cost` gives, for each period, the token cost, the people cost, the total, the split by stream (`make_charge`, the rules of STORY-520), the spend for each landed change and the normal range (the 25th to 75th percentile of the daily token cost of the 30 days before), and the cost of each feature and milestone.
  `sofa-floor` shows the card, with a share field for each person on the HTML views.
- `sofa-prices`: (notes: the NOTES block at the top of the file)
- The value cards (STORY-521, spec `docs/superpowers/specs/2026-11-29-STORY-521-each-landed-change-counts-toward-1-value-card-design.md`): the snapshot key `value` gives the Product and Operations cards: for each period and the period before, in the scopes `line` (the stories that a landed change of the line names) and `roadmap`, the features shipped and moved forward, the stories finished and the changes landed (each landed change toward 1 stream, `landed_stream`); the supply (ready stories / pace) with its word and level by `health.supply_red_d` and `supply_watch_d` (strict fields), or `no pace yet`; at most 2 Next verbs (close, spec, unblock, build); the stall of STORY-603; and the changes landed of 7 days against their normal range.
  The roadmap days of a period are after the day of its start, to the day of its end.
  `sofa-floor` shows the cards with a scope control (`terminal --scope line|roadmap`) and a drill-down disclosure.
- The normal ranges (STORY-450, spec `docs/superpowers/specs/2026-11-29-STORY-450-each-kpi-of-the-view-shows-its-normal-range-and-the-view-shows-the-age-of-its-snapshot-design.md`): the snapshot key `kpis` gives `normal_days` and, for each card (`KPI_PLAN`: `quality`, `cost`, `product`, `operations`), each KPI and each of its periods (`day`, `week`, `month`, or `now`) with `value`, `low`, `high` and `state` (`within`, `below`, `above`, `not measured`).
  A range comes from a rule (the fix rate over `fix_rate_red`, the supply at `supply_watch_d` or more, the hours since the last landed change under `stream_stall_h`) or from the history in the window of `health.normal_days` (a strict field, 7 to 90, default 30): the token spend, the changes landed and the open problems (`quality.open_normal_low` and `open_normal_high`).
  `build_snapshot` makes `stalls` before `value`, so the value cards get the stall of their stream.
  `sofa-floor` gives each KPI as words with its range (`kpi_line`), and the live band gives the time and the age of the snapshot too.
- The work type of each work order (STORY-461, spec `docs/superpowers/specs/2026-11-29-STORY-461-each-work-order-has-a-work-type-also-a-work-order-with-no-roadmap-parent-design.md`): `derived_work_types` gives the work type of a row by the rules W1 to W6 (a given `--type` wins; a roadmap story, feature or milestone and its work orders are `feature`; `issue-*` and `backlog.*` are `issue`; `bug-*`, `fix-*` and `hotfix-*` are `bug`; `PR-<n>-*` has the work type of the row that holds the PR; each other row is `operations`).
  `fill_work_types` gives each row with no work type its work type in the write transaction of `item set`, `session upsert` and `item migrate` (which prints `work type -> <type>: <n>`).
  Each row of the snapshot section `items` has `work_type`, the stored or the derived work type, so `snapshot take` stays a read.
- What a work order waits for (STORY-460, spec `docs/superpowers/specs/2026-11-29-STORY-460-a-work-order-records-the-station-or-the-person-that-it-waits-for-design.md`): `item set --waits-on` writes `items.waits_on`: `station:<role>` (a role of a row of `sessions`), `human:<login>` or `chore:<id>` (an open chore); an empty value clears it, and the free text of `--waits-for` stays.
  A bad form, a role with no session, or a chore that is not open exits 2 with `WAITS_ON_ERROR` and writes no row (`check_waits_on` runs under the write lock).
  Each item row of the snapshot has `waits_on_kind` (`station`, `person`, `chore`) and `waits_on` (the role or the chore id, null for a person; `item_field`).
  The login of a person in `items.waits_on` is a private value of the guard.
- The selected period and the replay (STORY-453, spec `docs/superpowers/specs/2026-11-29-STORY-453-the-operator-selects-a-period-and-replays-the-floor-in-it-design.md`): `snapshot take --period day:DATE|week:DATE|release:last|PR|dates:FROM..TO` (`parse_period`: a bad form exits 2 before any git call; `select_period`: a release is a landed change `chore(release): ...` of origin/main, from the release before it, and an unknown or first release exits 1).
  `period_windows` gives each section with periods (usage, bugs, quality, cost, value, KPIs) 1 more period `selected`, with the period of the same length before it.
  The key `period` gives `selected` and `releases`; the key `replay` gives `start` (the open work orders at the start) and `steps` (the rows of `item_history` in the period, at most `REPLAY_LIMIT`).
  `sofa-floor --select SPEC` passes it as `--period`; each card shows the period `selected` first; the live page has a period form and a snapshot for each query (`Live.snapshot_for`); the HTML views have the level `#replay` (`render_replay`, `REPLAY_JS`) and `terminal replay` prints the steps.
- The station view (STORY-463, spec `docs/superpowers/specs/2026-11-29-STORY-463-a-station-opens-on-its-active-work-orders-with-blocked-work-first-design.md`): `item set --summary` writes `items.summary` (1 line, 1 to 200 characters; `SUMMARY_ERROR` and exit 2 for another value; an empty value clears it), and each item row of the snapshot has `summary`, hidden as the words of a card by `hide_card_texts`.
  `sofa-floor` lists the active work orders of a station blocked first with their facts (`order_facts`: the id, the roadmap item, the summary or the words of the id, the work type, the state, the PR and what it waits for), the work orders that wait on the station and that another station holds (`station_orders`), and the description of the station from the roles table of `../templates/ADLC.md` (`station_about`): the line `ABOUT` of `terminal station NAME`, and a disclosure in the HTML.
- The executive brief (STORY-456, spec `docs/superpowers/specs/2026-11-29-STORY-456-the-operator-produces-an-executive-brief-for-any-period-design.md`): `sofa-floor brief [--period day|week|month|selected] [--select SPEC] [--out FILE]` gives the brief of 1 period in Markdown (`render_brief`): the verdict of the floor and of each line, the value of each stream in the whole roadmap, the cost at list prices, the quality rates and the open needs.
  It has at most `BRIEF_MAX_LINES` (40) lines (at most `BRIEF_LINES` lines and `BRIEF_NEEDS` needs, then 1 line for the rest) and reads no session name, no words of a card, no summary and no path.
- The operating policies (STORY-597, spec `docs/superpowers/specs/2026-11-29-STORY-597-the-project-configuration-holds-the-goal-of-a-period-and-the-operating-policies-design.md`): the optional rule set `policies` of the floor configuration holds `goal` (words and period), `wip_limit`, `queue_order` (`finish-first` or `current`), `supply_target_d` and `share` of each stream (`POLICY_KEYS`, `POLICY_STREAMS`).
  `check_policies` refuses a bad value with exit 1 and its schema name (`POLICY_ERRORS`); a file with no key policies stays valid and keeps the digest of its 3 sets.
  `policies_of` gives `rules.policies` of the snapshot: each policy, else its default, and `fix_rate_floor` (that is `health.fix_rate_red`).
  The supply target of a stream defaults to `health.supply_watch_d`, and its value card and the KPI of its supply read it.
- The answer of the operator (STORY-462, spec `docs/superpowers/specs/2026-11-29-STORY-462-the-operator-answers-a-question-from-the-needs-you-list-and-the-answer-goes-to-hitl-design.md`): a card of the live page has a form (an option by its number of the card, or words, and a condition); `POST /answer` writes 1 request file in the inbox of hitl, the folder hitl-inbox next to the store (`make_request`, `write_request`), and writes no row of the store and calls no Slack.
  The request holds the answer line `Answer to <question ID>: ...` (`answer_line`).
  `sofa-floor inbox take` (hitl) prints each new request and marks it `taken`; `inbox reply --id --text` gives the reply of hitl and marks it `done`; `inbox list` prints all.
  The card shows the state of its request.
  With no live hitl the page sends nothing; the published artifact gives the line to paste into the hitl session.
- The signals of the operating loop (STORY-598, spec `docs/superpowers/specs/2026-11-29-STORY-598-the-snapshot-raises-the-7-signals-of-the-operating-loop-from-the-floor-rules-design.md`): `signals_section` gives the key `signals`, the open signals in the order of `SIGNAL_KINDS` (`supply_low`, `stream_stalled`, `feature_not_moving`, `done_not_closed`, `fix_rate_low`, `wip_over`, `share_off`), each with its stream, feature, level, cause (1 sentence) and numbers.
  The signals of the supply, the stall, done but not closed and the fix rate read the value of the dashboard (CONSTRAINT-02); the other 3 read the policies `not_moving_h` (72), `wip_limit` and `share` with `share_tolerance_pp` (15), the 2 new policies of `POLICY_KEYS`.
- The actions of the station view (STORY-464, spec `docs/superpowers/specs/2026-11-29-STORY-464-the-operator-clears-each-block-that-a-person-can-clear-from-the-station-view-design.md`): the station view lists the questions of the station with the answer form, its open chores with "Mark done", and its stopped sessions with "Ask for a restart" (`station_actions_html`); the floor lists each open chore with its station.
  `POST /chore` and `POST /restart` write 1 request of the kind `chore_done` or `restart` (`REQUEST_KINDS`, `make_action_request`) in the inbox of hitl; `inbox take` prints the kind and the target. hitl sends them on to the orchestrator (the chores station marks the chore done; the orchestrator restarts the session by section 8).
  The view writes no row of the store and starts no session; the artifact and the terminal give the lines to paste.
- The terminal acts in place (STORY-465, spec `docs/superpowers/specs/2026-11-29-STORY-465-the-terminal-view-and-the-local-page-act-in-place-and-the-published-artifact-gives-the-answer-as-text-design.md`): `sofa-floor terminal answer QUESTION (--option N | --words TEXT) [--condition TEXT]`, `terminal chore-done CHORE` and `terminal restart SESSION` send the action by the route of the live page (`send_request`, the 1 function of both views): exit 0 when hitl has it, 2 for an action that is not an action of the floor, 1 when hitl does not run or has a request for the same target.
  The published artifact holds no send action and gives the text to paste.
- The attempts, checkpoints and effects (PLAN-STORY-1000, ADR-0048): `attempt open|show`, `item round`, `checkpoint write|show` and `effect begin|end|open`, with a gate (kv `attempt.gate.<station>` = `on`) that makes a write of a process that does not hold the open attempt exit 3, and `item close --pr` not gated; the spec is `docs/superpowers/specs/2026-12-09-PLAN-STORY-1000-sofa-checkpoint-and-execution-attempt-records-of-a-station-design.md`, and station Rule 6b and `../references/effects.md` give the station steps.
- The start mark of the watchdog pilot (PLAN-STORY-1154): `pilot settings` adds the 5 values of the pilot to the settings JSON of a station that `kv pilot.watchdog` names, `pilot mark` writes 1 row of `start_marks` for the job that got them, `watchdog_values` of `sofa_lifecycle.py` gives `proven` from that row, and the design is `deployment-11` of `docs/system-design/areas/deployment.md`.
- The recommendations (STORY-600, spec `docs/superpowers/specs/2026-11-30-STORY-600-a-recommendation-reaches-the-operator-through-hitl-as-an-item-of-the-needs-you-list-design.md`, ADR-0023): `sofa-state recommend sync [--config]` (the orchestrator, at each fill of the queue) takes the snapshot (`snapshot_dict`) and raises 1 recommendation `REC-<n>` for each signal of `REC_ACTIONS` (`stream_stalled`, `feature_not_moving`, `fix_rate_low`, `share_off`) that opened since the last sync, and marks each signal that cleared (tables `signal_states` and `recommendations`); it prints 1 JSON line for each new one.
  `recommend decide --id --decision accepted|changed|declined --by human:<login> [--change]` (hitl) records the decision.
  The snapshot key `recommendations` gives each one with its decision and times, and no person; `decided_by` is a private value of the guard.
  `sofa-floor` shows the log.
- The actions alone of the orchestrator (STORY-601, spec `docs/superpowers/specs/2026-11-30-STORY-601-the-orchestrator-does-the-policy-actions-that-adr-0023-gives-it-design.md`, ADR-0023, `docs/adlc.md` rule 30): `sofa-state loop actions [--config]` reads the snapshot and prints 1 JSON object (`loop_actions`): `queue` (the ready stories in the order of `policies.queue_order`; finish-first puts the features closest to shipping first), `held` (the ready stories of a feature that is not started in a stream at its WIP limit), `spec` (the next backlog story of each feature closest to shipping in a stream whose supply is under its target) and `close` (each feature done but not closed, for a TASK to the plan-auditor).
  It writes no row of the store and no roadmap row.
- The measures of the loop (STORY-602, spec `docs/superpowers/specs/2026-11-30-STORY-602-the-floor-measures-the-operating-loop-design.md`): `loop_section` gives the key `loop`: `clear_wait_h` (a new policy, default 48) and, for each period, `decision_hours` (the median of the hours from a recommendation to its decision, and the count), `decisions` and `accepted_share`, `actions` (the result of each accepted or changed recommendation: `cleared` in its wait, `cleared before`, `waiting`, `not cleared`) and `cleared_share`; null with no data.
  `sofa-floor` shows a Loop card and a `LOOP` section (`loop_lines`).
- `sofa_inbound.py`: (notes: the NOTES block at the top of the file)
- `sofa_worktree_allow.py`: (notes: the NOTES block at the top of the file)
- The bootstrap of the floor configuration (spec `docs/superpowers/specs/2026-11-30-sofa-the-floor-configuration-has-a-guided-bootstrap-design.md`): `sofa-state floor init [--stream MILESTONE-<n>=<stream>] [--default-stream S] [--write]` proposes the 4 sets with each milestone of the roadmap in a stream, and `--write` writes the file only when none exists, after the strict reader checks it; `floor check` runs the strict reader.
  `floor init` proposes revision 2 with the template `baseline` and `prices.prices_max_age_d` 30 (PLAN-STORY-667).
  `floor migrate [--write]` prints the revision 2 form of a revision 1 file (the people and the weekly hours of `prices` go; the template `baseline` comes, and a template line keeps the `share` of the old line with the same role); 1 stderr line gives the count of the old people rows when they or the weekly hours differ from the template; `--write` replaces the file through a temporary file and a rename, only after the strict reader checks it; a revision 2 file gives `floor migrate: the file is revision 2 already`, exit 0.
  The snapshot keeps its own `schema_version` 1 and adds `rules.baseline` (scrubbed: a parameter out of its form is null, a line item out of its form is left out, each counted in `nulled`); `rules_digest` covers `baseline`.
  `readiness.py` has the item `floor-config` (`check_floor_config`: ok, missing, wrong (also when git ignores the file); it does not block).
  With no file, `loop actions` prints `skipped` and `recommend sync` raises nothing (`LOOP_OFF`, exit 0); a bad file still exits 1.
  `sofa:setup` step 5.7 guides the file, keeps it in git, and `/sofa:floor` offers it.
  `readiness.py` also has the item `board-config` (`check_board_config`, slice G of the sofa Board): `ok`, `missing` (no `.claude/sofa-board.json`), `wrong` (the strict reader of `sofa_board.py` refuses it, or the Roadmap backend is not `plan`) or `unknown` (no `sofa_board.py` beside it, or the backend cannot be read); it does not block, makes no Plan or GitHub call, and `sofa:setup` step 5.8 guides the file.
- The floor data (PR 0, spec `docs/superpowers/specs/2026-12-01-sofa-the-floor-page-stays-small-and-its-normal-ranges-need-history-design.md`): a normal range from the history (the changes landed of `value`, the open problems of `quality`) counts only the days from the first event of its series (the first landed change of the line, the first bug found), and needs `HISTORY_MIN_DAYS` (7) of them, else it is not measured.
  `sofa-floor` draws the last `MERGED_MARKS` (5) merged work orders of the line with the count of the stage and `and <n> more` (`line_orders`), and the HTML holds a view only for each open work order, the last `CLOSED_VIEWS` (20) closed ones and each one that a mark links (`page_orders`); `terminal order ID` gives any work order.
  The page holds its copy of the snapshot (`page_snapshot`, OUT-50).
  `readiness.py` has the item `token-usage` (`check_token_usage`: a read of the store, the newest call against the newest heartbeat; it does not block).
  Setup step 5.7 writes the line name (`kv set line.label`).
- The look of the floor (spec `docs/superpowers/specs/2026-12-01-sofa-the-floor-page-has-the-look-of-the-prototype-design.md`, reference `docs/design/floor-view/prototype.html`): `CSS` holds the tokens and the components of the prototype (variants A and D of PLAN-STORY-666).
  `render_floor` gives the header (`header_html`: the tabs `data-tab` and 1 period control), the band (`band_html`), the lamp (`lamp_html`), the need rows (`need_html`, with a button for each option on the live page), the stream cards (`render_value`, `render_quality`: a table of the counts with `delta_html`, and `spark_html` with the shaded normal range), the cost figures and the stations.
  `render_details` gives the floor (`line_html`: the stages, the squares and the belts, and the hold row with `HOLD_SHOWN`; `bays_html`: `BAYS` and a tile for each session), and each station and work order as a drawer (`drawer`) over the floor; the router shows the floor under a drawer.
  `SHAPE_DEFS` defines the 6 SVG shapes 1 time, and `shape_svg` uses them.
- The retest of 2026-12-01 (spec `docs/superpowers/specs/2026-12-01-sofa-the-floor-page-has-the-changes-of-the-operator-retest-design.md`): `headline_html` (the run state, then the hitl cards that need you), `need_html` (3 lines of the question, a short `meta` line, the details in a disclosure) and `need_acts` (buttons of the class `opt`: on the live page with hitl running they send the answer, else `data-pick` marks the option and shows its line to paste), the Needs you panel (`needs_pane`: the groups To decide, the need rows, and To do, `chore_item` with Mark done; toggled by `needs_toggle` and `window.syncNeeds`; the floor has the line and the bays only), `kpi_row` with the tone of the change (`TONE`, `LEVEL_TONE`), `factory_controls` (`POST /factory` with `do` pause or resume: the request kinds `pause` and `resume` of `REQUEST_KINDS`, target `factory`, lines `FACTORY_LINES`), and the tooltips `LEVEL_HINTS`.
- The live artifact: `sofa-floor live-shell --out FILE` writes the page (`live_shell`, `LIVE_ARTIFACT_JS`: it subscribes to `floor/state`, joins `floor_parts/<text_digest>-<n>` (or `floor_parts/<n>` for a state with no `text_digest`) into `#floor`, and writes each action to `requests/<viewer id>`); `--rules` prints `LIVE_CAPABILITIES`; `--check FILE` compares a read-back of the declaration with it (`declaration_gaps`; exit 0 same, 1 different, 2 no file, PLAN-STORY-780).
  `--out` prints `LIVE_SHELL_FORM`.
  `live-data --out DIR [--since DIGEST]` writes `state.json` (with `text_digest` and `shell`), `part-<n>.json` and `batches.json` (`plan_batches`: at most `LIVE_BATCH_BYTES`, 900 KiB, and `LIVE_BATCH_WRITES`, 49 parts, in 1 batch, so a batch and `state.json` fit in 1 `db_write_files` call of at most 960 KiB and 50 files) (each part document at most `LIVE_PART_BYTES`, 180 KiB, as written; the digest is `live_digest` of the view model, with no clock value, only the level words of the figures, each alert with no `text`, and the key `renderer` (the sofa version); its key `refresh` changes each refresh time; exit 3 for the same digest).
  In that mode each action is a `req_button` (`data-request`, `data-target`).
  `inbox import --file F` (`inbox_import`, `item_form`) reads 1 JSON object (each key is the id of a document of `requests`, its value is the `items` list; a JSON list exits 1; a document value that is not a list gives 1 `refused` line) and handles only the items whose `state` is `sent`, at most `LIVE_ITEMS_MAX` (50) in all.
  The viewer of an item is its document id; an item with another `viewer` is refused.
  It reads the human team (`sofa-people list --json`, `SOFA_PEOPLE` in the tests) and the map (`sofa-state kv list --prefix floor.viewer.`, a value is a slug, an empty value is no map) 1 time, each child in its own process group with a time limit of 60 seconds; when a read fails it prints 1 `sofa-floor:` line, exits 1 and writes nothing (PLAN-STORY-779).
  A data fault of 1 item gives 1 `refused` line, and a fault of the inbox exits 1 (PLAN-STORY-780).
  An option is 1 to 3 ASCII digits (`_OPTION`), and `one_line` checks the answer, the condition and the reply of `inbox reply`: 1 to 500 characters, none in the categories `Cc`, `Cf`, `Cs`, `Zl` or `Zp`.
  An item of a viewer with no person page is refused with its viewer id.
  Each other item goes through `send_request` with `source` `live-artifact`, its `viewer` and `person` (`slug`, `name`, `github`), and the command prints 1 JSON line for each (`sent` with the request id, or `refused` with the words).
  `inbox take` also prints `source` (`local` for a request with none), `viewer` and `person`. hitl and `/sofa:floor live artifact` write with the tools of the MCP server `claude-artifacts`.
  In the mode `live-artifact` the view model sets no `old`.
  Each fragment holds 1 hidden caution row (`data-taken`, `data-old-after`: the limit plus `LIVE_OLD_MARGIN`, 1800 s, 1 idle tick of hitl), and `stamp()` of `AGE_JS` shows it when the page is older, with no new write; the figures are not dimmed (PLAN-STORY-785).
- `sofa_live.py`: (notes: the NOTES block at the top of the file)
- `sofa-board`: (notes: the NOTES block at the top of the file)
- No writer makes a store that `snapshot take` refuses (PLAN-STORY-922, issue 3910, spec `docs/superpowers/specs/2026-12-05-PLAN-STORY-922-hitl-acks-write-the-github-login-and-no-writer-makes-a-key-private-design.md`, D-10652 to D-10655 and D-10695 to D-10697).
  Each refusal exits 2, writes nothing, and names no value or key.
  A new item id or session name that holds a private value of the guard is refused where a writer makes it, also as a reference: `item set --id` and `--session`, `session upsert --name` and `--item`, `session heartbeat` and `session colour --name`, `item trip --id`, `queue set` ITEM, `chore open --item`, and the `--story` of `decision log`, `ask open` and `interaction log` (`refuse_private_key`).
  An existing key passes.
  - `ask ack`, `recommend decide` and `chore done` with `--by human:<x>` read the rows of the table `people` (the human team, the source of `sofa-people list --json`) before the write lock, and refuse `x` when it is not the `github` field of a person (casefold).
    They read no page and start no git, with 1 exception: a store that has no `kv` key `people.synced_at` gets the person pages of the main folder first (`readiness.person_pages`), 1 time.
    With no person who has a `github` field, they refuse (fail closed).
    `chore done --by <role>` reads no person.
  - `people upsert --file FILE [--replace] [--dry-run]` writes the table `people`, 1 row for each object of FILE (a JSON list of the objects of `sofa-people list --json`; `-` is stdin), and sets `people.synced_at`.
    `--replace` also removes each person that FILE does not hold.
    Only `sofa-people add` and `sofa-people sync` call it.
    It prints counts only, and a refusal (exit 2) names the number of the person and the field, never a value.
    No snapshot section reads the table.
  - `people teams-id` prints 1 JSON object: the Teams ID (the Entra object ID) of each person that has one, by slug.
    `--slug S --id GUID` keeps the ID of 1 person in the column `teams_id`.
    The ID is on no person page, and `people upsert` keeps it.
    A store of an earlier version has the ID in the `kv` key `chat.entra.<slug>`: a read takes the column first, then that key.
  - `ask ack`, `recommend decide`, `chore done`, `decision log`, `interaction log` (each `--by human:<x>`) and `item set --waits-on human:<x>` refuse `x` (4 characters or more) when it is in a live key of `ROW_TABLES` in any letter case: `<leaf>: the login is in <n> live keys of <table>[, <n> live keys of <table>]; run sofa-state snapshot fix-logins --dry-run, or rename the keys; no change`.
  - `item set` refuses a new `--id`, and `session upsert` a new `--name`, that holds a value of `private_values(keys_only=True)` (no path kind, no git): `item set: the new id holds <kind>; give another id; no change`.
    An existing key passes.
    `item rename --to` keeps its exit 1 (D-10696).
  - `snapshot fix-logins [--dry-run]` (only the operator, ADR-0016): in `interactions.by_whom`, `need_acks.by_whom`, `items.waits_on`, `recommendations.decided_by` and `chores.done_by`, it changes `human:<slug>` to `human:<github>` of the person (a row of `people`), after 1 copy of the store, in 1 transaction.
    It does not change `decisions.decided_by`, because the decision log takes inserts only: the guard of the snapshot reads the `github` value of that person from `people`.
    It prints `<table>.<column>: <n> rows changed` (`would change` with `--dry-run`, which writes nothing) and `left: <n> values that are not a slug or a github login`.
- The check of a retired key (STORY-503, ADR-0016): in the transaction of the change, each of the 4 row leaves writes the `kv` key `rows.retired.<table>.<digest>` with the value `--at`, as an upsert.
  `<table>` is `items` or `sessions`, and `<digest>` is the sha256 hex of the old key in `casefold()`, so the store keeps no old key and 2 keys that differ only in letter case have 1 digest.
  Then 9 leaves refuse a value whose digest is recorded for its table: `item set` (`--id`, `--session`), `session upsert` (`--name`, `--item`), `session heartbeat --name`, `session colour --name`, `queue set` (each item), `ask open --story`, `decision log --story`, `item trip --id` and `interaction log --story`.
  They make 11 calls to `refuse_retired`.
  Each call runs after `BEGIN IMMEDIATE`, so a writer that starts during a rename waits for the lock and reads the digest after the commit.
  In `item set` and `session upsert`, the check comes after `map_old_states` and before the guards of `check_item_set` and the upsert, so a retired key gets this message and not a guard message (D-7358).
  A refusal exits 1 with `<group> <leaf>: <arg> is a key that the operator took out of <table>; no change (use the new key)`.
  It names the argument and never the value, and it writes no row.
  The check passes an empty value, a value that is exactly a key of its table (so the live twin of a key that was taken out keeps its writers), and a key that no command took out.
  A new key that holds a private value is refused by `refuse_private_key` (PLAN-STORY-922), not by this check.
  It reads only its table and `kv`, so it starts no `git`.
  `kv set` refuses a key that starts with `rows.retired.` with exit 2, in this exact letter case, as it refuses `decision.`.
  `usage set` and `message log` have no such check, because neither the snapshot nor `story_metrics` reads `usage` or `messages`; `usage scan` has the check on `--name` (STORY-445).
  `interaction void` has no such check either, although `story_metrics` reads `interaction_voids` (STORY-525): it takes no story key, and a void row names `interactions.id`, so a rename of `interactions.story` keeps each void and `ROW_TABLES` gets no new column.
  `snapshot take`, `report` and `metrics` read no `rows.retired.` key, so a digest is in no output.
  No command deletes a `rows.retired.` key.
- `sofa-people`: the human team in the `knowledge` brain (the record) and in the state store (the read copy). (notes: the NOTES block at the top of the file)
- `sofa-post`: `sofa-post --repo <main folder> <decision ID>` (PLAN-STORY-1069): makes the approved public issue writes of 1 hitl decision (comment, labels, close, `support.issue.<n>`), 1 time. (notes: the NOTES block at the top of the file)
- `sofa-pr-body`: `sofa-pr-body line|section --repo <owner/name> --pr <n> ... [--plain-gh]` (PLAN-STORY-678): changes 1 named line or 1 section of a PR body. (notes: the NOTES block at the top of the file)
- `sofa-migration-check`: `sofa-migration-check --repo <worktree> --map <file> [--base <ref>] [--migration <file>]` (PLAN-STORY-1133): checks that each change of a migrated `docs/adlc.md` and of its rule files has a step and a real quote. (notes: the NOTES block at the top of the file)
- `sofa_rules_split.py`: `python3 sofa_rules_split.py --repo <worktree>`: moves the full text of the rules of `docs/adlc.md` into the files of `docs/adlc/rules/`. (notes: the text at the top of the file)
- `sofa_rule_reads.py`: `python3 sofa_rule_reads.py --repo <main folder> [--days N] [--json]`: counts the contexts that had the text of a rule file before its action, and holds the checks of the hook `push-rule-guard`. (notes: the text at the top of the file)
- `sofa-post-verdict`: `sofa-post-verdict --role <role> --pr <n> --head <commit> --file <path> [--plain-gh]` (PLAN-STORY-1257): posts the VERDICT comment of 1 judge of a story station. (notes: the NOTES block at the top of the file)
- `sofa-github`: the GitHub App identity of the team (STORY-148). (notes: the NOTES block at the top of the file)
- `slack_web.py`: the Slack Web API calls of `sofa-slack` and `sofa-people` (a module, not a command). (notes: the NOTES block at the top of the file)
- `sofa-slack`: the Slack app of the team. (notes: the NOTES block at the top of the file)
- `sofa-chat`: the one door from sofa to a chat, and the switch between the chat targets. (notes: the NOTES block at the top of the file)
- `chat_door.py`: the chat contract commands of `sofa-chat` (ADR-0055). (notes: the text at the top of the file)
- `chat_card_door.py`: the commands of `sofa-chat` for a decision card with buttons (ADR-0055). (notes: the text at the top of the file)
- `chat_contract.py`: the chat contract and the helper of a chat adapter script (ADR-0055). (notes: the text at the top of the file)
- `chat_cards.py`: the files and the rules of the decision cards with buttons (ADR-0055). (notes: the text at the top of the file)
- `chat-adapter-example`: an example of a generic chat adapter script. (notes: the text at the top of the file)
- `slack-listen` and `slack_listen.py` (STORY-526): the Slack listener of the chat-connector. (notes: the NOTES block at the top of the file)
- `chat-watch`: (notes: the NOTES block at the top of the file)

## sofa-no-token

`sofa-no-token '<command>'` runs `sh -c '<command>'` in the current folder and exits with its exit code (STORY-500).
With no argument or with 2 or more, it prints a usage line to stderr and exits 2.
`--list` prints the named list, 1 name for each line.
The child env has no name of the named list, no name that ends in `TOKEN`, `SECRET`, `PASSWORD`, `_KEY`, `APIKEY` or `CREDENTIALS` (any letter case), no `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>`, `GIT_CONFIG_VALUE_<n>` or `GIT_CONFIG_PARAMETERS`, and no `PATH` entry whose last folder is `github-shim`.
It sets `GH_CONFIG_DIR` to a new empty folder (removed after the child exits), `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=never` and `GIT_SSH_COMMAND=false`.
It prints no value of a variable.
The merger runs the copy of the skill folder.
Limit: code of the command runs as the same user, so it can still read key files and the token cache (ADR-0008).

## sofa-brains

`sofa-brains compare [--folder <folder>]` compares the local graphs of `.claude/knowledge.json` with their remote branches (PLAN-STORY-1326).
The docstring of the script gives the output and the exit codes.
Tests: `../tests/test_sofa_brains.py`.

## sofa-worktree

`sofa-worktree add --repo <main folder> --branch <branch> [--path <path>]` makes the worktree of an item branch with the 7 steps of station Rule 3, in 1 call (PLAN-STORY-723).
The 7 steps are in `../references/station/enter-worktree.md`, which the rule names.
A session that is in another worktree can run it.
Tests: `../tests/test_worktree.py`.

- `--repo` must be a folder, and the top folder of the main checkout: `git rev-parse --path-format=absolute --git-dir` equals `--git-common-dir`, and `--show-toplevel` is `<repo>` (a subfolder is refused).
  Else exit 2.
  Each git call runs with `cwd=<repo>`, as a list of arguments with no shell, and the path goes after `--`.
- With no `--path`, the path is `<repo>/.claude/worktrees/<branch>`, with each `/` of the branch changed to `-` (D-11297).
- Steps 1 and 2: a relative path gets `<repo>` before it.
  A `..` part exits 2.
  The real path (`realpath` of the folder, else of the parent folder plus the last part) must start with the real path of `<repo>/.claude/worktrees` and `/`.
  Else exit 2.
- Step 3: when the folder is there and the list has its block: with the line `branch refs/heads/<branch>`, print the real path and exit 0 with no other git call than the local one of the saved maker; else exit 4 (D-11300).
- Step 4: `git fetch origin` (a failure exits 3), then `git check-ref-format --branch <branch>` (a refusal exits 2).
- Step 5: when the block of the path is `prunable`, run `git worktree prune` only when no other block is `prunable`.
  Else exit 4 and print the other blocks.
- Step 6: when another worktree holds the branch, exit 4 and print its block (D-11300).
  Else add from `refs/heads/<branch>`, else with `-b <branch>` from `origin/<branch>`, else exit 4.
  It never makes the worktree from `origin/main`.
- Step 7: a failed add exits 3.
  After the add, steps 1 to 3 run again; when the path is not in the list, exit 3.
- Output: on exit 0 the last line of stdout is the real path and nothing else.
  Each failure writes 1 line `sofa-worktree: <step>: <cause>` to stderr, then the git output.
- The saved maker (PLAN-STORY-1274, also for `scratch`): with exit 0, it copies the creation line of the log of the worktree to the file `sofa-maker` in `<git folder>/worktrees/<id>`.
  The creation line is the first line of `logs/HEAD`, which `git worktree add` writes with the name and the email of the maker.
  `git gc` removes that line later, the saved maker stays, and git removes it with the worktree.
  It does the same for each other worktree of the clone that has a creation line and no good saved maker.
  `sofa-leftovers` reads the saved maker.
- A failed save does not change the exit code.
  It gives 1 or 2 lines on stderr: `sofa-worktree: maker: not saved for <real path>: <cause>`, and `sofa-worktree: maker: not saved for <n> other worktrees: <class name of the last error>`.
- The command never calls `git worktree remove`, `git branch -D`, a reset, or a forced add.

`sofa-worktree scratch --repo <main folder> --name <name> --commit <commit>` makes a scratch worktree (station Rule 3b): a detached worktree of 1 commit, which a session uses by its path and does not enter.
A session that is in another worktree can run it.

- The scratch folder is `<real path of /tmp>/sofa-worktrees/<name of the main folder>`.
  `sofa-automode` gives the same folder to the auto mode rules as `<scratch folder>`, and the hook `enterworktree-guard` refuses `EnterWorktree` with a path in it.
- `--repo` has the same checks as `add`.
  `--name` is 1 to 100 characters of `A-Z a-z 0-9 . _ -`, with a letter or a digit first.
  `--commit` must not start with `-`, and `git rev-parse --verify --quiet <commit>^{commit}` must find a commit.
  Else exit 2, with no folder made.
- It makes `sofa-worktrees` and the folder of the repository with mode 700 when they are not there.
  It refuses a link, a file, and a folder of another user (exit 4), and it sets mode 700 on a folder of the user with another mode.
- When `<scratch folder>/<name>` is there, or the worktree list has a record of that path (also a `prunable` record), exit 4.
  It prunes nothing.
- It runs `git worktree add --detach -- <path> <commit id>`.
  A failed add exits 3.
- Output: on exit 0 the last line of stdout is the real path.
  Each failure writes 1 line `sofa-worktree: <step>: <cause>` to stderr, then the git output.

`sofa-worktree take-main [--worktree <path>] [--merge]` does the git steps of station Rule 8 that need no decision, in 1 call.
The steps are "The 6 steps" of `../references/station/merge-main.md`, which the rule names.
With no `--merge` it compares the branch of an item with the new `main`, and it changes no file, no index and no branch.
With `--merge` it also merges `origin/main` into that branch.
The session keeps each decision.
The decisions are: if a merge is permitted, the commit of the files of its item, the fix of a conflict, each push, and the `REVIEW`.

- `--worktree` is the worktree of the item, or a folder in it, and the default is the current folder.
- Output: on exit 0 the last line of stdout is the result.
  The results are `up to date`, `no commit of your own`, `no conflict`, `conflict`, `merged`, `merge conflict`, `merge open` and `skipped: <cause>`.
- Exit 2 is bad input, and exit 3 is a git failure.
  On both, stdout is empty, and stderr has 1 line `sofa-worktree: <step>: <cause>`, then the git output.
  The step is `worktree`, or the number of the step of "The 6 steps": 1, 2, 3, 4, 5 or 6.
- The command runs no `git commit` and no `git push`, and it never aborts a merge, resets, checks out, stashes or prunes.
  The 1 commit that it can make is the merge commit of a merge with no conflict, which `git merge` makes.
- The notes of each step and of the output lines are comments at the function `take_main` of the script.

## sofa_watchdog_measure.py

`sofa_watchdog_measure.py TRANSCRIPT [TRANSCRIPT ...]` reads Claude Code transcripts (JSONL) and prints 1 JSON line for each file, with the file number, not the path (spec PLAN-STORY-999, Decision 3 and Measurements).
It skips sidechain records. 1 stall episode starts at the first `system` record with subtype `api_error`, or the first `assistant` record with `isApiErrorMessage`, and ends at the next verified progress: a `user` record with a `tool_result`, or an `assistant` record with text or a tool call that is not an error.
Retries and a watcher respawn before the progress stay in the same episode.
`blocked_ms` is the sum of the episode times; an episode with no progress ends at the last record and sets `open_episode`.
The keys are `requests`, `episodes`, `open_episode`, `blocked_ms`, `api_errors`, `watchdog_aborts`, `watchdog_aborts_after_output`, `stale_connection_aborts` and `timed_out_aborts`.
It prints no message text.
Exit 0: each file was read.
Exit 2: no file, or a file that cannot be read.

## onboarding_check.py

`onboarding_check.py [--repo PATH] [--json]` checks the setup of the person who runs it, for work with the sofa team of a repository.
Each row has the shape of `readiness.py` (`id`, `area`, `status`, `blocks_start`, `detail`, `fix`); `blocks_start` is always false.
The rows, in this order: `gh-login`, `repo-access` (REST `gh api repos/<Repository>`, `permissions`), 1 `marketplace-<name>` for each marketplace of `enabledPlugins`, `settings-marketplace` (`unknown`, never `missing`), 1 `plugin-<plugin>@<marketplace>` for each enabled key (an object of `claude plugin list --json` counts with no `projectPath`, or a `projectPath` that is the git root), `uv`, `person-page` (the person pages of the branch of origin that `.claude/knowledge.json` names for the graph `knowledge`, else of its default branch, from the last fetch, with the tag `github:<login>`, case ignored), `person-chat-id`, `person-owns`, `chat-channel` (the skill checks it) and `live-links`.
With no person page, it also prints 1 object with the id `draft`: the batch line, the request text and the route (the Slack channel of section 1, else `/sofa:request`).
A `.claude/settings.json` that does not parse gives `settings-marketplace` and `plugins` `unknown`; a branch of the person pages that git cannot read, or a `branch` value that is not a name, gives the 3 person rows `unknown`, with no draft.
When `person-chat-id` is `ok`, the row also has the key `slack_id`.
It reads `.claude/settings.json` only, no user or local settings file.
It reads no store, makes no fetch and writes nothing.
Exit 0: it ran to the end.
Exit 2: not a git repository, or no `docs/adlc.md`.
`READINESS_GH` and `READINESS_CLAUDE` replace `gh` and `claude`.

## Story stations

- `sofa-state story step|show|stuck|start-check` (ADR-0039, DATA-06): the progress of 1 story in a story station.
  The table `story_steps (id, story, station, at, kind, role, agent_id, round, head, pr, result, detail, next)` is append-only; the order of the rows is the order of `id`, not of `at`.
  `story step --story S --station NAME --kind K [--role R] [--agent-id A] [--round N] [--head SHA] [--pr N] [--result W] [--detail T] [--next T] [--request K]` inserts 1 row in 1 `BEGIN IMMEDIATE` transaction and prints its id.
  The kinds and their result words: `start` (no result), `report` (`done`, `failed`, `blocked`), `verdict` (`approve`, `changes`, `missing`), `blocked` (`decision`, `user step`, `team`, `spec change`, `limit`), `answer` (no result, `go on` or `amended`), `wait` (`person`, `ci`, `merge`, `amendment`), `message` (`review`, `done`), `next` (no result) and `done` (no result).
  A `start` row of a judge role also needs `--head` and `--pr`, because the count of the judged heads reads it.
  `start` and `report` need `--role`, `verdict` needs `--role`, `--head` and `--result`, `blocked`, `wait`, `message` and `report` need `--result`, and `next` needs `--next`.
  `--story` has the form `[A-Za-z0-9][A-Za-z0-9_-]*` (at most 100 characters), `--station` and `--agent-id` are 1 word, `--role` is 1 of the 9 role types (`story-specifier`, `story-architect`, `story-designer`, `story-implementer`, `story-tester`, `story-reviewer`, `story-verifier`, `story-security`, `story-code-quality`), `--round` is 1 to 3, `--head` is 40 hex characters (stored in lowercase), `--pr` is greater than 0, and `--detail` and `--next` are 1 line of at most 300 characters with no secret form (`_SECRET`).
  A bad value exits 2 with 1 line and writes nothing.
  `--request K` uses the request ledger: a second call with K and the same values writes nothing and prints nothing; other values exit 2.
  `story show --story S [--json]` prints the rows in order and the summary: the last row; the open role subagents (a `start` with no later `report` or `start` of the same `agent_id`; a `start` with no agent id stays open until a later `report` of its role); the current round and the last head (the last row that has one); the last `verdict` row of each judge at the last head (`result` and the comment id of `detail`); and the last `next` text.
  `--json` gives `{story, rows, summary}`.
  `story stuck [--limit-min 45] [--json]` reads the last row of each story.
  It skips a story whose last row is `done` or `wait`.
  The station of the last row is stuck when the newest of the `at` of that row and of the newest `heartbeats` row of that station name (the table that `session heartbeat` writes) is more than `--limit-min` minutes before `--at` (default: now).
  It prints 1 line for each stuck station: station, story, whole minutes with no progress, and the last kind, with 1 tab between; `--json` gives a list of `{station, story, minutes, kind, since}`.
  With no stuck station it prints nothing and exits 0.
  `show` and `stuck` are read commands: they make no store, and an old store with no `story_steps` table reads as a store with no rows.
  A write command adds the table to an old store (`CREATE TABLE IF NOT EXISTS`).
- `sofa-state story start-check --story S [--station NAME] [--head SHA] [--config <file>] [--json]` (PLAN-STORY-1302): says if a role of the story can start or continue.
  It writes no story row.
  With `--station`, it first does the work of `usage scan` for that station, so the cost holds the calls of the live session.
  Exit 0: a role can start.
  Exit 2: wrong use.
  Exit 3: no role can start.
  Another exit: the store cannot be read.
  Exit 3 prints 1 line for each cause: `waits: answer to the limit` (a `blocked` row `limit` with no later `answer` row `go on`), `waits: amendment` (a `blocked` row `spec change` with no later `answer` row `amended`), `limit heads <n>` (`--head` is a head that no judge got, and 4 or more judged heads are there; the line also has the words `(a new head after <n - 1> judged heads)`, but the `causes` of `--json` do not) and `limit cost <usd>` (the cost is $100 or more).
  The last 2 lines are always `judged heads: <n> of 5` and `cost: $<usd> of $100 (<state>)`.
  A judged head is a different `head` in the `start` and `verdict` rows of the 4 judge roles, over all stations, parts and PRs of the story.
  The cost is `usd` of `story cost`.
  After an `answer` row `go on`, only the rows and the calls after that row count; `amended` changes no count.
  The state is `complete`, `lower bound: <cause>` (a missing subagent log, a call with no price, or a failed scan; the limit holds for the known sum) or `not checked: no prices` (no floor configuration or no price list; only the head limit holds, and 1 line goes to stderr).
  The limits are the constants `STORY_LIMIT_HEADS` and `STORY_LIMIT_USD`.
  `--json` gives `{story, causes, judged_heads, limit_heads, usd, limit_usd, cost_state}`.
- `sofa-state story cost --story S [--config <file>] [--json]` (ADR-0039, CONSTRAINT-15): the cost of each role of the story stations of 1 story.
  `usage scan` writes `usage_calls.agent_id` (the `<id>` of the log `subagents/agent-<id>.jsonl` of a call; null for a call of the session log.
  A fork log repeats calls of its parent, so a call that the session log holds stays null in each scan order, and a call in 2 subagent logs keeps the agent id of the log that a scan read first) and `usage_children.agent_type` (the key `agentType` of `subagents/agent-<id>.meta.json` beside the log, of the form `[A-Za-z0-9][A-Za-z0-9._:-]*`, at most 100 characters; a missing or bad meta file, or a value of another form, gives the empty string; the scan reads the meta file only for an agent id with no stored type, and never changes a type that has a value).
  `open_db` adds both columns to an old store (`add_column`).
  `story cost` takes each station of the `story_steps` rows of S.
  The window of a station starts after the last row of an earlier other story of that station and ends at the first row of a later other story of that station (no limit when there is none), because a station name can serve 2 stories, 1 after the other.
  It reads the `usage_calls` and `usage_children` rows of the session name of the station in the window.
  A call with no `agent_id` goes to the line `station`; a call of a subagent goes to the `agent_type` of its `usage_children` row, or to the line `unknown` when the row is missing or has no type.
  A subagent start with no log (`found` 0) adds 1 to `missing_child_logs` of its line.
  Each line gives `agents` (the agent ids), `calls`, the 4 token counts, `usd` (`_sum_calls`: `model_price` and `call_usd` at the prices of the floor configuration, `--config` else the file of the main folder; with no configuration it prints `sofa-state: no prices, each call is unpriced: <cause>` to stderr and each call is unpriced) and `unpriced_calls`.
  The order is `station`, the 9 role types, the other types by name, then `unknown`.
  `coverage` is `incomplete` when a call is unpriced or a subagent log is missing; the text form then prints `usd and tokens are a lower bound (missing subagent logs: <n>)` for missing logs.
  `--json` gives `{story, stations, types, usd, unpriced_calls, missing_child_logs, coverage}`.
  It reads only what the last `usage scan` wrote: run `sofa-state usage scan --name <station>` first for fresh numbers.
  It is a read command: it makes no store, and an old store with no new columns or no `story_steps` table reads with nulls.
  A helper subagent that a role starts has its own type (for example `Explore`), so its cost is not in the line of the role.
  A call that a scan wrote before this change has no `agent_id` and goes to the line `station`.
- `dispatch.sh` and the station brief: a fresh start of each role runs `story-station brief --adlc <file> --main-folder <main folder> --write` (a dry run with no `--write`), and puts the brief between the lines `<adlc_brief>` and `</adlc_brief>` before the prompt of the caller.
  An exit of `brief` that is not 0 gives 1 warning line, and the session starts with no brief and reads the full file.
  For a story station, only exit 3 does this, and each other exit starts no session.
  A resume gets no brief, because its conversation has it.
- `dispatch.sh --role story-station --story <story id>` (ADR-0039): `--story` is valid only with `--role story-station`, and not with `--resume` or `--free-name`; an empty value is an error.
  A fresh start of `--role story-station` with no `--story` is an error.
  Each of these errors exits 2 with 1 line and starts no session.
  A `--free-name` of `story-station` with no `--story` works as before.
  A resume (`--resume <id>`) of `--role story-station` exits 2 with 1 line and starts no session (issue 4506): a stopped station gets a fresh start with the same `--story`, and the new session continues from the store rows.
  On a fresh start with `--story`, after the `SOFA_SESSION_NAME` step, the script runs `story-station settings --settings <json> --story=<id> --adlc <file>`, then `story-station brief --adlc <file> --main-folder <main folder>`, then `story-station agents --adlc <file> --main-folder <main folder>`, then `story-station check --settings <json> --agents <json> --main-folder <main folder>` (its output goes to stderr), and adds `--agents <json>` directly after `--settings`.
  The line that names the role file comes before the station brief.
  Each failure of 1 of the 4 but exit 3 of `brief` exits 2 and starts no session, also on `--dry-run`.
  A real start then writes the files of the brief with `story-station brief --write`, before it stops an older session; a failure exits 2.
  `DISPATCH_STORY_STATION` names another `story-station` command (tests).
  Each other role gets no `--agents` value and no hook entry.
  The models of the `--agents` entries come from the roles table as they are: they do not go through the `ANTHROPIC_DEFAULT_<FAMILY>_MODEL` mapping of `--model`.
- `story-station` and `story_station.py` (ADR-0039): the start values of a story station session.
  `agents --adlc <file> [--main-folder <dir>] [--plugin-root <dir>]` prints the `--agents` JSON on 1 line: 1 entry for each of the 9 role types (`story-specifier`, `story-architect`, `story-designer`, `story-implementer`, `story-tester`, `story-reviewer`, `story-verifier`, `story-security`, `story-code-quality`).
  Each entry has `description`, `prompt` (from `../references/story-station/role-prompt.md`, with `{role}`, `{role_type}`, `{role_class}` and `{plugin_root}` filled), `tools` for a judge (a builder gets each tool, so it has no `tools` key), and `model` from the Model cell of the row of the role in the roles table (no `model` key when the row is missing or the cell is empty or a dash).
  The prompt of a builder has the common sections and the section `## A builder` of the role prompt, and the prompt of a judge has the common sections and the section `## A judge` (D-13081).
  When the role prompt has no such section, has it 2 times or has it with no text, `agents` exits 2 with an error that names the section.
  With `--main-folder` and a station brief, each prompt also has the title of each rule (the full form), and the table of the rule files when section 2 has it.
  A row of the table that ends with role names in parentheses is only in the prompt of these roles.
  When the full form is more than 120,000 bytes, each prompt has 1 line that names the file `rules.md` of the brief folder in place of the titles (the short form).
  With `--main-folder`, the prompt of a role whose Skills cell has `skills/<name>` entries gets 1 line that starts with `Shared skills of your role:` and names each `SKILL.md` with its absolute path in that folder (the spec is the comment at `shared_skills`).
  `settings --settings <json> --story <id> [--plugin-root <dir>]` prints the settings with 1 `PreToolUse` entry (`matcher` `*`, the command `python3 "<plugin root>/hooks/story-station-hook.py"`, timeout 60; not added 2 times), `env.SOFA_STORY_STATION` `1` and `env.SOFA_STORY` `<id>`, and keeps each other key.
  With `--adlc <file>`, it also sets `enabledPlugins` `false` for each plugin of the section 1 row `Story station plugins off`, `autoMemoryEnabled` `false` and `skillListingBudgetFraction` `0.002`.
  `brief --adlc <file> --main-folder <dir> [--write]` prints the station brief: section 1 (a row of more than 600 characters only as a pointer), each rule of section 2 (a rule of more than 1,000 characters only as its title), section 5, and each other section of at most 400 characters.
  When section 2 names files of `docs/adlc/rules/`, the brief names each file with no folder and gives the folder 1 time, at the table.
  The brief copies no rule file.
  With `--write`, it also writes `<dir>/.sofa/briefs/<hash>/` with `brief.md`, `rules.md`, 1 file for each rule and 1 file for each section but section 2 (the spec is the comment at `Brief`).
  A story id matches `^[A-Za-z0-9][A-Za-z0-9_-]*$`.
  `check --settings <json> --agents <json> [--rules <file>]` exits 0 only when the settings hold the hook entry and both env values, and the agents JSON has the 9 types and each type has a rule set (a key of `sets`, or an alias to a key) in the rules file (`--rules`, then `SOFA_STORY_STATION_RULES`, then `../references/story-station-rules.json`); else it prints 1 line for each fault and exits 1.
  It also gives a fault for an agents JSON of more than 125,000 bytes and, with `--main-folder <dir>`, for a row `Story station plugins off` that names `sofa` or a plugin that a story role uses.
  Exit 1 of `brief --write`: the folder cannot be used.
  Exit 2: bad input.
  Exit 3 of `brief`: the ADLC file has not the sections or the rules that a brief needs, or section 2 names a rule file that is not a file of the main folder.
  Tests: `../tests/test_story_station_cli.py`.

## Floor rule defaults

`.claude/sofa-floor.json` of the main folder holds the rules of the owner.
A rule with no value has its default below.
A bad value in a strict field stops the read with exit 1.

`health`:

| Field | Range | Default |
| --- | --- | --- |
| `stream_stall_h` | whole number, 1 to 720 | 6 |
| `fix_rate_red` | number, 0 to 1 | 0.70 |
| `supply_red_d` | number, 0 to 90 | 1 |
| `supply_watch_d` | number, 0 to 90 | 2 |
| `normal_days` | whole number, 7 to 90 | 30 |
| `review_wait_limit` | whole number, 1 to 50 | 3 (not a field of the snapshot; `sofa-state review status` reads it) |
| `snapshot_max_age_seconds` | whole number, 60 to 86400 | 1800 (the age at which the view marks the snapshot as old; the page of the live artifact marks it 30 minutes later) |
| `heartbeat_stale_seconds` | whole number, 60 to 86400 | 900 |
| `need_critical_seconds` | whole number, 60 to 604800 | 7200 |

`policies` (an optional rule set: a file with no key `policies` is valid):

| Key | Default |
| --- | --- |
| `goal` | words `No goal is set for this period.`, period `week` (a period is `day`, `week` or `month`) |
| `wip_limit` | 2 for each stream (`product`, `quality`, `operations`); range 1 to 50 |
| `queue_order` | `finish-first` (the other value is `current`) |
| `supply_target_d` | `health.supply_watch_d` for each stream |
| `share` | `product` 60, `quality` 20, `operations` 20; the sum must be 100 |
| `not_moving_h` | 72 (whole number, 1 to 720) |
| `share_tolerance_pp` | 15 (whole number, 0 to 100) |
| `clear_wait_h` | 48 (whole number, 1 to 720) |
| `document_fix` | `refuse` (the other value is `allow`; PLAN-STORY-815, ADR-0031) |

The fix-rate floor of the policies is `health.fix_rate_red`.

`sofa-state floor document-fix [--repo <main folder>]` (PLAN-STORY-815) prints the document-fix route of `origin/main`, `refuse` or `allow`; the comment at `floor_document_fix` in `sofa_state.py` gives the rules.

`prices` (PLAN-STORY-667): `checked_at`, `models` and `us_inference_factor` come from `sofa-prices fetch --write`.
`prices_max_age_d` is a whole number of days, 1 to 365, default 30; a bad value stops the read in revision 1 and in revision 2.
Revision 2 refuses `prices.people` and `prices.weekly_hours`.

`baseline` (PLAN-STORY-667, ADR-0040): a required rule set of revision 2 (`schema_version` 2).
Revision 1 has no `baseline` and reads as before.
`baseline` holds exactly `region` (2 to 10 capital letters, template `US`), `parameters` and `people`.
Each parameter holds exactly `low`, `typical`, `high`, `unit` (the unit below), `label` and `source` (1 to 120 characters; the snapshot nulls a text that is not of the form `[A-Za-z0-9][A-Za-z0-9 ,.;:()/'%&+-]*`, and so for `role`), and `quality` (`primary`, `second-hand` or `unsourced`).
Low and high are the cheaper and the more expensive team, so low can be more than high.
Only `delay_cost` can be null in all 3 values.
The template values of `floor init` and `floor migrate`:

| Parameter | Unit | Low | Typical | High | Source | Quality |
| --- | --- | --- | --- | --- | --- | --- |
| `developer_pay` | USD per year | 105210 | 135980 | 171980 | BLS OEWS 15-1252, May 2025; owner-attributed | second-hand |
| `product_manager_pay` | USD per year | 125000 | 125000 | 125000 | Estimate | unsourced |
| `designer_pay` | USD per year | 105000 | 105000 | 105000 | Estimate | unsourced |
| `architect_pay` | USD per year | 157000 | 157000 | 157000 | Estimate | unsourced |
| `tester_pay` | USD per year | 104300 | 104300 | 104300 | Estimate | unsourced |
| `devops_pay` | USD per year | 133817 | 133817 | 133817 | Estimate | unsourced |
| `loaded_multiplier` | ratio | 1.32 | 1.35 | 1.47 | Estimate | unsourced |
| `productive_hours` | hours per person-year | 1855 | 1815 | 1799 | Estimate | unsourced |
| `weekly_hours` | hours per person-week | 40 | 40 | 40 | Estimate; proposed in the amendment of DECISION-13 for the owner to confirm | unsourced |
| `story_hours` | hours per story | 6.7 | 13 | 25 | Jellyfish benchmark, not calibrated; owner-attributed | second-hand |
| `fix_hours` | hours per closed problem | 2.4 | 6 | 15.3 | NIST 2002; owner-attributed | second-hand |
| `operations_factor` | ratio | 1.0 | 1.0 | 1.0 | Owner decision, 2026-11-17 | primary |
| `hands_on_share` | share of paid hours | 0.6 | 0.45 | 0.3 | Estimate | unsourced |
| `ai_saving` | share of paid effort | 0.15 | 0.08 | 0 | Estimate | unsourced |
| `engineer_seat` | USD per person-month | 19 | 39 | 69 | Estimate | unsourced |
| `pm_designer_seat` | USD per person-month | 20 | 20 | 20 | Estimate | unsourced |
| `token_overage` | USD per person-month | 20 | 20 | 20 | Estimate | unsourced |
| `story_cycle_d` | days per story | 3 | 9 | 15 | Estimate | unsourced |
| `region_ratio` | ratio | 1.0 | 1.0 | 1.0 | Owner decision, 2026-11-17 | primary |
| `delay_cost` | USD per feature-week | null | null | null | Operator supplies the value | unsourced |
| `operator_min_per_touch` | minutes per touch | 10 | 10 | 10 | Estimate | unsourced |

`baseline.people` is a list of 1 to 20 FTE line items, each with exactly `team` (`human-led` or `factory`), `role` (1 to 80 characters), `count` (1 to 50), `share` (0 to 100, at most 1 decimal), `pay` (a parameter that ends in `_pay`) and `seat` (`engineer_seat` or `pm_designer_seat`).
The template has 6 `human-led` items (Product manager, Designer, Architect, Developer 2, Tester, Operations engineer) and 2 `factory` items (Operator as product manager, Operator as engineer), each with share 100.
The people cost of the factory (`floor_people`) uses the `factory` items: hourly rate = pay typical × `loaded_multiplier` typical × `region_ratio` typical ÷ `productive_hours` typical, rounded to 2 places; weekly hours = `weekly_hours` typical.

`prices` of revision 1 (each key is optional; `sofa-state floor check` refuses a bad value with exit 1, and names the key, the item and the rule; the snapshot drops a bad value and counts it in `nulled`):

| Key | Form |
| --- | --- |
| `checked_at` | date, `YYYY-MM-DD` |
| `weekly_hours` | whole number, 1 to 80 (default 40) |
| `models` | model id -> `input`, `output`, `cache_read` (USD per million tokens, 0 to 10000); optional `long_context_threshold`, `long_context_factor`, `cache_write_5m`, `cache_write_1h`, `fast_factor` (1 to 10) |
| `us_inference_factor` | number, 1 to 2 (default 1.1) |
| `prices_max_age_d` | whole number, 1 to 365 (default 30) |
| `people` | a list of lines: `role` (1 to 80 characters of letters, digits, space and `():,.-`, a letter first), `count` (whole number, 1 to 50), `share` (0 to 100, at most 1 decimal), `hourly_rate` (USD, 0 to 1000) |

Optional keys of a `people` line: `basis` (`contract`, `salary` or `loaded`), `as_of` (date), `rate_low` and `rate_high` (USD, 0 to 1000; `rate_low` <= `hourly_rate` <= `rate_high`), `source` (an https URL of at most 300 characters, with no user, query or fragment) and `weekly_hours` (whole number, 1 to 80; in place of `prices.weekly_hours` for this line).
