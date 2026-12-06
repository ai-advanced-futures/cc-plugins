/**
 * dpo-stage-fanout.js — dynamic Workflow-stage delegation fan-out.
 *
 * ADR-062 (workflow stage delegation). Runs on the workflow runtime (not
 * node) — commands/execute.md dispatches it via the `Workflow` tool, in the
 * main session, at section 7 step 6, with `args` from
 * lib/workflow_args.assemble_args. Implements the three compositions
 * section 9.1.1 names: sweep (finding only), verify (finding + one
 * checker verdict), judge-panel (finding + three judge verdicts).
 *
 * The platform contract this file must satisfy, from the `Workflow` tool:
 *   - `export const meta = {...}` is the required first statement, a pure
 *     literal with `name` and `description`.
 *   - The script BODY is the program. There is no entry function; a
 *     `function run(args)` wrapper declares something nothing calls.
 *   - `args` arrives as a global, verbatim from the tool input.
 *   - `agent(prompt, opts)` takes the prompt positionally and returns a
 *     Promise. It must be awaited, and `opts.schema` is what makes the
 *     return a validated object rather than free text.
 *
 * An earlier revision of this file violated all four. It parsed, and every
 * text predicate over it passed, because those predicates read its contents
 * and none of them asked whether it was a program. tests/unit/
 * test_shipped_workflow_script.py now asks that question directly.
 *
 * pytest cannot EXECUTE this file — it runs on a different runtime — but it
 * can parse it under a forced ES-module check and pin the contract above.
 *
 * Two text constraints remain, because named predicates in
 * lib/workflow_result_shaping.py grep for them literally:
 *
 * 1. The size ceiling is the literal `32768` (RESULT_CEILING_BYTES in
 *    lib/workflow_result_shaping.py), measured in UTF-8 BYTES via
 *    TextEncoder. Do not introduce a second numeric literal in the
 *    30000-39999 range — test_shipped_script_carries_the_ceiling_guard
 *    asserts every such literal in this file equals 32768.
 * 2. An `if (!<name>.ok)` guard on the stage-2 record, placed before the
 *    first followup `agent()` call (the judge/checker calls below, which
 *    judge or refute the finding). followup_guard_present() greps for this
 *    guard by position; moving it after a followup call breaks row 30b's
 *    only pin. `ok` is the SCRIPT'S OWN envelope field, set in stage 1 — it
 *    is never read off the value `agent()` returned, because the
 *    descriptor's `result_schema` describes the finding and declares no
 *    such key.
 */

export const meta = {
  name: "dpo-stage-fanout",
  description:
    "Fan one DPO execute-stage work list out across leaf agents, then shape the result under a byte ceiling",
  phases: [
    {
      title: "Fan out",
      detail: "one leaf per work item, then pattern-specific followups",
    },
  ],
};

const { pattern, leaf, model, effort, items, result_schema } = args;

/**
 * The fixed verdict schema (section 10) — NOT result_schema, which
 * validates the leaf's finding only and has no verdict field. Row 20c:
 * three of these plus a finding at its own cap must fit 816 bytes/item
 * (PER_ITEM_BUDGET_BYTES); the reason cap below is VERDICT_REASON_MAX_WORDS
 * (10 words) at the 10-char/word token assumption used to size it.
 */
const VERDICT_SCHEMA = {
  type: "object",
  required: ["pass", "reason"],
  additionalProperties: false,
  properties: {
    pass: { type: "boolean" },
    reason: { type: "string", maxLength: 100 },
  },
};

// Followup agents dispatched per item, by pattern. This table and
// PATTERN_AGENTS_PER_ITEM in lib/workflow_eligibility.py describe the same
// spend: that table counts the leaf too, so its value is one greater than
// the count here. test_judge_panel_agents_per_item_matches pins the
// relationship, because a divergence bills the user for agents the offer
// never mentioned.
const FOLLOWUP_COUNT = { sweep: 0, verify: 1, "judge-panel": 3 };

// Section 9.1.1 gives the two followup roles distinct prompts. A checker
// refutes; a judge reads through one named lens. The shipped script used one
// identical string for both roles and named no lens, which makes three judges
// three copies of one opinion.
const JUDGE_LENSES = ["correctness", "evidence", "materiality"];

phase("Fan out");

// The fan-out runs through `pipeline()`, not a sequential await loop.
//
// The runtime caps concurrency at min(16, CPUs-2) and a bare
// `for (const w of items) { await agent(...) }` uses none of it. This call is
// a wave-level serial point (section 14.2) — every DPO in the wave waits for
// it, including DPOs with no workflow stage — so serialising 160 dispatches
// behind it costs the whole wave. `pipeline` also starts each item's followups
// as soon as ITS leaf lands, rather than making every item wait for the
// slowest leaf.
const shaped = await pipeline(
  items,

  // Stage 1 — the leaf. One dispatch per item, always.
  //
  // The work item is appended to the prompt because `agent(prompt, opts)`
  // has no channel for it: the opts contract is label/phase/schema/model/
  // effort/isolation/agentType, and an earlier revision passed `context: work`
  // there, which the platform silently dropped. Every leaf then received a
  // byte-identical prompt and N agents were billed for one undifferentiated
  // task. `prompt_template` carries no placeholder to render into, so
  // appending the item is what makes the dispatches differ at all.
  async (work) => {
    // Every stage catches its own failure. `pipeline()` drops an item whose
    // stage THROWS to null, and a null filtered out of the result set is an
    // item that silently vanishes: the caller writes a short record set to the
    // staging file, dpo-worker consumes it, and the stage passes its coverage
    // gate having skipped work the user paid for. A stage that cannot throw
    // cannot lose its item.
    let finding;
    try {
      finding = await agent(
        `${leaf.prompt_template}\n\nItem: ${JSON.stringify(work)}`,
        {
          label: `leaf:${work.id}`,
          phase: "Fan out",
          model: model,
          effort: effort,
          schema: result_schema,
        },
      );
    } catch (err) {
      return { id: work.id, ok: false, error: `leaf threw: ${err}` };
    }

    // `agent()` returns null when the user skips it mid-run, or when the
    // subagent dies on a terminal API error after retries. That is the only
    // failure signal the platform gives. An earlier revision read
    // `leafResult.ok` instead — a key the descriptor's `result_schema` never
    // declares, since that schema describes the FINDING — so the failure
    // branch was taken for every item, after every leaf had billed.
    //
    // `ok` below is the script's own envelope field, set here where it is
    // known to be true. Row 30: a failed leaf costs one item, not the run.
    if (!finding) {
      return { id: work.id, ok: false, error: "leaf returned no result" };
    }
    return { id: work.id, ok: true, finding: finding, verdicts: [] };
  },

  // Stage 2 — the pattern's followups, if any.
  async (record) => {
    // A failed leaf runs no checker and no judges (row 30b). This guard sits
    // before the first followup agent() call, which is the position
    // followup_guard_present() checks.
    if (!record.ok) {
      return record;
    }

    const followups = FOLLOWUP_COUNT[pattern] || 0;
    if (followups === 0) {
      return record;
    }

    const finding = record.finding;
    const verdicts = [];

    try {
      for (let i = 0; i < followups; i++) {
        // This agent() call judges/refutes the finding above.
        const lens = JUDGE_LENSES[i % JUDGE_LENSES.length];
        // The role wording is inline, not lifted into a variable above the call.
        // followup_guard_present() identifies a followup call by searching this
        // call's own argument window for a refute/judge intent, so a prompt built
        // out of scope makes the leaf dispatch look like the first followup and
        // the guard look mispositioned.
        const verdict = await agent(
          pattern === "judge-panel"
            ? `Judge this finding through one named lens: ${lens}.\n\nFinding: ${JSON.stringify(finding)}`
            : `Try to refute this finding. Say refuted when you are unsure.\n\nFinding: ${JSON.stringify(finding)}`,
          {
            label: `${pattern}:${record.id}:${i}`,
            phase: "Fan out",
            model: model,
            effort: effort,
            schema: VERDICT_SCHEMA,
          },
        );

        // A null verdict costs its own followup, not the item and not the run.
        //
        // `pass: null` and not `pass: false`. A followup that returned nothing
        // cast no judgement, and recording it as false invents a substantive
        // refutation no agent made — indistinguishable, to any consumer counting
        // pass votes, from one a judge actually cast. Missing has to be
        // representable as missing.
        verdicts.push(
          verdict
            ? { pass: verdict.pass, reason: verdict.reason }
            : { pass: null, reason: "no verdict: the followup returned nothing" },
        );
      }
    } catch (err) {
      return {
        id: record.id,
        ok: true,
        finding: finding,
        verdicts: verdicts,
        error: `followups incomplete: ${err}`,
      };
    }

    return { id: record.id, ok: true, finding: finding, verdicts: verdicts };
  },
);

// Both stages catch, so nothing should be null here. If one ever is, the item
// is gone and cannot be recovered — `pipeline` hands back null, not the item —
// so the discrepancy is counted and reported rather than filtered away. A
// short record set that looks complete is worse than a short one that says so:
// the caller writes it to the staging file and the stage passes its coverage
// gate having skipped work the user paid for.
const records = shaped.filter(Boolean);
const lost = items.length - records.length;

if (lost !== 0) {
  log(`fan-out lost ${lost} of ${items.length} items to a stage failure`);
  records.push({
    id: "__incomplete__",
    ok: false,
    error: `${lost} item(s) produced no record; this result set is partial`,
  });
}

const result = { records: records };
const serialized = JSON.stringify(result);

// Size ceiling — RESULT_CEILING_BYTES (32768) in
// lib/workflow_result_shaping.py. Oversized results return a stub, never
// the payload, so a runaway leaf cannot blow the caller's context budget.
//
// Measured in UTF-8 BYTES, matching the Python reference's
// len(serialized.encode('utf-8')). String.length counts UTF-16 code units,
// which lets a non-ASCII result through at roughly three times the ceiling.
const byteLength = new TextEncoder().encode(serialized).length;

if (byteLength > 32768) {
  return { oversized: true, bytes: byteLength };
}

return result;
