# The result file of a unit economics run

## Result file

Follow this section only in a run of `product-finance:unit-economics`: a person's run of `/product-finance:unit-economics`, whose command's `## Every run` step 2 sends the run here, or a run of `agents/unit-economics-runner.md`. The helper of the command writes no result file: the command's `## Every run` step 2 writes it, after the reply of the helper.

Run only this plugin's own scripts, as `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/<file>.py ...`, one command per Bash call. Never run inline code in any language (`python3 -c`, `python3 -`, `uv run python`, `ruby -e`, `node -e`, a heredoc), never write a script of your own and run it, and write every file with the Write tool, never with a shell command, because only the plugin's own scripts are tested.

In a plugin run, when the `run_id` holds a `'`, it is not a plain name: do not put it in a command, because a `'` ends the quotes and the shell runs the rest of the value. Else run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/result_name.py run-id '<run_id>'` on its own. When the `run_id` holds a `'` or the command exits 2, continue with no `run_id`, as a person's run does: the run has no run folder, the result file has no `run.run_id`, no `detail` and no `-<run_id>` in its name, and the run records the gap `{"kind": "<a result kind of this command>", "label": "run_id", "why": "the run_id of the plugin-run block is not a plain name; the run used none"}`. A halt writes this gap too.

At the end of every run, a halt and a partial run too, write one result file to `.product-finance/results/` under the git root (the working directory when there is no git root).
Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/result_name.py <finished_at> <command> '<run.subject>' <run_id>` on its own, after `run.subject` is written and `finished_at` is read, and leave out `<run_id>` when the run has none or the check above found it not a plain name. Put `run.subject` in single quotes, with each `'` in it written as `'\''`. Its output is the file name: use it as printed.
When the name call is denied or fails, set `run.subject` to `name call denied` and name the file `<finished_at as YYYYMMDDTHHMMSSZ>-<command part>-name-call-denied-<run_id>.json`, where `<command part>` is `unit-economics`, leaving out `-<run_id>` when the run has none; never build a name from another subject.
In that file, record the gap `{"kind": "<a result kind of this command>", "label": "File name", "why": "name call denied; subject: <the subject the run would have written>"}`.
A denied or failed tool call never ends the run without the result file: write it with what the run has, and record each result a denied call kept from the run as a gap whose `why` names that call.
The run never overwrites an earlier file: when the name is taken and there is no `run_id`, add `-2` before `.json`, then `-3`; when it is taken and there is a `run_id`, stop and say so.

- `schema` is `"plugin-result/1"`, `plugin` is `"product-finance"`, `plugin_version` is the `version` in `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`, and `command` is `"product-finance:unit-economics"`.
- `run.started_at` is the `started_at` the run read first. Run `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/result_name.py now` once, on its own, just before you write: its output is `run.finished_at`, and the file name's timestamp is that same time written as `YYYYMMDDTHHMMSSZ`.
  Never type a time yourself, because a typed time is a guess and not the time of the run.
- `run.mode` is `automated` only when a plugin-run block is present, and `interactive` otherwise. `case` and `run_id` come from the block, in a halt too, and `run.answers` is the block's `answers_path`. With no plugin-run block, leave out `case`, `run_id` and `answers`; never take them from a file the run read, because that file can belong to another run. `run.subject` is the answer to `product`.
- `run` holds only `started_at`, `finished_at`, `mode` and `subject` and, under a plugin-run block, `case`, `run_id` and `answers`; put no other key in it.
  In a halt, `run.subject` is `unit-economics run halted before its subject was known`.
- Copy each number and sentence from the run's files as written. Never estimate, round or invent one.
- When one of this plugin's scripts computed a result's figures, its `method` names that script. Otherwise work the figures out from the formula stated in the command, with no code at all, and end its `method` with this sentence: `Computed by the model from the formula stated in the command; no script ran.`
  The command names no script, so a result without a script ends with it, unless the Magic Number estimate rule after the `Results` line adds its note.
- `id` is `<kind>-<n>`, numbered through the file from 1, whatever the kind.
- Sources. An answer is the source `{"type": "person", "ref": "answers:<input>", "date": null}` for `settled_by: person`, or the same with type `default` for `settled_by: recommended`.
  An input the answers file does not give, which the run fills from a default the command file states, is a `default` source, never `model`, because the command file states it and no model produced it: its `ref` is `"<the file>: <input>"`, and its marker `<input> = <value>` goes in `defaults`. A figure the run could not work out from an answer or a stated default is not a result: it goes into `gaps`, with the inputs it lacked in `why`.
- In a person's run, a value read from `.product-finance/assumptions.json` is a `default` source with that file as `ref`, and its marker is `<input> = <value> (assumptions.json)`.
- No result is called validated, measured or actual unless one of its sources is `customer_data` or `published`. Each source of a `unit_economics` result is `person` (an input the person gave) or `default`; `customer_data` is only for a data file the person handed over in `actual` mode, with that file as `ref`. In `projected` or `hybrid` mode no source is `customer_data`.
- In a person's run, a value the run takes from another plugin's file, or from an earlier run's file, is a `default` source with `ref` `<file>: <key>`, and its marker is `<input> = <value> (<file>)`.
- In a person's run, an answer the person picked from an option labelled as the default or as recommended is a `default` source with `ref` `asked in this run: <input>`, and that default's marker goes in `defaults`.
- `rests_on_default` is true when a source has type `default`. It is also true when the `defaults` list of marker strings is not empty; otherwise it is false.
- `detail` is the copy in the run's own folder, `.product-finance/<run_id>/<file>`. A person's run has no run folder and leaves out `detail`. Leave out the key; do not write `"detail": null`, because the checker refuses a null.
- `gaps` lists each figure the run did not produce, with its `kind`, `label` and `why`. A gap's `kind` is one of the result kinds named below: the one the missing figure belongs with, for example `unit_economics` for a Magic Number the run could not work out. A halt writes `results: []` and the gap `{"kind": "unit_economics", "label": "Unit economics", "why": "product required for a plugin run"}`.

Results, from the `unit-economics.json` this run wrote: one `unit_economics` result whose `value` holds each of `cac`, `ltv`, `ltv_cac`, `payback_months`, `churn` (monthly, in percent) and `arpa` (monthly revenue per customer) that the file holds, `unit` `"USD"`, `period` `"month"`.
When the `magic_number` block of `unit-economics.json` has `"is_estimate": true`, append that block's `estimate_note` as the last sentence of the result's `method`, whether `method` names a script or ends with the sentence for figures worked out with no code at all, `Computed by the model from the formula stated in the command; no script ran.`
This is the one exception to the default-source rule: the estimate adds no `default` source and no marker to `defaults`. Set `rests_on_default` from the other sources and markers only; the estimate alone leaves it `false`.

A defaults run of `product-finance:unit-economics`, then the same run with `data_type` answered by the person:

```json
{
  "schema": "plugin-result/1",
  "plugin": "product-finance",
  "plugin_version": "0.16.16",
  "command": "product-finance:unit-economics",
  "run": {
    "started_at": "2026-11-01T11:00:00Z",
    "finished_at": "2026-11-01T11:03:00Z",
    "mode": "automated",
    "subject": "Acme invoicing",
    "case": "business-cases/acme",
    "run_id": "acme-0301",
    "answers": "/abs/business-cases/acme/team/answers-0301.json"
  },
  "results": [
    {
      "id": "unit_economics-1",
      "kind": "unit_economics",
      "label": "Unit economics, Acme invoicing",
      "value": {
        "cac": 2000,
        "ltv": 12500,
        "ltv_cac": 6.25,
        "payback_months": 5.3,
        "churn": 3,
        "arpa": 500
      },
      "unit": "USD",
      "period": "month",
      "sources": [
        {"type": "person", "ref": "answers:sm_spend", "date": null},
        {"type": "person", "ref": "answers:new_customers", "date": null},
        {"type": "person", "ref": "answers:arpc", "date": null},
        {"type": "person", "ref": "answers:gross_margin_percent", "date": null},
        {"type": "person", "ref": "answers:monthly_churn_percent", "date": null},
        {"type": "default", "ref": "commands/unit-economics.md: data_type", "date": null},
        {"type": "default", "ref": "commands/unit-economics.md: target_payback_months", "date": null}
      ],
      "method": "Figures the person gave, taken as current state because the data type was not given: acquisition cost is spend over new customers, lifetime value is revenue per customer times gross margin over monthly churn (churn in percent). Computed by the model from the formula stated in the command; no script ran.",
      "rests_on_default": true,
      "defaults": [
        "data_type = actual",
        "target_payback_months = 12"
      ],
      "detail": ".product-finance/acme-0301/unit-economics.json"
    }
  ],
  "gaps": []
}
```

```json
{
  "schema": "plugin-result/1",
  "plugin": "product-finance",
  "plugin_version": "0.16.16",
  "command": "product-finance:unit-economics",
  "run": {
    "started_at": "2026-11-01T11:00:00Z",
    "finished_at": "2026-11-01T11:03:00Z",
    "mode": "automated",
    "subject": "Acme invoicing",
    "case": "business-cases/acme",
    "run_id": "acme-0302",
    "answers": "/abs/business-cases/acme/team/answers-0302.json"
  },
  "results": [
    {
      "id": "unit_economics-1",
      "kind": "unit_economics",
      "label": "Unit economics, Acme invoicing",
      "value": {
        "cac": 2000,
        "ltv": 12500,
        "ltv_cac": 6.25,
        "payback_months": 5.3,
        "churn": 3,
        "arpa": 500
      },
      "unit": "USD",
      "period": "month",
      "sources": [
        {"type": "person", "ref": "answers:sm_spend", "date": null},
        {"type": "person", "ref": "answers:new_customers", "date": null},
        {"type": "person", "ref": "answers:arpc", "date": null},
        {"type": "person", "ref": "answers:gross_margin_percent", "date": null},
        {"type": "person", "ref": "answers:monthly_churn_percent", "date": null},
        {"type": "person", "ref": "answers:data_type", "date": null},
        {"type": "default", "ref": "commands/unit-economics.md: target_payback_months", "date": null}
      ],
      "method": "Projected figures the person gave: acquisition cost is spend over new customers, lifetime value is revenue per customer times gross margin over monthly churn (churn in percent). Computed by the model from the formula stated in the command; no script ran.",
      "rests_on_default": true,
      "defaults": [
        "target_payback_months = 12"
      ],
      "detail": ".product-finance/acme-0302/unit-economics.json"
    }
  ],
  "gaps": []
}
```
